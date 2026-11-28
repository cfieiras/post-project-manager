"""
In-App Toast Notification Widget for Post Project Manager.
Displays non-invasive, elegant floating alerts at the corner of the application.
"""

from PySide6.QtCore import QPropertyAnimation, QRect, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
    QPushButton, QVBoxLayout, QWidget
)


class ToastNotification(QWidget):
    """
    Floating toast notification with title, message, and auto-dismiss timer.
    """

    def __init__(self, parent: QWidget, title: str, message: str, icon_symbol: str = "🔔", duration_ms: int = 4000):
        super().__init__(parent)
        self.duration_ms = duration_ms

        self.setWindowFlags(Qt.SubWindow | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)

        # Drop shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(18)
        shadow.setColor(QColor(0, 0, 0, 180))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        # Container styling
        container = QWidget()
        container.setStyleSheet(
            "background-color: #1e1e24; "
            "border: 1px solid #3d3d4a; "
            "border-left: 4px solid #4da6ff; "
            "border-radius: 6px;"
        )
        c_layout = QHBoxLayout(container)
        c_layout.setContentsMargins(10, 8, 10, 8)
        c_layout.setSpacing(10)

        # Icon
        icon_lbl = QLabel(icon_symbol)
        icon_lbl.setStyleSheet("font-size: 18px;")
        c_layout.addWidget(icon_lbl)

        # Text Column
        text_col = QVBoxLayout()
        text_col.setSpacing(2)

        title_lbl = QLabel(f"<b>{title}</b>")
        title_lbl.setStyleSheet("color: #ffffff; font-size: 12px;")
        text_col.addWidget(title_lbl)

        msg_lbl = QLabel(message)
        msg_lbl.setStyleSheet("color: #c0c0cc; font-size: 11px;")
        msg_lbl.setWordWrap(True)
        text_col.addWidget(msg_lbl)

        c_layout.addLayout(text_col)

        # Close Button
        btn_close = QPushButton("✕")
        btn_close.setFixedSize(18, 18)
        btn_close.setStyleSheet(
            "QPushButton { background: transparent; color: #888894; border: none; font-size: 11px; font-weight: bold; } "
            "QPushButton:hover { color: #ffffff; }"
        )
        btn_close.clicked.connect(self.close)
        c_layout.addWidget(btn_close)

        layout.addWidget(container)
        self.adjustSize()

        # Position at bottom-right of parent
        self.update_position()

        # Auto-dismiss timer
        if duration_ms > 0:
            QTimer.singleShot(duration_ms, self.fade_out)

    def update_position(self):
        if not self.parent():
            return
        p_geom = self.parent().rect()
        w = max(300, min(420, self.sizeHint().width()))
        h = max(50, self.sizeHint().height())
        x = p_geom.width() - w - 24
        y = p_geom.height() - h - 36
        self.setGeometry(x, y, w, h)

    def fade_out(self):
        self.close()


def show_toast(parent: QWidget, title: str, message: str, icon_symbol: str = "🔔", duration_ms: int = 4000):
    """Convenience helper to instantiate and display a ToastNotification."""
    toast = ToastNotification(parent, title, message, icon_symbol, duration_ms)
    toast.show()
    return toast
