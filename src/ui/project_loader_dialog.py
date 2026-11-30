"""
Project Loader Dialog for Post Project Manager.
Displays a modern, sleek progress loader while reading project metadata,
synchronizing cloud collaboration, and scanning shots on disk.
"""

import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QProgressBar,
    QWidget, QApplication
)

from ..core.shot_scanner import ShotScanner
from ..core.collaboration_manager import CollaborationManager
from .theme import get_app_icon, get_app_icon_pixmap


class ProjectLoadWorker(QThread):
    progress = Signal(int, int, str)  # current, total, status_message
    finished = Signal(dict)
    failed = Signal(str)

    def __init__(self, project_path: Path):
        super().__init__()
        self.project_path = project_path

    def run(self):
        try:
            self.progress.emit(5, 100, "Reading project metadata...")
            meta_file = self.project_path / "_pipeline" / "project_meta.json"
            shot_data_file = self.project_path / "_pipeline" / "shot_data.json"

            meta: Dict[str, Any] = {}
            if meta_file.exists():
                try:
                    with open(meta_file, "r", encoding="utf-8") as f:
                        meta = json.load(f)
                except Exception:
                    pass

            shot_data: Dict[str, Any] = {}
            if shot_data_file.exists():
                try:
                    with open(shot_data_file, "r", encoding="utf-8") as f:
                        shot_data = json.load(f)
                except Exception:
                    pass

            self.progress.emit(20, 100, "Synchronizing cloud collaboration...")
            collab_manager = CollaborationManager(self.project_path, meta)

            sequences = meta.get("sequences", {})
            total_shots = sum(len(shots) for shots in sequences.values()) if sequences else 0

            def on_shot_progress(curr: int, tot: int, msg: str):
                pct = 25 + int((curr / max(tot, 1)) * 70)
                self.progress.emit(pct, 100, msg)

            self.progress.emit(25, 100, "Scanning shots and versions on disk...")
            scanned_shots = ShotScanner.scan_all_shots(
                self.project_path, sequences, progress_callback=on_shot_progress
            )

            self.progress.emit(100, 100, "Workspace ready!")
            self.finished.emit({
                "meta": meta,
                "shot_data": shot_data,
                "collab_manager": collab_manager,
                "scanned_shots": scanned_shots
            })
        except Exception as e:
            self.failed.emit(str(e))


class ProjectLoaderDialog(QDialog):
    def __init__(self, project_path: Path, parent=None):
        super().__init__(parent)
        self.project_path = project_path
        self.loaded_data: Optional[Dict[str, Any]] = None
        self.error_message: Optional[str] = None

        self.setWindowTitle(f"Opening {self.project_path.name}...")
        self.setWindowIcon(get_app_icon())
        self.setWindowFlags(Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint)
        self.setFixedSize(450, 170)
        self.setModal(True)

        self.init_ui()
        self.start_loading()

    def init_ui(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #1a1a24;
                border: 1px solid #2e3245;
                border-radius: 8px;
            }
            QLabel {
                color: #e0e0e8;
            }
            QProgressBar {
                background-color: #12121a;
                border: 1px solid #2c3042;
                border-radius: 4px;
                text-align: center;
                color: #ffffff;
                font-size: 11px;
                font-weight: bold;
                height: 18px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1976d2, stop:1 #4da6ff);
                border-radius: 3px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        # Header with Logo & Title
        header = QHBoxLayout()
        header.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_app_icon_pixmap(32))
        header.addWidget(icon_lbl)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        title_lbl = QLabel(f"<b>Opening {self.project_path.name}</b>")
        title_lbl.setStyleSheet("font-size: 14px; color: #4da6ff;")
        title_box.addWidget(title_lbl)

        sub_lbl = QLabel("Initializing workspace & scanning production shots...")
        sub_lbl.setStyleSheet("font-size: 11px; color: #8e8ea0;")
        title_box.addWidget(sub_lbl)

        header.addLayout(title_box)
        header.addStretch()
        layout.addLayout(header)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(10)
        layout.addWidget(self.progress_bar)

        # Status text below progress bar
        self.status_lbl = QLabel("Preparing project...")
        self.status_lbl.setStyleSheet("font-size: 11px; color: #a0a0b2;")
        layout.addWidget(self.status_lbl)

    def start_loading(self):
        self.worker = ProjectLoadWorker(self.project_path)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished.connect(self.on_finished)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    def on_progress(self, current: int, total: int, message: str):
        self.progress_bar.setValue(current)
        self.status_lbl.setText(message)

    def on_finished(self, data: dict):
        self.loaded_data = data
        self.accept()

    def on_failed(self, error: str):
        self.error_message = error
        self.reject()

    @classmethod
    def load(cls, project_path: Path, parent=None) -> Optional[Dict[str, Any]]:
        """Static helper to execute the loader dialog and return the loaded project data."""
        dlg = cls(project_path, parent=parent)
        if dlg.exec() == QDialog.Accepted:
            return dlg.loaded_data
        return None
