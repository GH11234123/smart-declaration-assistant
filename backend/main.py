"""
智能申报助手 — FastAPI 后端
申报资料解析与文案生成智能体
"""

# ============================================================================
# SECTION 1: Imports and Configuration
# ============================================================================
import os
import io
import json
import re
import uuid
import sqlite3
from datetime import datetime, date
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Optional, List

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel, Field
from openai import AsyncOpenAI

# Load environment variables
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

AI_API_BASE_URL = os.getenv("AI_API_BASE_URL", "http://localhost:8001/v1")
AI_API_KEY = os.getenv("AI_API_KEY", "sk-local")
AI_MODEL_NAME = os.getenv("AI_MODEL_NAME", "Qwen2.5-32B-Instruct")
USE_AI = os.getenv("USE_AI", "false").lower() == "true"
UPLOAD_DIR = BASE_DIR / os.getenv("UPLOAD_DIR", "uploads")
DOCS_DIR = BASE_DIR / os.getenv("DOCS_DIR", "generated_docs")
DATABASE_PATH = BASE_DIR / os.getenv("DATABASE_PATH", "data/assistant.db")

# Ensure directories exist
UPLOAD_DIR.mkdir(exist_ok=True)
DOCS_DIR.mkdir(exist_ok=True)
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

# OpenAI client for AI features
ai_client = AsyncOpenAI(base_url=AI_API_BASE_URL, api_key=AI_API_KEY)


# ============================================================================
# SECTION 2: Database Setup
# ============================================================================
def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_database():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS enterprises (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            industry TEXT DEFAULT '',
            registered_capital TEXT DEFAULT '',
            employees TEXT DEFAULT '',
            qualifications TEXT DEFAULT '{}',
            rd_investment TEXT DEFAULT '{}',
            ip_assets TEXT DEFAULT '[]',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS policies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            file_path TEXT NOT NULL,
            parsed_data TEXT DEFAULT '{}',
            confirmed INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS match_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            enterprise_id INTEGER NOT NULL,
            enterprise_name TEXT NOT NULL,
            policy_id INTEGER NOT NULL,
            policy_name TEXT NOT NULL,
            match_score INTEGER DEFAULT 0,
            comparison_items TEXT DEFAULT '[]',
            agent_suggestion TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            match_id INTEGER NOT NULL,
            content TEXT DEFAULT '',
            file_path TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (match_id) REFERENCES match_results(id)
        );

        CREATE TABLE IF NOT EXISTS reminder_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            remind_30d INTEGER DEFAULT 1,
            remind_7d INTEGER DEFAULT 1,
            remind_1d INTEGER DEFAULT 1,
            wechat_notify INTEGER DEFAULT 0
        );

        INSERT OR IGNORE INTO reminder_settings (id) VALUES (1);
    """)
    conn.commit()
    conn.close()


# ============================================================================
# SECTION 3: Pydantic Models
# ============================================================================

class IPAsset(BaseModel):
    name: str = ""
    type: str = ""


class Qualifications(BaseModel):
    high_tech: bool = False
    specialized: bool = False
    tech_sme: bool = False
    dual_soft: bool = False


class RDInvestment(BaseModel):
    year_2024: str = Field(default="", alias="2024")
    year_2025: str = Field(default="", alias="2025")
    year_2026: str = Field(default="", alias="2026")

    model_config = {"populate_by_name": True}


class EnterpriseCreate(BaseModel):
    name: str
    industry: str = ""
    registered_capital: str = ""
    employees: str = ""
    qualifications: dict = {}
    rd_investment: dict = {}
    ip_assets: list = []


class EnterpriseResponse(BaseModel):
    id: int
    name: str
    industry: str = ""
    registered_capital: str = ""
    employees: str = ""
    qualifications: dict = {}
    rd_investment: dict = {}
    ip_assets: list = []


class PolicyResponse(BaseModel):
    id: int
    filename: str = ""
    file_path: str = ""
    parsed_data: dict = {}
    confirmed: bool = False
    created_at: str = ""


class MatchRequest(BaseModel):
    enterprise_id: int
    policy_id: int


class ComparisonItem(BaseModel):
    condition: str
    current_status: str
    matched: bool
    gap: str = ""


class MatchResponse(BaseModel):
    id: int
    enterprise_id: int = 0
    enterprise_name: str = ""
    policy_id: int = 0
    policy_name: str = ""
    match_score: int = 0
    comparison_items: list = []
    agent_suggestion: str = ""


class DocumentGenerateRequest(BaseModel):
    match_id: int


class DocumentResponse(BaseModel):
    id: int
    match_id: int = 0
    content: str = ""


class ReminderSettings(BaseModel):
    remind_30d: bool = True
    remind_7d: bool = True
    remind_1d: bool = True
    wechat_notify: bool = False


# ============================================================================
# SECTION 4: Helper Functions
# ============================================================================

def row_to_dict(row) -> dict:
    if row is None:
        return {}
    d = dict(row)
    # Parse JSON fields
    for field in ("qualifications", "rd_investment", "ip_assets",
                  "parsed_data", "comparison_items"):
        if field in d and isinstance(d[field], str):
            try:
                d[field] = json.loads(d[field])
            except (json.JSONDecodeError, TypeError):
                pass
    # Convert boolean integer fields
    if "confirmed" in d and isinstance(d["confirmed"], int):
        d["confirmed"] = bool(d["confirmed"])
    for field in ("remind_30d", "remind_7d", "remind_1d", "wechat_notify"):
        if field in d and isinstance(d[field], int):
            d[field] = bool(d[field])
    return d


# ============================================================================
# SECTION 5: File Parsing
# ============================================================================

def extract_text_from_docx(file_path: str) -> str:
    from docx import Document
    doc = Document(file_path)
    return "\n".join(p.text for p in doc.paragraphs)


def extract_text_from_pdf(file_path: str) -> str:
    from pypdf import PdfReader
    reader = PdfReader(file_path)
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text_from_file(file_path: str, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".doc", ".docx"):
        return extract_text_from_docx(file_path)
    elif ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext in (".png", ".jpg", ".jpeg", ".bmp", ".tiff"):
        # For images, return a placeholder – the LLM can't process images
        # via text-only API. If vision API is available, implement encode + vision call.
        return f"[图片文件: {filename} — 请手动输入政策信息]"
    elif ext == ".txt":
        return Path(file_path).read_text(encoding="utf-8", errors="ignore")
    else:
        return f"[不支持的文件格式: {ext}]"


# ============================================================================
# SECTION 6: AI Service
# ============================================================================

async def call_llm(system_prompt: str, user_prompt: str) -> str:
    """Call the LLM and return the response text."""
    try:
        response = await ai_client.chat.completions.create(
            model=AI_MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=4096,
        )
        return response.choices[0].message.content or ""
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"AI服务调用失败: {e}"
        )


# ============================================================================
# Local fallback functions (used when USE_AI=false or AI call fails)
# ============================================================================

def _local_parse_policy(raw_text: str) -> dict:
    """Rule-based policy parsing when AI is unavailable."""
    text = raw_text[:8000]
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    # Try to find policy name (first line or line containing "通知"/"指南"/"办法")
    policy_name = ""
    for line in lines:
        if any(kw in line for kw in ["通知", "指南", "办法", "申报", "项目"]):
            policy_name = line[:100]
            break
    if not policy_name and lines:
        policy_name = lines[0][:100]

    # Try to find deadline
    deadline = ""
    date_patterns = [
        r"(\d{4}年\d{1,2}月\d{1,2}日)",
        r"(\d{4}-\d{2}-\d{2})",
        r"(\d{4}/\d{2}/\d{2})",
        r"截止.*?(\d{4}年\d{1,2}月\d{1,2}日)",
        r"截止.*?(\d{4}-\d{2}-\d{2})",
        r"截止.*?(\d{4}/\d{2}/\d{2})",
    ]
    for pat in date_patterns:
        m = re.search(pat, text)
        if m:
            date_str = m.group(1) if m.lastindex else m.group(0)
            if "年" in date_str:
                parts = re.findall(r"\d+", date_str)
                if len(parts) >= 3:
                    deadline = f"{parts[0]}-{parts[1].zfill(2)}-{parts[2].zfill(2)}"
            elif "-" in date_str:
                deadline = date_str
            elif "/" in date_str:
                deadline = date_str.replace("/", "-")
            break

    # Try to find conditions
    conditions = []
    for line in lines:
        if re.search(r"条件|要求|资格|标准", line):
            conditions.append(line[:200])
        elif re.match(r"^\d+[\.\、\)）]", line):
            conditions.append(line[:200])
        elif re.match(r"^[（\(]\d+[）\)]", line):
            conditions.append(line[:200])

    # Try to find support amount
    support_amount = ""
    for kw in ["万元", "补助", "奖励", "资金", "补贴", "支持", "资助"]:
        for line in lines:
            if kw in line:
                support_amount = line[:200]
                break
        if support_amount:
            break

    return {
        "policy_name": policy_name,
        "conditions": conditions if conditions else ["未自动识别出条件，请手动编辑"],
        "deadline": deadline,
        "support_amount": support_amount,
        "contact": "",
    }


def _local_match(enterprise: dict, policy: dict) -> dict:
    """Rule-based matching when AI is unavailable."""
    parsed = policy.get("parsed_data", {})
    conditions = parsed.get("conditions", [])
    if isinstance(conditions, str):
        conditions = [c.strip() for c in conditions.split("\n") if c.strip()]

    ent_text = json.dumps(enterprise, ensure_ascii=False).lower()

    comparison_items = []
    matched_count = 0

    for cond in conditions:
        cond_lower = cond.lower()
        # Simple keyword matching
        kw_map = {
            "高新技术": "high_tech",
            "专精特新": "specialized",
            "科技型": "tech_sme",
            "软著|软件著作权|双软": "dual_soft",
            "专利|知识产权": "ip_assets",
            "研发|R&D": "rd_investment",
            "注册|资本": "registered_capital",
            "营收|收入": "registered_capital",
            "员工|人数|人员": "employees",
        }

        matched = False
        current_status = "未提供相关信息"
        gap = ""

        for kw, field in kw_map.items():
            if any(k in cond_lower for k in kw.split("|")):
                if field == "high_tech" and enterprise.get("qualifications", {}).get("high_tech"):
                    matched = True
                    current_status = "高新技术企业"
                elif field == "specialized" and enterprise.get("qualifications", {}).get("specialized"):
                    matched = True
                    current_status = "专精特新企业"
                elif field == "tech_sme" and enterprise.get("qualifications", {}).get("tech_sme"):
                    matched = True
                    current_status = "科技型中小企业"
                elif field == "dual_soft" and enterprise.get("qualifications", {}).get("dual_soft"):
                    matched = True
                    current_status = "双软认证企业"
                elif field == "ip_assets":
                    ips = enterprise.get("ip_assets", [])
                    if ips:
                        matched = True
                        current_status = f"拥有{len(ips)}项知识产权"
                    else:
                        gap = "缺少知识产权"
                elif field == "rd_investment":
                    rd = enterprise.get("rd_investment", {})
                    if rd and any(v and str(v) != "0" for v in rd.values()):
                        matched = True
                        current_status = f"有研发投入记录"
                    else:
                        gap = "无研发投入记录"
                elif field == "registered_capital":
                    cap = enterprise.get("registered_capital", "")
                    if cap:
                        matched = True
                        current_status = f"{cap}万元"
                    else:
                        gap = "未填写注册资本"
                elif field == "employees":
                    emp = enterprise.get("employees", "")
                    if emp:
                        matched = True
                        current_status = f"{emp}人"
                    else:
                        gap = "未填写员工人数"
                break

        if not matched and not current_status:
            current_status = "待确认"

        comparison_items.append({
            "condition": cond,
            "current_status": current_status,
            "matched": matched,
            "gap": gap if not matched else "",
        })
        if matched:
            matched_count += 1

    total = len(conditions) if conditions else 1
    match_score = int((matched_count / total) * 100)
    if match_score == 100:
        match_score = 95  # Never perfect with simple rules

    agent_suggestion = f"本地规则匹配结果：{matched_count}/{total} 项条件满足（匹配度{match_score}%）。"
    if matched_count == total:
        agent_suggestion += "企业基本符合申报条件，建议准备相关材料进行申报。"
    elif matched_count > total / 2:
        agent_suggestion += "企业部分达标，建议针对未满足条件进行改进后再申报。"
    else:
        agent_suggestion += "企业目前未满足多数条件，建议对照条件逐一改善后重新评估。"

    return {
        "comparison_items": comparison_items,
        "match_score": match_score,
        "agent_suggestion": agent_suggestion,
    }


def _local_generate_document(match_result: dict) -> str:
    """Generate document content without AI."""
    ent_name = match_result.get("enterprise_name", "企业")
    pol_name = match_result.get("policy_name", "申报政策")
    score = match_result.get("match_score", 0)
    suggestion = match_result.get("agent_suggestion", "")

    lines = [
        f"# 申报文档 — {ent_name}",
        f"",
        f"## 一、申报概况",
        f"- 申报企业：{ent_name}",
        f"- 申报政策：{pol_name}",
        f"- 综合匹配度：{score}%",
        f"",
        f"## 二、申报准备清单",
        f"- 营业执照副本（加盖公章）",
        f"- 企业法人身份证复印件",
        f"- 近三年财务审计报告",
        f"- 知识产权证书复印件",
        f"- 研发费用专项审计报告",
        f"- 企业资质证书（高新技术企业证书等）",
        f"- 申报书（按政策要求格式填写）",
        f"",
        f"## 三、材料要求说明",
        f"1. 所有复印件需加盖企业公章",
        f"2. 财务报告需经有资质的会计师事务所审计",
        f"3. 知识产权证书需在有效期内",
        f"4. 申报书需按政策要求格式装订成册",
        f"",
        f"## 四、申报步骤",
        f"1. 准备上述所有材料",
        f"2. 登录主管部门申报系统在线填报",
        f"3. 提交电子版材料进行初审",
        f"4. 初审通过后，提交纸质版材料",
        f"5. 等待专家组评审",
        f"6. 评审通过后公示",
        f"",
        f"## 五、关键提醒",
        f"- 注意申报截止日期，建议提前1-2周完成材料准备",
        f"- 确保所有材料信息一致，避免因信息不符被退回",
        f"- 如有疑问，及时联系主管部门咨询",
        f"",
        f"---",
        f"*本文件由智能申报助手自动生成，仅供申报参考*",
    ]
    return "\n".join(lines)


def _extract_json(text: str) -> dict:
    """Try to extract a JSON object from LLM output that may contain markdown fences."""
    text = text.strip()
    if "```json" in text:
        text = text.split("```json", 1)[1].split("```", 1)[0]
    elif "```" in text:
        text = text.split("```", 1)[1].split("```", 1)[0]
    return json.loads(text)


async def parse_policy_with_ai(raw_text: str) -> dict:
    """Parse a policy document and extract structured fields."""
    if not USE_AI:
        return _local_parse_policy(raw_text)

    system = """你是一个专业的政府项目申报政策解析助手。请仔细阅读政策文件内容，提取关键的结构化信息。
严格按照JSON格式输出，不要包含其他文字。
如果某些字段在文件中找不到，请用空字符串或空列表代替，不要编造。
所有内容使用中文输出。"""

    user = """请解析以下政策文件内容，输出JSON：

##DOCUMENT_TEXT##

输出格式：
{
    "policy_name": "政策名称",
    "conditions": ["条件1", "条件2", ...],
    "deadline": "截止日期(YYYY-MM-DD格式)",
    "support_amount": "支持力度描述",
    "contact": "联系信息"
}

注意事项：
1. conditions 列表中的每个条件应是一个完整的可读句子
2. deadline 统一为 YYYY-MM-DD 格式，如找不到则填 ""
3. 不要在条件中包含编号（如"1."、"（1）"等前缀）"""

    try:
        resp = await call_llm(system, user.replace("##DOCUMENT_TEXT##", raw_text[:8000]))
        return _extract_json(resp)
    except Exception:
        return _local_parse_policy(raw_text)


async def match_enterprise_with_policy(enterprise: dict, policy: dict) -> dict:
    """Run AI matching between an enterprise profile and policy conditions."""
    if not USE_AI:
        return _local_match(enterprise, policy)

    quals = enterprise.get("qualifications", {})
    rd = enterprise.get("rd_investment", {})
    ips = enterprise.get("ip_assets", [])

    qual_texts = []
    if quals.get("high_tech"):
        qual_texts.append("高新技术企业")
    if quals.get("specialized"):
        qual_texts.append("专精特新企业")
    if quals.get("tech_sme"):
        qual_texts.append("科技型中小企业")
    if quals.get("dual_soft"):
        qual_texts.append("双软认证")

    ip_texts = [f"{ip.get('name', '?')}({ip.get('type', '?')})" for ip in ips]

    enterprise_profile = f"""企业名称：{enterprise.get('name', '')}
所属行业：{enterprise.get('industry', '')}
注册资本：{enterprise.get('registered_capital', '')}万元
员工人数：{enterprise.get('employees', '')}人
资质：{', '.join(qual_texts) if qual_texts else '无'}
研发投入：
  - 2024年：{get_rd(rd, '2024')}万元
  - 2025年：{get_rd(rd, '2025')}万元
  - 2026年：{get_rd(rd, '2026')}万元
知识产权：{', '.join(ip_texts) if ip_texts else '无'}
"""

    parsed = policy.get("parsed_data", {})
    policy_name = parsed.get("policy_name", "")
    conditions = parsed.get("conditions", [])
    if isinstance(conditions, str):
        conditions = [c.strip() for c in conditions.split("\n") if c.strip()]

    system = """你是一个专业的政府项目申报智能匹配专家。请根据企业信息和政策条件逐项匹配分析。
严格按照JSON格式输出，不要包含其他文字。所有内容使用中文输出。"""

    user = f"""企业信息：
{enterprise_profile}

政策名称：{policy_name}
政策申报条件：
{chr(10).join(f'- {c}' for c in conditions)}

请逐条分析企业是否满足每条申报条件，输出JSON：

{{
    "comparison_items": [
        {{
            "condition": "条件原文",
            "current_status": "企业实际状态",
            "matched": true/false,
            "gap": "差距描述，满足则为空"
        }}
    ],
    "match_score": 85,
    "agent_suggestion": "综合建议（已达标项、未达标项、改进建议、预计成功率）"
}}"""

    try:
        resp = await call_llm(system, user)
        return _extract_json(resp)
    except Exception:
        return _local_match(enterprise, policy)


async def generate_document_content(match_result: dict) -> str:
    """Generate application document content from match results."""
    if not USE_AI:
        return _local_generate_document(match_result)

    system = """你是一个专业的政府项目申报文档撰写专家。请根据匹配分析结果，生成完整的申报文档清单和内容建议。所有内容使用中文，格式为Markdown。"""

    comparison_summary_lines = []
    for item in match_result.get("comparison_items", []):
        icon = "✅" if item.get("matched") else "❌"
        gap = f" — 差距：{item['gap']}" if item.get("gap") else ""
        comparison_summary_lines.append(
            f"{icon} {item.get('condition', '?')} — 企业现状：{item.get('current_status', '?')}{gap}"
        )

    user = f"""匹配结果：
企业：{match_result.get('enterprise_name', '')}
政策：{match_result.get('policy_name', '')}
综合匹配度：{match_result.get('match_score', 0)}%

逐项分析：
{chr(10).join(comparison_summary_lines)}

专家建议：
{match_result.get('agent_suggestion', '')}

请生成以下内容：
1. **申报准备清单**：列出企业需要准备的所有材料
2. **材料要求说明**：每项材料的具体要求
3. **申报步骤**：从准备到提交的完整流程
4. **关键提醒**：截止日期、注意事项、常见问题"""

    try:
        return await call_llm(system, user)
    except Exception:
        return _local_generate_document(match_result)


def get_rd(rd: dict, year: str) -> str:
    val = rd.get(year, "")
    if isinstance(val, (int, float)):
        return str(val)
    return str(val) if val else "—"


# ============================================================================
# SECTION 7: DOCX Generation
# ============================================================================

def generate_docx_file(markdown_text: str, output_path: str) -> str:
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    style = doc.styles['Normal']
    style.font.name = 'SimSun'
    style.font.size = Pt(12)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.5

    lines = markdown_text.split('\n')
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith('# '):
            h = doc.add_heading(line[2:], level=1)
        elif line.startswith('## '):
            h = doc.add_heading(line[3:], level=2)
        elif line.startswith('### '):
            h = doc.add_heading(line[4:], level=3)
        elif line.startswith('- '):
            doc.add_paragraph(line[2:], style='List Bullet')
        elif line.startswith('**') and '**' in line[2:]:
            # Bold marker: handle separately or just add as paragraph
            p = doc.add_paragraph()
            p.add_run(line.replace('**', '')).bold = True
        else:
            doc.add_paragraph(line)

    doc.save(output_path)
    return output_path


# ============================================================================
# SECTION 8: FastAPI App & Routes
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database()
    yield

app = FastAPI(
    title="智能申报助手 API",
    description="申报资料解析与文案生成智能体 — 后端服务",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Health ---
@app.get("/health")
def health():
    return {"status": "ok"}


# --- Dashboard ---
@app.get("/api/v1/dashboard")
def dashboard():
    conn = get_db()
    try:
        policy_count = conn.execute("SELECT COUNT(*) FROM policies").fetchone()[0]
        match_count = conn.execute("SELECT COUNT(*) FROM match_results").fetchone()[0]
        doc_count = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]

        recent = conn.execute(
            "SELECT enterprise_name, policy_name, match_score as score, created_at "
            "FROM match_results ORDER BY created_at DESC LIMIT 5"
        ).fetchall()

        now = date.today()
        deadline_rows = conn.execute(
            "SELECT parsed_data FROM policies WHERE confirmed = 1"
        ).fetchall()

        upcoming = []
        for r in deadline_rows:
            try:
                parsed = json.loads(r["parsed_data"])
                dl_str = parsed.get("deadline", "")
                if dl_str:
                    dl = datetime.strptime(dl_str, "%Y-%m-%d").date()
                    days = (dl - now).days
                    if days >= 0:
                        upcoming.append({
                            "policy_name": parsed.get("policy_name", ""),
                            "days_left": days,
                        })
            except (ValueError, TypeError, json.JSONDecodeError):
                pass
        upcoming.sort(key=lambda x: x["days_left"])

        return {
            "policy_count": policy_count,
            "match_count": match_count,
            "document_count": doc_count,
            "upcoming_deadlines": len(upcoming),
            "recent_matches": [dict(r) for r in recent],
            "deadlines": upcoming[:5],
        }
    finally:
        conn.close()


# --- Enterprises CRUD ---
@app.post("/api/v1/enterprises")
def create_enterprise(data: EnterpriseCreate):
    conn = get_db()
    try:
        cur = conn.execute(
            """INSERT INTO enterprises (name, industry, registered_capital, employees,
               qualifications, rd_investment, ip_assets)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                data.name,
                data.industry,
                data.registered_capital,
                data.employees,
                json.dumps(data.qualifications, ensure_ascii=False),
                json.dumps(data.rd_investment, ensure_ascii=False),
                json.dumps(data.ip_assets, ensure_ascii=False),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM enterprises WHERE id = ?", (cur.lastrowid,)).fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


@app.get("/api/v1/enterprises")
def list_enterprises():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM enterprises ORDER BY created_at DESC").fetchall()
        return [row_to_dict(r) for r in rows]
    finally:
        conn.close()


@app.get("/api/v1/enterprises/{eid}")
def get_enterprise(eid: int):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM enterprises WHERE id = ?", (eid,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="企业不存在")
        return row_to_dict(row)
    finally:
        conn.close()


@app.put("/api/v1/enterprises/{eid}")
def update_enterprise(eid: int, data: EnterpriseCreate):
    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM enterprises WHERE id = ?", (eid,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="企业不存在")
        conn.execute(
            """UPDATE enterprises SET name=?, industry=?, registered_capital=?,
               employees=?, qualifications=?, rd_investment=?, ip_assets=?,
               updated_at=datetime('now','localtime')
               WHERE id=?""",
            (
                data.name,
                data.industry,
                data.registered_capital,
                data.employees,
                json.dumps(data.qualifications, ensure_ascii=False),
                json.dumps(data.rd_investment, ensure_ascii=False),
                json.dumps(data.ip_assets, ensure_ascii=False),
                eid,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM enterprises WHERE id = ?", (eid,)).fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


@app.delete("/api/v1/enterprises/{eid}")
def delete_enterprise(eid: int):
    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM enterprises WHERE id = ?", (eid,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="企业不存在")
        conn.execute("DELETE FROM enterprises WHERE id = ?", (eid,))
        conn.commit()
        return {"deleted": True}
    finally:
        conn.close()


# --- Policies ---
@app.post("/api/v1/policies/upload")
async def upload_policy(file: UploadFile = File(...)):
    # Save uploaded file
    ext = Path(file.filename).suffix if file.filename else ".tmp"
    unique_name = f"{uuid.uuid4().hex}{ext}"
    save_path = UPLOAD_DIR / unique_name

    content = await file.read()
    with open(save_path, "wb") as f:
        f.write(content)

    # Extract text
    raw_text = extract_text_from_file(str(save_path), file.filename or unique_name)

    # AI parse
    try:
        parsed = await parse_policy_with_ai(raw_text)
    except HTTPException:
        parsed = {
            "policy_name": "",
            "conditions": [],
            "deadline": "",
            "support_amount": "",
            "contact": "",
        }

    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO policies (filename, file_path, parsed_data) VALUES (?, ?, ?)",
            (file.filename, str(save_path), json.dumps(parsed, ensure_ascii=False)),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM policies WHERE id = ?", (cur.lastrowid,)).fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


@app.get("/api/v1/policies")
def list_policies():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM policies ORDER BY created_at DESC").fetchall()
        return [row_to_dict(r) for r in rows]
    finally:
        conn.close()


@app.get("/api/v1/policies/{pid}")
def get_policy(pid: int):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM policies WHERE id = ?", (pid,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="政策不存在")
        return row_to_dict(row)
    finally:
        conn.close()


@app.put("/api/v1/policies/{pid}/confirm")
def confirm_policy(pid: int, data: dict = {}):
    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM policies WHERE id = ?", (pid,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="政策不存在")
        # If updated parsed_data is provided, save it
        if data.get("parsed_data"):
            conn.execute(
                "UPDATE policies SET confirmed = 1, parsed_data = ? WHERE id = ?",
                (json.dumps(data["parsed_data"], ensure_ascii=False), pid),
            )
        else:
            conn.execute("UPDATE policies SET confirmed = 1 WHERE id = ?", (pid,))
        conn.commit()
        row = conn.execute("SELECT * FROM policies WHERE id = ?", (pid,)).fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


@app.delete("/api/v1/policies/{pid}")
def delete_policy(pid: int):
    conn = get_db()
    try:
        existing = conn.execute("SELECT id, file_path FROM policies WHERE id = ?", (pid,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="政策不存在")
        # Delete uploaded file
        path = existing["file_path"]
        if path and Path(path).exists():
            Path(path).unlink()
        conn.execute("DELETE FROM policies WHERE id = ?", (pid,))
        conn.commit()
        return {"deleted": True}
    finally:
        conn.close()


# --- Matching ---
@app.post("/api/v1/match")
async def start_match(req: MatchRequest):
    conn = get_db()
    try:
        ent = conn.execute("SELECT * FROM enterprises WHERE id = ?", (req.enterprise_id,)).fetchone()
        if not ent:
            raise HTTPException(status_code=404, detail="企业不存在")

        pol = conn.execute("SELECT * FROM policies WHERE id = ?", (req.policy_id,)).fetchone()
        if not pol:
            raise HTTPException(status_code=404, detail="政策不存在")

        ent_dict = row_to_dict(ent)
        pol_dict = row_to_dict(pol)

        # AI matching
        result = await match_enterprise_with_policy(ent_dict, pol_dict)
        match_score = result.get("match_score", 0)
        comparison_items = result.get("comparison_items", [])
        agent_suggestion = result.get("agent_suggestion", "")

        policy_name = pol_dict.get("parsed_data", {}).get("policy_name", "")

        cur = conn.execute(
            """INSERT INTO match_results
               (enterprise_id, enterprise_name, policy_id, policy_name,
                match_score, comparison_items, agent_suggestion)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                req.enterprise_id,
                ent_dict["name"],
                req.policy_id,
                policy_name,
                match_score,
                json.dumps(comparison_items, ensure_ascii=False),
                agent_suggestion,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM match_results WHERE id = ?", (cur.lastrowid,)).fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


@app.get("/api/v1/match/history")
def match_history():
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, enterprise_name, policy_name, match_score, created_at "
            "FROM match_results ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.get("/api/v1/match/{match_id}")
def get_match(match_id: int):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM match_results WHERE id = ?", (match_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="匹配记录不存在")
        return row_to_dict(row)
    finally:
        conn.close()


# --- Documents ---
@app.post("/api/v1/documents/generate")
async def generate_document(req: DocumentGenerateRequest):
    conn = get_db()
    try:
        match = conn.execute(
            "SELECT * FROM match_results WHERE id = ?", (req.match_id,)
        ).fetchone()
        if not match:
            raise HTTPException(status_code=404, detail="匹配记录不存在")

        match_dict = row_to_dict(match)

        # AI generate content
        content = await generate_document_content(match_dict)

        # Generate DOCX file
        doc_filename = f"{uuid.uuid4().hex}.docx"
        doc_path = DOCS_DIR / doc_filename
        generate_docx_file(content, str(doc_path))

        cur = conn.execute(
            "INSERT INTO documents (match_id, content, file_path) VALUES (?, ?, ?)",
            (req.match_id, content, str(doc_path)),
        )
        conn.commit()
        row = conn.execute("SELECT id, match_id, content FROM documents WHERE id = ?",
                          (cur.lastrowid,)).fetchone()
        result = dict(row)
        result["id"] = cur.lastrowid
        return result
    finally:
        conn.close()


@app.get("/api/v1/documents/{doc_id}/download")
def download_document(doc_id: int):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="文档不存在")
        file_path = row["file_path"]
        if not file_path or not Path(file_path).exists():
            raise HTTPException(status_code=404, detail="文档文件不存在")

        return FileResponse(
            path=file_path,
            filename=f"申报文档_{doc_id}.docx",
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    finally:
        conn.close()


# --- Timeline ---
@app.get("/api/v1/timeline")
def timeline():
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT parsed_data FROM policies WHERE confirmed = 1"
        ).fetchall()
        now = date.today()
        result = []
        for r in rows:
            try:
                parsed = json.loads(r["parsed_data"])
                dl_str = parsed.get("deadline", "")
                days = 999
                if dl_str:
                    dl = datetime.strptime(dl_str, "%Y-%m-%d").date()
                    days = (dl - now).days
                result.append({
                    "policy_name": parsed.get("policy_name", ""),
                    "deadline": dl_str,
                    "days_left": days,
                })
            except (ValueError, TypeError, json.JSONDecodeError):
                pass
        result.sort(key=lambda x: x["days_left"])
        return result
    finally:
        conn.close()


# --- Settings ---
@app.put("/api/v1/settings/reminders")
def update_reminders(data: ReminderSettings):
    conn = get_db()
    try:
        conn.execute(
            """UPDATE reminder_settings
               SET remind_30d=?, remind_7d=?, remind_1d=?, wechat_notify=?
               WHERE id=1""",
            (
                int(data.remind_30d),
                int(data.remind_7d),
                int(data.remind_1d),
                int(data.wechat_notify),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM reminder_settings WHERE id=1").fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


@app.get("/api/v1/settings/reminders")
def get_reminders():
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM reminder_settings WHERE id=1").fetchone()
        return row_to_dict(row)
    finally:
        conn.close()


# ============================================================================
# SECTION 9: Entry Point
# ============================================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
