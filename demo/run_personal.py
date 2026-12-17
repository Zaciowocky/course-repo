"""第 17 周展示「个性化学习主线」：两个画像不同的模拟学生各开一个工作台，放映同一门课，并排演示“同一页课件，各学各的”。

    python demo/run_personal.py --hermes D:/conda-envs/hermes/python.exe   # 真学伴（Hermes + DeepSeek，先设好 DEEPSEEK_API_KEY）
    python demo/run_personal.py --standin                                    # 替身学伴：不连模型，没密钥或断网时兜底
    python demo/run_personal.py --check                                      # 彩排自检：替身、不要密钥、不开端口，走完每一步，最后一行「通过」

课程是《从大模型到 ChatGPT》（courses/llm-chatgpt，放映模式）。昨天两人都学了第 1、2 章：
甲第 2 章错了两次、都把 system prompt 当成硬约束；乙全做对，还做对一道迁移题。昨天的题是本文件里手写的（ITEMS），今天的由学伴现写。
一条命令起好课程服务（中枢，这门课自己的一份）、学伴、两个工作台，并让学伴先备好要演的几页。每次启动都清空重灌（--keep 沿用上次的），
数据在 demo/.data-personal/（不进 git）。按 Ctrl+C 一起关掉。要用装了 uvicorn 的 Python 跑；--check 不用。讲稿见 demo/讲稿_个性化学习.md。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

REPO = pathlib.Path(__file__).resolve().parents[1]
WB = REPO / "student" / "workbench"
sys.path[:0] = [str(WB), str(REPO / "student" / "acceptance")]
import workbench as wb  # noqa: E402
import ask as ak  # noqa: E402
import hermes as hm  # noqa: E402
import standin as si  # noqa: E402
import jsonschema  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from report_link import local_hub  # noqa: E402

COURSE_DIR = REPO / "courses" / "llm-chatgpt"
COURSE = wb.co.Course(COURSE_DIR)
DATA = REPO / "demo" / ".data-personal"
WRITE = {"X-Workbench": "1"}
TEACHER = (os.environ.get("COURSE_MCP_ADMIN_USER", "teacher"), os.environ.get("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345"))
HUB_ENV = {"COURSE_MCP_COURSE_ID": COURSE.id, "COURSE_MCP_INITIAL_CHANGELOG": "首版：从大模型到 ChatGPT 完整课件"}
KP, HARD = "KP-LLM-002", "MIS-LLM-002-02"                        # 第 2 章；误区：以为 system prompt 是模型不敢违反的硬约束
CHAPTER, PAGE, ASK_PAGE = "PG-S01-013", "PG-S01-017", "PG-S01-028"  # 第 2 章第一页；“system prompt 没有任何特权”；“那把窗口做到一百万，不就都解决了？”
QUESTION = "把窗口做到一百万，不就什么都能记住了吗？为什么还要检索？"     # 两人问同一句；原话只进本机问答记忆，不能出现在上报里
READY = [(CHAPTER, "insert_slide"), (PAGE, "explain_pack"), (ASK_PAGE, "explain_pack")]   # 开场前让学伴先备好的
STUDENTS = {   # answers：{昨天做题的页: 每道题选哪个误区，None 是做对}；transfer：再做对一道迁移题
    "甲": {"dir": "a", "sid": "2026011", "port": 18094, "note": "第 2 章有缺口", "transfer": False,
           "profile": {"goal": "pass", "depth": "overview", "explain_pref": ["example", "analogy"]},
           "answers": {"PG-S01-009": [None, None, None], "PG-S01-014": [HARD, None, HARD]}},
    "乙": {"dir": "b", "sid": "2026012", "port": 18095, "note": "第 1、2 章都会了", "transfer": True,
           "profile": {"goal": "build", "depth": "deep", "explain_pref": ["code"]},
           "answers": {"PG-S01-009": [None, None, None], "PG-S01-014": [None, None, None]}},
}
ITEMS = {      # 昨天做的题：(题干, 正确选项, [(错误选项, 误区)])
    "KP-LLM-001": [
        ("昨天你告诉聊天机器人自己叫小林，今天新开一个对话，它却不知道。从模型本身看，原因是什么？", "两次调用之间模型什么都不留，这次没人把昨天的记录递给它",
         [("模型记住了，只是这次没想起来", "MIS-LLM-001-02"), ("模型隔一天会自动清空记忆", "MIS-LLM-001-02")]),
        ("大模型对外只开了一个口子，是什么？", "给它一串 token，它返回下一个 token 的概率分布",
         [("聊天、搜索、写代码各有一个函数", "MIS-LLM-001-03"), ("一个会自己保存历史的会话", "MIS-LLM-001-02")]),
        ("ChatGPT 和里面的大模型是什么关系？", "模型只是其中一个工位，外面还有一整套系统",
         [("ChatGPT 就是大模型，两个名字一回事", "MIS-LLM-001-01"), ("模型负责全部功能，外面只是一个网页", "MIS-LLM-001-01")])],
    KP: [
        ("系统提示里写了“绝不能透露内部规则”，用户多问几句，它还是说了。最可能的原因是什么？", "系统提示只是拼在最前面的一段文本，靠训练出来的倾向生效",
         [("系统提示是模型不敢违反的命令，这次一定是程序出了故障", HARD), ("模型没有切换到对话模式", "MIS-LLM-002-01")]),
        ("模型答完一句就停下，没有接着替用户说话，是因为什么？", "它吐出了结束 token，外面的循环看到就停",
         [("模型自己知道话说完了", "MIS-LLM-002-03"), ("对话模式规定一次只能说一句", "MIS-LLM-002-01")]),
        ("要保证用户绝对看不到某份内部资料，哪种做法靠得住？", "不把它放进上下文，或者由模型外面的程序拦下",
         [("在系统提示里写明禁止透露，模型就不会违反", HARD), ("让模型自己判断什么时候该停", "MIS-LLM-002-03")])],
}
TRANSFER = ("客服机器人的退款上限写在系统提示里：“最多退 200 元”。要让这个上限真正守得住，该怎么改？", "在执行退款的程序里检查金额，超过 200 元就拒绝",
            [("在系统提示里把这句话重复三遍", HARD), ("把模型切换到严格模式", "MIS-LLM-002-01")])


def item(row, kind, transfer=False):
    stem, right, wrong = row
    block = {"type": "choice", "item_kind": kind, "is_transfer": transfer, "stem": stem, "explanation": f"<p>{right}。</p>",
             "options": [{"text": right, "correct": True}] + [{"text": t, "correct": False, "misconception": m} for t, m in wrong]}
    return {**block, "item_hash": wb.co.item_hash(block)}


def yesterday(brief):
    """灌“昨天”的数据用：题都取自 ITEMS / TRANSFER，不连学伴。"""
    w = brief["write"]
    if brief["task"] == "diagnostic":
        return item(TRANSFER, "diagnostic", True)
    blocks = [item(row, w["item_kind"], w["is_transfer"]) for row in ITEMS[brief["overlay"]["kp_id"]][:w["questions"]]]
    return {"title": "这页不懂？先做几道题", "sources": w["sources"][:1], "blocks": blocks}


def post(client, path, **body):
    return client.post(f"/api/{path}", json=body, headers=WRITE)


def do_pack(client, page, picks):
    """翻到这一页，点“这页不懂”，做题包里的题。picks：每题选哪个误区，None 是做对。返回题包。"""
    ov = post(client, "deck/prepare", page_id=page, kind="explain_pack").json()["overlay"]
    post(client, "events", page_id=page, op="page_enter")
    post(client, "events", page_id=page, op="overlay_reveal")
    for block, code in zip([b for b in ov["blocks"] if b["type"] == "choice"], picks):
        option = next((i for i, o in enumerate(block["options"]) if (o.get("misconception") == code if code else o["correct"])), 0)
        post(client, "events", page_id=page, op="answer", overlay_id=ov["id"], item_hash=block["item_hash"], option=option)
    post(client, "events", page_id=page, op="page_leave", duration_s=240)
    return ov


def seed(data_dir, who):
    """按“昨天”的时间灌第 1、2 章的学习记录：和在放映页上点一样经工作台接口记，判错的自动进错题本、今天到期复习。"""
    st, then = STUDENTS[who], datetime.now(timezone.utc) - timedelta(days=1)
    app = wb.create_app(COURSE_DIR, data_dir, tutor=yesterday)
    learner = app.state.events.open()
    learner.now = lambda: then.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    try:
        post(c, "me/profile", **st["profile"]).raise_for_status()
        for page, picks in st["answers"].items():
            do_pack(c, page, picks)
        if st["transfer"]:                                       # “我其实会了”的验证题：是一道迁移题，做对
            q = post(c, "me/corrections", kp_id=KP, direction="higher").json()["question"]
            right = next(o["i"] for o in q["options"] if o["text"] == TRANSFER[1])
            post(c, f"me/corrections/{KP}/answer", item_hash=q["item_hash"], option=right).raise_for_status()
    finally:
        learner.close()


def roster(hub):
    """教师把甲、乙加进花名册，版本对上课件；已经有的重置成新的初始密码。返回 ({学号: 初始密码}, 教师令牌)。"""
    token, tag = hub.login(*TEACHER)["token"], f"v{COURSE.version}"
    if hub.course_version(token, COURSE.id).get("latest_tag") != tag:
        hub.call("POST", "/admin/course/versions", token, {"tag": tag, "changelog": "演示：与课件对齐"})
    rows = [{"student_id": st["sid"], "name": f"{who}同学", "class_name": "放映演示班"} for who, st in STUDENTS.items()]
    out = hub.call("POST", "/admin/roster", token, {"students": rows, "reset_existing": True})
    return {r["student_id"]: r["initial_password"] for r in out["created"] + out["reset"]}, token


# ---------- 彩排自检 ----------
def ask(client, page, **body):
    """问学伴或要提示：返回 (状态码, 最后一条 done 的数据)。"""
    r = post(client, "ask", page_id=page, **body)
    done = [c.split("data: ", 1)[1] for c in r.text.split("\n\n") if c.startswith("event: done")]
    return r.status_code, json.loads(done[-1]) if done else {}


def scenes(c, data, hub, initial, token, row):
    """照讲稿的顺序走一遍。c：{甲 / 乙: (TestClient, app)}。"""
    a, b = c["甲"][0], c["乙"][0]
    learner = {who: app.state.events.open() for who, (_, app) in c.items()}
    state = lambda who: learner[who].get_kp_state(kp_ids=[KP])["items"][0]  # noqa: E731

    row("昨天学完，两人第 2 章的档位不同", (state("甲")["state"], state("乙")["state"]) == ("gap", "transfer"),
        f"甲 {state('甲')['state']}，乙 {state('乙')['state']}")

    # 第一幕 同一页后面，甲多一张学伴插页
    ins = {who: post(cl, "deck/prepare", page_id=CHAPTER, kind="insert_slide").json() for who, (cl, _) in c.items()}
    extra = {who: "学伴补充 · 为你加的一页" in cl.get("/deck/frame").text for who, (cl, _) in c.items()}
    row("只给甲插页", ins["甲"].get("outcome") == "saved" and extra == {"甲": True, "乙": False}, f"放映里有没有插页 {extra}")

    # 第二幕 同一页点“这页不懂”：甲 3 道巩固题、先对着那个误区；乙 1 道迁移题。甲只做第一题，又选了那个误区
    before = state("甲")["evidence_count"]
    packs = {"甲": do_pack(a, PAGE, [HARD]), "乙": do_pack(b, PAGE, [None])}
    got = {who: [(q["item_kind"], q["is_transfer"]) for q in ov["blocks"] if q["type"] == "choice"] for who, ov in packs.items()}
    problems = [p for ov in [ins["甲"].get("overlay"), *packs.values()] if ov for p in wb.co.check(ov, COURSE)]
    row("同一页题包不同、都过检查器", got == {"甲": [("followup", False)] * 3, "乙": [("followup", True)]} and not problems
        and packs["甲"]["trigger"].get("misconception") == HARD, f"{ {w: len(v) for w, v in got.items()} } 道，检查器问题 {len(problems)} 条")
    row("做题结果进画像", (state("甲")["evidence_count"], state("甲")["state"]) == (before + 1, "gap"), f"甲第 2 章的有效作答 {before} → {state('甲')['evidence_count']} 次")

    # 第三幕 两人问同一句话：带给学伴的画像不同；要提示时逐级给，有缺口的不直接给答案
    done = [ask(cl, ASK_PAGE, message=QUESTION)[1] for cl in (a, b)]
    about = {who: hm.about_student(ak.Tools(x), COURSE, COURSE.kps["KP-LLM-003"]) for who, x in learner.items()}
    weak = {who: v["weak_prerequisites"] for who, v in about.items()}
    row("同一个问题，带的画像不同", all(d.get("qa_id") for d in done) and weak == {"甲": [COURSE.kps[KP]["title"]], "乙": []}
        and about["甲"]["explain_pref"] != about["乙"]["explain_pref"], f"先修缺口 {weak}")
    levels = [ask(a, PAGE, hint=True) for _ in range(4)]
    row("提示逐级给、不越级", [d.get("hint_level") for _, d in levels[:3]] == [1, 2, 3] and levels[3][0] == 409, f"第 4 级 → {levels[3][0]}")

    # 第四幕 错题回顾：昨天错的两道今天到期，做一道变式题，做对换到第 2 盒；乙没有
    due = {who: cl.get("/api/reviews").json()["items"] for who, (cl, _) in c.items()}
    box = None
    if due["甲"]:
        mid = due["甲"][0]["mistake_id"]
        q = post(a, f"reviews/{mid}/variant").json()
        right = next((o["i"] for o in q.get("options", []) if o["text"] in COURSE.kps[KP]["objectives"]), 0)
        box = post(a, f"reviews/{mid}/answer", item_hash=q.get("item_hash"), option=right).json().get("mistake", {}).get("box")
    row("错题回顾出变式题", [m["kp_id"] for m in due["甲"]] == [KP, KP] and not due["乙"] and box == 2,
        f"今天到期 甲 {len(due['甲'])} 道、乙 {len(due['乙'])} 道，变式题做对后第 {box} 盒")

    # 第五幕 我的记录：看得到、能导出、能删原话
    me = a.get("/api/me").json()
    qa, export = (me["memories"]["qa"] or [{}])[0], a.get("/api/me/export")
    post(a, "me/forget", kind="qa", key=qa.get("id"), raw_only=True)
    after = (a.get("/api/me").json()["memories"]["qa"] or [{}])[0].get("question_raw")
    row("我的记录：查看、导出、删原话", len(me["kps"]) == len(COURSE.kps) and qa.get("question_raw") == QUESTION and export.status_code == 200
        and after is None, f"{len(me['kps'])} 个知识点；导出 {export.status_code}；原话{'还在' if after else '已删'}")

    # 第六幕 上报：预览（合契约、没有原话）→ 登录、首次改密 → 发送；老师看得到第 17 页有人点不懂
    sid = STUDENTS["甲"]["sid"]
    post(a, "account/tier", tier="standard")
    view = post(a, "report/S01/preview").json()
    draft = json.loads((data / "a" / "_reports" / "drafts" / "S01.json").read_text(encoding="utf8"))
    schema = json.loads((REPO / "contracts" / "report.schema.json").read_text(encoding="utf8"))
    bad = [e.message for e in jsonschema.Draft7Validator(schema).iter_errors(draft)]
    row("上报预览只含统计字段", not bad and bool(view.get("lines")) and QUESTION not in json.dumps(draft, ensure_ascii=False), f"契约问题 {len(bad)} 条")
    first = post(a, "account/login", student_id=sid, password=initial[sid]).json().get("must_change_password")
    post(a, "account/password", old_password=initial[sid], new_password="Demo#Personal2026")
    sent = post(a, "report/S01/confirm", report_id=view.get("report_id")).json()
    pages = {p["page_id"]: p for p in hub.call("GET", f"/tools/get_class_view?course_id={COURSE.id}", token)["reading_pages"]}
    row("登录改密后发送，老师看得到哪页有人不懂", first is True and len(sent.get("sent", [])) == 1 and pages.get(PAGE, {}).get("reveals") == 1,
        f"已送达 {len(sent.get('sent', []))} 份；班级视图第 17 页 {pages.get(PAGE)}")


def check():
    """彩排自检：在本进程里起课程服务（临时库）和两个工作台（替身学伴），照讲稿走一遍、逐项打勾。返回是否全部通过。"""
    rows, delay, old = [], si.DELAY, {k: os.environ.get(k) for k in HUB_ENV}
    si.DELAY = 0                                                                     # 替身不用一段段停

    def row(name, ok, detail):
        rows.append(bool(ok))
        print(f"  {'✓' if ok else '✗'} {name}：{detail}", flush=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp, c = pathlib.Path(tmp), {}
        os.environ.update(HUB_ENV)
        try:
            svc, send = local_hub(tmp)
        finally:
            for k, v in old.items():
                os.environ.pop(k) if v is None else os.environ.update({k: v})
        hub = wb.hb.Hub("http://hub.local", send=send)
        try:
            initial, token = roster(hub)
            for who, st in STUDENTS.items():
                seed(tmp / st["dir"], who)
                app = wb.create_app(COURSE_DIR, tmp / st["dir"], tutor=si.write, chat=si.chat, hub=wb.hb.Hub("http://hub.local", send=send))
                c[who] = (TestClient(app, base_url="http://127.0.0.1:18090"), app)
            scenes(c, tmp, hub, initial, token, row)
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


def launch(name, cmd, cwd, url, procs, env=None):
    """起一个服务，日志写 logs/<name>.log，等它能访问。"""
    log = DATA / "logs" / f"{name}.log"
    with open(log, "a", encoding="utf8") as out:
        proc = subprocess.Popen([sys.executable, *cmd], cwd=cwd, stdout=out, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUTF8": "1", **(env or {})})
    procs.append(proc)
    deadline = time.time() + 60
    while proc.poll() is None and time.time() < deadline:
        try:
            urllib.request.urlopen(url, timeout=1).close()
            return
        except OSError:
            time.sleep(0.4)
    sys.exit(f"{name} 没起来，看日志 {log}")


def warm(base, who):
    """让学伴先备好要演的几页；写得不合格会被检查挡下，最多试三次。乙不该有插页，回“不用插页”是正常的。"""
    for page, kind in READY:
        if kind == "insert_slide" and STUDENTS[who]["transfer"]:
            continue
        for _ in range(3):
            req = urllib.request.Request(f"{base}/api/deck/prepare", json.dumps({"page_id": page, "kind": kind}).encode(), {**WRITE, "Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=120).close()
                break
            except (urllib.error.URLError, OSError):
                continue
        else:
            print(f"  ⚠ {who} 的 {page} 没备好，演示时翻到这一页会再试", flush=True)


def main():
    ap = argparse.ArgumentParser(description="个性化学习主线演示：两个模拟学生各开一个工作台")
    ap.add_argument("--hermes", metavar="PYTHON", default=os.environ.get("HERMES_PYTHON"), help="Hermes 环境的 python（真学伴；也可设 HERMES_PYTHON）")
    ap.add_argument("--standin", action="store_true", help="用替身学伴（不连模型）")
    ap.add_argument("--keep", action="store_true", help="沿用上次的数据，不清空重灌")
    ap.add_argument("--port-a", type=int, default=STUDENTS["甲"]["port"])
    ap.add_argument("--port-b", type=int, default=STUDENTS["乙"]["port"])
    ap.add_argument("--tutor-port", type=int, default=18101, help="学伴服务端口（18100 留给平时用的工作台）")
    ap.add_argument("--hub-port", type=int, default=8001, help="课程服务端口（8000 留给三端演示）")
    ap.add_argument("--check", action="store_true", help="彩排自检后退出（替身、不要密钥、不开端口）")
    args = ap.parse_args()
    if args.check:
        return 0 if check() else 1
    if importlib.util.find_spec("uvicorn") is None:
        sys.exit("这个 Python 没装 uvicorn：换跑工作台的那个 Python（本机是 D:/conda-envs/project/python.exe）")
    if not (args.standin or args.hermes):
        sys.exit("真学伴要 Hermes 环境的 python：加 --hermes <路径>（或设 HERMES_PYTHON）；没有就加 --standin 用替身")
    if not args.standin and not os.environ.get("DEEPSEEK_API_KEY"):
        sys.exit("没读到 DEEPSEEK_API_KEY：在新开的 PowerShell 窗口里跑（用户环境变量要新窗口才读得到），或者加 --standin")
    ports = {"甲": args.port_a, "乙": args.port_b}
    taken = [p for p in [*ports.values(), args.hub_port, *([] if args.standin else [args.tutor_port])] if busy(p)]
    if taken:
        sys.exit(f"端口 {taken} 被占了：用 --port-a / --port-b / --tutor-port / --hub-port 换一个")

    fresh, hub, passwords, procs = not (args.keep and DATA.exists()), f"http://127.0.0.1:{args.hub_port}", {}, []
    if fresh and DATA.exists():
        shutil.rmtree(DATA)
    (DATA / "logs").mkdir(parents=True, exist_ok=True)
    try:
        launch("hub", ["-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(args.hub_port)], REPO / "services" / "course-mcp", hub + "/readyz", procs,
               {**HUB_ENV, "COURSE_MCP_DB": str(DATA / "hub.db"), "COURSE_MCP_ADMIN_USER": TEACHER[0], "COURSE_MCP_ADMIN_PASSWORD": TEACHER[1]})
        if fresh:
            passwords = roster(wb.hb.Hub(hub))[0]
            for who, st in STUDENTS.items():
                seed(DATA / st["dir"], who)
            print("已灌好甲、乙昨天的学习记录", flush=True)
        tutor = ["--standin"]
        if not args.standin:
            print("正在起学伴服务（Hermes + DeepSeek），要十几秒……", flush=True)
            try:
                proc, url = hm.start(args.hermes, DATA, port=args.tutor_port)
            except hm.TutorError as e:
                sys.exit(f"{e}；可以加 --standin 用替身")
            procs.append(proc)
            tutor = ["--tutor", url]
        for who, st in STUDENTS.items():
            launch(st["dir"], [str(WB / "workbench.py"), "--course", str(COURSE_DIR), "--port", str(ports[who]), "--data", str(DATA / st["dir"]),
                               "--hub", hub, *tutor], WB, f"http://127.0.0.1:{ports[who]}/", procs)
        print("学伴在备要演的几页……", flush=True)
        for who in STUDENTS:
            warm(f"http://127.0.0.1:{ports[who]}", who)

        print("\n" + "=" * 64)
        for who, st in STUDENTS.items():
            print(f"  {who}（{st['note']}）  http://127.0.0.1:{ports[who]}/deck#{CHAPTER}   学号 {st['sid']} / 初始密码 {passwords.get(st['sid'], '（沿用上次的）')}")
        print(f"  学伴    {'替身（不连模型）' if args.standin else 'Hermes + DeepSeek'}")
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
