"""Page 7: System Settings / 系统设置."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QScrollArea, QGroupBox, QSpinBox, QCheckBox, QComboBox,
    QMessageBox,
)
from PyQt5.QtCore import pyqtSignal

from api.client import api, APIClient
from utils.config import SERVER_URL


class SettingsPage(QWidget):
    status_message = pyqtSignal(str)
    font_size_changed = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        title = QLabel("系统设置")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1a1a2e;")
        layout.addWidget(title)

        # Server settings
        server_group = QGroupBox("后端服务设置")
        server_group.setStyleSheet(
            "QGroupBox { font-weight: bold; font-size: 14px; padding-top: 16px; }"
        )
        server_layout = QVBoxLayout(server_group)
        server_layout.setSpacing(10)

        url_row = QHBoxLayout()
        url_row.addWidget(QLabel("API 地址:"))
        self.input_url = QLineEdit(SERVER_URL)
        self.input_url.setStyleSheet(
            "padding: 8px; border: 1px solid #ddd; border-radius: 6px; font-size: 13px;"
        )
        url_row.addWidget(self.input_url)
        server_layout.addLayout(url_row)

        btn_row = QHBoxLayout()
        self.btn_test = QPushButton("测试连接")
        self.btn_test.setStyleSheet(
            "background: #ff9800; color: white; border: none;"
            "border-radius: 6px; padding: 8px 16px; font-size: 12px;"
        )
        self.btn_test.clicked.connect(self._test_connection)
        btn_row.addWidget(self.btn_test)

        self.connection_status = QLabel("")
        self.connection_status.setStyleSheet("font-size: 12px;")
        btn_row.addWidget(self.connection_status)
        btn_row.addStretch()

        btn_save_url = QPushButton("保存")
        btn_save_url.setStyleSheet(
            "background: #0f3460; color: white; border: none;"
            "border-radius: 6px; padding: 8px 16px; font-size: 12px;"
        )
        btn_save_url.clicked.connect(self._save_server_url)
        btn_row.addWidget(btn_save_url)
        server_layout.addLayout(btn_row)
        layout.addWidget(server_group)

        # Appearance settings
        appearance_group = QGroupBox("外观设置")
        appearance_group.setStyleSheet(
            "QGroupBox { font-weight: bold; font-size: 14px; padding-top: 16px; }"
        )
        appearance_layout = QVBoxLayout(appearance_group)
        appearance_layout.setSpacing(10)

        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("主题:"))
        self.combo_theme = QComboBox()
        self.combo_theme.addItems(["浅色模式", "深色模式"])
        theme_row.addWidget(self.combo_theme)
        theme_row.addStretch()
        appearance_layout.addLayout(theme_row)

        font_row = QHBoxLayout()
        font_row.addWidget(QLabel("字体大小:"))
        self.spin_font = QSpinBox()
        self.spin_font.setRange(8, 22)
        self.spin_font.setValue(10)
        self.spin_font.valueChanged.connect(self._on_font_size_changed)
        font_row.addWidget(self.spin_font)
        font_row.addStretch()
        appearance_layout.addLayout(font_row)
        layout.addWidget(appearance_group)

        # Notification settings
        notif_group = QGroupBox("通知设置")
        notif_group.setStyleSheet(
            "QGroupBox { font-weight: bold; font-size: 14px; padding-top: 16px; }"
        )
        notif_layout = QVBoxLayout(notif_group)
        self.cb_desktop_notif = QCheckBox("启用桌面通知")
        self.cb_desktop_notif.setChecked(True)
        notif_layout.addWidget(self.cb_desktop_notif)

        self.cb_sound = QCheckBox("启用声音提醒")
        self.cb_sound.setChecked(True)
        notif_layout.addWidget(self.cb_sound)

        self.cb_auto_refresh = QCheckBox("自动刷新数据（每30秒）")
        self.cb_auto_refresh.setChecked(False)
        notif_layout.addWidget(self.cb_auto_refresh)
        layout.addWidget(notif_group)

        # About
        about_group = QGroupBox("关于")
        about_group.setStyleSheet(
            "QGroupBox { font-weight: bold; font-size: 14px; padding-top: 16px; }"
        )
        about_layout = QVBoxLayout(about_group)
        about_layout.addWidget(QLabel("智能申报助手 v1.0"))
        about_layout.addWidget(
            QLabel("申报资料解析与文案生成智能体")
        )
        about_layout.addWidget(
            QLabel("技术栈: PyQt5 + FastAPI + Qwen2.5 + RAG")
        )
        layout.addWidget(about_group)

        layout.addStretch()
        scroll.setWidget(container)

    def _on_font_size_changed(self, size: int):
        """Scale all UI font sizes based on the base font size 10."""
        scale = size / 10.0
        self.font_size_changed.emit(scale)

    def _test_connection(self):
        url = self.input_url.text().strip()
        client = APIClient(url)
        if client.health_check():
            self.connection_status.setText("✅ 连接成功")
            self.connection_status.setStyleSheet("color: #4caf50; font-size: 12px;")
            self.status_message.emit(f"后端连接成功: {url}")
        else:
            self.connection_status.setText("❌ 连接失败")
            self.connection_status.setStyleSheet("color: #f44336; font-size: 12px;")
            self.status_message.emit("后端连接失败")

    def _save_server_url(self):
        url = self.input_url.text().strip()
        global api
        api = APIClient(url)
        # Also trigger health check on main window
        w = self.parent()
        while w and not hasattr(w, "_check_backend_health"):
            w = w.parent()
        if w:
            w._check_backend_health()
        QMessageBox.information(self, "成功", f"API地址已更新为: {url}")
        self.status_message.emit(f"设置已保存: {url}")

    def on_activated(self):
        self.status_message.emit("系统设置 · 就绪")
        self.connection_status.setText("")
