"""Navigation sidebar widget."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, QFrame, QButtonGroup,
)
from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtGui import QFont, QIcon

from utils.config import PAGE_TITLES, PAGE_DASHBOARD

NAV_ITEMS = [
    (PAGE_DASHBOARD, "📊", "仪表盘"),
    (1, "🏢", "企业档案"),
    (2, "📚", "政策库"),
    (3, "🤖", "AI匹配"),
    (4, "📝", "文档生成"),
    (5, "⏱️", "时限追踪"),
    (6, "⚙️", "系统设置"),
]


class SidebarWidget(QFrame):
    page_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(220)
        self.setStyleSheet("""
            #Sidebar {
                background-color: #1a1a2e;
                border-right: 1px solid #16213e;
            }
            QLabel#AppTitle {
                color: #e0e0e0;
                font-size: 15px;
                font-weight: bold;
                padding: 20px 16px 6px 16px;
            }
            QLabel#AppSubtitle {
                color: #888;
                font-size: 10px;
                padding: 0px 16px 16px 16px;
            }
            QPushButton {
                background: transparent;
                color: #b0b0b0;
                text-align: left;
                padding: 11px 16px;
                border: none;
                border-radius: 6px;
                margin: 1px 10px;
                font-size: 13px;
            }
            QPushButton:hover {
                background: #16213e;
                color: #e0e0e0;
            }
            QPushButton:checked {
                background: #0f3460;
                color: #ffffff;
                font-weight: bold;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title = QLabel("智能申报助手")
        title.setObjectName("AppTitle")
        layout.addWidget(title)

        subtitle = QLabel("申报资料解析与文案生成")
        subtitle.setObjectName("AppSubtitle")
        layout.addWidget(subtitle)

        layout.addSpacing(8)

        self.btn_group = QButtonGroup(self)
        self.btn_group.setExclusive(True)
        self.buttons = {}

        for page_id, icon, label in NAV_ITEMS:
            btn = QPushButton(f"  {icon}  {label}")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            self.btn_group.addButton(btn, page_id)
            self.buttons[page_id] = btn
            btn.clicked.connect(lambda checked, pid=page_id: self.page_changed.emit(pid))
            layout.addWidget(btn)

        layout.addStretch()

        # Health indicator
        self.health_label = QLabel("  ● 后端未连接")
        self.health_label.setStyleSheet(
            "color: #f44336; font-size: 11px; padding: 10px 16px;"
        )
        layout.addWidget(self.health_label)

        # Select dashboard by default
        self.buttons[PAGE_DASHBOARD].setChecked(True)

    def set_active_page(self, page_id: int):
        if page_id in self.buttons:
            self.buttons[page_id].setChecked(True)

    def set_health_status(self, connected: bool):
        if connected:
            self.health_label.setText("  ● 后端已连接")
            self.health_label.setStyleSheet(
                "color: #4caf50; font-size: 11px; padding: 10px 16px;"
            )
        else:
            self.health_label.setText("  ● 后端未连接")
            self.health_label.setStyleSheet(
                "color: #f44336; font-size: 11px; padding: 10px 16px;"
            )
