"""第 15 周跨版本再绑定测试：模拟学生在旧版本上学习、拿到补充；老师发新版本（四类变更，各有合法与异常样例）；
学生再开工作台，逐项对照 contracts/overlay-rules.yaml 的再绑定规则检查。

    python student/acceptance/rebind_cases.py        # 打印结果表；有不通过的退出码为 1

每个样例一个“世界”：一份课程包副本（0.2.0）加一个模拟学生的数据目录，跑完删掉。都走工作台的 HTTP 接口，学伴用替身（同 simulate.py）。
补充的去向看本机文件的 status 和所在页，“挂回”还要在页面上真的看得到（GET /api/pages/{页}/overlays）。
"""
import json
import pathlib
import re
import shutil
import sys
import tempfile

import yaml
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "workbench"))
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402
import rebind as rb  # noqa: E402
from simulate import WRITE, tutor  # noqa: E402

OLD, NEW, PAGE, KP = "0.2.0", "0.3.0", "PG-S01-003", "KP-RAG-003"
LABEL = {"active": "挂回", "needs_review": "复核", "disabled": "停用"}


class World:
    """一份课程包副本 + 一个模拟学生。老师改课件、发版本；学生学习、重开工作台。"""

    def __init__(self, root):
        self.pack, self.data, self.app, self.home = root / "pack", root / "data", None, {}
        for part in ("course", "materials"):
            shutil.copytree(wb.REPO / part, self.pack / part)
        self.open()

    # ---------- 学生 ----------
    def open(self):
        """开（或重开）工作台：课程换了版本时，启动即再绑定。"""
        self.close()
        self.app = wb.create_app(course_dir=self.pack, data_dir=self.data, tutor=tutor)
        self.c = TestClient(self.app, base_url="http://127.0.0.1:18090")
        return self.app.state.rebind

    def close(self):
        if self.app and self.app.state.events.learner:
            self.app.state.events.learner.close()

    def post(self, url, body):
        return self.c.post(url, json=body, headers=WRITE).json()

    def answer(self, page, result, n=1, code=None):
        for _ in range(n):
            self.post("/api/events", {"page_id": page, "op": "answer", "activity_id": f"ACT-{page[3:6]}-{page[-3:]}", "result": result,
                                      **({"misconception": code} if code else {})})

    def learn(self, page=PAGE, nodes=("NODE-S01-007", "NODE-S01-008"), code="MIS-RAG-003-01"):
        """即学即测做错 3 次（有缺口），再在这些节点上各要一份补充。"""
        self.answer(page, "incorrect", 3, code)
        for n in nodes:
            self.home[self.post("/api/overlays/generate", {"page_id": page, "node_id": n})["overlay"]["id"]] = page

    def fate(self, by_id=False):
        """每份补充的去向（按节点尾号，by_id 时按补充 ID）：挂回（挪了页写上新页）/ 复核 / 停用；
        挂回了页面上却看不到，记“挂回但不展示”。"""
        out = {}
        for path in sorted((self.data / "_overlay/RAG").glob("*/*.json")):
            try:
                ov, page = json.loads(path.read_text(encoding="utf8")), path.parent.name
            except ValueError:
                out[path.stem] = "坏文件"
                continue
            label = LABEL[ov["status"]] + ("" if page == self.home.get(path.stem, page) else f"到 {page}")
            shown = [o["id"] for o in self.c.get(f"/api/pages/{page}/overlays").json()["overlays"]]
            out[path.stem if by_id else ov["node_id"][-3:]] = label if ov["status"] != "active" or path.stem in shown else "挂回但不展示"
        return out

    def kp(self, kp_id=KP):
        s = self.app.state.events.open().get_kp_state(kp_ids=[kp_id])["items"][0]
        return "待复核" if s["pending_reason"] == "kp_changed" else "照常"

    # ---------- 老师 ----------
    def edit(self, rel, change):
        path = self.pack / rel
        if rel.endswith(".yaml"):
            data = yaml.safe_load(path.read_text(encoding="utf8"))
            change(data)
            path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf8")
        else:
            path.write_text(change(path.read_text(encoding="utf8")), encoding="utf8")

    def page(self, page_id, change):
        self.edit("materials/manifest.yaml", lambda m: change(next(p for p in m["pages"] if p["id"] == page_id)))

    def node(self, node, page=PAGE):
        return re.search(rf'<section data-node-id="{node}">.*?</section>', (self.pack / f"materials/S01/pg-{page[-3:]}.html").read_text(encoding="utf8"), re.S).group(0)

    def reword(self, node, page=PAGE):
        self.edit(f"materials/S01/pg-{page[-3:]}.html", lambda t: t.replace(f'data-node-id="{node}">', f'data-node-id="{node}">\n<p>改过的说法。</p>', 1))

    def cut(self, node, page=PAGE):
        html = self.node(node, page)
        self.edit(f"materials/S01/pg-{page[-3:]}.html", lambda t: t.replace(html, ""))
        self.page(page, lambda p: p["slots"].remove(node))
        return html

    def kp_entry(self, kp_id, change):
        self.edit("course/knowledge/knowledge_points.yaml", lambda d: change(next(k for k in d["knowledge_points"] if k["id"] == kp_id)))

    def release(self, *changes, to=NEW, frm=OLD, raw=None):
        """发新版本。changes 只给一个 None：没附迁移清单；raw：清单原文（写坏的）。"""
        self.edit("course/syllabus.yaml", lambda d: d.update(version=to) or d["course"].update(version=to))
        if changes == (None,):
            return
        doc = {"version": "migrations.v0.1", "course_id": "RAG", "from": frm, "to": to, "changes": [{"note": "改动", **c} for c in changes]}
        (self.pack / "materials/migrations").mkdir(exist_ok=True)
        (self.pack / f"materials/migrations/{to}.yaml").write_text(raw or yaml.safe_dump(doc, allow_unicode=True), encoding="utf8")


def keep(**scope):
    return {"type": "layout", "overlay_action": "keep", **(scope or {"pages": [PAGE]})}


def swap_nodes(w):
    a, b = w.node("NODE-S01-007"), w.node("NODE-S01-008")
    w.edit("materials/S01/pg-003.html", lambda t: t.replace(a, "\0").replace(b, a).replace("\0", b).replace("<body", '<body class="v2"', 1))
    w.page(PAGE, lambda p: p["slots"].__setitem__(slice(0, 2), ["NODE-S01-008", "NODE-S01-007"]))


def drop_code(w):
    w.kp_entry(KP, lambda k: k.update(misconceptions=[m for m in k["misconceptions"] if m["code"] != "MIS-RAG-003-01"]))


def move_009(w, listed=True):
    html = w.cut("NODE-S01-009")
    (w.pack / "materials/S01/pg-011.html").write_text(f'<html><body data-kp="{KP}">\n{html}\n</body></html>', encoding="utf8")
    w.edit("materials/manifest.yaml", lambda m: m["pages"].append({"id": "PG-S01-011", "file": "materials/S01/pg-011.html", "kp": KP, "slots": ["NODE-S01-009"]}))
    w.release({"type": "restructure", "moves": [{"node": "NODE-S01-009", "to_page": "PG-S01-011"}], "overlay_action": "keep"} if listed
              else {"type": "restructure", "pages": [PAGE], "overlay_action": "keep"})


def replace_004(w, listed=True):
    """KP-RAG-004 停用，PG-S01-004 改讲新的 KP-RAG-009。"""
    w.edit("course/knowledge/knowledge_points.yaml", lambda d: d["knowledge_points"].append(
        {**next(k for k in d["knowledge_points"] if k["id"] == "KP-RAG-004"), "id": "KP-RAG-009", "title": "检索策略（新）", "misconceptions": []}))
    w.kp_entry("KP-RAG-004", lambda k: k.update(retired=True))
    w.page("PG-S01-004", lambda p: p.update(kp="KP-RAG-009"))
    w.release({"type": "kp_change", "kps": ["KP-RAG-004"], "pages": ["PG-S01-004"], "overlay_action": "disable"} if listed else None)


def new_objectives(w):
    w.kp_entry(KP, lambda k: k.update(objectives=[*k["objectives"], "能说明归一化后点积与余弦相似度的关系"]))


def cases():
    """(变更, 合法 / 异常, 样例, 老师怎么改, 预期)。预期是 {节点尾号: 去向}，部分样例另有画像或别的检查。"""
    two = {"007": "挂回", "008": "挂回"}
    return [
        ("排版 layout", "合法", "换版式、两个节点对调顺序，文字不变；清单 layout / keep",
         lambda w: (swap_nodes(w), w.release(keep())), two),
        ("排版 layout", "合法", "NODE-S01-008 措辞微调；清单 layout / keep（清单担保，指纹变了也挂回）",
         lambda w: (w.reword("NODE-S01-008"), w.release(keep())), two),
        ("排版 layout", "异常", "措辞微调，没附迁移清单",
         lambda w: (w.reword("NODE-S01-008"), w.release(None)), {"007": "挂回", "008": "复核"}),
        ("排版 layout", "异常", "清单 layout / keep，但删掉了补充针对的误区编码 MIS-RAG-003-01",
         lambda w: (drop_code(w), w.release(keep(kps=[KP]))), {"007": "复核", "008": "复核"}),
        ("节点调整 restructure", "合法", "拆页：NODE-S01-009 挪到新页 PG-S01-011；清单 moves / keep",
         lambda w: move_009(w), {"009": "挂回到 PG-S01-011", "007": "挂回"}, ("NODE-S01-009", "NODE-S01-007")),
        ("节点调整 restructure", "合法", "删掉 NODE-S01-013；清单 restructure / disable",
         lambda w: (w.cut("NODE-S01-013"), w.release({"type": "restructure", "nodes": ["NODE-S01-013"], "overlay_action": "disable"})),
         {"013": "停用", "007": "挂回"}, ("NODE-S01-013", "NODE-S01-007")),
        ("节点调整 restructure", "异常", "删掉 NODE-S01-013，清单却写 keep",
         lambda w: (w.cut("NODE-S01-013"), w.release(keep())), {"013": "停用", "007": "挂回"}, ("NODE-S01-013", "NODE-S01-007")),
        ("节点调整 restructure", "异常", "NODE-S01-009 挪到新页，清单漏写 moves（找不到节点就停用，不会挂错地方）",
         lambda w: move_009(w, listed=False), {"009": "停用", "007": "挂回"}, ("NODE-S01-009", "NODE-S01-007")),
        ("结论修订 conclusion", "合法", "改了 NODE-S01-008 的结论；清单 conclusion / review（只写节点）",
         lambda w: (w.reword("NODE-S01-008"), w.release({"type": "conclusion", "nodes": ["NODE-S01-008"], "overlay_action": "review"})),
         {"007": "挂回", "008": "复核", "画像": "照常"}),
        ("结论修订 conclusion", "异常", "改了结论，清单没写到这个节点（指纹兜底）",
         lambda w: (w.reword("NODE-S01-008"), w.release(keep(pages=["PG-S01-002"]))), {"007": "挂回", "008": "复核"}),
        ("结论修订 conclusion", "异常", "改了结论，清单错标成 layout / keep（学生端信清单，见报告“局限”）",
         lambda w: (w.reword("NODE-S01-008"), w.release(keep())), two),
        ("知识点替换 kp_change", "合法", "KP-RAG-004 停用，PG-S01-004 改讲新的 KP-RAG-009；清单 kp_change / disable",
         lambda w: replace_004(w), {"010": "停用", "画像": "照常"}, ("NODE-S01-010",), "PG-S01-004", "KP-RAG-004"),
        ("知识点替换 kp_change", "异常", "KP-RAG-004 停用了，清单没附",
         lambda w: replace_004(w, listed=False), {"010": "停用"}, ("NODE-S01-010",), "PG-S01-004"),
        ("知识点替换 kp_change", "合法", "KP-RAG-003 加了一条教学目标；清单 kp_change / review",
         lambda w: (new_objectives(w), w.release({"type": "kp_change", "kps": [KP], "overlay_action": "review"})),
         {"007": "复核", "008": "复核", "画像": "待复核"}),
        ("知识点替换 kp_change", "异常", "KP-RAG-003 加了一条教学目标，清单没附（指纹兜底）",
         lambda w: (new_objectives(w), w.release(None)), {"007": "复核", "008": "复核", "画像": "待复核"}),
        ("跨版本", "合法", "跳过一个版本：0.2.1 排版 keep，0.3.0 改 NODE-S01-008 结论 review，两份清单都在",
         lambda w: (w.reword("NODE-S01-007"), w.release(keep(), to="0.2.1"), w.reword("NODE-S01-008"),
                    w.release({"type": "conclusion", "nodes": ["NODE-S01-008"], "overlay_action": "review"}, frm="0.2.1")),
         {"007": "挂回", "008": "复核"}),
        ("跨版本", "异常", "0.2.1 改 NODE-S01-007 措辞、清单 keep，0.3.0 没附清单（缺一份，keep 不算数，按指纹判）",
         lambda w: (w.reword("NODE-S01-007"), w.release(keep(), to="0.2.1"), w.release(None, frm="0.2.1")), {"007": "复核", "008": "挂回"}),
        ("跨版本", "异常", "迁移清单写坏了（YAML 语法错），当作没附",
         lambda w: (w.reword("NODE-S01-008"), w.release(keep(), raw="changes: [")), {"007": "挂回", "008": "复核", "清单": "1 份不合格"}),
    ]


def run_case(root, case):
    kind, legal, sample, change, expect, *rest = case
    nodes, page, kp = (list(rest) + [("NODE-S01-007", "NODE-S01-008"), PAGE, KP][len(rest):])[:3]
    w = World(root)
    try:
        w.learn(page, nodes, "MIS-RAG-003-01" if page == PAGE else None)
        change(w)
        out = w.open()
        got = w.fate()
        if "画像" in expect:
            got["画像"] = w.kp(kp)
        if "清单" in expect:
            got["清单"] = f"{len(out['bad_lists'])} 份不合格"
        rows = [row(kind, legal, sample, expect, got)]
        if expect.get("画像") == "待复核":
            rows += review_loop(w, kind)
        return rows
    finally:
        w.close()


def review_loop(w, kind):
    """待复核之后：先诊断不补充 → 新版本上答一次题解除 → 学伴按新内容重写，旧的停用。"""
    rows = [row(kind, "复核", "待复核期间要补充", "diagnose",
                w.post("/api/overlays/generate", {"page_id": PAGE, "node_id": "NODE-S01-008"})["outcome"])]
    w.answer(PAGE, "correct")
    rows.append(row(kind, "复核", "在新版本上答一次题", "照常", w.kp()))
    w.post("/api/overlays/generate", {"page_id": PAGE, "node_id": "NODE-S01-008"})
    rows.append(row(kind, "复核", "学伴按新内容重写 NODE-S01-008 上的补充（OV-003-02 是旧的，OV-003-03 是新写的）",
                    {"OV-003-01": "复核", "OV-003-02": "停用", "OV-003-03": "挂回"}, w.fate(by_id=True)))
    return rows


def recovery(root):
    """写到一半出错、写到一半断电、有一份补充文件坏了、画像一时打不开。"""
    rows, w = [], World(root / "fail")
    try:
        w.learn()
        w.reword("NODE-S01-008")
        w.release(None)
        before = {p.name: p.read_bytes() for p in (w.data / "_overlay/RAG").rglob("*.json")}
        write, calls = rb._write, []
        rb._write = lambda p, ov: calls.append(p) or (len(calls) > 1 and 1 / 0) or write(p, ov)
        try:
            out = w.open()
        finally:
            rb._write = write
        after = {p.name: p.read_bytes() for p in (w.data / "_overlay/RAG").rglob("*.json")}
        rows.append(row("恢复", "异常", "再绑定写到第二份时出错", ("全部还原", "与改版前一字不差"),
                        ("全部还原" if "已还原" in out.get("failed", "") else out, "与改版前一字不差" if after == before else "有改动")))
        w.open()
        rows.append(row("恢复", "异常", "出错后下次开工作台", {"007": "挂回", "008": "复核"}, w.fate()))
    finally:
        w.close()
    w = World(root / "power")
    try:
        w.learn()
        w.reword("NODE-S01-008")
        w.release(None)
        shutil.copytree(w.data / "_overlay/RAG", w.data / "_rebind/RAG.backup")     # 改到一半断电：备份在，原目录少了一份
        next((w.data / "_overlay/RAG").rglob("*.json")).unlink()
        w.open()
        rows.append(row("恢复", "异常", "再绑定改到一半断电，下次开工作台", {"007": "挂回", "008": "复核"}, w.fate()))
    finally:
        w.close()
    w = World(root / "broken")
    try:
        w.learn()
        (w.data / "_overlay/RAG" / PAGE / "OV-003-09.json").write_text("{", encoding="utf8")
        w.reword("NODE-S01-008")
        w.release(None)
        out = w.open()
        rows.append(row("恢复", "异常", "有一份补充文件坏了（手改坏的）", {"007": "挂回", "008": "复核", "OV-003-09": "坏文件", "跳过": "1 份"},
                        {**w.fate(), "跳过": f"{len(out['skipped'])} 份"}))
    finally:
        w.close()
    w = World(root / "profile")
    try:
        w.learn()
        new_objectives(w)
        w.release(None)
        opener = wb.Events.open

        def busy(self):
            raise OSError("learner.db 被占用")
        wb.Events.open = busy
        try:
            out = w.open()
        finally:
            wb.Events.open = opener
        got = {"补充": "、".join(sorted(set(w.fate().values()))), "画像": "没对照完" if out.get("profile_failed") else "对照了"}
        w.open()
        rows.append(row("恢复", "异常", "画像一时打不开（learner.db 被占用），下次开工作台",
                        {"补充": "复核", "画像": "没对照完", "下次画像": "待复核"}, {**got, "下次画像": w.kp()}))
    finally:
        w.close()
    return rows


def row(kind, legal, sample, expect, got):
    return {"kind": kind, "legal": legal, "sample": sample, "expect": expect, "got": got, "ok": expect == got}


def run():
    rows = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for i, case in enumerate(cases()):
            rows += run_case(pathlib.Path(tmp) / str(i), case)
        rows += recovery(pathlib.Path(tmp) / "recovery")
    return rows


def show(value):
    return "、".join(f"{k} {v}" for k, v in value.items()) if isinstance(value, dict) else "、".join(value) if isinstance(value, tuple) else str(value)


def report(rows):
    lines = ["| 变更 | 类别 | 老师怎么改 / 学生做什么 | 预期 | 实际 | 结果 |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['kind']} | {r['legal']} | {r['sample']} | {show(r['expect'])} | {show(r['got'])} | {'通过' if r['ok'] else '**不通过**'} |"
              for r in rows]
    return "\n".join(lines + ["", f"{sum(r['ok'] for r in rows)} / {len(rows)} 项通过"])


if __name__ == "__main__":
    out = run()
    print(report(out))
    sys.exit(0 if all(r["ok"] for r in out) else 1)
