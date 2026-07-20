# 智能申报助手 (Smart Declaration Assistant)

PyQt5 桌面应用 + FastAPI 后端，面向企业项目申报场景的智能辅助系统。

## 功能

- 政策解析与智能匹配
- 申报文档管理与生成
- 企业信息维护
- 申报进度时间线
- AI 辅助文案生成（通义千问）

## 技术栈

**前端**: PyQt5, Python
**后端**: FastAPI, SQLite, python-docx
**AI**: 阿里云通义千问 (qwen2.5-32b-instruct)

## 项目结构

```
├── frontend/          # PyQt5 桌面客户端
│   ├── main.py        # 入口
│   ├── main_window.py # 主窗口
│   ├── api/           # 后端 API 客户端
│   ├── pages/         # 各功能页面
│   ├── widgets/       # 自定义控件
│   └── utils/         # 配置工具
├── backend/           # FastAPI 服务端
│   ├── main.py        # API 服务入口
│   └── .env.example   # 环境变量模板
└── requirements.txt
```

## 快速开始

```bash
# 后端
cd backend
pip install -r requirements.txt
cp .env.example .env  # 编辑 .env 填入 API Key
python main.py

# 前端（新终端）
cd frontend
pip install PyQt5 requests
python main.py
```

## 注意

运行前需在 `backend/.env` 中配置阿里云通义千问 API Key。
