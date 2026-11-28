"""
In-App GitHub Release Update Checker for Post Project Manager.
Runs asynchronously in the background to detect new versions and retrieve installer download URLs.
"""

import json
import re
import urllib.request
from typing import Any, Dict, Optional, Tuple

from PySide6.QtCore import QThread, Signal

from ..version import __version__


def parse_semver(v_str: str) -> Tuple[int, ...]:
    """Parses semantic version string like 'v1.4.0' into a tuple of integers."""
    clean = re.sub(r"^[vV]", "", v_str.strip())
    parts = []
    for p in clean.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            break
    return tuple(parts)


def check_for_updates_sync(repo: str = "cfieiras/post-project-manager") -> Optional[Dict[str, Any]]:
    """
    Synchronously queries the GitHub releases API.
    Returns release information dictionary if a newer version is available.
    """
    try:
        api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        req = urllib.request.Request(
            api_url,
            headers={"User-Agent": "PostProjectManager-App"}
        )
        with urllib.request.urlopen(req, timeout=6) as response:
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8"))
                latest_tag = data.get("tag_name", "")
                release_url = data.get("html_url", "")
                body = data.get("body", "")

                if latest_tag:
                    latest_ver = parse_semver(latest_tag)
                    curr_ver = parse_semver(__version__)
                    if latest_ver > curr_ver:
                        # Find best download asset (prefer Setup.exe or fallback to any .exe)
                        download_url = ""
                        asset_name = ""
                        for asset in data.get("assets", []):
                            a_name = asset.get("name", "").lower()
                            a_url = asset.get("browser_download_url", "")
                            if "setup" in a_name and a_name.endswith(".exe"):
                                download_url = a_url
                                asset_name = asset.get("name", "")
                                break
                            elif a_name.endswith(".exe") and not download_url:
                                download_url = a_url
                                asset_name = asset.get("name", "")

                        return {
                            "tag": latest_tag,
                            "current_version": __version__,
                            "html_url": release_url,
                            "body": body,
                            "download_url": download_url or release_url,
                            "asset_name": asset_name
                        }
    except Exception:
        pass
    return None


class UpdateCheckerThread(QThread):
    """
    Background worker thread to query GitHub releases without blocking the UI.
    """
    update_found = Signal(dict)

    def __init__(self, repo: str = "cfieiras/post-project-manager", parent=None):
        super().__init__(parent)
        self.repo = repo

    def run(self):
        info = check_for_updates_sync(self.repo)
        if info:
            self.update_found.emit(info)
