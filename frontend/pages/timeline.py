"""Page 6: Timeline Tracking / 时限追踪."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QScrollArea, QListWidget, QListWidgetItem, QCheckBox, QGroupBox,
    QMessageBox,
)
from PyQt5.QtCore import pyqtSignal, Qt, QRect
from PyQt5.QtGui import QPainter, QColor, QPen, QFont, QBrush, QLinearGradient

from api.client import api


class TimelineBar(QWidget):
    """A simple Gantt-style timeline visualization."""

    def __init__(self, items: list, parent=None):
        super().__init__(parent)
        self.items = items  # list of {name, deadline, days_left}
        self.setMinimumHeight(len(items) * 60 + 40)
        self.setMinimumWidth(600)

    def paintEvent(self, event):
        if not self.items:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width() - 60
        h = self.height()
        bar_x = 50
        bar_h = 28
        spacing = 32
        start_y = 20

        # Background
        painter.fillRect(self.rect(), QColor("#ffffff"))

        # Draw timeline axis
        pen = QPen(QColor("#ddd"), 2)
        painter.setPen(pen)
        painter.drawLine(bar_x, start_y - 5, bar_x + w, start_y - 5)

        for i, item in enumerate(self.items):
            y = start_y + i * (bar_h + spacing)
            name = item.get("policy_name", "?")
            days = item.get("days_left", 30)
            deadline = item.get("deadline", "?")

            # Clip days to [1, 90] for display
            display_days = min(max(days, 1), 90)

            # Bar color based on urgency
            if days <= 7:
                color = QColor("#f44336")
            elif days <= 30:
                color = QColor("#ff9800")
            else:
                color = QColor("#4caf50")

            # Label
            painter.setPen(QColor("#333"))
            painter.setFont(QFont("Microsoft YaHei", 9))
            painter.drawText(0, y + 17, f"{name}")

            # Bar background
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#eee"))
            painter.drawRoundedRect(QRect(bar_x, y, w, bar_h), 6, 6)

            # Filled bar (wider = more days left → urgency reversed: shorter = soon)
            fill_w = int(w * (display_days / 90.0))
            painter.setBrush(QBrush(color))
            painter.drawRoundedRect(QRect(bar_x, y, fill_w, bar_h), 6, 6)

            # Deadline text
            painter.setPen(QColor("#666"))
            painter.setFont(QFont("Microsoft YaHei", 8))
            emoji = "⚠️" if days <= 7 else "🔔" if days <= 30 else "✅"
            painter.drawText(
                bar_x + fill_w + 8, y + 18,
                f"{emoji} {deadline} (剩余{days}天)"
            )

        painter.end()


class TimelinePage(QWidget):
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
        layout.setSpacing(16)

        title = QLabel("时限追踪")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1a1a2e;")
        layout.addWidget(title)

        # Timeline visualization
        timeline_frame = QFrame()
        timeline_frame.setStyleSheet("""
            QFrame#TimelineFrame {
                background: white; border: 1px solid #ddd;
                border-radius: 8px; padding: 16px;
            }
        """)
        timeline_frame.setObjectName("TimelineFrame")
        timeline_layout = QVBoxLayout(timeline_frame)
        timeline_label = QLabel("时间线视图")
        timeline_label.setStyleSheet(
            "font-size: 14px; font-weight: bold; color: #1a1a2e;"
        )
        timeline_layout.addWidget(timeline_label)

        self.timeline_bar = TimelineBar([])
        timeline_layout.addWidget(self.timeline_bar)
        layout.addWidget(timeline_frame)

        # Deadline list
        list_frame = QFrame()
        list_frame.setStyleSheet("""
            QFrame#ListFrame {
                background: white; border: 1px solid #ddd;
                border-radius: 8px; padding: 16px;
            }
        """)
        list_frame.setObjectName("ListFrame")
        list_layout = QVBoxLayout(list_frame)

        list_title = QLabel("即将截止政策")
        list_title.setStyleSheet(
            "font-size: 14px; font-weight: bold; color: #1a1a2e;"
        )
        list_layout.addWidget(list_title)

        self.deadline_list = QListWidget()
        self.deadline_list.setMaximumHeight(200)
        self.deadline_list.setStyleSheet("""
            QListWidget { border: none; background: transparent; }
            QListWidget::item { padding: 10px 6px; border-bottom: 1px solid #f0f0f0; }
        """)
        list_layout.addWidget(self.deadline_list)
        layout.addWidget(list_frame)

        # Reminder settings
        settings_group = QGroupBox("提醒设置")
        settings_group.setStyleSheet(
            "QGroupBox { font-weight: bold; font-size: 14px; padding-top: 16px; }"
        )
        settings_layout = QVBoxLayout(settings_group)

        remind_row = QHBoxLayout()
        self.cb_30d = QCheckBox("截止前30天提醒")
        self.cb_30d.setChecked(True)
        remind_row.addWidget(self.cb_30d)

        self.cb_7d = QCheckBox("截止前7天提醒")
        self.cb_7d.setChecked(True)
        remind_row.addWidget(self.cb_7d)

        self.cb_1d = QCheckBox("截止前1天提醒")
        self.cb_1d.setChecked(True)
        remind_row.addWidget(self.cb_1d)

        self.cb_wechat = QCheckBox("微信通知")
        remind_row.addWidget(self.cb_wechat)
        remind_row.addStretch()
        settings_layout.addLayout(remind_row)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_save = QPushButton("修改设置")
        btn_save.setStyleSheet(
            "background: #0f3460; color: white; border: none;"
            "border-radius: 6px; padding: 8px 20px; font-size: 13px;"
        )
        btn_save.clicked.connect(self._save_reminder_settings)
        btn_row.addWidget(btn_save)
        settings_layout.addLayout(btn_row)
        layout.addWidget(settings_group)

        layout.addStretch()
        scroll.setWidget(container)

    def _save_reminder_settings(self):
        data = {
            "remind_30d": self.cb_30d.isChecked(),
            "remind_7d": self.cb_7d.isChecked(),
            "remind_1d": self.cb_1d.isChecked(),
            "wechat_notify": self.cb_wechat.isChecked(),
        }
        try:
            api.update_reminder_settings(data)
            QMessageBox.information(self, "成功", "提醒设置已保存")
            self.status_message.emit("提醒设置已更新")
        except Exception as e:
            QMessageBox.warning(self, "错误", f"保存失败: {e}")

    def on_activated(self):
        self.status_message.emit("时限追踪 · 加载中...")
        try:
            timeline = api.get_timeline()
            # Update timeline bar
            self.timeline_bar.items = timeline
            self.timeline_bar.update()

            # Update deadline list
            self.deadline_list.clear()
            urgent = [t for t in timeline if t.get("days_left", 999) <= 30]
            if urgent:
                for t in sorted(urgent, key=lambda x: x.get("days_left", 999)):
                    days = t.get("days_left", "?")
                    icon = "⚠️" if int(days) <= 7 else "🔔"
                    self.deadline_list.addItem(
                        f"{icon} {t.get('policy_name', '?')} — "
                        f"截止: {t.get('deadline', '?')} — 剩余 {days} 天"
                    )
            else:
                self.deadline_list.addItem("✅ 暂无即将截止的政策")

            # Load reminder settings
            try:
                settings = api.get_reminder_settings()
                self.cb_30d.setChecked(settings.get("remind_30d", True))
                self.cb_7d.setChecked(settings.get("remind_7d", True))
                self.cb_1d.setChecked(settings.get("remind_1d", True))
                self.cb_wechat.setChecked(settings.get("wechat_notify", False))
            except Exception:
                pass

            self.status_message.emit(f"时限追踪 · {len(timeline)} 条政策跟踪中")
        except Exception:
            self.timeline_bar.items = []
            self.timeline_bar.update()
            self.deadline_list.clear()
            self.deadline_list.addItem("无法连接后端")
            self.status_message.emit("时限追踪 · 离线模式")
