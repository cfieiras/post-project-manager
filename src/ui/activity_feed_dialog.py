"""
Activity Feed & Team Audit Log Dialog for Post Project Manager.
Displays real-time timeline of team events, publishes, locks, and status updates.
"""

from typing import List

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout
)

from ..core.collaboration_manager import CollaborationManager
from .theme import get_app_icon


class ActivityFeedDialog(QDialog):
    """
    Displays the chronological audit feed of project events.
    """

    def __init__(self, collab_manager: CollaborationManager, project_name: str, parent=None):
        super().__init__(parent)
        self.collab_manager = collab_manager
        self.project_name = project_name

        self.setWindowTitle(f"Activity Feed - {project_name}")
        self.setWindowIcon(get_app_icon())
        self.resize(700, 480)
        self.setMinimumSize(540, 360)

        self.init_ui()
        self.load_feed()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # Header
        top_bar = QHBoxLayout()
        header_lbl = QLabel(f"<b style='font-size: 14px; color: #4da6ff;'>🔔 Team Activity Timeline</b>")
        top_bar.addWidget(header_lbl)
        top_bar.addStretch()

        btn_refresh = QPushButton("↻ Refresh Feed")
        btn_refresh.clicked.connect(self.load_feed)
        top_bar.addWidget(btn_refresh)

        layout.addLayout(top_bar)

        # Activity Table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Time", "Date", "Artist", "Event Description"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setWordWrap(True)
        layout.addWidget(self.table)

        # Close bar
        btn_bar = QHBoxLayout()
        btn_bar.addStretch()
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        btn_bar.addWidget(btn_close)
        layout.addLayout(btn_bar)

    def load_feed(self):
        activities = self.collab_manager.get_recent_activities(limit=100)
        self.table.setRowCount(len(activities))

        for row, act in enumerate(activities):
            item_time = QTableWidgetItem(act.get("timestamp", ""))
            item_time.setTextAlignment(Qt.AlignCenter)
            item_time.setForeground(QColor("#a0a0aa"))
            self.table.setItem(row, 0, item_time)

            item_date = QTableWidgetItem(act.get("date", ""))
            item_date.setTextAlignment(Qt.AlignCenter)
            item_date.setForeground(QColor("#70707a"))
            self.table.setItem(row, 1, item_date)

            item_user = QTableWidgetItem(f"👤 {act.get('user_name', 'Artist')}")
            item_user.setForeground(QColor("#4da6ff"))
            self.table.setItem(row, 2, item_user)

            act_type = act.get("action_type", "")
            icon = "ℹ️"
            if act_type == "version_published":
                icon = "🚀"
            elif act_type == "lock_acquired":
                icon = "🔒"
            elif act_type == "lock_released":
                icon = "🔓"
            elif act_type == "status_changed":
                icon = "🏷️"

            item_msg = QTableWidgetItem(f"{icon} {act.get('message', '')}")
            self.table.setItem(row, 3, item_msg)
