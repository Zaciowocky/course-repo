#!/usr/bin/env python3
"""教师端 Web 服务：把五阶段开新课流水线包成浏览器里的按钮。

阶段：分批提取 → 知识点审核（红线 1）→ 签发入库 → 大纲审核（红线 2）→ 生成材料。
只做"遥控器"——所有课程逻辑仍在 tools/*.py，本服务负责：上传教材、展示覆盖表与
审阅材料、把教师的签发翻译成脚本调用、回显进度。真实模型调用一律先跑 dry-run
给出批次与 token 估算，教师确认后才执行。

运行（依赖 fastapi + uvicorn）：
  python teacher-ui/server.py            # 默认 http://127.0.0.1:8788

模型配置：脚本仍读 COURSE_GEN_* 环境变量。可在 teacher-ui/.env（不进 git）
里配置；缺省时自动尝试 ~/.codex/auth.json 里的 OPENAI_API_KEY。
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import yaml
from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parent.parent
_TOOLS = REPO_ROOT / "tools"
if str(_TOOLS) not in sys.path:
    sys.path.insert(0, str(_TOOLS))
from hub_client import Hub, HubError  # noqa: E402

UI_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = UI_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

# 课程中枢连接（教师端只是代理，不存学生原始数据）
HUB_URL = os.environ.get("COURSE_MCP_URL", "http://127.0.0.1:8000")
HUB_USER = os.environ.get("COURSE_MCP_ADMIN_USER", "teacher")
HUB_PASSWORD = os.environ.get("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345")
HUB_COURSE_ID = os.environ.get("COURSE_MCP_COURSE_ID", "RAG")
_HUB: Hub | None = None
_HUB_LOCK = threading.Lock()

TEACHER_API_BASE = os.environ.get("TEACHER_API_BASE", "http://127.0.0.1:8790").rstrip("/")
TEACHER_API_TOKEN = os.environ.get("TEACHER_API_TOKEN", "")


def teacher_api(path: str, method: str = "GET", body: dict | None = None):
    """调用教师副驾 API；审批执行走这里，不经过大模型。"""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if TEACHER_API_TOKEN:
        headers["Authorization"] = f"Bearer {TEACHER_API_TOKEN}"
    req = urllib.request.Request(f"{TEACHER_API_BASE}{path}", data=data, method=method,
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise HTTPException(exc.code, detail)


def get_hub() -> Hub:
    """中枢客户端单例；token 缓存在实例里，服务重启后自动重登。"""
    global _HUB
    with _HUB_LOCK:
        if _HUB is None or _HUB.base_url != HUB_URL.rstrip("/"):
            _HUB = Hub(HUB_URL, HUB_USER, HUB_PASSWORD)
        return _HUB


def hub_fail(exc: HubError):
    raise HTTPException(502 if exc.status == 0 else exc.status, exc.detail)


app = FastAPI(title="课程流水线教师端")

# ---------------------------------------------------------------- 登录
UI_PASSWORD = os.environ.get("TEACHER_UI_PASSWORD", "")
SESSION_SECRET = os.environ.get("TEACHER_UI_SESSION_SECRET") or secrets.token_hex(32)
TLS_CERT = os.environ.get("TEACHER_UI_TLS_CERT", "")
TLS_KEY = os.environ.get("TEACHER_UI_TLS_KEY", "")
PUBLIC_PATHS = {"/login", "/favicon.ico", "/healthz"}
SESSION_COOKIE = "teacher_session"


def _session_token() -> str:
    exp = int(time.time()) + 8 * 3600
    sig = hmac.new(SESSION_SECRET.encode(), str(exp).encode(), hashlib.sha256).hexdigest()
    return f"{exp}.{sig}"


def _session_ok(value: str | None) -> bool:
    if not value or "." not in value:
        return False
    exp_s, sig = value.split(".", 1)
    if not exp_s.isdigit() or int(exp_s) < time.time():
        return False
    expected = hmac.new(SESSION_SECRET.encode(), exp_s.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)


LOGIN_HTML = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>教师端登录</title>
<style>
body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f7f3ea;color:#1d2340;
font-family:"Noto Sans SC","Microsoft YaHei",system-ui,sans-serif}
.card{width:min(92vw,360px);background:#fff;border:1px solid #e6dfd3;border-radius:18px;padding:28px;
box-shadow:0 18px 50px rgba(29,35,64,.08)}
h1{font-size:22px;margin:0 0 6px}p{color:#6b6f82;font-size:13px;margin:0 0 18px}
input{width:100%;box-sizing:border-box;padding:12px 14px;border:1px solid #d9d2c5;border-radius:10px;
font-size:15px;margin-bottom:12px}button{width:100%;padding:12px;border:0;border-radius:10px;
background:#5b4bdb;color:#fff;font-size:15px;font-weight:600;cursor:pointer}
.err{color:#b42318;font-size:13px;margin:0 0 10px}
</style></head><body><form class="card" method="post" action="/login">
<h1>教师端</h1><p>局域网访问需要先登录</p><!--ERR-->
<input type="password" name="password" placeholder="教师访问密码" autofocus required>
<button type="submit">进入</button></form></body></html>"""


@app.get("/healthz")
def healthz():
    return {"ok": True, "auth": bool(UI_PASSWORD), "tls": bool(TLS_CERT)}


@app.get("/login")
def login_page():
    return HTMLResponse(LOGIN_HTML)


@app.post("/login")
def login(password: str = Form(...)):
    if UI_PASSWORD and not hmac.compare_digest(password, UI_PASSWORD):
        return HTMLResponse(LOGIN_HTML.replace("<!--ERR-->", "<p class='err'>密码不对</p>"),
                            status_code=401)
    resp = RedirectResponse("/", status_code=303)
    resp.set_cookie(SESSION_COOKIE, _session_token(), httponly=True, samesite="lax",
                    max_age=8 * 3600, secure=bool(TLS_CERT))
    return resp


@app.get("/logout")
def logout():
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie(SESSION_COOKIE)
    return resp


@app.middleware("http")
async def auth_guard(request: Request, call_next):
    if not UI_PASSWORD or request.url.path in PUBLIC_PATHS:
        return await call_next(request)
    if _session_ok(request.cookies.get(SESSION_COOKIE)):
        return await call_next(request)
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "请先登录教师端"}, status_code=401)
    return RedirectResponse("/login", status_code=303)

TASK_ID_RE = re.compile(r"任务号\s*(TASK-\d{4}-\d{3})")
TOKENS_RE = re.compile(r"估算(?:总消耗)?\s*~?\s*([\d,]+)\s*tokens")

# ---------------------------------------------------------------- 工具

TASKS_FILE = UI_DIR / "tasks.json"
TASKS: dict[str, dict] = {}
TASKS_LOCK = threading.Lock()


def save_tasks() -> None:
    """任务状态落盘（原子写）；锁避免并发任务争用同一个临时文件。"""
    with TASKS_LOCK:
        tmp = TASKS_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(TASKS, ensure_ascii=False), encoding="utf-8")
        tmp.replace(TASKS_FILE)


def load_tasks() -> None:
    if not TASKS_FILE.exists():
        return
    try:
        TASKS.update(json.loads(TASKS_FILE.read_text(encoding="utf-8")))
    except json.JSONDecodeError:
        return
    # 上次服务退出时还在跑的任务：子进程已随服务终止，如实标注
    for t in TASKS.values():
        if t["status"] == "running":
            t["status"] = "interrupted"
            t["log"] += "\n[服务重启，此任务被中断；已生成的产物以仓库文件为准，可重新发起]\n"
    save_tasks()


load_tasks()


def load_env() -> dict:
    """子进程环境：os.environ + teacher-ui/.env + ~/.codex/auth.json 兜底。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    dotenv = UI_DIR / ".env"
    if dotenv.exists():
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env.setdefault(k.strip(), v.strip())
    if "COURSE_GEN_API_KEY" not in env:
        auth = Path.home() / ".codex" / "auth.json"
        if auth.exists():
            try:
                key = json.loads(auth.read_text(encoding="utf-8")).get("OPENAI_API_KEY")
                if key:
                    env["COURSE_GEN_API_KEY"] = key
            except json.JSONDecodeError:
                pass
    return env


def run_bg(label: str, argv: list[str]) -> str:
    """后台跑流水线脚本，输出实时累积并持久化，前端轮询。"""
    tid = uuid.uuid4().hex[:8]
    TASKS[tid] = {"label": label, "status": "running",
                  "log": f"$ {' '.join(argv)}\n", "started": time.time()}
    save_tasks()

    def worker():
        proc = subprocess.Popen(
            [sys.executable, *argv], cwd=REPO_ROOT, env=load_env(),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace")
        n = 0
        for line in proc.stdout:
            TASKS[tid]["log"] += line
            n += 1
            if n % 5 == 0:  # 每 5 行落一次盘，兼顾实时性与 IO
                save_tasks()
        TASKS[tid]["status"] = "done" if proc.wait() == 0 else "failed"
        save_tasks()

    threading.Thread(target=worker, daemon=True).start()
    return tid


def run_sync(argv: list[str]) -> tuple[int, str]:
    """只跑不花钱的 dry-run / 自检，同步返回输出。"""
    proc = subprocess.run(
        [sys.executable, *argv], cwd=REPO_ROOT, env=load_env(),
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def safe_path(rel: str) -> Path:
    """防目录穿越：只允许访问仓库内的路径。"""
    p = (REPO_ROOT / rel).resolve()
    if not p.is_relative_to(REPO_ROOT):
        raise HTTPException(400, "路径越界")
    return p


def candidate_dir(task: str) -> Path:
    d = safe_path(f"candidates/{task}")
    if not d.exists() or not d.is_dir():
        raise HTTPException(404, f"候选任务 {task} 不存在")
    return d


def course_root_of(slug: str) -> Path:
    if slug == "main":
        return REPO_ROOT
    return safe_path(f"courses/{slug}")


def tool(name: str) -> str:
    return str(REPO_ROOT / "tools" / name)


# ---------------------------------------------------------------- 课程总览

@app.get("/api/courses")
def list_courses():
    out = []
    roots = [("main", REPO_ROOT)]
    courses_dir = REPO_ROOT / "courses"
    if courses_dir.exists():
        roots += [(d.name, d) for d in sorted(courses_dir.iterdir()) if (d / "course").exists()]
    for slug, root in roots:
        kp_file = root / "course" / "knowledge" / "knowledge_points.yaml"
        sy_file = root / "course" / "syllabus.yaml"
        mf_file = root / "materials" / "manifest.yaml"
        if not kp_file.exists():
            continue
        kps = (yaml.safe_load(kp_file.read_text(encoding="utf-8")) or {}).get("knowledge_points", [])
        sy = (yaml.safe_load(sy_file.read_text(encoding="utf-8")) or {}) if sy_file.exists() else {}
        sessions = sy.get("sessions", []) or []
        pages = (yaml.safe_load(mf_file.read_text(encoding="utf-8")) or {}).get("pages", []) if mf_file.exists() else []
        course_meta = sy.get("course", {})
        name = course_meta.get("title", slug) if isinstance(course_meta, dict) else str(course_meta or slug)
        version = course_meta.get("version", "0.1.0") if isinstance(course_meta, dict) else "0.1.0"
        course_ident = course_meta.get("id", slug) if isinstance(course_meta, dict) else slug
        out.append({
            "slug": slug, "name": name, "version": version, "id": course_ident,
            "kps": len(kps),
            "unassigned": sum(1 for kp in kps if not kp.get("session")),
            "sessions": [s.get("id") for s in sessions],
            "session_info": [{"id": s.get("id"), "title": s.get("title", ""),
                              "kps": s.get("knowledge_points") or []} for s in sessions],
            "pages": [{"id": p["id"], "kp": p.get("kp"), "file": p["file"],
                       "root": slug} for p in pages],
            "assignments": [
                {"id": f"{f.stem.split('-')[0].upper()}-{f.parent.name}-{f.stem.split('-')[1]}",
                 "file": str(f.relative_to(root)).replace("\\", "/")}
                for f in sorted((root / "materials").glob("S*/[he][wx]-*.html"))
            ] if (root / "materials").exists() else []})
    return out


@app.get("/api/knowledge")
def knowledge(root: str):
    """知识点总库视图：已排课的按课节分组，未选知识点单独列出。"""
    r = course_root_of(root)
    kp_file = r / "course" / "knowledge" / "knowledge_points.yaml"
    if not kp_file.exists():
        raise HTTPException(404, "知识点库不存在")
    kps = (yaml.safe_load(kp_file.read_text(encoding="utf-8")) or {}).get("knowledge_points", [])
    sy_file = r / "course" / "syllabus.yaml"
    sy = (yaml.safe_load(sy_file.read_text(encoding="utf-8")) or {}) if sy_file.exists() else {}
    sessions = sy.get("sessions", []) or []
    brief = {kp["id"]: {"id": kp["id"], "title": kp.get("title", ""),
                        "difficulty": kp.get("difficulty", ""),
                        "session": kp.get("session"), "core": kp.get("core")}
             for kp in kps}
    grouped = []
    assigned = set()
    for session in sessions:
        members = [brief[kid] for kid in session.get("knowledge_points") or [] if kid in brief]
        assigned.update(m["id"] for m in members)
        grouped.append({"id": session.get("id"), "title": session.get("title", ""),
                        "knowledge_points": members})
    unassigned = [brief[kp["id"]] for kp in kps if kp["id"] not in assigned]
    return {"course": sy.get("course", {}), "sessions": grouped,
            "unassigned": unassigned, "total": len(kps)}


# ---------------------------------------------------------------- 班级与中枢

def _hub_course(course_id: str = "") -> str:
    return course_id or HUB_COURSE_ID


@app.get("/api/approvals")
def list_approvals():
    """待确认单；教师点按钮直接执行，不经过大模型。"""
    return teacher_api("/tools/pending_approvals")


@app.post("/api/approvals/{approval_id}/confirm")
def confirm_approval(approval_id: str):
    data = teacher_api("/tools/pending_approvals")
    item = next((a for a in data.get("approvals", [])
                 if a.get("approval_id") == approval_id), None)
    if not item:
        raise HTTPException(404, "确认单不存在或已过期")
    endpoint = ("send_issue_reply" if item.get("action") == "send_issue_reply"
                else "publish_course" if item.get("action") == "publish_course"
                else "revise_page")
    return teacher_api(f"/tools/{endpoint}", "POST", {"approval_id": approval_id})


@app.get("/api/hub/status")
def hub_status():
    """中枢连线状态：不可达时教师端其他页签照常工作，只是班级页显示离线。"""
    hub = get_hub()
    reachable = hub.health()
    error, latest_tag, authenticated = "", "", False
    if reachable:
        try:
            versions = (hub.versions(HUB_COURSE_ID).get("versions") or [])
            latest_tag = versions[-1].get("tag", "") if versions else ""
            authenticated = True
        except HubError as exc:
            error = exc.detail
    return {"url": HUB_URL, "course_id": HUB_COURSE_ID, "reachable": reachable,
            "authenticated": authenticated, "latest_tag": latest_tag, "error": error}


@app.get("/api/hub/roster")
def hub_roster():
    try:
        return get_hub().roster()
    except HubError as exc:
        hub_fail(exc)


class RosterBody(BaseModel):
    csv: str
    reset_existing: bool = False


@app.post("/api/hub/roster")
def hub_import_roster(body: RosterBody):
    """花名册导入：CSV 原文交给中枢解析，初始密码只在这次响应里返回一次。"""
    if not body.csv.strip():
        raise HTTPException(400, "花名册内容为空")
    try:
        return get_hub().import_roster_csv(body.csv, body.reset_existing)
    except HubError as exc:
        hub_fail(exc)


@app.get("/api/hub/class-view")
def hub_class_view(course_id: str = ""):
    try:
        return get_hub().class_view(_hub_course(course_id))
    except HubError as exc:
        hub_fail(exc)


@app.get("/api/hub/issues")
def hub_issues(status: str = "pending"):
    if status not in ("pending", "resolved"):
        raise HTTPException(400, "status 只能是 pending 或 resolved")
    try:
        return get_hub().issues(status)
    except HubError as exc:
        hub_fail(exc)


class IssueReplyBody(BaseModel):
    reply: str = ""
    status: str = "resolved"


@app.post("/api/hub/issues/{issue_id}")
def hub_reply_issue(issue_id: str, body: IssueReplyBody):
    if body.status not in ("pending", "resolved"):
        raise HTTPException(400, "status 只能是 pending 或 resolved")
    try:
        return get_hub().reply_issue(issue_id, body.reply.strip() or None, body.status)
    except HubError as exc:
        hub_fail(exc)


@app.get("/api/hub/versions")
def hub_versions(course_id: str = ""):
    try:
        return get_hub().versions(_hub_course(course_id))
    except HubError as exc:
        hub_fail(exc)


class VersionBody(BaseModel):
    tag: str
    changelog: str
    migration_required: bool = False
    announce: bool = True
    course_id: str = ""


@app.post("/api/hub/versions")
def hub_publish_version(body: VersionBody):
    if not body.tag.strip() or not body.changelog.strip():
        raise HTTPException(400, "版本号和变更说明都要填")
    try:
        return get_hub().publish_version(
            tag=body.tag.strip(), changelog=body.changelog.strip(),
            migration_required=body.migration_required, announce=body.announce,
            course_id=_hub_course(body.course_id))
    except HubError as exc:
        hub_fail(exc)


# ---------------------------------------------------------------- 阶段 1：分批与提取

def _save_upload(upload: UploadFile) -> Path:
    filename = Path(upload.filename or "").name
    suffix = Path(filename).suffix.lower()
    if suffix not in (".html", ".htm", ".pdf"):
        raise HTTPException(400, "教材只支持思维导图 HTML 或 PDF 文件")
    saved = UPLOAD_DIR / f"{uuid.uuid4().hex[:6]}-{filename}"
    saved.write_bytes(upload.file.read())
    return saved


@app.post("/api/extract/estimate")
async def extract_estimate(source: UploadFile, course_name: str = Form(...),
                           kp_prefix: str = Form(...), max_chars: int = Form(18_000)):
    """只分批、不调模型：返回批次表与 token 估算，等教师确认。"""
    if max_chars < 2_000:
        raise HTTPException(400, "每批字符数至少 2000")
    saved = _save_upload(source)
    code, log = run_sync([tool("new_course.py"), "prepare", "--source", str(saved),
                          "--course-name", course_name, "--kp-prefix", kp_prefix,
                          "--max-chars", str(max_chars), "--dry-run"])
    match = TASK_ID_RE.search(log)
    if code != 0 or not match:
        raise HTTPException(400, log or "分批失败，未获得任务号")
    task = match.group(1)
    out = candidate_dir(task)
    plan = read_json(out / "batches-plan.json")
    (out / "extract-request.json").write_text(json.dumps({
        "source": str(saved), "source_name": Path(saved.name).name,
        "course_name": course_name, "kp_prefix": kp_prefix, "max_chars": max_chars,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"task": task, "max_chars": max_chars,
            "batch_count": plan.get("batch_count", 0),
            "estimated_tokens": plan.get("estimated_tokens", 0),
            "batches": plan.get("batches", []), "log": log}


class ExtractRunBody(BaseModel):
    task: str
    resume: bool = True


@app.post("/api/extract/run")
def extract_run(body: ExtractRunBody):
    """教师确认报价后，才真正调用模型做完整提取。"""
    d = candidate_dir(body.task)
    request = read_json(d / "extract-request.json")
    if not request:
        raise HTTPException(400, "找不到该任务的分批记录，请重新分批")
    argv = [tool("new_course.py"), "prepare", "--source", request["source"],
            "--course-name", request["course_name"], "--kp-prefix", request["kp_prefix"],
            "--task", body.task, "--max-chars", str(request.get("max_chars", 18_000))]
    if body.resume:
        argv.append("--resume")
    tid = run_bg(f"完整提取（{request['course_name']}）", argv)
    return {"task": tid}


# ---------------------------------------------------------------- 阶段 2：知识点审核

@app.get("/api/candidates")
def list_candidates():
    cdir = REPO_ROOT / "candidates"
    out = []
    if cdir.exists():
        for d in sorted(cdir.iterdir()):
            if not d.is_dir():
                continue
            draft = d / "kp-draft.yaml"
            plan_file = d / "batches-plan.json"
            if not draft.exists() and not plan_file.exists():
                continue
            kp_count = 0
            if draft.exists():
                data = load_yaml(draft) or {}
                kp_count = len(data.get("knowledge_points") or [])
            plan = read_json(plan_file)
            approve_req = read_json(d / "approve-request.json")
            extract_req = read_json(d / "extract-request.json")
            out.append({
                "task": d.name,
                "kp_count": kp_count,
                "batch_count": plan.get("batch_count", 0),
                "estimated_tokens": plan.get("estimated_tokens", 0),
                "root": approve_req.get("root", ""),
                "course_name": approve_req.get("course_name", extract_req.get("course_name", "")),
                "stage": ("outline" if (d / "outline-draft.yaml").exists()
                          else "draft" if draft.exists() else "planned"),
                "has_review_card": (d / "review-card.md").exists(),
                "has_coverage": (d / "coverage.md").exists(),
                "has_outline_draft": (d / "outline-draft.yaml").exists(),
                "has_outline_review": (d / "outline-review.md").exists(),
                "files": sorted(f.name for f in d.iterdir())})
    return out


@app.get("/api/candidates/{task}/meta")
def candidate_meta(task: str):
    """该候选任务的分批记录与入库记录，供刷新后恢复流程。"""
    d = candidate_dir(task)
    return {"extract": read_json(d / "extract-request.json"),
            "approve": read_json(d / "approve-request.json")}


@app.get("/api/candidates/{task}/draft")
def get_draft(task: str):
    f = candidate_dir(task) / "kp-draft.yaml"
    if not f.exists():
        raise HTTPException(404, "知识点草稿还不存在（提取可能尚未完成）")
    return yaml.safe_load(f.read_text(encoding="utf-8"))


class DraftBody(BaseModel):
    data: dict


@app.put("/api/candidates/{task}/draft")
def save_draft(task: str, body: DraftBody):
    """教师改过的草稿落盘（修改轨迹本身就是审核留痕的一部分）。"""
    f = candidate_dir(task) / "kp-draft.yaml"
    if not f.exists():
        raise HTTPException(404, "草稿不存在")
    if not isinstance(body.data.get("knowledge_points"), list):
        raise HTTPException(400, "草稿必须包含 knowledge_points 列表")
    f.write_text(yaml.safe_dump(body.data, allow_unicode=True, sort_keys=False),
                 encoding="utf-8")
    return {"ok": True}


@app.get("/api/candidates/{task}/coverage")
def candidate_coverage(task: str):
    """覆盖表 + 审阅卡 + 疑似重复：教师做红线 1 审核的材料。"""
    d = candidate_dir(task)
    plan = read_json(d / "batches-plan.json")
    return {"coverage": read_text(d / "coverage.md"),
            "review_card": read_text(d / "review-card.md"),
            "duplicates": load_yaml(d / "possible-duplicates.yaml") or [],
            "batch_count": plan.get("batch_count", 0),
            "estimated_tokens": plan.get("estimated_tokens", 0),
            "batches": plan.get("batches", [])}


class ApproveBody(BaseModel):
    task_dir: str
    root: str
    course_id: str
    course_name: str
    src_title: str
    src_publisher: str = "教材"


@app.post("/api/approve")
def approve(body: ApproveBody):
    """红线 1 之后：知识点入库，但还不排课。"""
    root = course_root_of(body.root)
    d = candidate_dir(body.task_dir)
    (d / "approve-request.json").write_text(json.dumps({
        "root": body.root, "course_id": body.course_id, "course_name": body.course_name,
        "src_title": body.src_title, "src_publisher": body.src_publisher,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    tid = run_bg(f"知识点入库（{body.course_name}）", [
        tool("new_course.py"), "approve",
        "--root", str(root), "--task-dir", str(d),
        "--course-id", body.course_id, "--course-name", body.course_name,
        "--src-title", body.src_title, "--src-publisher", body.src_publisher])
    return {"task": tid}


# ---------------------------------------------------------------- 阶段 3：大纲候选

class OutlineBody(BaseModel):
    root: str
    task_dir: str
    audience: str
    sessions: int
    minutes: int = 45
    target_kps: int = 30
    objectives: str = "完成本课程核心知识的理解、应用与迁移"


def _outline_argv(body: OutlineBody) -> list[str]:
    return [tool("new_course.py"), "outline", "--root", str(course_root_of(body.root)),
            "--task-dir", str(candidate_dir(body.task_dir)),
            "--audience", body.audience, "--sessions", str(body.sessions),
            "--minutes", str(body.minutes), "--target-kps", str(body.target_kps),
            "--objectives", body.objectives]


@app.post("/api/outline/estimate")
def outline_estimate(body: OutlineBody):
    """只写提示词并估算，不调模型、不改正式课程。"""
    if body.sessions < 1 or body.minutes < 10 or body.target_kps < 1:
        raise HTTPException(400, "课节数/目标知识点必须为正数，每课至少 10 分钟")
    code, log = run_sync([*_outline_argv(body), "--dry-run"])
    match = TOKENS_RE.search(log)
    return {"ok": code == 0, "text": log,
            "estimated_tokens": int(match.group(1).replace(",", "")) if match else 0}


@app.post("/api/outline/run")
def outline_run(body: OutlineBody):
    tid = run_bg(f"生成大纲候选（{body.root}）", _outline_argv(body))
    return {"task": tid}


@app.get("/api/candidates/{task}/outline")
def get_outline(task: str):
    d = candidate_dir(task)
    draft = load_yaml(d / "outline-draft.yaml")
    if not draft:
        raise HTTPException(404, "大纲候选还不存在")
    return {"draft": draft, "review_card": read_text(d / "outline-review.md"),
            "request": read_json(d / "outline-request.json")}


class OutlineSaveBody(BaseModel):
    draft: dict
    request: dict | None = None


@app.put("/api/candidates/{task}/outline")
def save_outline(task: str, body: OutlineSaveBody):
    """教师调整大纲候选：改课节目标、挪动知识点、标题等。"""
    d = candidate_dir(task)
    if not (d / "outline-draft.yaml").exists():
        raise HTTPException(404, "大纲候选还不存在")
    sessions = body.draft.get("sessions")
    if not isinstance(sessions, list) or not sessions:
        raise HTTPException(400, "大纲必须包含 sessions 列表")
    for session in sessions:
        if not isinstance(session, dict) or not isinstance(session.get("knowledge_points"), list):
            raise HTTPException(400, "每个课节都必须有 knowledge_points 列表")
    (d / "outline-draft.yaml").write_text(
        yaml.safe_dump(body.draft, allow_unicode=True, sort_keys=False), encoding="utf-8")
    if body.request is not None:
        (d / "outline-request.json").write_text(
            json.dumps(body.request, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True}


class CheckBody(BaseModel):
    root: str
    task_dir: str


@app.post("/api/outline/check")
def outline_check(body: CheckBody):
    """签发前自检：不写任何课程文件。"""
    code, log = run_sync([tool("approve_outline.py"), "--root", str(course_root_of(body.root)),
                          "--task-dir", str(candidate_dir(body.task_dir)), "--dry-run"])
    return {"ok": code == 0, "text": log}


class ApproveOutlineBody(BaseModel):
    root: str
    task_dir: str


@app.post("/api/approve-outline")
def approve_outline(body: ApproveOutlineBody):
    """红线 2 之后：正式分配 session/core，失败自动回滚。"""
    tid = run_bg(f"签发大纲（{body.root}）", [
        tool("new_course.py"), "approve-outline",
        "--root", str(course_root_of(body.root)), "--task-dir", str(candidate_dir(body.task_dir))])
    return {"task": tid}


# ---------------------------------------------------------------- 阶段 5：生成材料

@app.get("/api/plan")
def plan(root: str, session: str):
    """只展示计划与估算（不调模型），同步执行、毫秒级返回。"""
    code, log = run_sync([tool("new_course.py"), "generate",
                          "--root", str(course_root_of(root)), "--session", session])
    return {"ok": code == 0, "text": log}


class GenerateBody(BaseModel):
    root: str
    session: str


@app.post("/api/generate")
def generate(body: GenerateBody):
    tid = run_bg(f"生成课件（{body.root}/{body.session}）", [
        tool("new_course.py"), "generate",
        "--root", str(course_root_of(body.root)), "--session", body.session, "--yes"])
    return {"task": tid}


def _check_deck_slides(value: int) -> int:
    if value < 1 or value > 10:
        raise HTTPException(400, "每个知识点张数必须在 1 到 10 之间")
    return value


@app.get("/api/deck/plan")
def deck_plan(root: str, slides_per_kp: int = 2, replace: bool = False):
    """整门课放映课件：不加 --yes 只打印计划，不调模型。"""
    _check_deck_slides(slides_per_kp)
    argv = [tool("new_course.py"), "generate-deck",
            "--root", str(course_root_of(root)), "--slides-per-kp", str(slides_per_kp)]
    if replace:
        argv.append("--replace")
    code, log = run_sync(argv)
    return {"ok": code == 0, "text": log}


class DeckBody(BaseModel):
    root: str
    slides_per_kp: int = 2
    replace: bool = False


@app.post("/api/deck/generate")
def deck_generate(body: DeckBody):
    _check_deck_slides(body.slides_per_kp)
    argv = [tool("new_course.py"), "generate-deck",
            "--root", str(course_root_of(body.root)), "--slides-per-kp", str(body.slides_per_kp)]
    if body.replace:
        argv.append("--replace")
    argv.append("--yes")
    tid = run_bg(f"生成放映课件（{body.root}）", argv)
    return {"task": tid}


@app.get("/api/assignment/plan")
def assignment_plan(root: str, session: str, kind: str = "homework"):
    """作业/考卷报价：只读大纲与知识库，不调模型。"""
    if kind not in ("homework", "exam"):
        raise HTTPException(400, "kind 只能是 homework/exam")
    r = course_root_of(root)
    sy = yaml.safe_load((r / "course" / "syllabus.yaml").read_text(encoding="utf-8"))
    sess = next((s for s in sy.get("sessions", []) if s.get("id") == session), None)
    if not sess:
        raise HTTPException(404, f"大纲里找不到课节 {session}")
    kps = sess.get("knowledge_points", [])
    kind_name = "课后作业" if kind == "homework" else "测验考卷"
    est = 12_000 if kind == "homework" else 18_000
    mat = r / "materials" / session
    existing = sorted(f.name for f in mat.glob(("hw" if kind == "homework" else "ex") + "-*.html")) if mat.exists() else []
    text = (f"准备生成{kind_name}（课节 {session}，覆盖 {len(kps)} 个知识点：{', '.join(kps)}）\n"
            f"单次模型调用，估算消耗 ~{est:,} tokens（以实际返回为准）\n"
            + (f"该课节已有{kind_name}：{', '.join(existing)}（新文件编号顺延，不覆盖）\n" if existing else ""))
    return {"ok": True, "text": text, "existing": existing}


class AssignmentBody(BaseModel):
    root: str
    session: str
    kind: str = "homework"


@app.post("/api/assignment/generate")
def assignment_generate(body: AssignmentBody):
    if body.kind not in ("homework", "exam"):
        raise HTTPException(400, "kind 只能是 homework/exam")
    tid = run_bg(f"生成{'作业' if body.kind == 'homework' else '考卷'}（{body.root}/{body.session}）", [
        tool("generate_assignment.py"),
        "--root", str(course_root_of(body.root)), "--section", body.session, "--kind", body.kind])
    return {"task": tid}


class ReviseBody(BaseModel):
    root: str
    page_id: str
    note: str


@app.post("/api/revise")
def revise(body: ReviseBody):
    if not body.note.strip():
        raise HTTPException(400, "修改意见不能为空")
    tid = run_bg(f"修订课件（{body.page_id}）", [
        tool("revise_page.py"),
        "--root", str(course_root_of(body.root)), "--page", body.page_id,
        "--note", body.note])
    return {"task": tid}


class PublishBody(BaseModel):
    root: str
    publish_version: bool = False
    tag: str = ""
    course_id: str = ""
    migration_required: bool = False
    announce: bool = True


@app.post("/api/publish")
def publish_course(body: PublishBody):
    """教师明确确认后发布；工具在隔离 worktree 中校验、提交、push。

    勾选"同时登记中枢版本"时，push 成功后调用 /admin/course/versions；
    中枢失败只告警，不回滚已经完成的本地发布。
    """
    root = course_root_of(body.root)
    argv = [tool("publish_course.py"), "--root", str(root), "--yes"]
    if body.publish_version:
        argv += ["--hub", HUB_URL, "--publish-version",
                 "--course-id", body.course_id or HUB_COURSE_ID]
        if body.tag.strip():
            argv += ["--tag", body.tag.strip()]
        if body.migration_required:
            argv.append("--migration-required")
        if not body.announce:
            argv.append("--no-announce")
    tid = run_bg(f"审核发布（{body.root}）", argv)
    return {"task": tid}


@app.get("/api/tasks")
def list_tasks():
    """最近的任务（新的在前），供页面刷新后恢复进度。"""
    return sorted(
        ({"id": k, "label": v["label"], "status": v["status"],
          "started": v.get("started", 0)} for k, v in TASKS.items()),
        key=lambda t: t["started"], reverse=True)[:20]


@app.get("/api/tasks/{tid}")
def task_status(tid: str):
    t = TASKS.get(tid)
    if not t:
        raise HTTPException(404, "任务不存在")
    return t


# ---------------------------------------------------------------- 页面预览与入口

@app.get("/api/preview/{path:path}")
def preview_file(path: str):
    """按真实路径提供预览文件；这样 HTML 里的相对 iframe/资源路径才能解析。"""
    f = safe_path(path)
    if not f.exists() or not f.is_file():
        raise HTTPException(404, "文件不存在")
    return FileResponse(f)


@app.get("/api/file")
def read_file(path: str):
    f = safe_path(path)
    if not f.exists() or not f.is_file():
        raise HTTPException(404, "文件不存在")
    return FileResponse(f)


@app.get("/")
def index():
    return FileResponse(UI_DIR / "static" / "index.html")


@app.exception_handler(Exception)
async def on_error(request, exc):  # noqa: ARG001
    return JSONResponse({"detail": str(exc)}, status_code=500)


if __name__ == "__main__":
    import uvicorn  # 只有真正启动服务才需要；导入模块做测试时不依赖它

    port = int(os.environ.get("TEACHER_UI_PORT", "8788"))
    host = os.environ.get("TEACHER_UI_HOST", "127.0.0.1")
    scheme = "https" if TLS_CERT and TLS_KEY else "http"
    print(f"教师端已启动：{scheme}://{host}:{port}（登录：{'开' if UI_PASSWORD else '关'}）")
    uvicorn.run(app, host=host, port=port, log_level="warning",
                ssl_certfile=TLS_CERT or None, ssl_keyfile=TLS_KEY or None)
