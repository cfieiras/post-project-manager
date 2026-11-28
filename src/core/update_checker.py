"""
In-App GitHub Release Update Checker for Post Project Manager.
Runs asynchronously in the background to detect new versions and notify artists.
"""

import json
import re
import urllib.request
from typing import Optional, Tuple

from PySide6.QtCore import QThread, Signal

from ..version import __version__


def parse_semver(v_str: str) -> Tuple[int, ...]:
    """Parses 'v1.4.0' or '1.3.0' into tuple of integers."""
    clean = re.sub(r"^[vV]", "", v_str.strip())
    parts = []
    for p in clean.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            break
    return tuple(parts)


class UpdateCheckerThread(QThread):
    """
    Background worker that queries GitHub releases API.
    """
    update_found = Signal(str, str, str)  # (new_version, html_url, body)

    def __init__(self, repo: str = "cfieiras/post-project-manager", parent=None):
        super().__init__(parent)
        self.repo = repo

    def run(self):
        try:
            api_url = f"https://api.github.com/repos/{self.repo}/releases/latest"
            req = urllib.request.Request(
                api_url,
                headers={"User-Agent": "PostProjectManager-App"}
            )
            with urllib.request.urlopen(req, timeout=5) as response:
                if response.status == 200:
                    data = json.loads(response.read().decode("utf-8"))
                    latest_tag = data.get("tag_name", "")
                    release_url = data.get("html_url", "")
                    body = data.get("body", "")

                    if latest_tag:
                        latest_ver = parse_semver(latest_tag)
                        curr_ver = parse_semver(__version__)
                        if latest_ver > curr_ver:
                            self.update_found.emit(latest_tag, release_url, body)
        except Exception:
            # Silent fail if offline or rate limited
            pass
