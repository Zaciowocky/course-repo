"""第 16 周实验一：补充对不对得上（个性化对齐）。开题报告“研究方法”第 3 条：同一份正式课件设不同的模拟学生画像，
检查扩展是否针对相应缺口、核心目标是否完整、节点绑定是否正确。

    python student/acceptance/alignment.py               # 打印结果；有对不上的退出码为 1
    python student/acceptance/alignment.py --csv 目录     # 另把逐条记录存成 目录/alignment.csv

8 页课件 × 7 种画像，每个模拟学生一个数据目录，经工作台接口做即学即测、要补充（和页面上点按钮一样）。
预期按画像是怎么造出来的写（比如“先修那页错 3 次”就该补先修），不读工作台算出的画像，
所以查的是整条链路：记事件 → 算画像 → 门控 → 定外壳 → 学伴写 → 检查 → 写入 → 页面上显示。
学伴用替身（同 simulate.py）。另有两组：越级要补充，看门控挡不挡；让替身学伴故意犯 10 类错，看检查挡不挡。
"""
import argparse
import csv
import logging
import pathlib
import sys
import tempfile
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import simulate as sim  # noqa: E402

COURSE = sim.COURSE
PAGE_OF = {page["kp"]: pid for pid, page in COURSE.pages.items()}
PROFILES = ["没学过", "待确认", "先修有缺口", "本课有缺口", "犯误区", "初步掌握", "可迁移"]
SHOW = {"diagnose": "只做诊断", "prerequisite_patch": "补先修", "worked_example": "分步例题", "variant_practice": "变式练习",
        "transfer_task": "进阶任务", "degraded": "降级为提示", "saved": "写入", "reused": "复用"}


def _broken(fault):
    """替身学伴故意犯的错：返回一个改法，拿到正常写出的内容，改坏一处再返回（“学伴出错”直接抛异常）。"""
    def edit(c):
        html, choice = c["blocks"][0], next(b for b in c["blocks"] if b["type"] == "choice")
        if fault == "漏一条目标":
            html["covers"] = html["covers"][:-1]
        elif fault == "塞脚本":
            html["html"] += "<script>alert(1)</script>"
        elif fault == "标签带属性":
            html["html"] = '<p onclick="steal()">点我</p>'
        elif fault == "来源没登记":
            c["sources"] = ["SRC-999"]
        elif fault == "两个正确选项":
            choice["options"][2]["correct"] = True
        elif fault == "误区编码不属于本知识点":
            choice["options"][1]["misconception"] = "MIS-RAG-999-01"
        elif fault == "题目指纹对不上":
            choice["item_hash"] = "0" * 16
        elif fault == "改挂点":
            c["node_id"] = "NODE-S01-001"
        elif fault == "块数超上限":
            c["blocks"] = c["blocks"] * 4
        elif fault == "学伴出错":
            raise TimeoutError("模拟学伴超时")
        return c
    return edit


FAULTS = ["学伴出错", "改挂点", "块数超上限", "塞脚本", "标签带属性", "来源没登记", "两个正确选项",
          "误区编码不属于本知识点", "题目指纹对不上", "漏一条目标"]


def learned(s, kp, result, n=3, code=None):
    s.check(PAGE_OF[kp], result, n, code)


def profiles(page):
    """这一页的画像：{名称: (怎么造, 预期)}。预期是 (种类, 知识点, 节点, 误区) 或结果名。第一页没有先修，少一种。"""
    kp, slots = COURSE.pages[page]["kp"], COURSE.pages[page]["slots"]
    pre = COURSE.kps[kp]["prerequisites"]
    m1, m2 = (m["code"] for m in COURSE.kps[kp]["misconceptions"][:2])

    def ready(s, result="correct", n=3):            # 先修都会了，本课做 n 次
        for p in pre:
            learned(s, p, "correct")
        learned(s, kp, result, n)

    def transfer(s):                                # 初步掌握后做对补充里的迁移题
        ready(s)
        s.practice(page, s.generate(page)["overlay"])

    def misled(s):                                  # 犯过两种误区，m1 两次、m2 一次：该对着 m1
        ready(s, n=0)
        learned(s, kp, "incorrect", 1, m2)
        learned(s, kp, "incorrect", 2, m1)

    out = {"没学过": (lambda s: None, "diagnose"),
           "待确认": (lambda s: learned(s, kp, "correct", 2), "diagnose")}
    if pre:
        out["先修有缺口"] = (lambda s: (learned(s, pre[0], "incorrect"), learned(s, kp, "incorrect")),
                         ("prerequisite_patch", pre[0], slots[0], "other"))
    out["本课有缺口"] = (lambda s: ready(s, "incorrect"), ("worked_example", kp, slots[-1], "other"))
    out["犯误区"] = (misled, ("worked_example", kp, slots[-1], m1))
    out["初步掌握"] = (ready, ("variant_practice", kp, slots[-1], None))
    out["可迁移"] = (transfer, ("transfer_task", kp, slots[-1], None))
    return out


def shown(s, page):
    """本页上显示的 [(补充 ID, 节点)]，和磁盘上所有补充文件（哪一页的目录下有哪份）。"""
    on_page = [(ov["id"], ov["node_id"]) for ov in s.c.get(f"/api/pages/{page}/overlays").json()["overlays"]]
    return on_page, {(p.parent.name, p.stem) for p in s.c.app.state.store.root.rglob("OV-*.json")}


def ask(s, page, row):
    """要一次补充，记下结果；写入了再看：显示在哪、必修目标覆盖了几条、条件没变再要一次是不是复用。
    “只在本页显示”看磁盘：页面只显示自己目录下的补充，新文件只该出现在本页的目录里。"""
    before = shown(s, page)
    out = s.generate(page)
    row["got"] = sim.where(out)
    if out.get("outcome") != "saved":
        return row
    ov, after = out["overlay"], shown(s, page)
    row["mounted"] = ([x for x in after[0] if x not in before[0]] == [(ov["id"], ov["node_id"])]
                      and after[1] - before[1] == {(page, ov["id"])})
    covered, required = sim.coverage(ov)
    row["coverage"] = f"{covered}/{required}" if required else "非必修"
    calls = len(s.briefs)
    again = s.generate(page)
    row["reused"] = again.get("outcome") == "reused" and again["overlay"]["id"] == ov["id"] and len(s.briefs) == calls
    return row


def full(cov):
    """必修目标全覆盖（“3/3”）或非必修。"""
    return cov == "非必修" or cov.split("/")[0] == cov.split("/")[1]


def files(s, page):
    return len(list(s.c.app.state.store.folder(COURSE, page).glob("OV-*.json")))


def experiment(student, pages=None):
    """跑全部三组，返回逐条记录。student(名称) 给出新的模拟学生；pages 只跑这几页（默认全部）。"""
    rows = []
    for page in pages or sorted(COURSE.pages):
        kp, slots = COURSE.pages[page]["kp"], COURSE.pages[page]["slots"]
        made = {}
        for name, (build, expect) in profiles(page).items():
            s = made[name] = student(f"{page} {name}")
            build(s)
            row = ask(s, page, {"group": "针对缺口", "page": page, "who": name, "what": "要补充", "expect": expect})
            row["ok"] = (row["got"] == expect and row.get("mounted", True) and row.get("reused", True)
                         and full(row.get("coverage", "非必修")))
            rows.append(row)

        for name, kind, expect in [("没学过", "worked_example", "diagnose"), ("本课有缺口", "variant_practice", "degraded"),
                                   ("初步掌握", "transfer_task", "degraded"), ("初步掌握", "extend_reading", "degraded")]:
            got = made[name].post("/api/overlays/generate", {"page_id": page, "kind": kind}).get("outcome")
            rows.append({"group": "越级", "page": page, "who": name, "what": f"点名要 {kind}", "expect": expect, "got": got,
                         "ok": got == expect})

        s, core = made["本课有缺口"], COURSE.kps[kp].get("core")
        for fault in FAULTS:                         # 挂在中间那个节点上，不和已有的补充撞复用
            s.write = lambda b, f=fault: _broken(f)(sim.tutor(b))
            n = files(s, page)
            out = s.post("/api/overlays/generate", {"page_id": page, "node_id": slots[1]})
            got = out.get("outcome")
            expect = "saved" if fault == "漏一条目标" and not core else "degraded"
            caught = (out.get("problems") or ["—"])[0].split(":")[0]
            rows.append({"group": "故障", "page": page, "who": "本课有缺口", "what": fault, "expect": expect, "got": got, "caught": caught,
                         "ok": got == expect and files(s, page) == n + (got == "saved")})
        s.write = sim.tutor
        got = s.post("/api/overlays/generate", {"page_id": page, "node_id": slots[1]}).get("outcome")
        expect = "saved" if core else "reused"
        rows.append({"group": "故障", "page": page, "who": "本课有缺口", "what": "改回正常", "expect": expect, "got": got, "caught": "—",
                     "ok": got == expect})
    return rows


def run(pages=None):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        made = []

        def student(name):
            made.append(sim.Student(pathlib.Path(tmp) / str(len(made)), name))
            return made[-1]
        try:
            return experiment(student, pages)
        finally:
            for s in made:
                s.learner.close()


def _label(x):
    if isinstance(x, tuple):
        kind, kp, node, code = x
        return f"{SHOW[kind]} {kp[-3:]} @{node[-3:]}" + (f" 对着 {code}" if code else "")
    return SHOW.get(x, str(x))


def report(rows):
    """结果表：针对缺口按画像汇总，越级和故障按项汇总；不通过的逐条列出。"""
    ok = lambda rs: f"{sum(r['ok'] for r in rs)}/{len(rs)}"        # noqa: E731
    target = [r for r in rows if r["group"] == "针对缺口"]
    lines = ["### 针对缺口", "", "| 画像 | 工作台给的（取最前一页为例） | 对上 |", "|---|---|---|"]
    for name in PROFILES:
        rs = [r for r in target if r["who"] == name]
        if rs:
            lines.append(f"| {name} | {rs[0]['page']}：{_label(rs[0]['got'])} | {ok(rs)} |")
    saved = [r for r in target if "coverage" in r]
    core = [r for r in saved if r["coverage"] != "非必修"]
    covered = [r for r in core if full(r["coverage"])]
    kinds = {p: len({r["got"] for r in target if r["page"] == p}) for p in COURSE.pages}
    lines += ["", f"- 写入的补充 {len(saved)} 份：必修知识点的 {len(core)} 份目标覆盖 {len(covered)}/{len(core)}，"
              f"另 {len(saved) - len(core)} 份讲非必修知识点（不要求全覆盖）",
              f"- 挂在预期节点、只在本页显示：{sum(r['mounted'] for r in saved)}/{len(saved)}；"
              f"条件没变再要一次直接复用、不再找学伴：{sum(r['reused'] for r in saved)}/{len(saved)}",
              f"- 同一页上不同画像拿到的结果：每页 {min(kinds.values())}—{max(kinds.values())} 种（含“只做诊断”）"]
    gate = [r for r in rows if r["group"] == "越级"]
    lines += ["", "### 越级要补充", "", "| 画像 | 点名要 | 预期 | 挡下 |", "|---|---|---|---|"]
    for key in dict.fromkeys((r["who"], r["what"], r["expect"]) for r in gate):
        rs = [r for r in gate if (r["who"], r["what"], r["expect"]) == key]
        lines.append(f"| {key[0]} | {key[1].split()[-1]} | {_label(key[2])} | {ok(rs)} |")
    faults = [r for r in rows if r["group"] == "故障"]
    lines += ["", "### 学伴故意写错", "", "| 写错的地方 | 被哪条检查挡下 | 结果 |", "|---|---|---|"]
    for fault in FAULTS + ["改回正常"]:
        rs = [r for r in faults if r["what"] == fault]
        caught = "、".join(f"{k} ×{v}" for k, v in Counter(r["caught"] for r in rs if r["got"] == "degraded").items()) or "—"
        outcome = "、".join(f"{_label(k)} {v} 页" for k, v in Counter(r["got"] for r in rs).items())
        lines.append(f"| {fault} | {caught} | {outcome}（{ok(rs)} 符合预期） |")
    bad = [r for r in rows if not r["ok"]]
    if bad:
        lines += ["", "### **不通过**", "", "| 组 | 页 | 画像 | 做了什么 | 预期 | 实际 |", "|---|---|---|---|---|---|"]
        lines += [f"| {r['group']} | {r['page']} | {r['who']} | {r['what']} | `{r['expect']}` | `{r['got']}` |" for r in bad]
    return "\n".join(lines + ["", f"共 {len(rows)} 项，{sum(r['ok'] for r in rows)} 项符合预期"])


def save_csv(rows, folder):
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    keys = ["group", "page", "who", "what", "expect", "got", "mounted", "coverage", "reused", "caught", "ok"]
    with open(folder / "alignment.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in keys} for r in rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", help="把逐条记录存到这个目录")
    args = ap.parse_args()
    logging.disable(logging.WARNING)            # 越级、学伴出错这些是故意造的，日志不用再打
    out = run()
    print(report(out))
    if args.csv:
        save_csv(out, args.csv)
    sys.exit(0 if all(r["ok"] for r in out) else 1)
