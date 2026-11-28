"""
Publish Shot Version Dialog for Post Project Manager.
Allows artists to submit a specific version for review, append supervisor notes,
flag version as officially published, and trigger background headless renders.
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QGroupBox, QHBoxLayout, QLabel,
    QPlainTextEdit, QPushButton, QVBoxLayout
)

from .theme import get_app_icon


class PublishDialog(QDialog):
    """
    Dialog for officially publishing a shot version to review.
    """

    def __init__(
        self,
        shot_data: dict,
        target_version: str,
        current_notes: str = "",
        user_name: str = "Artist",
        parent=None
    ):
        super().__init__(parent)
        self.shot_data = shot_data
        self.target_version = target_version
        self.current_notes = current_notes
        self.user_name = user_name

        self.confirmed = False
        self.publish_notes = ""
        self.render_review = True
        self.render_hires = False

        shot_name = shot_data.get("shot_name", "")
        seq_name = shot_data.get("seq_name", "")
        self.shot_display = f"{seq_name} / {shot_name}"

        self.setWindowTitle(f"Publish Shot Version - {self.shot_display} ({target_version})")
        self.setWindowIcon(get_app_icon())
        self.resize(560, 420)
        self.setMinimumSize(480, 360)

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)

        # Header info
        header_lbl = QLabel(
            f"<div style='font-size: 15px; color: #4da6ff; font-weight: bold;'>Publish {self.target_version}</div>"
            f"<div style='color: #b0b0b8; font-size: 12px; margin-top: 3px;'>"
            f"Shot: <b>{self.shot_display}</b> &nbsp;|&nbsp; Publishing as: <b>{self.user_name}</b>"
            f"</div>"
        )
        layout.addWidget(header_lbl)

        # Explanatory tip
        tip_box = QLabel(
            "Publishing marks this version as official, notifies team members in real-time, "
            "changes status to <b>Pending Review</b>, and triggers the selected render passes."
        )
        tip_box.setStyleSheet(
            "background-color: #1a222d; border-left: 3px solid #2196f3; "
            "padding: 8px 10px; border-radius: 4px; color: #d0d8e4; font-size: 11px;"
        )
        tip_box.setWordWrap(True)
        layout.addWidget(tip_box)

        # Notes section
        notes_group = QGroupBox("Review & Delivery Notes")
        ng_layout = QVBoxLayout(notes_group)
        ng_layout.setSpacing(6)

        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText("Describe changes made in this version (e.g. Adjusted matte feather, fixed shadow integration)...")
        self.notes_edit.setStyleSheet(
            "QPlainTextEdit { background-color: #18181c; border: 1px solid #363644; "
            "border-radius: 4px; padding: 6px; color: #ffffff; font-size: 12px; }"
            "QPlainTextEdit:focus { border: 1px solid #4da6ff; }"
        )
        ng_layout.addWidget(self.notes_edit)
        layout.addWidget(notes_group)

        # Render options
        render_group = QGroupBox("Render Targets")
        rg_layout = QVBoxLayout(render_group)
        rg_layout.setSpacing(6)

        self.cb_render_review = QCheckBox(f"Render Review Proxy ({self.target_version}) — Recommended for dailies")
        self.cb_render_review.setChecked(True)
        rg_layout.addWidget(self.cb_render_review)

        self.cb_render_hires = QCheckBox(f"Render High-Res Master ({self.target_version}) — 16-bit Half OpenEXR frames")
        self.cb_render_hires.setChecked(False)
        rg_layout.addWidget(self.cb_render_hires)

        layout.addWidget(render_group)

        # Action Buttons
        btn_bar = QHBoxLayout()
        btn_bar.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_bar.addWidget(btn_cancel)

        btn_publish = QPushButton(f"🚀 Publish & Render ({self.target_version})")
        btn_publish.setObjectName("primaryButton")
        btn_publish.setStyleSheet(
            "QPushButton { background-color: #ff9800; color: #101010; font-weight: bold; padding: 7px 18px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #ffa726; }"
        )
        btn_publish.clicked.connect(self.on_publish_clicked)
        btn_bar.addWidget(btn_publish)

        layout.addLayout(btn_bar)

    def on_publish_clicked(self):
        self.confirmed = True
        self.publish_notes = self.notes_edit.toPlainText().strip()
        self.render_review = self.cb_render_review.isChecked()
        self.render_hires = self.cb_render_hires.isChecked()
        self.accept()

    def get_result(self) -> Tuple[bool, str, bool, bool]:
        """Returns (confirmed, notes, render_review, render_hires)."""
        return self.confirmed, self.publish_notes, self.render_review, self.render_hires
