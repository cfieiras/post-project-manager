"""
Collaboration and Real-Time State Manager for Post Project Manager.
Handles user identity, project UUIDs, shot locking (concurrency), published version tracking,
activity feeds, and cloud synchronization (Supabase / REST / Offline-First).
"""

import json
import os
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config_manager import load_app_config, save_app_config


def get_current_user_name() -> str:
    """Returns configured artist display name or falls back to OS login user."""
    cfg = load_app_config()
    configured_user = cfg.get("user_name", "").strip()
    if configured_user:
        return configured_user
    try:
        return os.getlogin()
    except Exception:
        return os.environ.get("USER", os.environ.get("USERNAME", "Artist"))


def set_current_user_name(name: str) -> bool:
    """Saves configured artist display name."""
    cfg = load_app_config()
    cfg["user_name"] = name.strip()
    return save_app_config(cfg)


def get_client_id() -> str:
    """Returns or generates persistent unique station client UUID."""
    cfg = load_app_config()
    client_id = cfg.get("client_id", "").strip()
    if not client_id:
        client_id = str(uuid.uuid4())
        cfg["client_id"] = client_id
        save_app_config(cfg)
    return client_id


# Default Studio Supabase Credentials (baked into builds or overridden by env/user config)
DEFAULT_SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
DEFAULT_SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "").strip()


def get_cloud_credentials() -> Dict[str, str]:
    """Returns Supabase / Cloud configuration if provided."""
    cfg = load_app_config()
    url = cfg.get("supabase_url", "").strip() or os.environ.get("SUPABASE_URL", "").strip() or DEFAULT_SUPABASE_URL
    anon_key = cfg.get("supabase_anon_key", "").strip() or os.environ.get("SUPABASE_ANON_KEY", "").strip() or DEFAULT_SUPABASE_ANON_KEY
    return {
        "supabase_url": url,
        "supabase_anon_key": anon_key
    }


def save_cloud_credentials(url: str, anon_key: str) -> bool:
    """Saves Supabase cloud credentials."""
    cfg = load_app_config()
    cfg["supabase_url"] = url.strip()
    cfg["supabase_anon_key"] = anon_key.strip()
    return save_app_config(cfg)


def test_cloud_connection(url: str, anon_key: str) -> Tuple[bool, str]:
    """Tests if Supabase URL and Anon Key are valid and reach the REST endpoint."""
    if not url or not anon_key:
        return False, "URL and Anon Key cannot be empty."
    clean_url = url.strip().rstrip("/")
    if not clean_url.startswith(("http://", "https://")):
        return False, "URL must start with https:// or http://"
    try:
        import urllib.request
        endpoint = f"{clean_url}/rest/v1/"
        headers = {
            "apikey": anon_key.strip(),
            "Authorization": f"Bearer {anon_key.strip()}",
            "User-Agent": "PostProjectManager-App"
        }
        req = urllib.request.Request(endpoint, headers=headers)
        with urllib.request.urlopen(req, timeout=5) as response:
            if response.status in (200, 204):
                return True, "Connection successful! Cloud sync service is active and reachable."
            return True, f"Connected with HTTP {response.status}."
    except Exception as e:
        return False, f"Connection failed: {e}"



def ensure_project_uuid(project_meta_file: Path, meta_dict: Dict[str, Any]) -> str:
    """
    Ensures that a project has a persistent project_uuid in project_meta.json.
    Auto-upgrades legacy projects seamlessly.
    """
    project_uuid = meta_dict.get("project_uuid")
    if not project_uuid:
        project_uuid = str(uuid.uuid4())
        meta_dict["project_uuid"] = project_uuid
        try:
            with open(project_meta_file, "w", encoding="utf-8") as f:
                json.dump(meta_dict, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Warning: Failed to save project_uuid: {e}")
    return project_uuid


class CollaborationManager:
    """
    Manages real-time multi-user state:
    - Shot locking (presence / who is editing what)
    - Published version registry (preventing accidental overwrite)
    - Activity feed (real-time audit log of team actions)
    - Local-first persistence with optional cloud sync
    """

    def __init__(self, project_path: Path, project_meta: Dict[str, Any]):
        self.project_path = project_path
        self.project_meta = project_meta
        self.pipeline_dir = self.project_path / "_pipeline"
        self.collab_file = self.pipeline_dir / "collab_data.json"
        self.activity_file = self.pipeline_dir / "activity_feed.json"

        # Ensure project UUID
        meta_file = self.pipeline_dir / "project_meta.json"
        self.project_uuid = ensure_project_uuid(meta_file, self.project_meta)

        self.user_name = get_current_user_name()
        self.client_id = get_client_id()

        # Load local collab data
        self.data = self._load_json(self.collab_file, default={
            "published_versions": {},  # { "seq_shot": "v002" }
            "active_locks": {}         # { "seq_shot": { "user": ..., "client_id": ..., "time": ..., "software": ... } }
        })
        self.activities = self._load_json(self.activity_file, default=[])

        # Clean expired locks (locks older than 2 hours are considered stale)
        self.cleanup_stale_locks()

    def _load_json(self, file_path: Path, default: Any) -> Any:
        if file_path.exists():
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return default

    def _save_json(self, file_path: Path, data: Any):
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Warning: Failed to save {file_path.name}: {e}")

    # ================= 1. SHOT LOCKING / PRESENCE =================

    def acquire_lock(self, shot_key: str, software: str, version: str) -> Dict[str, Any]:
        """Registers that current user is actively working on a shot."""
        self.reload()
        now_iso = datetime.now().isoformat()
        lock_info = {
            "user_name": self.user_name,
            "client_id": self.client_id,
            "software": software,
            "version": version,
            "acquired_at": now_iso,
            "timestamp": time.time()
        }
        self.data.setdefault("active_locks", {})[shot_key] = lock_info
        self._save_json(self.collab_file, self.data)

        self.log_activity(
            action_type="lock_acquired",
            message=f"{self.user_name} started working on {shot_key} ({version} in {software})"
        )
        self._push_to_cloud_lock(shot_key, lock_info)
        return lock_info

    def release_lock(self, shot_key: str):
        """Releases lock on a shot if held by current station."""
        self.reload()
        locks = self.data.get("active_locks", {})
        if shot_key in locks:
            lock = locks[shot_key]
            # Release if owned by this client or forced
            if lock.get("client_id") == self.client_id:
                del locks[shot_key]
                self._save_json(self.collab_file, self.data)
                self.log_activity(
                    action_type="lock_released",
                    message=f"{self.user_name} finished working on {shot_key}"
                )
                self._delete_cloud_lock(shot_key)

    def get_lock(self, shot_key: str) -> Optional[Dict[str, Any]]:
        """Returns active lock info if shot is being worked on by someone else."""
        self.reload()
        locks = self.data.get("active_locks", {})
        lock = locks.get(shot_key)
        if not lock:
            return None
        # Check if expired (stale after 2 hours)
        if time.time() - lock.get("timestamp", 0) > 7200:
            del locks[shot_key]
            self._save_json(self.collab_file, self.data)
            return None
        return lock

    def is_locked_by_other(self, shot_key: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """Returns (True, lock_info) if shot is locked by another artist."""
        lock = self.get_lock(shot_key)
        if lock and lock.get("client_id") != self.client_id:
            return True, lock
        return False, lock

    def cleanup_stale_locks(self):
        """Removes locks older than 2 hours."""
        locks = self.data.get("active_locks", {})
        now = time.time()
        changed = False
        for k in list(locks.keys()):
            if now - locks[k].get("timestamp", 0) > 7200:
                del locks[k]
                changed = True
        if changed:
            self._save_json(self.collab_file, self.data)

    # ================= 2. PUBLISH & VERSION MANAGEMENT =================

    def mark_version_published(
        self,
        shot_key: str,
        version: str,
        notes: str = "",
        render_types: Optional[List[str]] = None
    ):
        """Marks a version as published, recording audit timestamp and artist."""
        self.reload()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        pub_info = {
            "version": version,
            "published_by": self.user_name,
            "published_at": now_str,
            "notes": notes,
            "renders": render_types or []
        }
        self.data.setdefault("published_versions", {})[shot_key] = pub_info
        self._save_json(self.collab_file, self.data)

        self.log_activity(
            action_type="version_published",
            message=f"{self.user_name} published {version} for {shot_key}" + (f": '{notes}'" if notes else "")
        )
        self._push_to_cloud_publish(shot_key, pub_info)

    def get_published_info(self, shot_key: str) -> Optional[Dict[str, Any]]:
        """Returns publication details for the shot."""
        self.reload()
        return self.data.get("published_versions", {}).get(shot_key)

    def is_version_published(self, shot_key: str, version: str) -> bool:
        """Returns True if the specified version has already been published."""
        info = self.get_published_info(shot_key)
        if info and info.get("version") == version:
            return True
        return False

    # ================= 3. ACTIVITY FEED =================

    def log_activity(self, action_type: str, message: str):
        """Appends an event to the project activity feed."""
        now_str = datetime.now().strftime("%H:%M")
        event = {
            "id": str(uuid.uuid4()),
            "timestamp": now_str,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "user_name": self.user_name,
            "action_type": action_type,
            "message": message
        }
        self.activities.insert(0, event)
        # Keep latest 200 events
        if len(self.activities) > 200:
            self.activities = self.activities[:200]
        self._save_json(self.activity_file, self.activities)
        self._push_to_cloud_activity(event)

    def get_recent_activities(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns recent activity entries."""
        self.reload()
        return self.activities[:limit]

    def reload(self):
        """Reloads latest state from disk and pulls cloud updates if available."""
        self.data = self._load_json(self.collab_file, default={
            "published_versions": {},
            "active_locks": {}
        })
        self.activities = self._load_json(self.activity_file, default=[])
        self.user_name = get_current_user_name()
        self.pull_from_cloud()

    def pull_from_cloud(self):
        """Pulls active locks, published versions, and activity feed from Supabase."""
        creds = get_cloud_credentials()
        url = creds.get("supabase_url")
        key = creds.get("supabase_anon_key")
        if not url or not key:
            return

        clean_url = url.strip().rstrip("/")
        headers = self._get_cloud_headers(key)

        try:
            import urllib.request

            # 1. Pull active locks
            locks_url = f"{clean_url}/rest/v1/active_locks?project_uuid=eq.{self.project_uuid}&select=*"
            req_locks = urllib.request.Request(locks_url, headers=headers)
            with urllib.request.urlopen(req_locks, timeout=3) as resp:
                if resp.status == 200:
                    remote_locks = json.loads(resp.read().decode("utf-8"))
                    changed = False
                    for l in remote_locks:
                        k = l.get("shot_key")
                        if k and (k not in self.data["active_locks"] or self.data["active_locks"][k].get("client_id") != self.client_id):
                            self.data["active_locks"][k] = {
                                "user_name": l.get("user_name"),
                                "client_id": l.get("client_id"),
                                "software": l.get("software"),
                                "version": l.get("version"),
                                "acquired_at": l.get("updated_at"),
                                "timestamp": time.time()
                            }
                            changed = True
                    if changed:
                        self._save_json(self.collab_file, self.data)

            # 2. Pull published versions
            pub_url = f"{clean_url}/rest/v1/published_versions?project_uuid=eq.{self.project_uuid}&select=*"
            req_pub = urllib.request.Request(pub_url, headers=headers)
            with urllib.request.urlopen(req_pub, timeout=3) as resp:
                if resp.status == 200:
                    remote_pubs = json.loads(resp.read().decode("utf-8"))
                    changed = False
                    for p in remote_pubs:
                        k = p.get("shot_key")
                        if k:
                            self.data["published_versions"][k] = {
                                "version": p.get("version"),
                                "published_by": p.get("published_by"),
                                "published_at": p.get("published_at"),
                                "notes": p.get("notes", "")
                            }
                            changed = True
                    if changed:
                        self._save_json(self.collab_file, self.data)

            # 3. Pull recent activity feed
            act_url = f"{clean_url}/rest/v1/activity_feed?project_uuid=eq.{self.project_uuid}&order=created_at.desc&limit=50&select=*"
            req_act = urllib.request.Request(act_url, headers=headers)
            with urllib.request.urlopen(req_act, timeout=3) as resp:
                if resp.status == 200:
                    remote_acts = json.loads(resp.read().decode("utf-8"))
                    existing_msgs = {a.get("message") for a in self.activities}
                    for a in reversed(remote_acts):
                        msg = a.get("message")
                        if msg and msg not in existing_msgs:
                            created = a.get("created_at", "")
                            time_str = created[11:16] if len(created) >= 16 else ""
                            date_str = created[:10] if len(created) >= 10 else ""
                            self.activities.insert(0, {
                                "id": str(uuid.uuid4()),
                                "timestamp": time_str,
                                "date": date_str,
                                "user_name": a.get("user_name"),
                                "action_type": a.get("action_type"),
                                "message": msg
                            })
                    self._save_json(self.activity_file, self.activities)
        except Exception:
            pass


    # ================= 4. CLOUD SYNC (SUPABASE / REST) =================

    def _get_cloud_headers(self, anon_key: str) -> Dict[str, str]:
        return {
            "apikey": anon_key,
            "Authorization": f"Bearer {anon_key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation"
        }

    def _push_to_cloud_lock(self, shot_key: str, lock_info: dict):
        creds = get_cloud_credentials()
        url = creds.get("supabase_url")
        key = creds.get("supabase_anon_key")
        if not url or not key:
            return
        try:
            import urllib.request
            endpoint = f"{url.rstrip('/')}/rest/v1/active_locks"
            payload = {
                "project_uuid": self.project_uuid,
                "shot_key": shot_key,
                "user_name": lock_info.get("user_name"),
                "client_id": lock_info.get("client_id"),
                "software": lock_info.get("software"),
                "version": lock_info.get("version"),
                "updated_at": lock_info.get("acquired_at")
            }
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers=self._get_cloud_headers(key),
                method="POST"
            )
            urllib.request.urlopen(req, timeout=3)
        except Exception:
            pass

    def _delete_cloud_lock(self, shot_key: str):
        creds = get_cloud_credentials()
        url = creds.get("supabase_url")
        key = creds.get("supabase_anon_key")
        if not url or not key:
            return
        try:
            import urllib.request
            endpoint = f"{url.rstrip('/')}/rest/v1/active_locks?project_uuid=eq.{self.project_uuid}&shot_key=eq.{shot_key}"
            req = urllib.request.Request(
                endpoint,
                headers=self._get_cloud_headers(key),
                method="DELETE"
            )
            urllib.request.urlopen(req, timeout=3)
        except Exception:
            pass

    def _push_to_cloud_publish(self, shot_key: str, pub_info: dict):
        creds = get_cloud_credentials()
        url = creds.get("supabase_url")
        key = creds.get("supabase_anon_key")
        if not url or not key:
            return
        try:
            import urllib.request
            endpoint = f"{url.rstrip('/')}/rest/v1/published_versions"
            payload = {
                "project_uuid": self.project_uuid,
                "shot_key": shot_key,
                "version": pub_info.get("version"),
                "published_by": pub_info.get("published_by"),
                "notes": pub_info.get("notes"),
                "published_at": pub_info.get("published_at")
            }
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers=self._get_cloud_headers(key),
                method="POST"
            )
            urllib.request.urlopen(req, timeout=3)
        except Exception:
            pass

    def _push_to_cloud_activity(self, event: dict):
        creds = get_cloud_credentials()
        url = creds.get("supabase_url")
        key = creds.get("supabase_anon_key")
        if not url or not key:
            return
        try:
            import urllib.request
            endpoint = f"{url.rstrip('/')}/rest/v1/activity_feed"
            payload = {
                "project_uuid": self.project_uuid,
                "user_name": event.get("user_name"),
                "action_type": event.get("action_type"),
                "message": event.get("message"),
                "created_at": datetime.now().isoformat()
            }
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers=self._get_cloud_headers(key),
                method="POST"
            )
            urllib.request.urlopen(req, timeout=3)
        except Exception:
            pass
