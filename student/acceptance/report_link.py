"""第 14 周进度上报联调：六个模拟学生各开一个工作台，连真的课程服务（成员 C 的 services/course-mcp），走完
导入名单 → 首次登录改密 → 选档位 → 学习 → 预览确认 → 断网排队与补报 → 去重 → 教师看班级视图 → 学生清空自己在服务上的数据，
逐项对照任务书 3.3 第 14 周“report_progress 联调通过（含预览、档位、离线补报）”与 4.4 的口径。

    python student/acceptance/report_link.py                          # 课程服务在本进程里起（临时库、不开端口），CI 跑这个
    python student/acceptance/report_link.py --hub http://127.0.0.1:8000
        # 连已经起好的课程服务（真 HTTP）；教师账号读环境变量 COURSE_MCP_ADMIN_USER / COURSE_MCP_ADMIN_PASSWORD
"""
import argparse
import collections
import importlib.util
import itertools
import json
import os
import pathlib
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "workbench"))
import workbench as wb  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from simulate import report  # noqa: E402

SERVICE = wb.REPO / "services" / "course-mcp"
COURSE = wb.co.Course(wb.REPO)
TAG, NEW = f"v{COURSE.version}", "LinkPass2026"
NEXT = "v{}.{}.{}".format(*COURSE.version.split(".")[:2], int(COURSE.version.split(".")[2]) + 1)
SECRET = "我其实不太懂为什么要先检索"                     # 学生问题的原话：只进本机问答记忆
WRITE = {"X-Workbench": "1"}
S01 = [p for p in COURSE.pages if p.startswith("PG-S01")]
_n = itertools.count()


class Line:
    """工作台到课程服务的那根线：down = True 就像拔了网线。"""

    def __init__(self, send):
        self.inner, self.down = send, False

    def send(self, *args):
        if self.down:
            raise ConnectionRefusedError("拔了网线")
        return self.inner(*args)


def local_hub(tmp):
    """在本进程里起课程服务：临时库，经 TestClient 收发。返回 (服务模块, 收发函数)。"""
    old = os.environ.get("COURSE_MCP_DB")
    os.environ["COURSE_MCP_DB"] = str(tmp / "hub.db")
    sys.path.insert(0, str(SERVICE))
    spec = importlib.util.spec_from_file_location(f"course_hub_link_{next(_n)}", SERVICE / "app.py")
    svc = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(svc)
    finally:
        os.environ.pop("COURSE_MCP_DB") if old is None else os.environ.update(COURSE_MCP_DB=old)
    http = TestClient(svc.app)

    def send(method, url, headers, body, timeout):
        r = http.request(method, "/" + url.split("://", 1)[1].split("/", 1)[1], headers=headers, content=body)
        return r.status_code, r.content
    return svc, send


class Student:
    def __init__(self, data_dir, sid, line, base):
        self.sid, self.line = sid, Line(line)
        app = wb.create_app(data_dir=data_dir, hub=wb.hb.Hub(base, send=self.line.send))
        self.c, self.app, self.box = TestClient(app, base_url="http://127.0.0.1:18090"), app, data_dir / "_reports"

    def post(self, path, **body):
        return self.c.post(f"/api/{path}", json=body, headers=WRITE).json()

    def study(self, pages, results):
        """每页进去、即学即测做 3 次（有效证据满 3 次画像才定档）、离开。"""
        for page, result in zip(pages, results):
            act = f"ACT-{page[3:6]}-{page[-3:]}"
            self.post("events", page_id=page, op="page_enter")
            for _ in range(3):
                self.post("events", page_id=page, op="answer", activity_id=act, result=result,
                          **({"misconception": COURSE.kps[COURSE.pages[page]["kp"]]["misconceptions"][0]["code"]} if result != "correct" else {}))
            self.post("events", page_id=page, op="page_leave", duration_s=300)

    def send(self, session="S01"):
        """预览后确认；返回 (草稿原文, 确认后的发件箱状态)。"""
        view = self.post(f"report/{session}/preview")
        draft = json.loads((self.box / "drafts" / f"{session}.json").read_text(encoding="utf8"))
        return draft, self.post(f"report/{session}/confirm", report_id=view["report_id"])


def align(svc, teacher, token, tag, migration_required=False):
    """把本进程里起的课程服务的当前版本设成 tag。#104 以前版本写死在 app.py 的 COURSE 常量里（联调记录里的发现 1），直接改；
    #104 以后由教师发布（POST /admin/course/versions），只能往上发。两种都认，合不合 #104 都能跑。"""
    if hasattr(svc, "COURSE"):
        svc.COURSE["latest_tag"] = tag
    else:
        teacher.call("POST", "/admin/course/versions", token, {"tag": tag, "changelog": "联调", "migration_required": migration_required})


def scenarios(rows, tmp, hub_url=None):
    svc, line = (None, wb.hb._urllib) if hub_url else local_hub(tmp)
    base = hub_url or "http://hub.local"
    teacher = wb.hb.Hub(base, send=line)
    t = teacher.login(os.environ.get("COURSE_MCP_ADMIN_USER", "teacher"), os.environ.get("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345"))["token"]
    if svc:                       # 课程服务的版本先对上课程包
        align(svc, teacher, t, TAG)
    view = lambda: {k["kp_id"]: k for k in teacher.call("GET", f"/tools/get_class_view?course_id={COURSE.id}", t)["kp_stats"]}  # noqa: E731
    row = lambda item, who, expect, got: rows.append({"item": item, "who": who, "expect": expect, "got": got, "ok": expect == got})  # noqa: E731
    stamp = time.strftime("%m%d%H%M%S")
    ids = [f"T{stamp}{i}" for i in range(6)]
    initial = {c["student_id"]: c["initial_password"] for c in teacher.call(
        "POST", "/admin/roster", t, {"students": [{"student_id": s, "name": f"联调{i}", "class_name": "联调"} for i, s in enumerate(ids)]})["created"]}
    students = [Student(tmp / s, s, line, base) for s in ids]
    sent, before = [], view()
    try:
        firsts = [s.post("account/login", student_id=s.sid, password=initial[s.sid])["must_change_password"] for s in students]
        for i, s in enumerate(students):
            s.post("account/tier", tier="minimal" if i == 1 else "standard")
            s.study(S01[: 2 + i % 3], ["correct", "incorrect", "correct", "partial"][i % 2:])
            s.app.state.events.open().add_qa(kp_id="KP-RAG-001", question_summary=SECRET, resolved=False)
        draft, early = students[0].send()                                   # 还没改初始密码就确认
        after = [s.post("account/password", old_password=initial[s.sid], new_password=NEW)["must_change_password"] for s in students]
        late = students[0].post("report/flush")
        row("首次登录先改密", "全部 6 人", [[True] * 6, [False] * 6, "LOCAL-403-05", 1],
            [firsts, after, early["last"]["error"]["code"], late["last"]["sent"]])
        sent.append(draft)

        students[2].line.down = True                                        # 断网确认 → 待发；来网补报
        draft, offline = students[2].send()
        students[2].line.down = False
        back = students[2].post("report/flush")
        row("离线补报", students[2].sid, [1, "OFFLINE", 0, 1], [len(offline["pending"]), offline["last"]["error"]["code"],
                                                                  len(back["pending"]), back["last"]["sent"]])
        sent.append(draft)
        for i in (1, 3, 4, 5):
            sent.append(students[i].send()[0])
        students[5].study(["PG-S02-001"], ["incorrect"])
        sent.append(students[5].send("S02")[0])

        got = {r["report_id"]: r for s in students for r in teacher.call("GET", f"/admin/students/{s.sid}/export", t)["reports"]}
        row("预览即所发", "全部", f"{len(sent)} 份与草稿逐字相同", f"{sum(got.get(d['report_id']) == d for d in sent)} 份与草稿逐字相同")
        row("两档", f"{students[1].sid}（最少）/ 其余（标准）", [True, True],
            [all(set(k) == {"kp_id", "state"} for k in got[sent[2]["report_id"]]["kp_stats"]),
             all("attempts" in k for d in sent if d["tier"] == "standard" for k in d["kp_stats"])])
        row("只含统计字段", "全部", False, SECRET in json.dumps(list(got.values()), ensure_ascii=False))

        item = next((students[3].box / "sent").glob("*.json"))              # 发出去了、没来得及记成已发就断电：再发一次
        wb.rv.save_json(students[3].box / "outbox" / item.name, json.loads(item.read_text(encoding="utf8")))
        item.unlink()
        again = students[3].post("report/flush")
        row("report_id 去重", students[3].sid, ["DATA-409-01", 1], [again["sent"][-1]["note"][:11],
            len(teacher.call("GET", f"/admin/students/{students[3].sid}/export", t)["reports"])])

        cv, s01 = view(), [k for k in COURSE.kps if COURSE.kps[k].get("session") == "S01"]
        counts = collections.Counter(k["state"] for d in sent if d["session_id"] == "S01" for k in d["kp_stats"])   # 每人一份 S01
        dist = collections.Counter()
        for kp in s01:
            dist.update({st: n - before.get(kp, {}).get("distribution", {}).get(st, 0) for st, n in cv[kp].get("distribution", {}).items()})
        row("班级视图", "教师", [[6] * 4, True, dict(counts)],
            [[cv[k]["students"] - before.get(k, {}).get("students", 0) for k in s01], cv["KP-RAG-005"]["suppressed"], {k: v for k, v in dist.items() if v}])

        if svc:                 # 版本对不上 → 拒收、进“没被接收”、不重发。放在最后：#104 以后版本只能往上发，发了要迁移的新版，旧版上报一律拒收
            align(svc, teacher, t, "v0.1.0") if hasattr(svc, "COURSE") else align(svc, teacher, t, NEXT, migration_required=True)
            _, refused = students[4].send()
            row("课程版本闸", students[4].sid, ["DATA-422-03", []],
                [(refused["rejected"] or [{"note": "收了"}])[0]["note"][:11], students[4].post("report/flush")["pending"]])
        else:
            row("课程版本闸", "课程服务", TAG, teacher.call("GET", f"/tools/get_course_version?course_id={COURSE.id}", t)["latest_tag"])

        for s in students:
            s.post("account/delete-data", confirm=True)
        cleared = view()
        row("我的数据（清空）", "全部 6 人", [[0] * 6, [0] * 4],
            [[len(s.c.get("/api/account/export").json()["reports"]) for s in students],
             [cleared.get(k, {}).get("students", 0) - before.get(k, {}).get("students", 0) for k in s01]])
    finally:
        for s in students:
            s.app.state.events.learner and s.app.state.events.learner.close()
        if svc:
            svc.store.conn.close()


def run(hub_url=None):
    rows = []
    with tempfile.TemporaryDirectory(prefix="report-link-", ignore_cleanup_errors=True) as tmp:
        scenarios(rows, pathlib.Path(tmp), hub_url)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="进度上报联调")
    parser.add_argument("--hub", help="已经起好的课程服务地址；不给就在本进程里起一个")
    out = run(parser.parse_args().hub)
    print(report(out))
    sys.exit(0 if all(r["ok"] for r in out) else 1)
