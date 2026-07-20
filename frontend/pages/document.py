"""Page 5: Document Generation / 申报文档生成."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QScrollArea, QListWidget, QListWidgetItem, QTextEdit, QStackedWidget,
    QFileDialog, QMessageBox, QCheckBox,
)
from PyQt5.QtCore import pyqtSignal, Qt

from api.client import api


class DocumentPage(QWidget):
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

        title = QLabel("申报文档生成")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1a1a2e;")
        layout.addWidget(title)

        self.stack = QStackedWidget()

        # --- List page ---
        list_page = QWidget()
        list_layout = QVBoxLayout(list_page)
        list_layout.setContentsMargins(0, 0, 0, 0)

        desc = QLabel("选择一个匹配结果来生成申报文档")
        desc.setStyleSheet("color: #888; font-size: 13px;")
        list_layout.addWidget(desc)

        self.doc_list = QListWidget()
        self.doc_list.setStyleSheet("""
            QListWidget { border: 1px solid #ddd; border-radius: 6px; background: white; }
            QListWidget::item { padding: 12px; border-bottom: 1px solid #f0f0f0; }
            QListWidget::item:hover { background: #f8f9ff; }
        """)
        self.doc_list.itemClicked.connect(self._on_doc_clicked)
        list_layout.addWidget(self.doc_list)

        self.stack.addWidget(list_page)

        # --- Generate/Preview page ---
        self.preview_page = self._create_preview_page()
        self.stack.addWidget(self.preview_page)

        layout.addWidget(self.stack)
        scroll.setWidget(container)

    def _create_preview_page(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(12)

        btn_back = QPushButton("← 返回文档列表")
        btn_back.setStyleSheet("background: none; border: none; color: #0f3460; font-size: 13px;")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        layout.addWidget(btn_back)

        self.doc_title = QLabel("")
        self.doc_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1a1a2e;")
        layout.addWidget(self.doc_title)

        # Document type checkboxes
        types_frame = QFrame()
        types_frame.setStyleSheet("""
            QFrame#TypesFrame {
                background: white; border: 1px solid #ddd;
                border-radius: 8px; padding: 16px;
            }
        """)
        types_frame.setObjectName("TypesFrame")
        types_layout = QVBoxLayout(types_frame)
        types_label = QLabel("选择生成内容：")
        types_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        types_layout.addWidget(types_label)

        self.cb_bg = QCheckBox("立项背景与企业优势")
        self.cb_bg.setChecked(True)
        types_layout.addWidget(self.cb_bg)

        self.cb_checklist = QCheckBox("佐证附件清单")
        self.cb_checklist.setChecked(True)
        types_layout.addWidget(self.cb_checklist)

        self.cb_framework = QCheckBox("申报书框架")
        self.cb_framework.setChecked(True)
        types_layout.addWidget(self.cb_framework)
        layout.addWidget(types_frame)

        # Preview area
        preview_label = QLabel("文档预览")
        preview_label.setStyleSheet("font-size: 14px; font-weight: bold; color: #1a1a2e;")
        layout.addWidget(preview_label)

        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setStyleSheet(
            "border: 1px solid #ddd; border-radius: 6px; background: white;"
            "font-size: 13px; padding: 16px;"
        )
        self.preview_text.setMinimumHeight(300)
        layout.addWidget(self.preview_text)

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_generate = QPushButton("🔄 重新生成")
        self.btn_generate.setStyleSheet(
            "background: #ff9800; color: white; border: none;"
            "border-radius: 6px; padding: 10px 24px; font-size: 13px;"
        )
        self.btn_generate.clicked.connect(self._generate_doc)
        btn_row.addWidget(self.btn_generate)

        self.btn_download = QPushButton("📥 下载文档")
        self.btn_download.setStyleSheet(
            "background: #0f3460; color: white; border: none;"
            "border-radius: 6px; padding: 10px 24px; font-size: 13px;"
        )
        self.btn_download.clicked.connect(self._download_doc)
        btn_row.addWidget(self.btn_download)
        layout.addLayout(btn_row)
        layout.addStretch()
        return w

    def _generate_doc(self):
        self.status_message.emit("生成文档中...")
        try:
            result = api.generate_document(self._current_match_id)
            self._current_doc_id = result.get("id")
            content = result.get("content", "")
            self.preview_text.setHtml(content)
            self.status_message.emit("文档生成完成")
            QMessageBox.information(self, "成功", "申报文档已生成")
        except Exception as e:
            QMessageBox.warning(self, "错误", f"生成失败: {e}")
            self.status_message.emit("文档生成失败")

    def _download_doc(self):
        if not hasattr(self, "_current_doc_id"):
            QMessageBox.warning(self, "提示", "请先生成文档")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "保存文档", "申报文档.docx", "Word文档 (*.docx)"
        )
        if path:
            try:
                api.download_document(self._current_doc_id, path)
                QMessageBox.information(self, "成功", f"文档已保存到: {path}")
                self.status_message.emit("文档下载完成")
            except Exception as e:
                QMessageBox.warning(self, "错误", f"下载失败: {e}")

    def _on_doc_clicked(self, item: QListWidgetItem):
        mid = item.data(Qt.UserRole)
        if mid is not None:
            self._current_match_id = mid
            try:
                match = api.get_match_result(mid)
                self.doc_title.setText(
                    f"企业：{match.get('enterprise_name', '—')}  ↔  "
                    f"政策：{match.get('policy_name', '—')}"
                )
                self.stack.setCurrentIndex(1)
                self._generate_doc()
            except Exception:
                pass

    def on_activated(self):
        self.status_message.emit("文档生成 · 加载中...")
        self.stack.setCurrentIndex(0)
        try:
            history = api.get_match_history()
            self.doc_list.clear()
            for m in history:
                ent = m.get("enterprise_name", "?")
                pol = m.get("policy_name", "?")
                score = m.get("match_score", "?")
                time_str = m.get("created_at", "")[:16]
                item = QListWidgetItem(
                    f"📝 {ent} ↔ {pol} — 匹配度 {score}%  |  {time_str}"
                )
                item.setData(Qt.UserRole, m.get("id"))
                self.doc_list.addItem(item)
            self.status_message.emit(
                f"文档生成 · {len(history)} 条匹配记录"
            )
        except Exception:
            self.doc_list.clear()
            self.doc_list.addItem("无法连接后端，请检查服务状态")
            self.status_message.emit("文档生成 · 离线模式")
