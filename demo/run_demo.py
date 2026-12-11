"""一键启动三端演示：中枢 + 教师端 + 学生工作台，并灌好演示数据。

    python demo/run_demo.py            # 沿用上次的演示数据
    python demo/run_demo.py --fresh    # 清空演示数据，从头来（正式演示前用）

起来后会打印三个地址和账号。按 Ctrl+C 一起关掉。
运行时数据都在 demo/.data/（不进 git）：中枢的库、工作台的学生数据、三端日志。

演示数据：
- 5 名「模拟同学」：脚本直接替他们登录、改密、上报，班级视图因此超过 5 人、解除抑制，
  并能看到「未掌握偏多」「共性误区」等标记；其中 2 人提了求助
- 1 名「现场同学」：留给你在工作台里现场登录（首次登录要改密）、学习、上报
只依赖 Python 标准库与仓库自身的依赖，Windows / macOS / Linux 都能跑。
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

REPO = pathlib.Path(__file__).resolve().parents[1]
DATA = REPO / "demo" / ".data"
STATE = DATA / "state.json"

TEACHER = ("teacher", os.environ.get("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345"))
SIM_PASSWORD = "Demo#Student2026"
LIVE_ID = "2026000"
SIMULATED = [
    # (学号, 姓名, 知识点状态, 误区, 是否求助)
    ("2026001", "林小雨", "gap", ["MIS-RAG-003-01"], "相似度高为什么不一定和问题相关？"),
    ("2026002", "周明", "gap", ["MIS-RAG-003-01"], None),
    ("2026003", "陈思远", "partial", ["MIS-RAG-003-01"], "检索出来的片段太多，怎么取舍？"),
    ("2026004", "王一诺", "gap", [], None),
    ("2026005", "赵晨", "transfer", [], None),
]


# ---------- 小工具 ----------
def log(msg: str) -> None:
    print(f"[demo] {msg}", flush=True)


def call(base: str, method: str, path: str, token: str | None = None, body=None, ok404=False):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        if ok404 and err.code in (404, 405):
            return None
        raise RuntimeError(f"{method} {path} -> {err.code} {err.read().decode('utf-8', 'replace')}")


def wait_ready(url: str, proc: subprocess.Popen, name: str, timeout: float = 40) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise SystemExit(f"{name} 没起来，看日志 {DATA / 'logs' / (name + '.log')}")
        try:
            urllib.request.urlopen(url, timeout=1).close()
            return
        except (urllib.error.URLError, OSError):
            time.sleep(0.4)
    raise SystemExit(f"{name} {timeout:.0f} 秒内没有就绪：{url}")


def course_tag() -> str:
    """课件版本：course/syllabus.yaml 的 course.version，上报时带 v 前缀。"""
    import yaml

    syllabus = yaml.safe_load((REPO / "course" / "syllabus.yaml").read_text(encoding="utf-8"))
    return "v" + str(syllabus["course"]["version"])


def report(n: int, version: str, state: str, misconceptions: list[str]) -> dict:
    """模拟同学的上报：S01 知识点 KP-RAG-003（「相似度 ≠ 语义相关」那一页）。"""
    correct = {"gap": 0, "partial": 2, "transfer": 4}[state]
    stat = {
        "kp_id": "KP-RAG-003", "state": state,
        "mastery_band": {"gap": "low", "partial": "mid", "transfer": "high"}[state],
        "attempts": 4, "correct_alone": correct, "correct_with_hint": 2 if state == "gap" else 1,
        "wrong": max(0, 4 - correct - (2 if state == "gap" else 1)), "hint_level_max": 2,
        "duration_s": 600 + 60 * n,
    }
    if state == "transfer":
        stat.update({"transfer_attempts": 1, "transfer_correct": 1, "correct_with_hint": 0,
                     "wrong": 0})
    if misconceptions:
        stat["misconceptions"] = [{"code": c, "count": 2} for c in misconceptions]
    return {
        "schema_version": "report.v0.2",
        "report_id": str(uuid.uuid4()),
        "course_id": "RAG", "course_version": version, "session_id": "S01",
        "tier": "standard",
        "period": {"from": time.strftime("%Y-%m-%d"), "to": time.strftime("%Y-%m-%d")},
        "progress": {"pages_total": 4, "pages_done": 3, "study_seconds": 1500},
        "kp_stats": [stat],
        "content_gaps": [{"page_id": "PG-S01-003", "kp_id": "KP-RAG-003", "count": 1}],
    }


# ---------- 进程 ----------
class Stack:
    def __init__(self):
        self.procs: list[tuple[str, subprocess.Popen]] = []
        (DATA / "logs").mkdir(parents=True, exist_ok=True)

    def start(self, name: str, args: list[str], cwd: pathlib.Path, env: dict | None = None):
        logf = open(DATA / "logs" / f"{name}.log", "a", encoding="utf-8")
        logf.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} 启动 =====\n")
        logf.flush()
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        proc = subprocess.Popen([sys.executable, *args], cwd=cwd, stdout=logf,
                                stderr=subprocess.STDOUT, env={**os.environ, **(env or {})},
                                **kwargs)
        self.procs.append((name, proc))
        return proc

    def stop(self) -> None:
        for name, proc in reversed(self.procs):
            if proc.poll() is None:
                proc.terminate()
        for name, proc in self.procs:
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
        self.procs.clear()


def supports_flag(script: pathlib.Path, flag: str) -> bool:
    out = subprocess.run([sys.executable, str(script), "--help"], cwd=script.parent,
                         capture_output=True, text=True, timeout=30)
    return flag in out.stdout


# ---------- 灌数据 ----------
def seed(hub: str, tag: str) -> dict:
    teacher = call(hub, "POST", "/auth/login",
                   body={"username": TEACHER[0], "password": TEACHER[1]})["token"]

    info = call(hub, "GET", "/tools/get_course_version", teacher)
    warnings = []
    if info["latest_tag"] != tag:
        published = call(hub, "POST", "/admin/course/versions", teacher, ok404=True, body={
            "tag": tag, "changelog": "演示：与课件 course/syllabus.yaml 对齐", "announce": True})
        if published:
            log(f"中枢课程版本 {info['latest_tag']} → {tag}（已发布并发公告）")
        else:
            warnings.append(
                f"中枢课程版本是 {info['latest_tag']}，课件是 {tag}，且这个中枢不支持发布新版"
                f"（需要 #104）。工作台的上报会被版本闸拒收；模拟同学按 {info['latest_tag']} 上报。")
            tag = info["latest_tag"]

    rows = [{"student_id": sid, "name": name, "class_name": "RAG 演示班"}
            for sid, name, *_ in SIMULATED]
    rows.append({"student_id": LIVE_ID, "name": "现场同学", "class_name": "RAG 演示班"})
    created = {c["student_id"]: c["initial_password"]
               for c in call(hub, "POST", "/admin/roster", teacher, {"students": rows})["created"]}

    for n, (sid, name, state, mis, question) in enumerate(SIMULATED, start=1):
        if sid not in created:
            continue
        tok = call(hub, "POST", "/auth/login",
                   body={"username": sid, "password": created[sid]})["token"]
        call(hub, "POST", "/auth/password", tok,
             {"old_password": created[sid], "new_password": SIM_PASSWORD})
        out = call(hub, "POST", "/tools/report_progress", tok, report(n, tag, state, mis))
        if not out.get("accepted"):
            warnings.append(f"{name} 的上报被拒：{out.get('errors')}")
        if question:
            issue = {"course_id": "RAG", "kp_id": "KP-RAG-003", "question": question,
                     "context": {"page_id": "PG-S01-003"}}
            try:
                call(hub, "POST", "/tools/report_issue", tok, issue)
            except RuntimeError:
                # 旧版中枢的求助单号只到秒，同一秒两条会撞（#103 修复），隔一秒重试
                time.sleep(1.1)
                call(hub, "POST", "/tools/report_issue", tok, issue)
    log(f"已导入 {len(created)} 人；模拟同学上报 {len(SIMULATED)} 份、求助 2 条")
    return {"live_password": created.get(LIVE_ID), "warnings": warnings}


# ---------- 主流程 ----------
def main() -> int:
    ap = argparse.ArgumentParser(description="一键启动三端演示")
    ap.add_argument("--fresh", action="store_true", help="清空 demo/.data 从头来")
    ap.add_argument("--hub-port", type=int, default=8000)
    ap.add_argument("--workbench-port", type=int, default=18090)
    ap.add_argument("--no-teacher-ui", action="store_true")
    ap.add_argument("--no-workbench", action="store_true")
    ap.add_argument("--no-standin", action="store_true",
                    help="不启用替身学伴（真 Hermes 接上后用它）")
    ap.add_argument("--check", action="store_true", help="起来、灌完数据、自检后立刻退出（给 CI / 彩排用）")
    args = ap.parse_args()

    if args.fresh and DATA.exists():
        shutil.rmtree(DATA)
        log("已清空 demo/.data")
    DATA.mkdir(parents=True, exist_ok=True)
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}

    hub = f"http://127.0.0.1:{args.hub_port}"
    stack = Stack()
    signal.signal(signal.SIGINT, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt))
    try:
        proc = stack.start("hub", ["-m", "uvicorn", "app:app", "--host", "127.0.0.1",
                                   "--port", str(args.hub_port)],
                           REPO / "services" / "course-mcp",
                           {"COURSE_MCP_DB": str(DATA / "hub.db"),
                            "COURSE_MCP_ADMIN_USER": TEACHER[0],
                            "COURSE_MCP_ADMIN_PASSWORD": TEACHER[1]})
        wait_ready(hub + "/readyz", proc, "hub")
        log(f"中枢已就绪 {hub}")

        if "live_password" not in state:
            state.update(seed(hub, course_tag()))
            STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            log("沿用上次的演示数据（要从头来加 --fresh）")

        urls = {"中枢接口文档": hub + "/docs"}
        teacher_ui = REPO / "teacher-ui" / "server.py"
        if not args.no_teacher_ui and teacher_ui.exists():
            proc = stack.start("teacher-ui", [str(teacher_ui)], REPO)
            wait_ready("http://127.0.0.1:8788/", proc, "teacher-ui")
            urls["教师端"] = "http://127.0.0.1:8788"

        workbench = REPO / "student" / "workbench" / "workbench.py"
        standin = False
        if not args.no_workbench and workbench.exists():
            wb_args = [str(workbench), "--port", str(args.workbench_port),
                       "--data", str(DATA / "student")]
            if supports_flag(workbench, "--hub"):
                wb_args += ["--hub", hub]
            else:
                state.setdefault("warnings", []).append(
                    "这个版本的工作台还不能连中枢（缺 --hub，陈奕霖的 task/74 起才有），只能本地学习。")
            if supports_flag(workbench, "--demo"):
                wb_args.append("--demo")
            if not args.no_standin and supports_flag(workbench, "--standin"):
                wb_args.append("--standin")
                standin = True
            proc = stack.start("workbench", wb_args, workbench.parent)
            wait_ready(f"http://127.0.0.1:{args.workbench_port}/", proc, "workbench")
            urls["学生工作台"] = f"http://127.0.0.1:{args.workbench_port}"

        print("\n" + "=" * 64)
        for name, url in urls.items():
            print(f"  {name:<8} {url}")
        print(f"\n  教师账号   {TEACHER[0]} / {TEACHER[1]}")
        print(f"  现场同学   学号 {LIVE_ID} / 初始密码 {state.get('live_password') or '（已改过）'}")
        print(f"  模拟同学   2026001–2026005 / {SIM_PASSWORD}")
        if standin:
            print("  学伴       替身模式（页面标「替身」，回答由模板生成，不连模型）")
        for w in state.get("warnings", []):
            print(f"\n  ⚠ {w}")
        print("=" * 64 + "\n讲稿见 demo/讲稿.md。按 Ctrl+C 结束。", flush=True)

        if args.check:
            teacher = call(hub, "POST", "/auth/login",
                           body={"username": TEACHER[0], "password": TEACHER[1]})["token"]
            view = call(hub, "GET", "/tools/get_class_view", teacher)
            kp = next(k for k in view["kp_stats"] if k["kp_id"] == "KP-RAG-003")
            issues = call(hub, "GET", "/tools/list_issues", teacher)["issues"]
            ok = kp["suppressed"] is False and len(issues) >= 2
            log(f"自检：KP-RAG-003 {kp.get('students')} 人、标记 {kp.get('markers')}、"
                f"待处理求助 {len(issues)} 条 → {'通过' if ok else '失败'}")
            return 0 if ok else 1

        while True:
            for name, p in stack.procs:
                if p.poll() is not None:
                    log(f"{name} 意外退出，看日志 demo/.data/logs/{name}.log")
                    return 1
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        log("正在关闭……")
        return 0
    finally:
        stack.stop()


if __name__ == "__main__":
    sys.exit(main())
