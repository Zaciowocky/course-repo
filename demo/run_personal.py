"""第 17 周展示「个性化学习主线」：两个画像不同的模拟学生各开一个工作台，并排演示“同一节课，各学各的”。

    python demo/run_personal.py --hermes D:/conda-envs/hermes/python.exe   # 真学伴（Hermes + DeepSeek，先设好 DEEPSEEK_API_KEY）
    python demo/run_personal.py --standin                                    # 替身学伴：不连模型，没密钥或断网时兜底
    python demo/run_personal.py --standin --hub http://127.0.0.1:8000        # 再连三端演示的中枢（先起 demo/run_demo.py），甲、乙能登录、上报
    python demo/run_personal.py --check                                      # 彩排自检：替身、不要密钥、不开端口，走完每一步，最后一行「通过」

甲：S01 的 KP-RAG-002 昨天错了两次、两次都是同一个误区，KP-RAG-004 只做对一次；乙：S01 四页都做对三次。
每次启动都清空两人的数据重灌（--keep 沿用上次的），数据在 demo/.data-personal/（不进 git）。按 Ctrl+C 一起关掉。
要用装了 uvicorn 的 Python 跑（就是跑工作台的那个）；--check 不用。讲稿见 demo/讲稿_个性化学习.md。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta, timezone

REPO = pathlib.Path(__file__).resolve().parents[1]
WB = REPO / "student" / "workbench"
sys.path[:0] = [str(WB), str(REPO / "student" / "acceptance")]
import workbench as wb  # noqa: E402
import hermes as hm  # noqa: E402
import standin as si  # noqa: E402
import jsonschema  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from report_link import align, local_hub  # noqa: E402

COURSE = wb.co.Course(wb.REPO)
KP_OF = {kp["title"]: k for k, kp in COURSE.kps.items()}
DATA = REPO / "demo" / ".data-personal"
WRITE = {"X-Workbench": "1"}
TEACHER = (os.environ.get("COURSE_MCP_ADMIN_USER", "teacher"), os.environ.get("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345"))
S01 = sorted(p for p in COURSE.pages if p.startswith("PG-S01"))
PAGE = "PG-S02-001"                       # S02 第一页，讲 KP-RAG-005；它的先修 KP-RAG-002 在 S01
QUESTION = "材料放不下的时候，是不是上下文塞得越长越好？"      # 自检里甲问学伴的原话：只进本机问答记忆，不能出现在上报里
STUDENTS = {   # answers：(页, 做几次, 误区)；误区为 None 是做对
    "甲": {"dir": "a", "sid": "2026011", "port": 18094, "note": "先修有缺口", "profile": {"goal": "pass", "pace": "slow"},
           "answers": [("PG-S01-001", 3, None), ("PG-S01-002", 2, "MIS-RAG-002-01"), ("PG-S01-003", 3, None), ("PG-S01-004", 1, None)]},
    "乙": {"dir": "b", "sid": "2026012", "port": 18095, "note": "基础扎实", "profile": {"goal": "build", "pace": "fast"},
           "answers": [(p, 3, None) for p in S01]},
}


def post(client, path, **body):
    return client.post(f"/api/{path}", json=body, headers=WRITE)


def seed(data_dir, who):
    """按“昨天”的时间灌 S01 的学习记录：和在页面上点课件一样经工作台接口记事件，判错的进错题本、今天到期复习。"""
    st, yesterday = STUDENTS[who], datetime.now(timezone.utc) - timedelta(days=1)
    app = wb.create_app(data_dir=data_dir)
    learner = app.state.events.open()
    learner.now = lambda: yesterday.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    try:
        post(c, "me/profile", **st["profile"])
        for page, n, code in st["answers"]:
            act = f"ACT-{page[3:6]}-{page[-3:]}"
            post(c, "events", page_id=page, op="page_enter")
            for _ in range(n):
                post(c, "events", page_id=page, op="answer", activity_id=act, result="incorrect" if code else "correct",
                     **({"misconception": code} if code else {}))
            post(c, "events", page_id=page, op="page_leave", duration_s=240)
    finally:
        learner.close()


def roster(hub, token, reset=True):
    """教师把甲、乙加进花名册（和三端演示同一个班）；已经有的重置成新的初始密码。返回 {学号: 初始密码}。"""
    rows = [{"student_id": st["sid"], "name": f"{who}同学", "class_name": "RAG 演示班"} for who, st in STUDENTS.items()]
    out = hub.call("POST", "/admin/roster", token, {"students": rows, "reset_existing": reset})
    return {r["student_id"]: r["initial_password"] for r in out["created"] + out["reset"]}


# ---------- 彩排自检 ----------
def sse(text):
    """SSE 原文 → {事件: 最后一条数据}。"""
    out = {}
    for chunk in text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in chunk.splitlines() if ": " in line)
        if "event" in fields:
            out[fields["event"]] = json.loads(fields.get("data", "null"))
    return out


def pick(q, kp_id, right):
    """替身出的题：对的选项是一条教学目标，错的是登记过的误区。"""
    kp = COURSE.kps[kp_id]
    want = set(kp["objectives"]) if right else {m["name"] for m in kp.get("misconceptions", [])}
    return next((o["i"] for o in q["options"] if o["text"] in want), 0)


def scenes(c, data, initial, row):
    """照讲稿的顺序走一遍。c：{甲 / 乙: (TestClient, app)}。"""
    a, b = c["甲"][0], c["乙"][0]

    # 第一幕 warm-up：甲被问 002、004，002 选误区 → 回去补；乙的先修都已确认掌握 → 一道不考，直接进新课
    w, asked = post(a, "warmup/S02/start").json(), []
    while w.get("status") == "asking":
        q = w["questions"][0]
        asked.append(KP_OF[q["kp_title"]])
        w = post(a, "warmup/S02/answer", item_hash=q["item_hash"], option=pick(q, asked[-1], asked[-1] != "KP-RAG-002")).json()["warmup"]
    v = post(b, "warmup/S02/start").json()
    lesson = c["甲"][1].state.events.open().get_lesson_state(course_id=COURSE.id, session_id="S02")["lesson"] or {}
    back = (lesson.get("return_stack") or [{}])[-1].get("page_id")                   # 补完回到哪一页
    got = (asked, w.get("branch"), [(r["kp_id"], r["page_id"]) for r in w.get("remedial", [])], back, v.get("branch"), len(v.get("questions") or []))
    row("同一课节 warm-up 分流不同",
        got == (["KP-RAG-002", "KP-RAG-004"], "remedial", [("KP-RAG-002", "PG-S01-002")], PAGE, "direct", 0),
        f"甲被问 {got[0]}，去向 {got[1]}，先补 {got[2]}、补完回 {got[3]}；乙去向 {got[4]}，考了 {got[5]} 题")

    # 第二幕 补充：同一页，甲做错三次（选 A，误区 MIS-RAG-005-01），乙做对三次，各要一份补充
    for cl, code in ((a, "MIS-RAG-005-01"), (b, None)):
        post(cl, "events", page_id=PAGE, op="page_enter")
        for _ in range(3):
            post(cl, "events", page_id=PAGE, op="answer", activity_id="ACT-S02-001", result="incorrect" if code else "correct",
                 **({"misconception": code} if code else {}))
    out = {who: post(cl, "overlays/generate", page_id=PAGE).json() for who, (cl, _) in c.items()}
    got = {who: (o.get("outcome"), (o.get("overlay") or {}).get("kind"), (o.get("overlay") or {}).get("kp_id")) for who, o in out.items()}
    saved = [json.loads(f.read_text(encoding="utf8")) for _, app in c.values() for f in app.state.store.folder(COURSE, PAGE).glob("*.json")]
    problems = [p for ov in saved for p in wb.co.check(ov, COURSE)]                  # 存在磁盘上的原件再过一遍检查器
    row("同一页补充不同、都过检查器",
        got == {"甲": ("saved", "prerequisite_patch", "KP-RAG-002"), "乙": ("saved", "variant_practice", "KP-RAG-005")} and not problems,
        f"{got}，检查器问题 {len(problems)} 条")

    # 第三幕 问学伴：先提问（学伴猜误区），再要提示 1、2、3 级；甲这页有缺口、还没连续做错两次，第 4 级（答案）不给
    done = sse(post(a, "ask", page_id=PAGE, message=QUESTION).text).get("done") or {}
    levels = [(sse(post(a, "ask", page_id=PAGE, hint=True).text).get("done") or {}).get("hint_level") for _ in range(3)]
    fourth = post(a, "ask", page_id=PAGE, hint=True).status_code
    row("问学伴：回答并猜出误区", (done.get("misconception") or {}).get("code") == "MIS-RAG-005-01", f"猜的误区 {done.get('misconception')}")
    row("提示逐级给、不越级", levels == [1, 2, 3] and fourth == 409, f"给到 {levels} 级，再要第 4 级 → {fourth}")

    # 第四幕 错题回顾：昨天 002 做错进了错题本，今天到期，出一道变式题，做对换到第 2 盒
    items = a.get("/api/reviews").json()["items"]
    q = post(a, f"reviews/{items[0]['mistake_id']}/variant").json() if items else {}
    m = post(a, f"reviews/{items[0]['mistake_id']}/answer", item_hash=q.get("item_hash"), option=pick(q, "KP-RAG-002", True)).json().get("mistake", {}) if q.get("options") else {}
    row("错题回顾出变式题", [i["kp_id"] for i in items] == ["KP-RAG-002"] and m.get("box") == 2,
        f"今天到期 {[i['kp_id'] for i in items]}，变式题做对后第 {m.get('box')} 盒")

    # 第五幕 我的记录：看画像和记忆；“我其实会了”要做验证题；导出；删掉刚才提问的原话
    me = a.get("/api/me").json()
    qa = (me["memories"]["qa"] or [{}])[0]
    corr = post(a, "me/corrections", kp_id="KP-RAG-005", direction="higher").json()
    probe = corr.get("question") or {}
    res = post(a, "me/corrections/KP-RAG-005/answer", item_hash=probe.get("item_hash"), option=pick(probe, "KP-RAG-005", True)).json() if probe else {}
    export = a.get("/api/me/export")
    removed = post(a, "me/forget", kind="qa", key=qa.get("id"), raw_only=True).json().get("removed")
    raw_after = (a.get("/api/me").json()["memories"]["qa"] or [{}])[0].get("question_raw")
    row("我的记录：查看、更正要验证、导出、删除",
        len(me["kps"]) == len(COURSE.kps) and qa.get("question_raw") == QUESTION and res.get("result") == "correct"
        and export.status_code == 200 and "attachment" in export.headers.get("content-disposition", "") and removed == 1 and raw_after is None,
        f"{len(me['kps'])} 个知识点；验证题 {res.get('result')}（{res.get('status')}）；导出 {export.status_code}；删原话 {removed} 条")

    # 第六幕 上报：选标准档 → 预览（草稿合契约、没有自由文本）→ 登录、首次改密 → 确认发送，中枢收下
    sid = STUDENTS["甲"]["sid"]
    post(a, "account/tier", tier="standard")
    view = post(a, "report/S02/preview").json()
    draft = json.loads((data / "a" / "_reports" / "drafts" / "S02.json").read_text(encoding="utf8"))
    schema = json.loads((REPO / "contracts" / "report.schema.json").read_text(encoding="utf8"))
    bad = [e.message for e in jsonschema.Draft7Validator(schema).iter_errors(draft)]
    row("上报预览只含统计字段", not bad and QUESTION not in json.dumps(draft, ensure_ascii=False) and bool(view.get("lines")),
        f"契约问题 {len(bad)} 条，提问原话{'出现' if QUESTION in json.dumps(draft, ensure_ascii=False) else '没出现'}在报告里")
    first = post(a, "account/login", student_id=sid, password=initial.get(sid, "")).json().get("must_change_password")
    post(a, "account/password", old_password=initial.get(sid, ""), new_password="Demo#Personal2026")
    state = post(a, "report/S02/confirm", report_id=view.get("report_id")).json()
    row("登录改密后发送，中枢收下", first is True and len(state.get("sent", [])) == 1 and not state.get("pending"),
        f"首次登录要改密 {first}；已送达 {len(state.get('sent', []))} 份，待发 {len(state.get('pending', []))} 份")

    missing = [p for p, page in COURSE.pages.items() if "course:answer" not in (wb.REPO / page["file"]).read_text(encoding="utf8")]
    row("主课每页都派发作答事件", not missing, f"{len(COURSE.pages)} 页，缺 {missing or '无'}")


def check():
    """彩排自检：在本进程里起中枢（临时库）和两个工作台（替身学伴），照讲稿走一遍、逐项打勾。返回是否全部通过。"""
    rows, delay, si.DELAY = [], si.DELAY, 0                                          # 替身不用一段段停

    def row(item, ok, detail):
        rows.append(ok)
        print(f"  {'✓' if ok else '✗'} {item}：{detail}", flush=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = pathlib.Path(tmp)
        svc, send = local_hub(tmp)
        hub = wb.hb.Hub("http://hub.local", send=send)
        token = hub.login(*TEACHER)["token"]
        align(svc, hub, token, f"v{COURSE.version}")
        initial, c = roster(hub, token), {}
        try:
            for who, st in STUDENTS.items():
                seed(tmp / st["dir"], who)
                app = wb.create_app(data_dir=tmp / st["dir"], tutor=si.write, chat=si.chat, hub=wb.hb.Hub("http://hub.local", send=send))
                c[who] = (TestClient(app, base_url="http://127.0.0.1:18090"), app)
            scenes(c, tmp, initial, row)
        finally:
            for _, app in c.values():
                app.state.events.open().close()
            svc.store.conn.close()
            si.DELAY = delay
    print(f"{sum(rows)} / {len(rows)} 项通过\n" + ("通过" if rows and all(rows) else "不通过"), flush=True)
    return bool(rows) and all(rows)


# ---------- 真起服务 ----------
def busy(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait_ready(url, proc, log, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            sys.exit(f"没起来，看日志 {log}")
        try:
            urllib.request.urlopen(url, timeout=1).close()
            return
        except OSError:
            time.sleep(0.4)
    sys.exit(f"{timeout} 秒内没有就绪：{url}，看日志 {log}")


def main():
    ap = argparse.ArgumentParser(description="个性化学习主线演示：两个模拟学生各开一个工作台")
    ap.add_argument("--hermes", metavar="PYTHON", default=os.environ.get("HERMES_PYTHON"), help="Hermes 环境的 python（真学伴；也可设 HERMES_PYTHON）")
    ap.add_argument("--tutor", metavar="URL", help="连已经起好的学伴服务，不再自己起")
    ap.add_argument("--standin", action="store_true", help="用替身学伴（不连模型）")
    ap.add_argument("--hub", metavar="URL", help="三端演示的中枢地址，如 http://127.0.0.1:8000；不给就只能预览上报")
    ap.add_argument("--keep", action="store_true", help="沿用上次的数据，不清空重灌")
    ap.add_argument("--port-a", type=int, default=STUDENTS["甲"]["port"])
    ap.add_argument("--port-b", type=int, default=STUDENTS["乙"]["port"])
    ap.add_argument("--tutor-port", type=int, default=18100)
    ap.add_argument("--check", action="store_true", help="彩排自检后退出（替身、不要密钥、不开端口）")
    args = ap.parse_args()
    if args.check:
        return 0 if check() else 1
    if importlib.util.find_spec("uvicorn") is None:
        sys.exit("这个 Python 没装 uvicorn：换跑工作台的那个 Python（本机是 D:/conda-envs/project/python.exe）")
    if not (args.standin or args.tutor or args.hermes):
        sys.exit("真学伴要 Hermes 环境的 python：加 --hermes <路径>（或设 HERMES_PYTHON）；没有就加 --standin 用替身")
    if args.hermes and not (args.standin or args.tutor) and not os.environ.get("DEEPSEEK_API_KEY"):
        sys.exit("没读到 DEEPSEEK_API_KEY：在新开的 PowerShell 窗口里跑（用户环境变量要新窗口才读得到），或者加 --standin")
    ports = {"甲": args.port_a, "乙": args.port_b}
    taken = [p for p in [*ports.values(), *([args.tutor_port] if args.hermes and not (args.standin or args.tutor) else [])] if busy(p)]
    if taken:
        sys.exit(f"端口 {taken} 被占了：用 --port-a / --port-b / --tutor-port 换一个")

    passwords, warnings = {}, []
    if args.hub:
        hub = wb.hb.Hub(args.hub)
        try:
            token = hub.login(*TEACHER)["token"]
            latest = hub.course_version(token, COURSE.id).get("latest_tag")
            passwords = roster(hub, token) if not args.keep else {}
        except (wb.hb.HubError, OSError) as e:
            sys.exit(f"连不上中枢 {args.hub}，或教师账号不对（{e}）：先起 demo/run_demo.py")
        if latest != f"v{COURSE.version}":
            warnings.append(f"中枢的课程版本是 {latest}，课件是 v{COURSE.version}：上报会被版本闸拒收（run_demo.py 起中枢时会发布对齐的版本）")
    else:
        warnings.append("没给 --hub：上报只能预览，不能登录、发送（要发送先起 demo/run_demo.py，再加 --hub http://127.0.0.1:8000）")

    if not args.keep or not DATA.exists():
        shutil.rmtree(DATA, ignore_errors=True)
        for who, st in STUDENTS.items():
            seed(DATA / st["dir"], who)
        print(f"已灌好甲、乙的学习记录（{DATA}）", flush=True)
    (DATA / "logs").mkdir(parents=True, exist_ok=True)

    procs, tutor = [], ["--standin"] if args.standin else ["--tutor", args.tutor] if args.tutor else None
    try:
        if tutor is None:
            print("正在起学伴服务（Hermes + DeepSeek），要十几秒……", flush=True)
            try:
                proc, url = hm.start(args.hermes, DATA, port=args.tutor_port)
            except hm.TutorError as e:
                sys.exit(f"{e}；可以加 --standin 用替身")
            procs.append(proc)
            tutor = ["--tutor", url]
        for who, st in STUDENTS.items():
            log = DATA / "logs" / f"{st['dir']}.log"
            cmd = [sys.executable, str(WB / "workbench.py"), "--port", str(ports[who]), "--data", str(DATA / st["dir"]), *tutor,
                   *(["--hub", args.hub] if args.hub else [])]
            procs.append(subprocess.Popen(cmd, cwd=WB, stdout=open(log, "a", encoding="utf8"), stderr=subprocess.STDOUT,
                                          env={**os.environ, "PYTHONUTF8": "1"}))
            wait_ready(f"http://127.0.0.1:{ports[who]}/", procs[-1], log)

        print("\n" + "=" * 64)
        for who, st in STUDENTS.items():
            account = f"   学号 {st['sid']} / 初始密码 {passwords[st['sid']]}" if st["sid"] in passwords else ""
            print(f"  {who}（{st['note']}）  http://127.0.0.1:{ports[who]}{account}")
        print(f"  学伴          {'替身（不连模型）' if args.standin else tutor[1]}")
        for w in warnings:
            print(f"\n  ⚠ {w}")
        print("=" * 64 + "\n讲稿见 demo/讲稿_个性化学习.md。按 Ctrl+C 结束。", flush=True)
        while all(p.poll() is None for p in procs):
            time.sleep(1)
        print(f"有服务意外退出，看日志 {DATA / 'logs'}（学伴服务的在 {DATA / '_hermes' / 'tutor.log'}）")
        return 1
    except KeyboardInterrupt:
        print("\n正在关闭……")
        return 0
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    sys.exit(main())
