"""
Smart Open & Version Decision Dialog for Post Project Manager.
Handles concurrency locks (when another artist is working on the shot)
and published version protection (prompting to increment version or create a personal work copy).
"""

import re
import shutil
from pathlib import Path
from typing import Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QGroupBox, QHBoxLayout, QLabel,
    QPushButton, QRadioButton, QVBoxLayout, QWidget
)

from ..core.nuke_generator import conform_nuke_script_write_paths
from .theme import get_app_icon


def increment_version_in_filename(filepath: Path) -> Path:
    """
    Given a file like 'proj_sq010_sh010_comp_v002.nk',
    generates 'proj_sq010_sh010_comp_v003.nk' in the same folder.
    """
    stem = filepath.stem
    match = re.search(r"[vV](\d+)", stem)
    if match:
        curr_ver = int(match.group(1))
        padding = len(match.group(1))
        next_ver = curr_ver + 1
        new_stem = stem[:match.start()] + f"v{next_ver:0{padding}d}" + stem[match.end():]
        return filepath.parent / f"{new_stem}{filepath.suffix}"
    # Fallback if no version token found
    return filepath.parent / f"{stem}_v002{filepath.suffix}"


def create_user_work_copy(filepath: Path, user_name: str) -> Path:
    """
    Given 'proj_sq010_sh010_comp_v002.nk' and user 'cristian',
    creates 'proj_sq010_sh010_comp_v002_cristian.nk'.
    """
    clean_user = re.sub(r"[^a-zA-Z0-9_-]", "_", user_name.lower())
    new_stem = f"{filepath.stem}_{clean_user}"
    return filepath.parent / f"{new_stem}{filepath.suffix}"


class OpenShotDecisionDialog(QDialog):
    """
    Presents the artist with safe choices when opening a shot file that is
    either currently locked by a teammate or was already published.
    """

    MODE_NEXT_VERSION = "next_version"
    MODE_OPEN_EXISTING = "open_existing"
    MODE_PERSONAL_COPY = "personal_copy"

    def __init__(
        self,
        filepath: Path,
        shot_display: str,
        is_locked_by_other: bool = False,
        lock_info: Optional[dict] = None,
        is_published: bool = False,
        published_info: Optional[dict] = None,
        user_name: str = "Artist",
        parent=None
    ):
        super().__init__(parent)
        self.filepath = filepath
        self.shot_display = shot_display
        self.is_locked = is_locked_by_other
        self.lock_info = lock_info or {}
        self.is_published = is_published
        self.published_info = published_info or {}
        self.user_name = user_name

        self.selected_action: Optional[str] = None
        self.target_file_to_open: Optional[Path] = filepath

        self.setWindowTitle("Launch Decision - Post Project Manager")
        self.setWindowIcon(get_app_icon())
        self.resize(540, 380)
        self.setMinimumSize(460, 320)

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        # 1. Warning Banner
        if self.is_locked:
            locking_user = self.lock_info.get("user_name", "Another artist")
            software = self.lock_info.get("software", "DCC")
            version = self.lock_info.get("version", "")
            banner_title = "⚠️ Shot Currently In Use by Team Member"
            banner_desc = (
                f"<b>{locking_user}</b> is currently working on <b>{self.shot_display}</b> "
                f"({version} in {software}).<br>"
                f"Opening the same file directly might overwrite each other's changes."
            )
            banner_style = "background-color: #3e2723; border-left: 4px solid #ff5722; color: #ffebee;"
        else:
            pub_ver = self.published_info.get("version", self.filepath.name)
            pub_by = self.published_info.get("published_by", "Team")
            pub_at = self.published_info.get("published_at", "")
            banner_title = "📦 Version Already Published"
            banner_desc = (
                f"Version <b>{pub_ver}</b> was already submitted for review "
                f"by <b>{pub_by}</b> ({pub_at}).<br>"
                f"To keep historical renders matching project files, it is recommended to increment to the next version."
            )
            banner_style = "background-color: #1a2733; border-left: 4px solid #29b6f6; color: #e1f5fe;"

        banner = QLabel(
            f"<div style='font-size: 13px; font-weight: bold; margin-bottom: 4px;'>{banner_title}</div>"
            f"<div style='font-size: 11px;'>{banner_desc}</div>"
        )
        banner.setStyleSheet(f"{banner_style} padding: 10px 12px; border-radius: 4px;")
        banner.setWordWrap(True)
        layout.addWidget(banner)

        # 2. Options Group
        group = QGroupBox("Select how to open this shot:")
        g_layout = QVBoxLayout(group)
        g_layout.setSpacing(10)

        next_file = increment_version_in_filename(self.filepath)
        user_file = create_user_work_copy(self.filepath, self.user_name)

        # Option A: Increment Next Version (Available especially if published)
        if not self.is_locked and self.is_published:
            self.rb_next = QRadioButton(f"🟢 Create & Open Next Version ({next_file.name})")
            self.rb_next.setChecked(True)
            self.rb_next.setToolTip("Duplicates scene to next version and conforms write paths")
            g_layout.addWidget(self.rb_next)
        else:
            self.rb_next = None

        # Option B: Personal Work Copy (Ideal when someone else has the file open)
        self.rb_personal = QRadioButton(f"🔵 Create Personal Work Copy ({user_file.name})")
        if self.is_locked:
            self.rb_personal.setChecked(True)
        self.rb_personal.setToolTip("Creates your own isolated copy with your username without altering official pipeline numbers")
        g_layout.addWidget(self.rb_personal)

        # Option C: Open existing / published file directly
        self.rb_existing = QRadioButton(f"🟡 Open Existing File ({self.filepath.name})")
        if not self.is_locked and not self.is_published:
            self.rb_existing.setChecked(True)
        self.rb_existing.setToolTip("Opens the original file directly")
        g_layout.addWidget(self.rb_existing)

        layout.addWidget(group)

        # 3. Action Buttons
        btn_bar = QHBoxLayout()
        btn_bar.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_bar.addWidget(btn_cancel)

        btn_confirm = QPushButton("Open Scene")
        btn_confirm.setObjectName("primaryButton")
        btn_confirm.setStyleSheet(
            "QPushButton { background-color: #2196f3; color: #ffffff; font-weight: bold; padding: 6px 18px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #1e88e5; }"
        )
        btn_confirm.clicked.connect(self.on_confirm)
        btn_bar.addWidget(btn_confirm)

        layout.addLayout(btn_bar)

    def on_confirm(self):
        if self.rb_next and self.rb_next.isChecked():
            self.selected_action = self.MODE_NEXT_VERSION
            next_path = increment_version_in_filename(self.filepath)
            # Duplicate file
            try:
                shutil.copy2(self.filepath, next_path)
                # If Nuke, conform write paths
                if next_path.suffix.lower() == ".nk":
                    conform_nuke_script_write_paths(next_path)
                self.target_file_to_open = next_path
            except Exception as e:
                print(f"Error duplicating to next version: {e}")
                self.target_file_to_open = self.filepath

        elif self.rb_personal.isChecked():
            self.selected_action = self.MODE_PERSONAL_COPY
            user_path = create_user_work_copy(self.filepath, self.user_name)
            try:
                if not user_path.exists():
                    shutil.copy2(self.filepath, user_path)
                self.target_file_to_open = user_path
            except Exception as e:
                print(f"Error creating personal copy: {e}")
                self.target_file_to_open = self.filepath

        else:
            self.selected_action = self.MODE_OPEN_EXISTING
            self.target_file_to_open = self.filepath

        self.accept()

    def get_file_to_open(self) -> Optional[Path]:
        return self.target_file_to_open
