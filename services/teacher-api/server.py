#!/usr/bin/env python3
"""教师副驾 API：只读查询 + 求助回复审批。

只读接口不改任何数据；写操作（回复学生）必须先由 Agent 创建 approval，
教师确认后凭 approval_id 执行，一次性、10 分钟有效。

环境变量：
  COURSE_MCP_URL / COURSE_MCP_ADMIN_USER / COURSE_MCP_ADMIN_PASSWORD / COURSE_MCP_COURSE_ID
  TEACHER_UI_BASE        教师端地址，用于深链
  TEACHER_API_TOKEN      可选；设置后所有 /tools/* 要带 Bearer
  TEACHER_API_DB         审批库路径，默认同目录 approvals.db
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import secrets
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml
from fastapi import FastAPI, Header, HTTPException, Query
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[2]
COURSE_ROOT = Path(os.environ.get("TEACHER_COURSE_ROOT", str(REPO_ROOT))).resolve()
sys.path.insert(0, str(REPO_ROOT / "tools"))
from hub_client import Hub, HubError  # noqa: E402
import publish_course as pub  # noqa: E402
import revise_page as rp  # noqa: E402
import weekly_report as wr  # noqa: E402

HUB_URL = os.environ.get("COURSE_MCP_URL", "http://127.0.0.1:8000")
COURSE_ID = os.environ.get("COURSE_MCP_COURSE_ID", "RAG")
TEACHER_UI_BASE = os.environ.get("TEACHER_UI_BASE", "http://127.0.0.1:8788").rstrip("/")
API_TOKEN = os.environ.get("TEACHER_API_TOKEN", "")
DB_PATH = Path(os.environ.get("TEACHER_API_DB", Path(__file__).resolve().parent / "approvals.db"))
APPROVAL_TTL_MIN = int(os.environ.get("TEACHER_APPROVAL_TTL_MIN", "30"))
ALLOWED_ACTIONS = {"send_issue_reply", "publish_course", "revise_page"}

app = FastAPI(title="教师副驾 API")


def now() -> datetime:
    return datetime.now(timezone.utc)


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS approvals ("
        "id TEXT PRIMARY KEY, action TEXT, summary TEXT, payload TEXT,"
        "created_at TEXT, expires_at TEXT, used_at TEXT)")
    return conn


def hub() -> Hub:
    return Hub(HUB_URL)


def require_token(authorization: str | None = Header(default=None)) -> None:
    if not API_TOKEN:
        return
    if authorization != f"Bearer {API_TOKEN}":
        raise HTTPException(401, "缺少或错误的教师 API token")


def fail(exc: HubError):
    raise HTTPException(502 if exc.status == 0 else exc.status, exc.detail)


@app.get("/healthz")
def healthz():
    return {"ok": True, "hub": HUB_URL, "course_id": COURSE_ID,
            "course_root": str(COURSE_ROOT),
            "readonly": False, "teacher_ui": TEACHER_UI_BASE}


# ---------------------------------------------------------------- 只读
@app.get("/tools/class_view")
def class_view(course_id: str = Query(default=""), authorization: str | None = Header(default=None)):
    require_token(authorization)
    try:
        data = hub().class_view(course_id or COURSE_ID)
    except HubError as exc:
        fail(exc)
    data["link"] = f"{TEACHER_UI_BASE}/?course={course_id or COURSE_ID}#class"
    return data


@app.get("/tools/list_issues")
def list_issues(status: str = Query(default="pending"),
                authorization: str | None = Header(default=None)):
    require_token(authorization)
    if status not in ("pending", "resolved"):
        raise HTTPException(400, "status 只能是 pending/resolved")
    try:
        data = hub().issues(status)
    except HubError as exc:
        fail(exc)
    data["link"] = f"{TEACHER_UI_BASE}/?course={COURSE_ID}#issues"
    return data


@app.get("/tools/course_status")
def course_status(root: str = Query(default=""), authorization: str | None = Header(default=None)):
    require_token(authorization)
    course_root = (REPO_ROOT / root).resolve() if root else COURSE_ROOT
    syllabus = yaml.safe_load((course_root / "course/syllabus.yaml").read_text("utf8")) or {}
    manifest = yaml.safe_load((course_root / "materials/manifest.yaml").read_text("utf8")) or {}
    course = syllabus.get("course") or {}
    try:
        versions = hub().versions(COURSE_ID).get("versions") or []
    except HubError:
        versions = []
    return {
        "course": course,
        "sessions": [{"id": s.get("id"), "kps": len(s.get("knowledge_points") or [])}
                     for s in syllabus.get("sessions") or []],
        "pages": len(manifest.get("pages") or []),
        "hub_latest_tag": versions[-1]["tag"] if versions else None,
        "link": f"{TEACHER_UI_BASE}/?course={course.get('id', COURSE_ID)}#overview",
    }


# ---------------------------------------------------------------- 审批
@app.get("/tools/weekly_report")
def weekly_report(period: str = Query(default=""),
                  authorization: str | None = Header(default=None)):
    require_token(authorization)
    try:
        view = hub().class_view(COURSE_ID)
        issues = hub().issues("pending")
        issues["issues"] += hub().issues("resolved").get("issues") or []
        students_total = hub().roster().get("total")
    except HubError as exc:
        fail(exc)
    label = period.strip() or f"{date.today().isoformat()} 当周"
    markdown = wr.render(view, issues, wr.load_course_meta(COURSE_ROOT), label,
                         HUB_URL, students_total=students_total)
    return {
        "period": label,
        "markdown": markdown,
        "stats": {"kps": len(view["kp_stats"]), "issues": len(issues["issues"]),
                  "content_gaps": len(view["content_gaps"])},
        "link": f"{TEACHER_UI_BASE}/?course={COURSE_ID}#class",
    }


@app.post("/tools/revision_draft")
def revision_draft(body: dict, authorization: str | None = Header(default=None)):
    """从周报/班级视图生成改课草稿：只列页面与改法，不改文件、不调模型。"""
    require_token(authorization)
    session = str(body.get("session") or "").strip().upper()
    want_kps = [str(k) for k in (body.get("kp_ids") or [])]
    try:
        view = hub().class_view(COURSE_ID)
    except HubError as exc:
        fail(exc)
    kp_meta, page_file, page_kp, course = wr.load_course_meta(COURSE_ROOT)
    rows = [r for r in view["kp_stats"]
            if not r.get("suppressed")
            and (r.get("markers") or (r.get("unmastered_ratio") or 0) >= 0.5)]
    if want_kps:
        rows = [r for r in rows if r["kp_id"] in want_kps]
    if session:
        rows = [r for r in rows if kp_meta.get(r["kp_id"], {}).get("session") == session]
    items = []
    for row in rows:
        kp = kp_meta.get(row["kp_id"], {})
        pages = [{"page_id": p, "file": page_file.get(p, "")} for p in (kp.get("pages") or [])]
        items.append({
            "kp_id": row["kp_id"],
            "title": kp.get("title", ""),
            "pages": pages,
            "markers": row.get("markers") or [],
            "unmastered_ratio": row.get("unmastered_ratio"),
            "misconceptions": row.get("misconceptions") or [],
            "suggestions": wr.suggest(row),
            "estimated_tokens": 12000 * max(1, len(pages)),
        })
    return {
        "course": course,
        "session": session,
        "items": items,
        "total_estimated_tokens": sum(i["estimated_tokens"] for i in items),
        "note": "只生成改课草稿；教师确认后再进入逐页生成/发布审批。",
        "link": f"{TEACHER_UI_BASE}/?course={COURSE_ID}#approvals",
    }


class ApprovalIn(BaseModel):
    action: str
    summary: str
    payload: dict


@app.post("/tools/prepare_publish")
def prepare_publish(body: dict, authorization: str | None = Header(default=None)):
    """只做准备：fetch/复制/校验/统计变更，不 commit、不 push。"""
    require_token(authorization)
    root = str(body.get("root") or "").strip()
    root_path = ((REPO_ROOT / root).resolve()
                 if root and root != "." else COURSE_ROOT)
    try:
        result = pub.prepare(root_path, repo=REPO_ROOT)
    except pub.PublishError as exc:
        raise HTTPException(422, f"发布准备失败：{exc}")
    result["link"] = f"{TEACHER_UI_BASE}/?course={COURSE_ID}#publish"
    return result


@app.post("/tools/create_approval")
def create_approval(body: ApprovalIn, authorization: str | None = Header(default=None)):
    require_token(authorization)
    if body.action not in ALLOWED_ACTIONS:
        raise HTTPException(400, f"action 只能是 {sorted(ALLOWED_ACTIONS)}")
    if body.action == "send_issue_reply":
        issue_id = str(body.payload.get("issue_id") or "").strip()
        reply = str(body.payload.get("reply") or "").strip()
        if not issue_id or not reply:
            raise HTTPException(400, "send_issue_reply 需要 payload.issue_id 与 payload.reply")
        if len(reply) > 5000:
            raise HTTPException(400, "回复不超过 5000 字")
    if body.action == "publish_course":
        if not str(body.payload.get("root") or "").strip():
            raise HTTPException(400, "publish_course 需要 payload.root")
    if body.action == "revise_page":
        if not str(body.payload.get("page_id") or "").strip():
            raise HTTPException(400, "revise_page 需要 payload.page_id")
        if not str(body.payload.get("note") or "").strip():
            raise HTTPException(400, "revise_page 需要 payload.note")
    approval_id = f"APR-{now():%Y%m%d}-{secrets.token_hex(2).upper()}"
    expires = now() + timedelta(minutes=APPROVAL_TTL_MIN)
    conn = db()
    conn.execute("INSERT INTO approvals VALUES (?,?,?,?,?,?,?)",
                 (approval_id, body.action, body.summary,
                  yaml.safe_dump(body.payload, allow_unicode=True),
                  now().isoformat(timespec="seconds"),
                  expires.isoformat(timespec="seconds"), None))
    conn.commit()
    conn.close()
    section = "approvals"
    card = (f"【待确认 {approval_id}】{body.summary}\n"
            f"- 直接回复「确认」执行；多条待确认时回复「确认 {approval_id}」\n"
            f"- {APPROVAL_TTL_MIN} 分钟内有效；详情：{TEACHER_UI_BASE}/?course={COURSE_ID}#{section}")
    card_json = {
        "card_type": "button_interaction",
        "main_title": {"title": body.summary[:60],
                       "desc": f"{body.action} · 有效期至 {expires:%H:%M}"},
        "button_list": [
            {"text": "确认执行", "style": 1, "key": f"confirm:{approval_id}"},
            {"text": "取消", "style": 4, "key": f"cancel:{approval_id}"},
        ],
        "task_id": f"task_approval_{approval_id.replace('-', '_')}",
    }
    return {"approval_id": approval_id, "expires_at": expires.isoformat(timespec="seconds"),
            "card_text": card, "card": card_json}


@app.get("/tools/pending_approvals")
def pending_approvals(authorization: str | None = Header(default=None)):
    """教师回「确认」时用：列出当前未使用、未过期的确认单（新的在前）。"""
    require_token(authorization)
    conn = db()
    rows = conn.execute(
        "SELECT id, action, summary, created_at, expires_at FROM approvals "
        "WHERE used_at IS NULL AND expires_at > ? ORDER BY created_at DESC",
        (now().isoformat(timespec="seconds"),)).fetchall()
    conn.close()
    return {"approvals": [
        {"approval_id": r[0], "action": r[1], "summary": r[2],
         "created_at": r[3], "expires_at": r[4]} for r in rows]}


def _load_approval(approval_id: str) -> dict:
    conn = db()
    row = conn.execute("SELECT id, action, summary, payload, expires_at, used_at "
                       "FROM approvals WHERE id = ?", (approval_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(404, "确认单不存在")
    if row[5]:
        raise HTTPException(409, "确认单已使用")
    if datetime.fromisoformat(row[4]) <= now():
        raise HTTPException(410, "确认单已过期")
    return {"id": row[0], "action": row[1], "summary": row[2],
            "payload": yaml.safe_load(row[3]) or {}, "expires_at": row[4]}


class SendIssueReplyIn(BaseModel):
    approval_id: str


@app.post("/tools/send_issue_reply")
def send_issue_reply(body: SendIssueReplyIn, authorization: str | None = Header(default=None)):
    require_token(authorization)
    approval = _load_approval(body.approval_id)
    if approval["action"] != "send_issue_reply":
        raise HTTPException(400, "确认单类型不是回复求助")
    issue_id = approval["payload"]["issue_id"]
    reply = approval["payload"]["reply"]
    try:
        result = hub().reply_issue(issue_id, reply, "resolved")
    except HubError as exc:
        fail(exc)
    conn = db()
    conn.execute("UPDATE approvals SET used_at = ? WHERE id = ?",
                 (now().isoformat(timespec="seconds"), body.approval_id))
    conn.commit()
    conn.close()
    return {"ok": True, "approval_id": body.approval_id, "issue_id": issue_id,
            "result": result}


class RevisePageIn(BaseModel):
    approval_id: str


@app.post("/tools/revise_page")
def revise_page(body: RevisePageIn, authorization: str | None = Header(default=None)):
    require_token(authorization)
    approval = _load_approval(body.approval_id)
    if approval["action"] != "revise_page":
        raise HTTPException(400, "确认单类型不是改页")
    page_id = approval["payload"]["page_id"]
    note = approval["payload"]["note"]
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            rc = rp.revise(COURSE_ROOT, page_id, note)
    except rp.ReviseError as exc:
        raise HTTPException(422, f"{exc}\n{output.getvalue()[-3000:]}")
    if rc != 0:
        raise HTTPException(422, f"改页失败\n{output.getvalue()[-3000:]}")
    conn = db()
    conn.execute("UPDATE approvals SET used_at = ? WHERE id = ?",
                 (now().isoformat(timespec="seconds"), body.approval_id))
    conn.commit()
    conn.close()
    return {"ok": True, "approval_id": body.approval_id, "page_id": page_id,
            "output": output.getvalue()[-4000:]}


class PublishCourseIn(BaseModel):
    approval_id: str


@app.post("/tools/publish_course")
def publish_course(body: PublishCourseIn, authorization: str | None = Header(default=None)):
    require_token(authorization)
    approval = _load_approval(body.approval_id)
    if approval["action"] != "publish_course":
        raise HTTPException(400, "确认单类型不是发布课程")
    payload = approval["payload"]
    root = (REPO_ROOT / str(payload["root"])).resolve()
    output = io.StringIO()
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            rc = pub.publish(
                root, repo=REPO_ROOT, yes=True,
                hub_url=HUB_URL if payload.get("publish_version") else None,
                publish_version=bool(payload.get("publish_version")),
                tag=payload.get("tag"),
                migration_required=bool(payload.get("migration_required")),
                announce=bool(payload.get("announce", True)),
                course_id=COURSE_ID,
            )
    except pub.PublishError as exc:
        raise HTTPException(422, f"{exc}\n{output.getvalue()[-3000:]}")
    text = output.getvalue()

    def pick(prefix: str) -> str | None:
        for line in text.splitlines():
            if line.startswith(prefix):
                return line.split("=", 1)[1].strip()
        return None

    if rc != 0:
        raise HTTPException(422, f"发布失败\n{text[-3000:]}")
    conn = db()
    conn.execute("UPDATE approvals SET used_at = ? WHERE id = ?",
                 (now().isoformat(timespec="seconds"), body.approval_id))
    conn.commit()
    conn.close()
    return {"ok": True, "approval_id": body.approval_id,
            "branch": pick("PUBLISH_BRANCH="), "pr_url": pick("PR_URL="),
            "hub_version": pick("HUB_VERSION="), "output": text[-4000:]}


@app.get("/tools/approvals/{approval_id}")
def get_approval(approval_id: str, authorization: str | None = Header(default=None)):
    require_token(authorization)
    return _load_approval(approval_id)


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser(description="教师副驾 API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8790)
    args = parser.parse_args()
    db().close()
    print(f"teacher-api: http://{args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
