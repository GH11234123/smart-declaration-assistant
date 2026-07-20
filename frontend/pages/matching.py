"""Page 4: AI Matching / AI智能匹配."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QComboBox, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QProgressBar, QTextEdit, QMessageBox,
)
from PyQt5.QtCore import pyqtSignal, Qt
from PyQt5.QtGui import QFont

from api.client import api
from utils.config import PAGE_DOCUMENT


class MatchingPage(QWidget):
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

        title = QLabel("AI智能匹配")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1a1a2e;")
        layout.addWidget(title)

        self.stack = QStackedWidget()

        # --- Request page ---
        self._build_request_page()
        # --- Result page ---
        self._build_result_page()

        layout.addWidget(self.stack)
        scroll.setWidget(container)

    def _build_request_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(16)

        # Selection area
        select_frame = QFrame()
        select_frame.setStyleSheet("""
            QFrame#SelectFrame {
                background: white; border: 1px solid #ddd;
                border-radius: 8px; padding: 24px;
            }
        """)
        select_frame.setObjectName("SelectFrame")
        select_layout = QVBoxLayout(select_frame)
        select_layout.setSpacing(12)

        subtitle = QLabel("选择匹配对象")
        subtitle.setStyleSheet("font-size: 16px; font-weight: bold; color: #1a1a2e;")
        select_layout.addWidget(subtitle)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("选择企业:"))
        self.combo_enterprise = QComboBox()
        self.combo_enterprise.setMinimumWidth(300)
        self.combo_enterprise.setStyleSheet("padding: 6px; font-size: 13px;")
        row1.addWidget(self.combo_enterprise)
        row1.addStretch()
        select_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("选择政策:"))
        self.combo_policy = QComboBox()
        self.combo_policy.setMinimumWidth(300)
        self.combo_policy.setStyleSheet("padding: 6px; font-size: 13px;")
        row2.addWidget(self.combo_policy)
        row2.addStretch()
        select_layout.addLayout(row2)

        layout.addWidget(select_frame)

        # Start button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_match = QPushButton("🤖 开始匹配")
        self.btn_match.setStyleSheet("""
            QPushButton {
                background: #e94560; color: white; border: none;
                border-radius: 8px; padding: 14px 40px; font-size: 15px; font-weight: bold;
            }
            QPushButton:hover { background: #ff6b6b; }
            QPushButton:disabled { background: #ccc; }
        """)
        self.btn_match.clicked.connect(self._start_match)
        btn_row.addWidget(self.btn_match)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        layout.addStretch()
        self.stack.addWidget(page)

    def _build_result_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(16)

        # Back button
        btn_back = QPushButton("← 返回继续匹配")
        btn_back.setStyleSheet("background: none; border: none; color: #0f3460; font-size: 13px;")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        layout.addWidget(btn_back)

        # Score card
        self.result_title = QLabel("")
        self.result_title.setStyleSheet(
            "font-size: 18px; font-weight: bold; color: #1a1a2e;"
        )
        layout.addWidget(self.result_title)

        score_frame = QFrame()
        score_frame.setStyleSheet("""
            QFrame#ScoreFrame {
                background: white; border: 1px solid #ddd;
                border-radius: 8px; padding: 20px;
            }
        """)
        score_frame.setObjectName("ScoreFrame")
        score_layout = QVBoxLayout(score_frame)
        score_layout.setAlignment(Qt.AlignCenter)

        self.match_label = QLabel("综合匹配度")
        self.match_label.setAlignment(Qt.AlignCenter)
        self.match_label.setStyleSheet("color: #888; font-size: 14px;")
        score_layout.addWidget(self.match_label)

        self.score_value = QLabel("—")
        self.score_value.setAlignment(Qt.AlignCenter)
        self.score_value.setStyleSheet(
            "color: #0f3460; font-size: 56px; font-weight: bold;"
        )
        score_layout.addWidget(self.score_value)

        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: none; border-radius: 8px; background: #eee;
                height: 14px; text-align: center;
            }
            QProgressBar::chunk { background: #4caf50; border-radius: 8px; }
        """)
        score_layout.addWidget(self.progress_bar)

        self.status_indicator = QLabel("")
        self.status_indicator.setAlignment(Qt.AlignCenter)
        self.status_indicator.setStyleSheet("font-size: 14px; font-weight: bold;")
        score_layout.addWidget(self.status_indicator)
        layout.addWidget(score_frame)

        # Comparison table
        comp_label = QLabel("逐项分析")
        comp_label.setStyleSheet("font-size: 15px; font-weight: bold; color: #1a1a2e; margin-top: 8px;")
        layout.addWidget(comp_label)

        self.compare_table = QTableWidget()
        self.compare_table.setColumnCount(4)
        self.compare_table.setHorizontalHeaderLabels(
            ["条件项", "企业现状", "匹配状态", "差距"]
        )
        self.compare_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )
        self.compare_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd; border-radius: 6px;
                background: white; gridline-color: #f0f0f0;
            }
            QHeaderView::section {
                background: #f5f6fa; padding: 8px; border: none;
                font-weight: bold; font-size: 12px;
            }
            QTableWidget::item { padding: 8px; }
        """)
        layout.addWidget(self.compare_table)

        # Agent suggestion
        suggestion_label = QLabel("🤖 Agent 建议")
        suggestion_label.setStyleSheet(
            "font-size: 15px; font-weight: bold; color: #1a1a2e; margin-top: 8px;"
        )
        layout.addWidget(suggestion_label)

        self.suggestion_text = QTextEdit()
        self.suggestion_text.setReadOnly(True)
        self.suggestion_text.setMaximumHeight(120)
        self.suggestion_text.setStyleSheet(
            "border: 1px solid #ddd; border-radius: 6px; background: #fff8e1;"
            "font-size: 13px; padding: 12px;"
        )
        layout.addWidget(self.suggestion_text)

        # Document generation button
        doc_row = QHBoxLayout()
        doc_row.addStretch()
        self.btn_generate = QPushButton("📝 生成申报文档清单")
        self.btn_generate.setStyleSheet("""
            QPushButton {
                background: #5f27cd; color: white; border: none;
                border-radius: 6px; padding: 10px 24px; font-size: 13px;
            }
            QPushButton:hover { background: #7c3aed; }
        """)
        self.btn_generate.clicked.connect(self._go_to_document)
        doc_row.addWidget(self.btn_generate)
        doc_row.addStretch()
        layout.addLayout(doc_row)
        layout.addStretch()

        self.stack.addWidget(page)

    def _start_match(self):
        eid = self.combo_enterprise.currentData()
        pid = self.combo_policy.currentData()
        if eid is None or pid is None:
            QMessageBox.warning(self, "提示", "请选择企业和政策")
            return

        self.status_message.emit("匹配中...")
        self.btn_match.setEnabled(False)
        self.btn_match.setText("⏳ 分析中...")

        try:
            result = api.start_match(eid, pid)
            self._show_result(result)
        except Exception as e:
            QMessageBox.warning(self, "错误", f"匹配失败: {e}")
        finally:
            self.btn_match.setEnabled(True)
            self.btn_match.setText("🤖 开始匹配")

    def _show_result(self, data: dict):
        score = data.get("match_score", 0)
        self.score_value.setText(f"{score}%")
        self.progress_bar.setValue(score)

        if score >= 85:
            self.status_indicator.setText("✅ 推荐申报")
            self.status_indicator.setStyleSheet(
                "font-size: 14px; font-weight: bold; color: #4caf50;"
            )
        elif score >= 60:
            self.status_indicator.setText("⚠️ 部分达标")
            self.status_indicator.setStyleSheet(
                "font-size: 14px; font-weight: bold; color: #ff9800;"
            )
        else:
            self.status_indicator.setText("❌ 不建议申报")
            self.status_indicator.setStyleSheet(
                "font-size: 14px; font-weight: bold; color: #f44336;"
            )

        self.result_title.setText(
            f"企业：{data.get('enterprise_name', '—')} ↔ 政策：{data.get('policy_name', '—')}"
        )

        # Comparison table
        items = data.get("comparison_items", [])
        self.compare_table.setRowCount(len(items))
        for i, item in enumerate(items):
            self.compare_table.setItem(i, 0, QTableWidgetItem(item.get("condition", "")))
            self.compare_table.setItem(i, 1, QTableWidgetItem(item.get("current_status", "")))
            matched = item.get("matched", False)
            match_text = "✅ 满足" if matched else "❌ 不满足"
            match_item = QTableWidgetItem(match_text)
            match_item.setForeground(
                Qt.green if matched else Qt.red
            )
            self.compare_table.setItem(i, 2, match_item)
            self.compare_table.setItem(i, 3, QTableWidgetItem(item.get("gap", "")))

        # Agent suggestion
        self.suggestion_text.setHtml(
            f'<p style="color: #333;">{data.get("agent_suggestion", "暂无建议")}</p>'
        )

        self._current_match_id = data.get("id")
        self.stack.setCurrentIndex(1)
        self.status_message.emit(f"匹配完成 · 匹配度 {score}%")

    def _go_to_document(self):
        w = self.parent()
        while w and not hasattr(w, "_switch_page"):
            w = w.parent()
        if w:
            w._switch_page(PAGE_DOCUMENT)

    def on_activated(self):
        self.status_message.emit("AI匹配 · 加载中...")
        self.stack.setCurrentIndex(0)
        try:
            enterprises = api.get_enterprises()
            self.combo_enterprise.clear()
            for e in enterprises:
                self.combo_enterprise.addItem(
                    e.get("name", "—"), e.get("id")
                )

            policies = api.get_policies()
            self.combo_policy.clear()
            for p in policies:
                parsed = p.get("parsed_data", {})
                name = parsed.get("policy_name", p.get("filename", "—"))
                self.combo_policy.addItem(name, p.get("id"))

            self.status_message.emit(
                f"AI匹配 · {len(enterprises)} 企业, {len(policies)} 政策就绪"
            )
        except Exception:
            self.status_message.emit("AI匹配 · 离线模式")
