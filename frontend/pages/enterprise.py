"""Page 2: Enterprise Profile Management / 企业档案管理."""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QLineEdit, QComboBox, QCheckBox, QScrollArea, QListWidget,
    QListWidgetItem, QStackedWidget, QGridLayout, QMessageBox,
    QGroupBox, QSpinBox, QTextEdit, QDateEdit,
)
from PyQt5.QtCore import pyqtSignal, Qt, QDate
from PyQt5.QtGui import QFont

from api.client import api
from utils.config import PAGE_MATCHING


class EnterprisePage(QWidget):
    status_message = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._selected_enterprise_id = None
        self._current_edit_id = None  # None = create mode, int = edit mode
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
        title = QLabel("企业档案管理")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #1a1a2e;")
        header.addWidget(title)
        header.addStretch()
        self.btn_add = QPushButton("+ 新增企业")
        self.btn_add.setStyleSheet("""
            QPushButton {
                background: #0f3460; color: white; border: none;
                border-radius: 6px; padding: 8px 20px; font-size: 13px;
            }
            QPushButton:hover { background: #1a4a7a; }
        """)
        self.btn_add.clicked.connect(self._show_form)
        header.addWidget(self.btn_add)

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

        # Stacked: list view / form view
        self.stack = QStackedWidget()

        # --- List view ---
        self.list_widget = QWidget()
        list_layout = QVBoxLayout(self.list_widget)
        list_layout.setContentsMargins(0, 0, 0, 0)
        toolbar = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("搜索企业名称...")
        self.search_input.setStyleSheet(
            "padding: 8px 12px; border: 1px solid #ddd; border-radius: 6px;"
            "font-size: 13px;"
        )
        toolbar.addWidget(self.search_input)
        self.search_input.textChanged.connect(self._filter_list)
        list_layout.addLayout(toolbar)

        self.enterprise_list = QListWidget()
        self.enterprise_list.setStyleSheet("""
            QListWidget { border: 1px solid #ddd; border-radius: 6px; background: white; }
            QListWidget::item { padding: 12px; border-bottom: 1px solid #f0f0f0; }
            QListWidget::item:hover { background: #f8f9ff; }
            QListWidget::item:selected { background: #e8ecff; }
        """)
        self.enterprise_list.itemClicked.connect(self._on_item_clicked)
        list_layout.addWidget(self.enterprise_list)
        self.stack.addWidget(self.list_widget)

        # --- Form view (Add/Edit) ---
        self.form_widget = self._create_form()
        self.stack.addWidget(self.form_widget)

        # --- Detail view ---
        self.detail_widget = self._create_detail_view()
        self.stack.addWidget(self.detail_widget)

        layout.addWidget(self.stack)
        scroll.setWidget(container)

    def _create_form(self):
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setSpacing(12)

        # Back button
        back_row = QHBoxLayout()
        btn_back = QPushButton("← 返回企业列表")
        btn_back.setStyleSheet("background: none; border: none; color: #0f3460; font-size: 13px;")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        back_row.addWidget(btn_back)
        back_row.addStretch()
        layout.addLayout(back_row)

        form_title = QLabel("企业档案 > 新增企业")
        form_title.setStyleSheet("font-size: 18px; font-weight: bold; color: #1a1a2e;")
        form_title.setObjectName("FormTitle")
        layout.addWidget(form_title)

        # Basic info
        basic_group = QGroupBox("基本信息")
        basic_group.setStyleSheet("QGroupBox { font-weight: bold; padding-top: 16px; }")
        grid = QGridLayout(basic_group)
        grid.setSpacing(10)

        self.form_name = QLineEdit()
        self.form_name.setPlaceholderText("企业名称")
        grid.addWidget(QLabel("企业名称"), 0, 0)
        grid.addWidget(self.form_name, 0, 1)

        self.form_industry = QComboBox()
        self.form_industry.addItems(["制造业", "信息技术", "生物医药", "新能源", "新材料", "环保", "农业", "服务业", "其他"])
        grid.addWidget(QLabel("所属行业"), 1, 0)
        grid.addWidget(self.form_industry, 1, 1)

        self.form_capital = QLineEdit()
        self.form_capital.setPlaceholderText("万元")
        grid.addWidget(QLabel("注册资本(万元)"), 2, 0)
        grid.addWidget(self.form_capital, 2, 1)

        self.form_employees = QLineEdit()
        self.form_employees.setPlaceholderText("员工人数")
        grid.addWidget(QLabel("员工人数"), 3, 0)
        grid.addWidget(self.form_employees, 3, 1)

        layout.addWidget(basic_group)

        # Qualifications
        qual_group = QGroupBox("资质信息")
        qual_group.setStyleSheet("QGroupBox { font-weight: bold; padding-top: 16px; }")
        qual_layout = QVBoxLayout(qual_group)
        qual_row = QHBoxLayout()
        self.cb_high_tech = QCheckBox("高新技术企业")
        self.cb_specialized = QCheckBox("专精特新企业")
        self.cb_tech_sme = QCheckBox("科技型中小企业")
        self.cb_dual_soft = QCheckBox("双软认证")
        qual_row.addWidget(self.cb_high_tech)
        qual_row.addWidget(self.cb_specialized)
        qual_row.addWidget(self.cb_tech_sme)
        qual_row.addWidget(self.cb_dual_soft)
        qual_row.addStretch()
        qual_layout.addLayout(qual_row)
        layout.addWidget(qual_group)

        # R&D investment
        rd_group = QGroupBox("研发投入（近三年）")
        rd_group.setStyleSheet("QGroupBox { font-weight: bold; padding-top: 16px; }")
        rd_layout = QHBoxLayout(rd_group)
        rd_layout.addWidget(QLabel("2024年(万元):"))
        self.form_rd_2024 = QLineEdit()
        self.form_rd_2024.setPlaceholderText("0")
        rd_layout.addWidget(self.form_rd_2024)
        rd_layout.addWidget(QLabel("2025年(万元):"))
        self.form_rd_2025 = QLineEdit()
        self.form_rd_2025.setPlaceholderText("0")
        rd_layout.addWidget(self.form_rd_2025)
        rd_layout.addWidget(QLabel("2026年(万元):"))
        self.form_rd_2026 = QLineEdit()
        self.form_rd_2026.setPlaceholderText("0")
        rd_layout.addWidget(self.form_rd_2026)
        layout.addWidget(rd_group)

        # IP assets (simplified)
        ip_group = QGroupBox("知识产权")
        ip_group.setStyleSheet("QGroupBox { font-weight: bold; padding-top: 16px; }")
        ip_layout = QVBoxLayout(ip_group)
        ip_row = QHBoxLayout()
        self.form_patent_name = QLineEdit()
        self.form_patent_name.setPlaceholderText("专利名称")
        ip_row.addWidget(QLabel("专利名称:"))
        ip_row.addWidget(self.form_patent_name)
        self.form_patent_type = QComboBox()
        self.form_patent_type.addItems(["发明专利", "实用新型", "外观设计", "软件著作权"])
        ip_row.addWidget(QLabel("类型:"))
        ip_row.addWidget(self.form_patent_type)
        btn_add_ip = QPushButton("+ 添加")
        btn_add_ip.setStyleSheet("background: #5f27cd; color: white; border-radius: 4px; padding: 4px 12px;")
        btn_add_ip.clicked.connect(self._add_ip_item)
        ip_row.addWidget(btn_add_ip)
        ip_layout.addLayout(ip_row)
        self.ip_list = QListWidget()
        self.ip_list.setMaximumHeight(120)
        self.ip_list.setStyleSheet("QListWidget { border: 1px solid #ddd; border-radius: 4px; }")
        ip_layout.addWidget(self.ip_list)
        layout.addWidget(ip_group)

        # Save buttons
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cancel = QPushButton("取消")
        btn_cancel.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        btn_cancel.setStyleSheet(
            "background: #ddd; border: none; border-radius: 6px; padding: 8px 20px;"
        )
        btn_row.addWidget(btn_cancel)

        btn_save = QPushButton("保存")
        btn_save.clicked.connect(self._save_enterprise)
        btn_save.setStyleSheet(
            "background: #0f3460; color: white; border: none; border-radius: 6px; padding: 8px 20px;"
        )
        btn_row.addWidget(btn_save)

        btn_save_match = QPushButton("保存并开始匹配")
        btn_save_match.clicked.connect(self._save_and_match)
        btn_save_match.setStyleSheet(
            "background: #e94560; color: white; border: none; border-radius: 6px; padding: 8px 20px;"
        )
        btn_row.addWidget(btn_save_match)
        layout.addLayout(btn_row)
        layout.addStretch()
        return w

    def _create_detail_view(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        back_row = QHBoxLayout()
        btn_back = QPushButton("← 返回企业列表")
        btn_back.setStyleSheet("background: none; border: none; color: #0f3460; font-size: 13px;")
        btn_back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        back_row.addWidget(btn_back)
        back_row.addStretch()
        layout.addLayout(back_row)

        self.detail_content = QLabel("")
        self.detail_content.setStyleSheet("""
            background: white; border: 1px solid #ddd; border-radius: 8px;
            padding: 24px; font-size: 13px; color: #333;
        """)
        self.detail_content.setWordWrap(True)
        self.detail_content.setAlignment(Qt.AlignTop)
        layout.addWidget(self.detail_content)

        # Edit button row
        edit_row = QHBoxLayout()
        edit_row.addStretch()
        self.btn_edit_detail = QPushButton("✏ 编辑该企业")
        self.btn_edit_detail.setStyleSheet(
            "background: #ff9800; color: white; border: none; border-radius: 6px; padding: 8px 20px;"
        )
        self.btn_edit_detail.clicked.connect(self._edit_current)
        edit_row.addWidget(self.btn_edit_detail)
        layout.addLayout(edit_row)
        layout.addStretch()
        return w

    def _show_form(self, data: dict = None):
        self._clear_form()
        if data:
            self._current_edit_id = data.get("id")
            self.form_name.setText(data.get("name", ""))
            self.form_capital.setText(str(data.get("registered_capital", "")))
            self.form_employees.setText(str(data.get("employees", "")))
            # Set industry
            idx = self.form_industry.findText(data.get("industry", ""))
            if idx >= 0:
                self.form_industry.setCurrentIndex(idx)
            # Qualifications
            quals = data.get("qualifications", {})
            if isinstance(quals, str):
                import json
                quals = json.loads(quals) if quals else {}
            self.cb_high_tech.setChecked(quals.get("high_tech", False))
            self.cb_specialized.setChecked(quals.get("specialized", False))
            self.cb_tech_sme.setChecked(quals.get("tech_sme", False))
            self.cb_dual_soft.setChecked(quals.get("dual_soft", False))
            # RD investment
            rd = data.get("rd_investment", {})
            if isinstance(rd, str):
                import json
                rd = json.loads(rd) if rd else {}
            self.form_rd_2024.setText(str(rd.get("2024", "")))
            self.form_rd_2025.setText(str(rd.get("2025", "")))
            self.form_rd_2026.setText(str(rd.get("2026", "")))
            # IP assets
            ips = data.get("ip_assets", [])
            if isinstance(ips, str):
                import json
                ips = json.loads(ips) if ips else []
            self.ip_list.clear()
            for ip in ips:
                self.ip_list.addItem(f"{ip.get('name', '?')} | {ip.get('type', '?')}")
            self.stack.findChild(QLabel, "FormTitle").setText("企业档案 > 编辑企业")
        else:
            self._current_edit_id = None
            self.stack.findChild(QLabel, "FormTitle").setText("企业档案 > 新增企业")
        self.stack.setCurrentIndex(1)

    def _edit_current(self):
        if self._selected_enterprise_id is None:
            return
        try:
            data = api.get_enterprise(self._selected_enterprise_id)
            self._show_form(data)
        except Exception as e:
            QMessageBox.warning(self, "错误", f"获取企业信息失败: {e}")

    def _clear_form(self):
        self.form_name.clear()
        self.form_capital.clear()
        self.form_employees.clear()
        self.form_rd_2024.clear()
        self.form_rd_2025.clear()
        self.form_rd_2026.clear()
        self.form_patent_name.clear()
        self.ip_list.clear()
        self.cb_high_tech.setChecked(False)
        self.cb_specialized.setChecked(False)
        self.cb_tech_sme.setChecked(False)
        self.cb_dual_soft.setChecked(False)

    def _add_ip_item(self):
        name = self.form_patent_name.text().strip()
        if name:
            ptype = self.form_patent_type.currentText()
            self.ip_list.addItem(f"{name} | {ptype}")
            self.form_patent_name.clear()

    def _collect_form_data(self) -> dict:
        ip_data = []
        for i in range(self.ip_list.count()):
            parts = self.ip_list.item(i).text().split(" | ")
            ip_data.append({"name": parts[0], "type": parts[1] if len(parts) > 1 else ""})

        return {
            "name": self.form_name.text().strip(),
            "industry": self.form_industry.currentText(),
            "registered_capital": self.form_capital.text().strip(),
            "employees": self.form_employees.text().strip(),
            "qualifications": {
                "high_tech": self.cb_high_tech.isChecked(),
                "specialized": self.cb_specialized.isChecked(),
                "tech_sme": self.cb_tech_sme.isChecked(),
                "dual_soft": self.cb_dual_soft.isChecked(),
            },
            "rd_investment": {
                "2024": self.form_rd_2024.text().strip(),
                "2025": self.form_rd_2025.text().strip(),
                "2026": self.form_rd_2026.text().strip(),
            },
            "ip_assets": ip_data,
        }

    def _save_enterprise(self):
        data = self._collect_form_data()
        if not data["name"]:
            QMessageBox.warning(self, "提示", "请输入企业名称")
            return
        try:
            if self._current_edit_id:
                result = api.update_enterprise(self._current_edit_id, data)
                QMessageBox.information(self, "成功", f"企业「{data['name']}」已更新")
                self._current_edit_id = None
            else:
                result = api.create_enterprise(data)
                QMessageBox.information(self, "成功", f"企业「{data['name']}」已保存")
            self.stack.setCurrentIndex(0)
            self.on_activated()
        except Exception as e:
            QMessageBox.warning(self, "错误", f"保存失败: {e}")

    def _save_and_match(self):
        data = self._collect_form_data()
        if not data["name"]:
            QMessageBox.warning(self, "提示", "请输入企业名称")
            return
        try:
            result = api.create_enterprise(data)
            eid = result.get("id", 0)
            self.stack.setCurrentIndex(0)
            # Navigate to matching page
            w = self.parent()
            while w and not hasattr(w, "_switch_page"):
                w = w.parent()
            if w:
                w._switch_page(PAGE_MATCHING)
        except Exception as e:
            QMessageBox.warning(self, "错误", f"保存失败: {e}")

    def _filter_list(self, text: str):
        for i in range(self.enterprise_list.count()):
            item = self.enterprise_list.item(i)
            item.setHidden(text.lower() not in item.text().lower())

    def _on_item_clicked(self, item: QListWidgetItem):
        eid = item.data(Qt.UserRole)
        if eid is not None:
            self._selected_enterprise_id = eid
            try:
                data = api.get_enterprise(eid)
                self._show_detail(data)
            except Exception:
                pass

    def _delete_selected(self):
        if self._selected_enterprise_id is None:
            QMessageBox.warning(self, "提示", "请先在列表中选择一家企业")
            return
        eid = self._selected_enterprise_id
        reply = QMessageBox.question(
            self, "确认删除", f"确定要删除该企业及其所有数据吗？此操作不可恢复。",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            try:
                api.delete_enterprise(eid)
                self._selected_enterprise_id = None
                self.on_activated()
                self.status_message.emit("企业已删除")
            except Exception as e:
                QMessageBox.warning(self, "错误", f"删除失败: {e}")

    def _show_detail(self, data: dict):
        quals = data.get("qualifications", {})
        rd = data.get("rd_investment", {})
        ips = data.get("ip_assets", [])
        html = f"""
        <h3>{data.get('name', '—')}</h3>
        <p><b>行业:</b> {data.get('industry', '—')} &nbsp;|&nbsp;
        <b>注册资本:</b> {data.get('registered_capital', '—')} 万元 &nbsp;|&nbsp;
        <b>员工人数:</b> {data.get('employees', '—')}</p>
        <hr>
        <p><b>资质:</b>
        {'✅ 高新技术企业' if quals.get('high_tech') else ''}
        {'✅ 专精特新企业' if quals.get('specialized') else ''}
        {'✅ 科技型中小企业' if quals.get('tech_sme') else ''}
        {'✅ 双软认证' if quals.get('dual_soft') else ''}
        {('无资质记录' if not any(quals.values()) else '')}
        </p>
        <p><b>研发投入:</b> 2024: {rd.get('2024', '—')}万 | 2025: {rd.get('2025', '—')}万 | 2026: {rd.get('2026', '—')}万</p>
        <p><b>知识产权:</b></p>
        <ul>
        {"".join(f"<li>{ip.get('name', '?')} — {ip.get('type', '?')}</li>" for ip in ips) if ips else "<li>无</li>"}
        </ul>
        """
        self.detail_content.setText(html)
        self.stack.setCurrentIndex(2)

    def on_activated(self):
        self.status_message.emit("企业档案 · 加载中...")
        self.stack.setCurrentIndex(0)
        try:
            enterprises = api.get_enterprises()
            self.enterprise_list.clear()
            for ent in enterprises:
                item = QListWidgetItem(f"{ent.get('name', '—')} — {ent.get('industry', '—')}")
                item.setData(Qt.UserRole, ent.get("id"))
                self.enterprise_list.addItem(item)
            self.status_message.emit(f"企业档案 · {len(enterprises)} 家企业")
        except Exception:
            self.enterprise_list.clear()
            self.enterprise_list.addItem("无法连接后端，请检查服务状态")
            self.status_message.emit("企业档案 · 离线模式")
