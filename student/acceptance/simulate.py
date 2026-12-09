"""第 13 周本地学习闭环整体验收：模拟学生经工作台接口走完整条链路，对照任务书 3.2 阶段③验收标准逐条检查。

    python student/acceptance/simulate.py        # 跑一遍，打印结果表；有不通过的退出码为 1

链路：做 S01 的即学即测 → S02 课前 warm-up → 打开 S02 第一页、做即学即测 → 要补充 → 做补充里的练习 → 往后几十天做错题回顾。
都走工作台的 HTTP 接口（和页面上点按钮一样），学伴用替身：只照 brief 写，补什么、对着哪个误区、能不能写入都由工作台定。
每个模拟学生一个临时数据目录，时钟按天拨，跑完删掉。
"""
import pathlib
import sys
import tempfile
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "workbench"))
import workbench as wb  # noqa: E402

COURSE = wb.co.Course(wb.REPO)
KP_OF = {kp["title"]: k for k, kp in COURSE.kps.items()}
WRITE = {"X-Workbench": "1"}
DAY0 = datetime(2026, 12, 7, 2, tzinfo=timezone.utc)              # 北京时间上午 10 点
PRE_PAGE, PAGE, PRE, KP = "PG-S01-002", "PG-S02-001", "KP-RAG-002", "KP-RAG-005"   # S02 第一页讲 005，它的先修 002 在 S01


def choice(stem, kind, code, transfer=False):
    block = {"type": "choice", "item_kind": kind, "is_transfer": transfer, "stem": f"{stem}，哪种说法对？",
             "options": [{"text": "对的说法", "correct": True, "feedback": "对"},
                         {"text": "误区说法", "correct": False, "misconception": code or "other", "feedback": "这是常见误区"},
                         {"text": "无关说法", "correct": False}],
             "explanation": "<p>回到教学目标再看一遍。</p>"}
    block["item_hash"] = wb.co.item_hash(block)
    return block


def tutor(brief, drop=False):
    """学伴的替身。overlay：一段覆盖要求目标的讲解加一道练习（drop 时故意漏一条目标）；variant / diagnostic：一道单选题。"""
    w = brief["write"]
    if brief["task"] == "overlay":
        ov, covers = brief["overlay"], list(w["must_cover"] or w["objectives"])
        code = (w["misconception"] or {}).get("code")
        practice = choice(f"{w['kp_title']}（{ov['kind']}）", "followup", code, transfer=ov["kind"] == "variant_practice")
        return {"title": w["kp_title"][:40], "sources": w["sources"][:1],
                "blocks": [{"type": "html", "html": f"<p>{w['kp_title']}</p>", "covers": covers[:-1] if drop else covers}, practice]}
    kp, code = (brief["kp"], next(iter(brief["kp"]["misconceptions"]), None)) if brief["task"] == "diagnostic" else (brief["mistake"], None)
    return choice(f"{kp['kp_title']}（第 {len(w['avoid_item_hashes']) + 1} 题）", w["item_kind"], w["misconception_option"] or code)


class Student:
    """一个模拟学生：自己的数据目录、自己的时钟，经工作台接口学习。"""

    def __init__(self, data_dir, name):
        self.name, self.write, self.briefs = name, tutor, []
        app = wb.create_app(data_dir=data_dir, tutor=lambda b: self.briefs.append(b) or self.write(b))
        self.c, self.learner = TestClient(app, base_url="http://127.0.0.1:18090"), app.state.events.open()
        self.learner.tz = timezone(timedelta(hours=8))
        self.day(0)

    def day(self, n):
        ts = (DAY0 + timedelta(days=n)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        self.learner.now = lambda: ts

    def post(self, url, body=None):
        r = self.c.post(url, json=body or {}, headers=WRITE)
        return r.json()

    def check(self, page, result, n=1, code=None):
        """课件里的即学即测做 n 次（页面派发 course:answer → POST /api/events）。"""
        for _ in range(n):
            self.post("/api/events", {"page_id": page, "op": "answer", "activity_id": f"ACT-{page[3:6]}-{page[-3:]}", "result": result,
                                      **({"misconception": code} if code else {})})

    def warmup(self, session, wrong_once=()):
        """做 warm-up：wrong_once 里的知识点第一次选误区选项，其余都答对，直到定下去向。"""
        w, missed = self.post(f"/api/warmup/{session}/start"), set()
        while w["status"] == "asking":
            q = w["questions"][0]
            kp = KP_OF[q["kp_title"]]
            right = kp not in wrong_once or kp in missed
            missed.add(kp)
            pick = next(o["i"] for o in q["options"] if o["text"] == ("对的说法" if right else "误区说法"))
            w = self.post(f"/api/warmup/{session}/answer", {"item_hash": q["item_hash"], "option": pick})["warmup"]
        return w

    def generate(self, page):
        self.post("/api/events", {"page_id": page, "op": "page_enter"})
        return self.post("/api/overlays/generate", {"page_id": page})

    def practice(self, page, ov):
        """做补充里的练习，答对（overlay.js 派发 wb:answer → POST /api/events）。"""
        block = next(b for b in ov["blocks"] if b["type"] == "choice")
        self.post("/api/events", {"page_id": page, "op": "answer", "overlay_id": ov["id"], "item_hash": block["item_hash"], "option": 0})

    def review(self, right):
        """今天的错题回顾：列表里每道都出变式题来做。返回 [(变式题指纹, 换盒后的错题)]。"""
        done = []
        for item in self.c.get("/api/reviews").json()["items"]:
            q = self.post(f"/api/reviews/{item['mistake_id']}/variant")
            pick = next(o["i"] for o in q["options"] if o["text"] == ("对的说法" if right else "误区说法"))
            done.append((q["item_hash"], self.post(f"/api/reviews/{item['mistake_id']}/answer", {"item_hash": q["item_hash"], "option": pick})["mistake"]))
        return done

    def kp(self, kp_id):
        return self.learner.get_kp_state(kp_ids=[kp_id])["items"][0]

    def lesson(self, session):
        return self.learner.get_lesson_state(course_id=COURSE.id, session_id=session)["lesson"]


def where(out):
    """生成结果：存下了就看补的种类、讲哪个知识点、挂哪个节点、对着哪个误区；没存下就是结果名。"""
    ov = out.get("overlay") if out.get("outcome") == "saved" else None
    return (ov["kind"], ov["kp_id"], ov["node_id"], ov["trigger"].get("misconception")) if ov else out.get("outcome")


def coverage(ov):
    kp = COURSE.kps[ov["kp_id"]]
    covers = {c for b in ov["blocks"] for c in b.get("covers", [])}
    return len(set(ov["targets"]) & covers), len(kp["objectives"]) if kp.get("core") else 0


def scenarios(s, rows, overlays):
    """四个模拟学生各一个数据目录；s(name) 给出新学生。"""
    def row(item, who, expect, got):
        rows.append({"item": item, "who": who, "expect": str(expect), "got": str(got), "ok": expect == got})

    def kept(out):
        if out.get("outcome") == "saved":
            overlays.append(out["overlay"])
        return out
    slots = COURSE.pages[PAGE]["slots"]

    new = s("小新：什么都没学过")
    w = new.warmup("S02", wrong_once={PRE})
    row("两层 warm-up", "小新", ("diagnostic", "core"), (w["branch"], w["next"]))
    mistakes = new.learner.search_memory(kinds=["mistakes"], kp_id=PRE)["mistakes"]
    row("事件与记忆库", "小新", ("diagnostic", 4, [PRE]), (new.lesson("S02")["warmup_branch"], len(new.lesson("S02")["warmup_result"]),
                                                        [m["kp_id"] for m in mistakes]))
    row("扩展针对缺口", "小新", "diagnose", new.generate(PAGE)["outcome"])

    pre = s("小补：先修 002 有缺口，本课 005 也错")
    pre.check(PRE_PAGE, "incorrect", 3)
    w = pre.warmup("S02")
    row("两层 warm-up", "小补", ("remedial", [PRE], PAGE), (w["branch"], [r["kp_id"] for r in w["remedial"]], pre.lesson("S02")["return_stack"][-1]["page_id"]))
    pre.check(PAGE, "incorrect", 3)
    row("扩展针对缺口", "小补", ("prerequisite_patch", PRE, slots[0], "other"), where(kept(pre.generate(PAGE))))

    mis = s("小误：先修会了，本课 005 犯误区 MIS-RAG-005-01")
    mis.check(PRE_PAGE, "correct", 3)
    w = mis.warmup("S02")
    row("两层 warm-up", "小误", ("direct", "core"), (w["branch"], w["next"]))
    mis.check(PAGE, "incorrect", 3, code="MIS-RAG-005-01")
    mis.write = lambda b: tutor(b, drop=True)
    bad = mis.generate(PAGE)
    row("核心目标覆盖率 100%", "小误", ("degraded", True, 0), (bad.get("outcome"), any(p.startswith("coverage") for p in bad.get("problems", [])),
                                                          len(list(mis.c.app.state.store.root.rglob("*.json")))))
    mis.write = tutor
    row("扩展针对缺口", "小误", ("worked_example", KP, slots[-1], "MIS-RAG-005-01"), where(kept(mis.generate(PAGE))))

    calm = s("小稳：先修会了，本课 005 做对")
    calm.check(PRE_PAGE, "correct", 3)
    calm.warmup("S02")
    calm.check(PAGE, "correct", 3)
    first = kept(calm.generate(PAGE))
    row("扩展针对缺口", "小稳", ("variant_practice", KP, slots[-1], None), where(first))
    again = calm.generate(PAGE)
    row("扩展针对缺口", "小稳", ("reused", 1), (again["outcome"], sum(b["task"] == "overlay" for b in calm.briefs)))
    if "overlay" in first:
        calm.practice(PAGE, first["overlay"])                                    # 补充里的迁移题做对 → 可迁移
    row("扩展针对缺口", "小稳", ("transfer", ("transfer_task", KP, slots[-1], None)), (calm.kp(KP)["state"], where(kept(calm.generate(PAGE)))))

    covered, total = map(sum, zip(*[coverage(ov) for ov in overlays])) if overlays else (0, 0)
    row("核心目标覆盖率 100%", "小补、小误、小稳", "100%", f"{100 * covered // total}%" if total else "没有存下的补充")

    # 小误的错题（ACT-S02-001，第 0 天）往后几十天：盒子间隔 1、2、4、8、16 天，答错回第 1 盒
    plan = [(1, True, 2), (2, None, None), (3, True, 3), (7, False, 1), (8, True, 2), (10, True, 3),
            (14, True, 4), (22, True, 5), (30, None, None), (38, True, 5), (54, True, "mastered")]
    seen = set()
    for day, right, box in plan:
        mis.day(day)
        done = mis.review(right is not False)                                    # right 为 None：没到期，列表应为空
        fresh = all(h not in seen for h, _ in done)
        seen.update(h for h, _ in done)
        got = [m["status"] if m["status"] == "mastered" else m["box"] for _, m in done]
        row("按期推送变式题", f"小误 第 {day} 天", [box] if box else [], got if fresh else "变式题重复")


def run():
    rows, overlays = [], []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        made = []

        def student(name):
            made.append(Student(pathlib.Path(tmp) / str(len(made)), name))
            return made[-1]
        try:
            scenarios(student, rows, overlays)
        finally:
            for st in made:
                st.learner.close()
    return rows


def report(rows):
    lines = ["| 验收项 | 模拟学生 | 预期 | 实际 | 结果 |", "|---|---|---|---|---|"]
    lines += [f"| {r['item']} | {r['who']} | `{r['expect']}` | `{r['got']}` | {'通过' if r['ok'] else '**不通过**'} |" for r in rows]
    passed = sum(r["ok"] for r in rows)
    return "\n".join(lines + ["", f"{passed} / {len(rows)} 项通过"])


if __name__ == "__main__":
    out = run()
    print(report(out))
    sys.exit(0 if all(r["ok"] for r in out) else 1)
