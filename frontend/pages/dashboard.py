"""Page 1: Dashboard / 首页仪表盘."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QGridLayout, QScrollArea, QListWidget, QListWidgetItem,
)
from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtGui import QFont

from api.client import api
from utils.config import PAGE_ENTERPRISE, PAGE_POLICY, PAGE_MATCHING


class StatCard(QFrame):
    def __init__(self, title, value, color, parent=None):
        super().__init__(parent)
        self.setObjectName("StatCard")
        self.setStyleSheet(f"""
            #StatCard {{
                background: #ffffff;
                border-radius: 8px;
                border-left: 4px solid {color};
                padding: 16px;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setSpacing(4)
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("color: #888; font-size: 12px;")
        layout.addWidget(title_lbl)
        value_lbl = QLabel(str(value))
        value_lbl.setStyleSheet(f"color: {color}; font-size: 28px; font-weight: bold;")
        layout.addWidget(value_lbl)


class DashboardPage(QWidget):
    status_message = pyqtSignal(str)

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
        layout.setSpacing(20)

        # Title
        title = QLabel("仪表盘")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1a1a2e;")
        layout.addWidget(title)

        # Stats row
        stats_layout = QHBoxLayout()
        stats_layout.setSpacing(16)
        self.stat_policies = StatCard("政策总数", "—", "#0f3460")
        self.stat_matches = StatCard("匹配次数", "—", "#e94560")
        self.stat_documents = StatCard("已生成文档", "—", "#5f27cd")
        self.stat_deadlines = StatCard("即将截止", "—", "#ff6b6b")
        stats_layout.addWidget(self.stat_policies)
        stats_layout.addWidget(self.stat_matches)
        stats_layout.addWidget(self.stat_documents)
        stats_layout.addWidget(self.stat_deadlines)
        layout.addLayout(stats_layout)

        # Quick actions
        actions_label = QLabel("快捷操作")
        actions_label.setStyleSheet(
            "font-size: 15px; font-weight: bold; color: #1a1a2e; margin-top: 8px;"
        )
        layout.addWidget(actions_label)

        actions_layout = QHBoxLayout()
        actions_layout.setSpacing(16)

        btn_style = """
            QPushButton {
                background: #ffffff;
                border: 1px solid #ddd;
                border-radius: 8px;
                padding: 20px 28px;
                font-size: 14px;
                color: #333;
            }
            QPushButton:hover {
                background: #f0f4ff;
                border-color: #0f3460;
            }
        """

        self.btn_upload = QPushButton("📄\n上传政策文件")
        self.btn_upload.setStyleSheet(btn_style)
        self.btn_upload.setCursor(Qt.PointingHandCursor)
        self.btn_upload.clicked.connect(lambda: self._navigate(PAGE_POLICY))
        actions_layout.addWidget(self.btn_upload)

        self.btn_enterprise = QPushButton("🏢\n录入企业信息")
        self.btn_enterprise.setStyleSheet(btn_style)
        self.btn_enterprise.setCursor(Qt.PointingHandCursor)
        self.btn_enterprise.clicked.connect(lambda: self._navigate(PAGE_ENTERPRISE))
        actions_layout.addWidget(self.btn_enterprise)

        self.btn_match = QPushButton("🤖\n开始智能匹配")
        self.btn_match.setStyleSheet(btn_style)
        self.btn_match.setCursor(Qt.PointingHandCursor)
        self.btn_match.clicked.connect(lambda: self._navigate(PAGE_MATCHING))
        actions_layout.addWidget(self.btn_match)

        layout.addLayout(actions_layout)

        # Bottom row: Recent matches + Upcoming deadlines
        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(16)

        # Recent matches
        recent_frame = QFrame()
        recent_frame.setStyleSheet("""
            QFrame#RecentFrame {
                background: #ffffff;
                border-radius: 8px;
                padding: 16px;
            }
        """)
        recent_frame.setObjectName("RecentFrame")
        recent_layout = QVBoxLayout(recent_frame)
        recent_title = QLabel("最近匹配记录")
        recent_title.setStyleSheet(
            "font-size: 14px; font-weight: bold; color: #1a1a2e;"
        )
        recent_layout.addWidget(recent_title)
        self.recent_list = QListWidget()
        self.recent_list.setStyleSheet(
            "QListWidget { border: none; background: transparent; }"
            "QListWidget::item { padding: 8px 4px; border-bottom: 1px solid #f0f0f0; }"
        )
        self.recent_list.addItem("暂无匹配记录")
        recent_layout.addWidget(self.recent_list)
        bottom_layout.addWidget(recent_frame)

        # Upcoming deadlines
        deadline_frame = QFrame()
        deadline_frame.setStyleSheet("""
            QFrame#DeadlineFrame {
                background: #ffffff;
                border-radius: 8px;
                padding: 16px;
            }
        """)
        deadline_frame.setObjectName("DeadlineFrame")
        deadline_layout = QVBoxLayout(deadline_frame)
        deadline_title = QLabel("即将截止提醒")
        deadline_title.setStyleSheet(
            "font-size: 14px; font-weight: bold; color: #1a1a2e;"
        )
        deadline_layout.addWidget(deadline_title)
        self.deadline_list = QListWidget()
        self.deadline_list.setStyleSheet(
            "QListWidget { border: none; background: transparent; }"
            "QListWidget::item { padding: 8px 4px; border-bottom: 1px solid #f0f0f0; }"
        )
        self.deadline_list.addItem("暂无即将截止的政策")
        deadline_layout.addWidget(self.deadline_list)
        bottom_layout.addWidget(deadline_frame)

        layout.addLayout(bottom_layout, 1)
        layout.addStretch()

        scroll.setWidget(container)

    def _navigate(self, page_id: int):
        w = self.parent()
        while w and not hasattr(w, "_switch_page"):
            w = w.parent()
        if w:
            w._switch_page(page_id)

    def on_activated(self):
        self.status_message.emit("仪表盘 · 加载中...")
        try:
            data = api.get_dashboard()
            self.stat_policies.findChildren(QLabel)[1].setText(
                str(data.get("policy_count", "—"))
            )
            self.stat_matches.findChildren(QLabel)[1].setText(
                str(data.get("match_count", "—"))
            )
            self.stat_documents.findChildren(QLabel)[1].setText(
                str(data.get("document_count", "—"))
            )
            self.stat_deadlines.findChildren(QLabel)[1].setText(
                str(data.get("upcoming_deadlines", "—"))
            )
            # Recent matches
            recent = data.get("recent_matches", [])
            if recent:
                self.recent_list.clear()
                for m in recent:
                    ent = m.get("enterprise_name", "?")
                    pol = m.get("policy_name", "?")
                    score = m.get("score", "?")
                    time_str = m.get("created_at", "")[:16]
                    self.recent_list.addItem(
                        f"{ent} ↔ {pol} — {score}%  |  {time_str}"
                    )
            # Deadlines
            deadlines = data.get("deadlines", [])
            if deadlines:
                self.deadline_list.clear()
                for d in deadlines:
                    name = d.get("policy_name", "?")
                    days = d.get("days_left", "?")
                    icon = "⚠️" if days != "?" and int(days) <= 30 else "🟢"
                    self.deadline_list.addItem(
                        f"{icon} {name} — 剩余 {days} 天"
                    )
            self.status_message.emit("仪表盘 · 就绪")
        except Exception:
            self.status_message.emit("仪表盘 · 离线模式（后端未连接）")
