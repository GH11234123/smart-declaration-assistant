"""Main application window."""

import re

from PyQt5.QtWidgets import (
    QMainWindow, QHBoxLayout, QWidget, QStackedWidget, QStatusBar, QLabel,
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont

from widgets import SidebarWidget
from utils.config import (
    PAGE_DASHBOARD, PAGE_ENTERPRISE, PAGE_POLICY,
    PAGE_MATCHING, PAGE_DOCUMENT, PAGE_TIMELINE, PAGE_SETTINGS,
    PAGE_TITLES, FONT_SCALE,
)
from api.client import api
from pages.dashboard import DashboardPage
from pages.enterprise import EnterprisePage
from pages.policy import PolicyPage
from pages.matching import MatchingPage
from pages.document import DocumentPage
from pages.timeline import TimelinePage
from pages.settings_page import SettingsPage


def _scale_stylesheet(stylesheet: str, scale: float) -> str:
    """Multiply all font-size pixel values in a stylesheet by scale factor."""
    def replacer(m):
        original = float(m.group(1))
        new = max(6, int(original * scale))
        return f"font-size: {new}px"
    return re.sub(r"font-size:\s*(\d+)px", replacer, stylesheet)


class MainWindow(QMainWindow):
    _original_stylesheets = {}  # id(widget) -> original stylesheet string

    def __init__(self):
        super().__init__()
        self.setWindowTitle("智能申报助手")
        self.resize(1280, 820)
        self.setMinimumSize(1024, 680)

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        self.sidebar = SidebarWidget()
        self.sidebar.page_changed.connect(self._switch_page)
        main_layout.addWidget(self.sidebar)

        # Content area
        self.stack = QStackedWidget()
        self.stack.setObjectName("ContentArea")
        main_layout.addWidget(self.stack)

        # Create pages
        self.pages = {}
        self._create_pages()

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("就绪")
        self.status_bar.addWidget(self.status_label)

        # Health check timer
        self._check_backend_health()

        # Apply base stylesheet after all widgets created
        self._apply_base_stylesheet(1.0)

        self._switch_page(PAGE_DASHBOARD)

    def _apply_base_stylesheet(self, scale: float):
        ss = f"""
            QMainWindow {{
                background-color: #f5f6fa;
            }}
            QWidget#ContentArea {{
                background-color: #f5f6fa;
            }}
            QScrollArea {{
                border: none;
                background: transparent;
            }}
            QStatusBar {{
                background: #1a1a2e;
                color: #888;
                font-size: {max(6, int(11 * scale))}px;
            }}
        """
        self.setStyleSheet(ss)

    def set_font_scale(self, scale: float):
        """Recursively scale font-size in all widget stylesheets."""
        # Update app base font
        app = self.parent() or self
        font = QFont("Microsoft YaHei", max(8, int(10 * scale)))
        from PyQt5.QtWidgets import QApplication
        QApplication.instance().setFont(font)

        # Update main window stylesheet
        self._apply_base_stylesheet(scale)

        # Recursively traverse all widgets
        self._apply_font_scale_recursive(self, scale)

        # Store current scale
        import utils.config as cfg
        cfg.FONT_SCALE = scale

    def _apply_font_scale_recursive(self, widget, scale: float):
        """Recursively scale font-size in widget's and children's stylesheets."""
        ss = widget.styleSheet()
        if ss:
            wid = id(widget)
            if wid not in self._original_stylesheets:
                self._original_stylesheets[wid] = ss
            scaled = _scale_stylesheet(self._original_stylesheets[wid], scale)
            widget.setStyleSheet(scaled)

        for child in widget.children():
            from PyQt5.QtWidgets import QWidget
            if isinstance(child, QWidget):
                self._apply_font_scale_recursive(child, scale)

    def _create_pages(self):
        page_classes = {
            PAGE_DASHBOARD: DashboardPage,
            PAGE_ENTERPRISE: EnterprisePage,
            PAGE_POLICY: PolicyPage,
            PAGE_MATCHING: MatchingPage,
            PAGE_DOCUMENT: DocumentPage,
            PAGE_TIMELINE: TimelinePage,
            PAGE_SETTINGS: SettingsPage,
        }
        for pid, cls in page_classes.items():
            page = cls()
            page.status_message.connect(self._set_status)
            self.pages[pid] = page
            self.stack.addWidget(page)

        # Connect settings font size signal
        if PAGE_SETTINGS in self.pages:
            self.pages[PAGE_SETTINGS].font_size_changed.connect(self.set_font_scale)

    def _switch_page(self, page_id: int):
        if page_id in self.pages:
            self.stack.setCurrentWidget(self.pages[page_id])
            self.sidebar.set_active_page(page_id)
            self._set_status(PAGE_TITLES.get(page_id, ""))
            self.pages[page_id].on_activated()

    def _set_status(self, msg: str):
        self.status_label.setText(msg)

    def _check_backend_health(self):
        connected = api.health_check()
        self.sidebar.set_health_status(connected)
        if connected:
            self._set_status("后端已连接 · 就绪")
        else:
            self._set_status("后端未连接 · 离线模式")
        QTimer.singleShot(30000, self._check_backend_health)
