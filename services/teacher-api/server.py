#!/usr/bin/env python3
"""教师副驾只读 API：给 OpenClaw teacher-copilot 查班级、求助、课程状态。

只读，不写课程、不发学生回复、不发布。默认监听 127.0.0.1:8790；
局域网使用时显式 `--host 0.0.0.0`，并可设 TEACHER_API_TOKEN（Bearer）。

环境变量：
  COURSE_MCP_URL          中枢地址，默认 http://127.0.0.1:8000
  COURSE_MCP_ADMIN_USER   教师账号，默认 teacher
  COURSE_MCP_ADMIN_PASSWORD
  COURSE_MCP_COURSE_ID    默认 RAG
  TEACHER_UI_BASE         教师端地址，用于深链，默认 http://127.0.0.1:8788
  TEACHER_API_TOKEN       可选；设置后所有 /tools/* 要带 Bearer
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import yaml
from fastapi import FastAPI, Header, HTTPException, Query

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))
from hub_client import Hub, HubError  # noqa: E402

HUB_URL = os.environ.get("COURSE_MCP_URL", "http://127.0.0.1:8000")
COURSE_ID = os.environ.get("COURSE_MCP_COURSE_ID", "RAG")
TEACHER_UI_BASE = os.environ.get("TEACHER_UI_BASE", "http://127.0.0.1:8788").rstrip("/")
API_TOKEN = os.environ.get("TEACHER_API_TOKEN", "")

app = FastAPI(title="教师副驾只读 API")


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
            "readonly": True, "teacher_ui": TEACHER_UI_BASE}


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
    course_root = (REPO_ROOT / root).resolve() if root else REPO_ROOT
    syllabus = yaml.safe_load((course_root / "course/syllabus.yaml").read_text("utf8")) or {}
    manifest = yaml.safe_load((course_root / "materials/manifest.yaml").read_text("utf8")) or {}
    course = syllabus.get("course") or {}
    try:
        versions = hub().versions(COURSE_ID).get("versions") or []
    except HubError as exc:
        versions = []
    return {
        "course": course,
        "sessions": [{"id": s.get("id"), "kps": len(s.get("knowledge_points") or [])}
                     for s in syllabus.get("sessions") or []],
        "pages": len(manifest.get("pages") or []),
        "pages_by_session": {s["id"]: sum(1 for p in manifest.get("pages") or []
                                          if p["id"].startswith(f"PG-{s['id']}-")) for s in syllabus.get("sessions") or []},
        "hub_latest_tag": versions[-1]["tag"] if versions else None,
        "link": f"{TEACHER_UI_BASE}/?course={course.get('id', COURSE_ID)}#overview",
    }


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser(description="教师副驾只读 API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8790)
    args = parser.parse_args()
    print(f"teacher-api: http://{args.host}:{args.port}（只读）")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
