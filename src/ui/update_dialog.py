"""
In-App Interactive Updater Dialog for Post Project Manager.
Displays release notes, downloads the new installer/executable in background,
and launches the installer before closing the application cleanly.
"""

import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Dict

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel,
    QProgressBar, QPushButton, QTextEdit, QVBoxLayout
)

from .theme import get_app_icon


class FileDownloadThread(QThread):
    """
    Asynchronously streams file download and emits percent progress.
    """
    progress = Signal(int, int)  # (received_bytes, total_bytes)
    finished = Signal(str)      # local_temp_file_path
    failed = Signal(str)        # error message

    def __init__(self, download_url: str, filename: str, parent=None):
        super().__init__(parent)
        self.download_url = download_url
        self.filename = filename

    def run(self):
        try:
            target_dir = Path(tempfile.gettempdir()) / "ppm_updates"
            target_dir.mkdir(parents=True, exist_ok=True)
            local_path = target_dir / self.filename

            req = urllib.request.Request(
                self.download_url,
                headers={"User-Agent": "PostProjectManager-App"}
            )
            with urllib.request.urlopen(req, timeout=30) as response, open(local_path, "wb") as out_file:
                total_size = int(response.info().get("Content-Length", 0))
                downloaded = 0
                chunk_size = 65536

                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    out_file.write(chunk)
                    downloaded += len(chunk)
                    self.progress.emit(downloaded, total_size)

            self.finished.emit(str(local_path))
        except Exception as e:
            self.failed.emit(str(e))


class UpdateDialog(QDialog):
    """
    1-Click In-App Update Modal.
    """

    def __init__(self, release_info: Dict[str, str], parent=None):
        super().__init__(parent)
        self.release_info = release_info
        self.download_thread = None

        new_tag = release_info.get("tag", "New Version")
        curr_ver = release_info.get("current_version", "")

        self.setWindowTitle("Software Update Available - Post Project Manager")
        self.setWindowIcon(get_app_icon())
        self.resize(520, 380)
        self.setMinimumSize(460, 320)

        self.init_ui(new_tag, curr_ver)

    def init_ui(self, new_tag: str, curr_ver: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Header Title
        title_lbl = QLabel(
            f"<div style='font-size: 15px; color: #4da6ff; font-weight: bold;'>✨ A new version is available!</div>"
            f"<div style='color: #b0b0b8; font-size: 12px; margin-top: 3px;'>"
            f"Installed: <b>v{curr_ver}</b> &nbsp;➔&nbsp; New: <b style='color: #81c784;'>{new_tag}</b>"
            f"</div>"
        )
        layout.addWidget(title_lbl)

        # Release Notes / Description
        notes_lbl = QLabel("<b>Changelog & Highlights:</b>")
        layout.addWidget(notes_lbl)

        self.text_notes = QTextEdit()
        self.text_notes.setReadOnly(True)
        notes_body = self.release_info.get("body", "").strip() or "No release notes provided."
        self.text_notes.setPlainText(notes_body)
        self.text_notes.setStyleSheet(
            "QTextEdit { background-color: #16161a; border: 1px solid #33333e; "
            "border-radius: 4px; padding: 6px; color: #d0d0dc; font-size: 11px; }"
        )
        layout.addWidget(self.text_notes)

        # Download Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("color: #4da6ff; font-size: 11px;")
        layout.addWidget(self.status_lbl)

        # Buttons
        btn_bar = QHBoxLayout()
        btn_bar.addStretch()

        self.btn_cancel = QPushButton("Later")
        self.btn_cancel.clicked.connect(self.reject)
        btn_bar.addWidget(self.btn_cancel)

        self.btn_update = QPushButton("🚀 Download & Install Update")
        self.btn_update.setObjectName("primaryButton")
        self.btn_update.setStyleSheet(
            "QPushButton { background-color: #2e7d32; color: #ffffff; font-weight: bold; padding: 6px 18px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #388e3c; }"
        )
        self.btn_update.clicked.connect(self.start_download)
        btn_bar.addWidget(self.btn_update)

        layout.addLayout(btn_bar)

    def start_download(self):
        download_url = self.release_info.get("download_url")
        if not download_url or download_url.startswith("https://github.com") and "/releases/tag/" in download_url:
            # Fallback to browser if no direct binary asset is attached yet
            import webbrowser
            webbrowser.open(self.release_info.get("html_url", download_url))
            self.accept()
            return

        filename = self.release_info.get("asset_name") or "PostProjectManager_Setup.exe"

        self.btn_update.setEnabled(False)
        self.btn_cancel.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.status_lbl.setText("⏳ Downloading update package...")

        self.download_thread = FileDownloadThread(download_url, filename, parent=self)
        self.download_thread.progress.connect(self.on_download_progress)
        self.download_thread.finished.connect(self.on_download_finished)
        self.download_thread.failed.connect(self.on_download_failed)
        self.download_thread.start()

    def on_download_progress(self, received: int, total: int):
        if total > 0:
            pct = int((received / total) * 100)
            mb_rec = received / (1024 * 1024)
            mb_tot = total / (1024 * 1024)
            self.progress_bar.setValue(pct)
            self.status_lbl.setText(f"Downloading: {mb_rec:.1f} MB / {mb_tot:.1f} MB ({pct}%)")
        else:
            mb_rec = received / (1024 * 1024)
            self.status_lbl.setText(f"Downloading: {mb_rec:.1f} MB...")

    def on_download_finished(self, local_path: str):
        self.status_lbl.setText("✅ Download complete! Starting installer...")
        # Launch installer and terminate current application
        try:
            if sys.platform == "win32":
                subprocess.Popen([local_path], shell=True)
            else:
                os.chmod(local_path, 0o755)
                subprocess.Popen([local_path])
        except Exception as e:
            self.status_lbl.setText(f"Launch error: {e}")
            return

        # Exit current instance to allow clean installer replacement
        QApplication.quit()

    def on_download_failed(self, error_msg: str):
        self.status_lbl.setText(f"❌ Download failed: {error_msg}")
        self.btn_update.setEnabled(True)
        self.btn_cancel.setEnabled(True)
