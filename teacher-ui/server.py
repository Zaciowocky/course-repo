#!/usr/bin/env python3
"""教师端 Web 服务：把 new_course 三阶段流水线包成浏览器里的按钮。

只做"遥控器"——所有课程逻辑仍在 tools/*.py，本服务负责：
上传教材、展示/编辑审阅卡、把教师的批准与确认翻译成脚本调用、回显进度。

运行（依赖 fastapi + uvicorn）：
  python teacher-ui/server.py            # 默认 http://127.0.0.1:8788

模型配置：脚本仍读 COURSE_GEN_* 环境变量。可在 teacher-ui/.env（不进 git）
里配置；缺省时自动尝试 ~/.codex/auth.json 里的 OPENAI_API_KEY。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import uuid
from pathlib import Path

import uvicorn
import yaml
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parent.parent
UI_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = UI_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(title="课程流水线教师端")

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
                  "log": f"$ {' '.join(argv)}\n", "started": __import__("time").time()}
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


def safe_path(rel: str) -> Path:
    """防目录穿越：只允许访问仓库内的路径。"""
    p = (REPO_ROOT / rel).resolve()
    if not p.is_relative_to(REPO_ROOT):
        raise HTTPException(400, "路径越界")
    return p


def course_root_of(slug: str) -> Path:
    if slug == "main":
        return REPO_ROOT
    return safe_path(f"courses/{slug}")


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
        sessions = (yaml.safe_load(sy_file.read_text(encoding="utf-8")) or {}).get("sessions", []) if sy_file.exists() else []
        pages = (yaml.safe_load(mf_file.read_text(encoding="utf-8")) or {}).get("pages", []) if mf_file.exists() else []
        sy = (yaml.safe_load(sy_file.read_text(encoding="utf-8")) or {}) if sy_file.exists() else {}
        course_meta = sy.get("course", {})
        name = course_meta.get("title", slug) if isinstance(course_meta, dict) else str(course_meta or slug)
        out.append({"slug": slug, "name": name, "kps": len(kps),
                    "sessions": [s.get("id") for s in sessions],
                    "pages": [{"id": p["id"], "kp": p.get("kp"), "file": p["file"],
                               "root": slug} for p in pages],
                    "assignments": [
                        {"id": f"{f.stem.split('-')[0].upper()}-{f.parent.name}-{f.stem.split('-')[1]}",
                         "file": str(f.relative_to(root)).replace("\\", "/")}
                        for f in sorted((root / "materials").glob("S*/[he][wx]-*.html"))
                    ] if (root / "materials").exists() else []})
    return out


# ---------------------------------------------------------------- 阶段 1：上传教材提取

@app.post("/api/prepare")
async def prepare(mindmap: UploadFile, course_name: str, kp_prefix: str):
    """接收思维导图或 PDF，按真实文件类型选择提取器。"""
    filename = Path(mindmap.filename or "").name
    suffix = Path(filename).suffix.lower()
    if suffix not in (".html", ".htm", ".pdf"):
        raise HTTPException(400, "教材只支持思维导图 HTML 或 PDF 文件")
    saved = UPLOAD_DIR / f"{uuid.uuid4().hex[:6]}-{filename}"
    saved.write_bytes(await mindmap.read())
    source_flag = "--pdf" if suffix == ".pdf" else "--mindmap"
    tid = run_bg(f"提取知识点（{course_name}）", [
        str(REPO_ROOT / "tools" / "new_course.py"), "prepare",
        source_flag, str(saved), "--course-name", course_name, "--kp-prefix", kp_prefix])
    return {"task": tid}


# ---------------------------------------------------------------- 候选与审核

@app.get("/api/candidates")
def list_candidates():
    cdir = REPO_ROOT / "candidates"
    out = []
    if cdir.exists():
        for d in sorted(cdir.iterdir()):
            if d.is_dir() and (d / "kp-draft.yaml").exists():
                out.append({"task": d.name,
                            "has_review_card": (d / "review-card.md").exists(),
                            "files": sorted(f.name for f in d.iterdir())})
    return out


@app.get("/api/candidates/{task}/draft")
def get_draft(task: str):
    f = safe_path(f"candidates/{task}/kp-draft.yaml")
    if not f.exists():
        raise HTTPException(404, "草稿不存在")
    return yaml.safe_load(f.read_text(encoding="utf-8"))


class DraftBody(BaseModel):
    data: dict


@app.put("/api/candidates/{task}/draft")
def save_draft(task: str, body: DraftBody):
    """教师改过的草稿落盘（修改轨迹本身就是审核留痕的一部分）。"""
    f = safe_path(f"candidates/{task}/kp-draft.yaml")
    if not f.exists():
        raise HTTPException(404, "草稿不存在")
    f.write_text(yaml.safe_dump(body.data, allow_unicode=True, sort_keys=False),
                 encoding="utf-8")
    return {"ok": True}


class ApproveBody(BaseModel):
    task_dir: str
    root: str
    course_id: str
    course_name: str
    src_title: str


@app.post("/api/approve")
def approve(body: ApproveBody):
    root = course_root_of(body.root)
    tid = run_bg(f"合并入库（{body.course_name}）", [
        str(REPO_ROOT / "tools" / "new_course.py"), "approve",
        "--root", str(root), "--task-dir", str(safe_path(f"candidates/{body.task_dir}")),
        "--course-id", body.course_id, "--course-name", body.course_name,
        "--src-title", body.src_title])
    return {"task": tid}


# ---------------------------------------------------------------- 阶段 3：生成

@app.get("/api/plan")
def plan(root: str, session: str):
    """只展示计划与估算（不调模型），同步执行、毫秒级返回。"""
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "new_course.py"), "generate",
         "--root", str(course_root_of(root)), "--session", session],
        cwd=REPO_ROOT, env=load_env(), capture_output=True, text=True,
        encoding="utf-8", errors="replace")
    return {"ok": proc.returncode == 0, "text": proc.stdout + proc.stderr}


class GenerateBody(BaseModel):
    root: str
    session: str


@app.post("/api/generate")
def generate(body: GenerateBody):
    tid = run_bg(f"生成课件（{body.root}/{body.session}）", [
        str(REPO_ROOT / "tools" / "new_course.py"), "generate",
        "--root", str(course_root_of(body.root)), "--session", body.session, "--yes"])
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
        str(REPO_ROOT / "tools" / "generate_assignment.py"),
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
        str(REPO_ROOT / "tools" / "revise_page.py"),
        "--root", str(course_root_of(body.root)), "--page", body.page_id,
        "--note", body.note])
    return {"task": tid}


class PublishBody(BaseModel):
    root: str


@app.post("/api/publish")
def publish_course(body: PublishBody):
    """教师明确确认后发布；工具在隔离 worktree 中校验、提交、push。"""
    root = course_root_of(body.root)
    tid = run_bg(f"审核发布（{body.root}）", [
        str(REPO_ROOT / "tools" / "publish_course.py"),
        "--root", str(root), "--yes"])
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
    port = int(os.environ.get("TEACHER_UI_PORT", "8788"))
    print(f"教师端已启动：http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
