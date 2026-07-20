"""Page 3: Policy Library / 政策库."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QScrollArea, QListWidget, QListWidgetItem, QStackedWidget,
    QFileDialog, QGroupBox, QTextEdit, QMessageBox, QComboBox,
)
from PyQt5.QtCore import pyqtSignal, Qt, QMimeData
from PyQt5.QtGui import QDragEnterEvent, QDropEvent

from api.client import api


class DropArea(QFrame):
    file_dropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setObjectName("DropArea")
        self.setMinimumHeight(160)
        self.setStyleSheet("""
            #DropArea {
                border: 3px dashed #ccc;
                border-radius: 12px;
                background: #fafafa;
                color: #888;
                font-size: 14px;
            }
            #DropArea:hover {
                border-color: #0f3460;
                background: #f0f4ff;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        label = QLabel("拖拽文件到此处，或点击上传")
        label.setAlignment(Qt.AlignCenter)
        label.setStyleSheet("color: #888; font-size: 14px;")
        layout.addWidget(label)
        sub = QLabel("支持 PDF / Word / 图片格式")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color: #aaa; font-size: 12px;")
        layout.addWidget(sub)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet(self.styleSheet().replace(
                "border: 3px dashed #ccc", "border: 3px solid #0f3460"
            ))

    def dragLeaveEvent(self, event):
        self.setStyleSheet(self.styleSheet().replace(
            "border: 3px solid #0f3460", "border: 3px dashed #ccc"
        ))

    def dropEvent(self, event: QDropEvent):
        self.setStyleSheet(self.styleSheet().replace(
            "border: 3px solid #0f3460", "border: 3px dashed #ccc"
        ))
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if file_path:
                self.file_dropped.emit(file_path)

    def mousePressEvent(self, event):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择政策文件", "",
            "文档文件 (*.pdf *.doc *.docx *.png *.jpg *.jpeg)"
        )
        if path:
            self.file_dropped.emit(path)


class PolicyPage(QWidget):
    status_message = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected_policy_id = None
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

        # Header
        header = QHBoxLayout()
        title = QLabel("政策库")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1a1a2e;")
        header.addWidget(title)
        header.addStretch()
        self.btn_upload = QPushButton("+ 上传政策文件")
        self.btn_upload.setStyleSheet("""
            QPushButton {
                background: #0f3460; color: white; border: none;
                border-radius: 6px; padding: 8px 20px; font-size: 13px;
            }
            QPushButton:hover { background: #1a4a7a; }
        """)
        self.btn_upload.clicked.connect(self._show_upload)
        header.addWidget(self.btn_upload)

        self.btn_delete = QPushButton("🗑 删除选中")
        self.btn_delete.setStyleSheet("""
            QPushButton {
                background: #f44336; color: white; border: none;
                border-radius: 6px; padding: 8px 20px; font-size: 13px;
            }
            QPushButton:hover { background: #d32f2f; }
        """)
        self.btn_delete.clicked.connect(self._delete_selected)
        header.addWidget(self.btn_delete)
        layout.addLayout(header)

        # Stack: list / upload+parse / detail
        self.stack = QStackedWidget()

        # --- List page ---
        list_page = QWidget()
        list_layout = QVBoxLayout(list_page)
        list_layout.setContentsMargins(0, 0, 0, 0)

        filter_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索政策名称...")
        self.search_input.setStyleSheet(
            "padding: 8px 12px; border: 1px solid #ddd; border-radius: 6px; font-size: 13px;"
        )
        self.search_input.textChanged.connect(self._filter_list)
        filter_row.addWidget(self.search_input)
        list_layout.addLayout(filter_row)

        self.policy_list = QListWidget()
        self.policy_list.setStyleSheet("""
            QListWidget { border: 1px solid #ddd; border-radius: 6px; background: white; }
            QListWidget::item { padding: 12px; border-bottom: 1px solid #f0f0f0; }
            QListWidget::item:hover { background: #f8f9ff; }
        """)
        self.policy_list.itemClicked.connect(self._on_policy_clicked)
        list_layout.addWidget(self.policy_list)
        self.stack.addWidget(list_page)

        # --- Upload page ---
        self.upload_page = self._create_upload_page()
        self.stack.addWidget(self.upload_page)

        # --- Detail page ---
        self.detail_page = self._create_detail_page()
        self.stack.addWidget(self.detail_page)

        layout.addWidget(self.stack)
        scroll.setWidget(container)

    def _create_upload_page(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(12)

        back_row = QHBoxLayout()
        btn_back = QPushButton("← 返回政策库")
        btn_back.setStyleSheet("background: none; border: none; color: #0f3460; font-size: 13px;")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        back_row.addWidget(btn_back)
        back_row.addStretch()
        layout.addLayout(back_row)

        title = QLabel("政策库 > 新增政策")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1a1a2e;")
        layout.addWidget(title)

        self.drop_area = DropArea()
        self.drop_area.file_dropped.connect(self._handle_upload)
        layout.addWidget(self.drop_area)

        self.upload_status = QLabel("")
        self.upload_status.setStyleSheet("color: #0f3460; font-size: 13px;")
        layout.addWidget(self.upload_status)

        # AI parse result group
        self.parse_group = QGroupBox("AI自动解析结果")
        self.parse_group.setStyleSheet(
            "QGroupBox { font-weight: bold; padding-top: 16px; }"
        )
        self.parse_group.hide()
        parse_layout = QVBoxLayout(self.parse_group)
        self.parse_text = QTextEdit()
        self.parse_text.setReadOnly(True)
        self.parse_text.setStyleSheet(
            "border: 1px solid #ddd; border-radius: 4px; font-size: 13px;"
        )
        self.parse_text.setMinimumHeight(200)
        parse_layout.addWidget(self.parse_text)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.btn_edit = QPushButton("手动修正")
        self.btn_edit.setStyleSheet(
            "background: #5f27cd; color: white; border: none; border-radius: 6px; padding: 8px 20px;"
        )
        self.btn_edit.clicked.connect(self._enable_edit)
        btn_row.addWidget(self.btn_edit)

        self.btn_confirm = QPushButton("确认解析结果")
        self.btn_confirm.setStyleSheet(
            "background: #0f3460; color: white; border: none; border-radius: 6px; padding: 8px 20px;"
        )
        self.btn_confirm.clicked.connect(self._confirm_parse)
        btn_row.addWidget(self.btn_confirm)
        parse_layout.addLayout(btn_row)
        layout.addWidget(self.parse_group)
        layout.addStretch()
        return w

    def _create_detail_page(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        back_row = QHBoxLayout()
        btn_back = QPushButton("← 返回政策库")
        btn_back.setStyleSheet("background: none; border: none; color: #0f3460; font-size: 13px;")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        back_row.addWidget(btn_back)
        back_row.addStretch()
        layout.addLayout(back_row)

        self.detail_content = QTextEdit()
        self.detail_content.setReadOnly(True)
        self.detail_content.setStyleSheet(
            "background: white; border: 1px solid #ddd; border-radius: 8px;"
            "padding: 24px; font-size: 13px;"
        )
        layout.addWidget(self.detail_content)
        layout.addStretch()
        return w

    def _show_upload(self):
        self.upload_status.setText("")
        self.parse_group.hide()
        self.stack.setCurrentIndex(1)

    def _handle_upload(self, file_path: str):
        self.upload_status.setText(f"⏳ 正在上传并解析: {file_path}...")
        self.status_message.emit("解析中...")
        try:
            result = api.upload_policy(file_path)
            self._current_policy = result
            self.upload_status.setText(f"✅ 已上传: {file_path.split('/')[-1]}")

            # Show parse result
            parsed = result.get("parsed_data", {})
            conditions = parsed.get("conditions", [])
            if isinstance(conditions, str):
                conditions = [c.strip() for c in conditions.split("\n") if c.strip()]
            cond_html = ""
            for i, c in enumerate(conditions, 1):
                cond_html += f"<p>  {i}. {c}</p>"
            if not cond_html:
                cond_html = "<p>  — 未识别出条件</p>"

            html = f"""
<p><b>● 政策名称：</b>{parsed.get('policy_name') or '—'}</p>
<p><b>● 申报条件：</b></p>
{cond_html}
<p><b>● 截止日期：</b>{parsed.get('deadline') or '—'}</p>
<p><b>● 支持力度：</b>{parsed.get('support_amount') or '—'}</p>
<p><b>● 联系方式：</b>{parsed.get('contact') or '—'}</p>
            """
            self.parse_text.setHtml(html)
            self.parse_group.show()
            self.status_message.emit("解析完成 · 请确认结果")
        except Exception as e:
            self.upload_status.setText(f"❌ 上传失败: {e}")
            self.status_message.emit("上传失败")

    def _enable_edit(self):
        if self.parse_text.isReadOnly():
            self.parse_text.setReadOnly(False)
            self.btn_edit.setText("🔒 完成编辑")
            self.status_message.emit("手动编辑模式 — 修改后请点"完成编辑"")
        else:
            self.parse_text.setReadOnly(True)
            self.btn_edit.setText("✏ 手动修正")
            self.status_message.emit("编辑模式已退出")

    def _confirm_parse(self):
        try:
            pid = self._current_policy.get("id")
            # Read the (possibly edited) content from QTextEdit
            edited_html = self.parse_text.toHtml()
            # Simple extraction: parse HTML back to text lines
            plain = self.parse_text.toPlainText()
            lines = [l.strip() for l in plain.split("\n") if l.strip()]

            # Try to extract fields from the edited text
            policy_name = ""
            conditions = []
            deadline = ""
            support_amount = ""
            contact = ""

            for line in lines:
                if line.startswith("● 政策名称：") or line.startswith("政策名称："):
                    policy_name = line.split("：", 1)[-1].strip()
                elif line.startswith("● 截止日期：") or line.startswith("截止日期："):
                    deadline = line.split("：", 1)[-1].strip()
                elif line.startswith("● 支持力度：") or line.startswith("支持力度："):
                    support_amount = line.split("：", 1)[-1].strip()
                elif line.startswith("● 联系方式：") or line.startswith("联系方式："):
                    contact = line.split("：", 1)[-1].strip()
                elif line and line[0].isdigit() and ". " in line[:4]:
                    # Numbered condition like "1. xxx"
                    cond = line.split(". ", 1)[-1].strip()
                    if cond:
                        conditions.append(cond)

            updated = {
                "policy_name": policy_name,
                "conditions": conditions,
                "deadline": deadline,
                "support_amount": support_amount,
                "contact": contact,
            }

            api.confirm_policy_parse(pid, {"confirmed": True, "parsed_data": updated})
            QMessageBox.information(self, "成功", "政策解析结果已确认并保存")
            self.stack.setCurrentIndex(0)
            self.on_activated()
        except Exception as e:
            QMessageBox.warning(self, "错误", f"确认失败: {e}")

    def _filter_list(self, text: str):
        for i in range(self.policy_list.count()):
            item = self.policy_list.item(i)
            item.setHidden(text.lower() not in item.text().lower())

    def _on_policy_clicked(self, item: QListWidgetItem):
        pid = item.data(Qt.UserRole)
        if pid is not None:
            self._selected_policy_id = pid
            try:
                data = api.get_policy(pid)
                parsed = data.get("parsed_data", {})
                conditions = parsed.get("conditions", [])
                if isinstance(conditions, str):
                    conditions = [c.strip() for c in conditions.split("\n") if c.strip()]
                cond_html = ""
                for i, c in enumerate(conditions, 1):
                    cond_html += f"<p>  {i}. {c}</p>"
                if not cond_html:
                    cond_html = "<p>  — 未识别出条件</p>"

                html = f"""
<h3>{parsed.get('policy_name') or data.get('filename') or '—'}</h3>
<p><b>申报条件:</b></p>
{cond_html}
<p><b>截止日期:</b> {parsed.get('deadline') or '—'}</p>
<p><b>支持力度:</b> {parsed.get('support_amount') or '—'}</p>
<p><b>联系方式:</b> {parsed.get('contact') or '—'}</p>
                """
                self.detail_content.setHtml(html)
                self.stack.setCurrentIndex(2)
            except Exception:
                pass

    def _delete_selected(self):
        if self._selected_policy_id is None:
            QMessageBox.warning(self, "提示", "请先在列表中选择一条政策")
            return
        pid = self._selected_policy_id
        reply = QMessageBox.question(
            self, "确认删除", f"确定要删除该政策及其文件吗？此操作不可恢复。",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            try:
                api.delete_policy(pid)
                self._selected_policy_id = None
                self.on_activated()
                self.status_message.emit("政策已删除")
            except Exception as e:
                QMessageBox.warning(self, "错误", f"删除失败: {e}")

    def on_activated(self):
        self.status_message.emit("政策库 · 加载中...")
        self.stack.setCurrentIndex(0)
        try:
            policies = api.get_policies()
            self.policy_list.clear()
            for p in policies:
                parsed = p.get("parsed_data", {})
                name = parsed.get("policy_name") or p.get("filename") or "未命名政策"
                deadline = parsed.get("deadline") or "—"
                conditions = parsed.get("conditions", [])
                if isinstance(conditions, str):
                    conditions = [c.strip() for c in conditions.split("\n") if c.strip()]
                cond_count = len(conditions)
                info = f"📄 {name}"
                if deadline != "—":
                    info += f"  |  截止: {deadline}"
                if cond_count > 0:
                    info += f"  |  {cond_count}条条件"
                item = QListWidgetItem(info)
                item.setData(Qt.UserRole, p.get("id"))
                self.policy_list.addItem(item)
            self.status_message.emit(f"政策库 · {len(policies)} 条政策")
        except Exception:
            self.policy_list.clear()
            self.policy_list.addItem("无法连接后端，请检查服务状态")
            self.status_message.emit("政策库 · 离线模式")
