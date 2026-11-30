"""
Unit and integration tests for CollaborationManager, Publish Workflow, and Version Locking.
"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from src.core.collaboration_manager import (
    CollaborationManager, get_current_user_name, set_current_user_name,
    get_client_id, ensure_project_uuid
)
from src.core.update_checker import parse_semver
from src.ui.open_shot_dialog import increment_version_in_filename, create_user_work_copy
from src.version import __version__


class TestCollaborationAndPublish(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.project_path = Path(self.test_dir) / "PRJ_TEST"
        self.pipeline_dir = self.project_path / "_pipeline"
        self.pipeline_dir.mkdir(parents=True)

        self.meta = {
            "project_name": "PRJ_TEST",
            "project_settings": {"fps": 24.0, "resolution": "1920x1080"},
            "sequences": {"sq010": ["sh010", "sh020"]}
        }
        with open(self.pipeline_dir / "project_meta.json", "w", encoding="utf-8") as f:
            json.dump(self.meta, f)

        self.collab = CollaborationManager(self.project_path, self.meta)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_version_bump(self):
        self.assertEqual(__version__, "1.4.2")
        self.assertGreater(parse_semver(__version__), parse_semver("1.3.0"))

    def test_auto_project_uuid_generation(self):
        self.assertTrue(bool(self.collab.project_uuid))
        with open(self.pipeline_dir / "project_meta.json", "r", encoding="utf-8") as f:
            saved_meta = json.load(f)
        self.assertEqual(saved_meta.get("project_uuid"), self.collab.project_uuid)

    def test_shot_locking_lifecycle(self):
        shot_key = "sq010_sh010"
        # 1. Acquire lock
        lock = self.collab.acquire_lock(shot_key, "Nuke", "v001")
        self.assertEqual(lock["software"], "Nuke")
        self.assertEqual(lock["version"], "v001")

        # 2. Query lock
        active_lock = self.collab.get_lock(shot_key)
        self.assertIsNotNone(active_lock)
        self.assertEqual(active_lock["user_name"], self.collab.user_name)

        # 3. Release lock
        self.collab.release_lock(shot_key)
        self.assertIsNone(self.collab.get_lock(shot_key))

    def test_published_version_tracking(self):
        shot_key = "sq010_sh010"
        self.assertFalse(self.collab.is_version_published(shot_key, "v001"))

        # Mark published
        self.collab.mark_version_published(shot_key, "v001", "Approved matte", ["Review"])
        self.assertTrue(self.collab.is_version_published(shot_key, "v001"))
        self.assertFalse(self.collab.is_version_published(shot_key, "v002"))

        pub_info = self.collab.get_published_info(shot_key)
        self.assertEqual(pub_info["version"], "v001")
        self.assertEqual(pub_info["notes"], "Approved matte")

    def test_activity_logging(self):
        self.collab.log_activity("custom_action", "Artist updated comp")
        acts = self.collab.get_recent_activities(limit=10)
        self.assertTrue(any("Artist updated comp" in a["message"] for a in acts))

    def test_filename_helpers(self):
        p = Path("sq010_sh010_comp_v002.nk")
        inc = increment_version_in_filename(p)
        self.assertEqual(inc.name, "sq010_sh010_comp_v003.nk")

        user_copy = create_user_work_copy(p, "Martín")
        self.assertEqual(user_copy.name, "sq010_sh010_comp_v002_mart_n.nk")

    def test_scan_all_shots_progress(self):
        from src.core.shot_scanner import ShotScanner
        callbacks = []
        def on_prog(curr, tot, msg):
            callbacks.append((curr, tot, msg))

        shots = ShotScanner.scan_all_shots(self.project_path, self.meta["sequences"], progress_callback=on_prog)
        self.assertEqual(len(shots), 2)
        self.assertEqual(len(callbacks), 2)
        self.assertEqual(callbacks[-1][0], 2)
        self.assertEqual(callbacks[-1][1], 2)

    def test_project_load_worker(self):
        from src.ui.project_loader_dialog import ProjectLoadWorker
        worker = ProjectLoadWorker(self.project_path)
        progress_events = []
        finished_data = {}

        worker.progress.connect(lambda c, t, m: progress_events.append((c, t, m)))
        worker.finished.connect(lambda d: finished_data.update(d))

        worker.run()
        self.assertTrue(len(progress_events) >= 3)
        self.assertIn("meta", finished_data)
        self.assertIn("scanned_shots", finished_data)
        self.assertEqual(len(finished_data["scanned_shots"]), 2)


if __name__ == "__main__":
    unittest.main()
