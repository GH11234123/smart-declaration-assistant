"""Application configuration."""

SERVER_URL = "http://127.0.0.1:8000"
API_PREFIX = "/api/v1"
FONT_SCALE = 1.0

# Page identifiers
PAGE_DASHBOARD = 0
PAGE_ENTERPRISE = 1
PAGE_POLICY = 2
PAGE_MATCHING = 3
PAGE_DOCUMENT = 4
PAGE_TIMELINE = 5
PAGE_SETTINGS = 6

PAGE_TITLES = {
    PAGE_DASHBOARD: "首页仪表盘",
    PAGE_ENTERPRISE: "企业档案管理",
    PAGE_POLICY: "政策库",
    PAGE_MATCHING: "AI智能匹配",
    PAGE_DOCUMENT: "申报文档生成",
    PAGE_TIMELINE: "时限追踪",
    PAGE_SETTINGS: "系统设置",
}
