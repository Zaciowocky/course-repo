"""第 16 周实验二、三：画像认不认得出学生真会还是真不会（实验二），课前 warm-up 分流对不对（实验三）。
开题报告“研究方法”第 3 条：不同画像下的扩展是否针对相应缺口——先得画像本身判得对。

    python student/acceptance/profile_trials.py              # 打印两组结果表（约 1 分钟）
    python student/acceptance/profile_trials.py --csv 目录    # 另存逐条记录 judge.csv、warmup.csv
    python student/acceptance/profile_trials.py --n 50       # 每格人数改小（默认实验二 1000、实验三 200）

模拟学生事先定好真会还是真不会，再按概率答题：真会的答对概率是 1 - 失误率，真不会的只能猜（猜对率）。
因为事先知道真相，才算得出画像判得准不准。随机数固定种子，重跑结果一样。
实验二：答题记录交给画像计算（learner/profile.py 的 compute，learner.db 重算画像用的就是它），看答到第 n 题时判成什么，
        和三种简单判法比：只看最后一次、看正确率、只看掌握概率（去掉“仍在出现的误区”那条）；
        另试一种调法：没登记的误区（other，选了知识库没登记的错误选项）不算“仍在出现的误区”。
实验三：先修真会 / 真不会的学生做 S02 的课前 warm-up，看哪些先修被安排补习。人数多，直接调工作台接口背后的同一组函数，
        不走 HTTP；学伴出题用替身（同 simulate.py）。和“一层：一错就补”“不考，只看画像”比。
"""
import argparse
import csv
import logging
import pathlib
import random
import statistics
import sys
import tempfile
from datetime import timedelta, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import simulate as sim  # noqa: E402

from learner import profile  # noqa: E402
from learner.store import RULES  # noqa: E402

wb, COURSE = sim.wb, sim.COURSE
SEED = 20261209

# ---------- 实验二：画像判断 ----------
KP = COURSE.kps["KP-RAG-003"]                            # “进阶”难度：画像按 guess 0.20、slip 0.10、learn 0.18 算
M1, M2 = (m["code"] for m in KP["misconceptions"][:2])
# (猜对率, 失误率, 每做一题学会的概率)：前四种做题时学不会，最后一种和画像假设的一样边做边学
CONDITIONS = {"参数相符": (0.20, 0.10, 0), "四选一": (0.25, 0.10, 0), "三选一": (1 / 3, 0.10, 0), "粗心": (0.25, 0.20, 0),
              "边做边学": (0.25, 0.10, 0.18)}
TRUTHS = ["会", "不会", "有误区"]
METHODS = {"画像（现在的规则）": "ours", "画像，other 不算误区": "no_other", "只看掌握概率": "p_only",
           "看正确率 ≥ 60%": "rate", "只看最后一次": "last"}
MAX_N = 10


def answers(rng, truth, guess, slip, learn):
    """一个模拟学生在同一知识点上的 MAX_N 次作答（课件即学即测，记法同工作台 Events.record），和每题做完后会不会。
    会的答对概率 1 - slip，不会的 guess；不会的每做一题有 learn 的概率学会。
    做错时选到的误区：有误区（还没学会）的 70% 选同一个 M1，其余在 M1、M2、没登记的 other 里随便选。"""
    events, knows, know = [], [], truth == "会"
    for i in range(MAX_N):
        right = rng.random() < (1 - slip if know else guess)
        e = {"event_id": f"e{i}", "ts": f"2026-12-07T02:{i:02d}:00.000Z", "op": "answer", "item_kind": "check",
             "result": "correct" if right else "incorrect", "is_transfer": False}
        if not right:
            e["misconception"] = M1 if truth == "有误区" and not know and rng.random() < 0.7 else rng.choice([M1, M2, "other"])
        events.append(e)
        know = know or rng.random() < learn
        knows.append(know)
    return events, knows


def judge(events, n):
    """答到第 n 题时各判法的结论：True 判会，False 判不会，None 还没下结论；另给画像对着的误区。"""
    s, mis = profile.compute(KP, events[:n], [], RULES)
    right = [e["result"] == "correct" for e in events[:n]]
    active = sorted((m["count"], m["last_seen_at"], code) for code, m in mis.items() if m["status"] == "active")
    registered = any(code != "other" for _, _, code in active)
    return {"ours": None if s["pending"] else s["state"] in ("partial", "transfer"),
            "no_other": None if s["pending"] else profile.decide_state(s, registered, RULES) in ("partial", "transfer"),
            "p_only": None if n < RULES["states"]["min_evidence"] else
            s["p_mastery"] >= RULES["states"]["partial_at_least"] and s["correct_alone"] >= 1,
            "rate": sum(right) / n >= 0.6, "last": right[-1], "top": active[-1][2] if active else None}


def judgement(per_cell=1000):
    """实验二：每个条件、每种起点 per_cell 人，逐题记下各判法的结论；knows 是这时的真相（做完第 n 题后会不会）。"""
    rng, rows = random.Random(SEED), []
    for cond, params in CONDITIONS.items():
        for truth in TRUTHS:
            for k in range(per_cell):
                events, knows = answers(rng, truth, *params)
                rows += [{"condition": cond, "truth": truth, "student": k, "n": n, "knows": knows[n - 1], **judge(events, n)}
                         for n in range(1, MAX_N + 1)]
    return rows


def _pct(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "—"


def _errors(rs, key):
    """误判掌握（这时不会却判会）、误判缺口（这时会却判不会），按这时的真相算；还没下结论的两样都不算。"""
    no, yes = [r for r in rs if not r["knows"]], [r for r in rs if r["knows"]]
    return _pct(sum(r[key] is True for r in no), len(no)), _pct(sum(r[key] is False for r in yes), len(yes))


def judgement_report(rows, ns=(3, 6)):
    by = {}
    for r in rows:
        by.setdefault((r["condition"], r["n"]), []).append(r)
    head = " | ".join(f"第 {n} 题：误判掌握 | 误判缺口" for n in ns)
    lines = ["### 实验二：画像判断", "",
             "误判掌握 = 这时还不会却被判成会；误判缺口 = 这时会了却被判成不会。前两题画像一律待确认、不下结论，第 3 题起各判法都下结论。", "",
             f"| 条件（猜对 / 失误 / 学会） | 判法 | {head} |", "|---|---|" + "---|---|" * len(ns)]
    for cond, (guess, slip, learn) in CONDITIONS.items():
        for label, key in METHODS.items():
            cells = " | ".join(" | ".join(_errors(by[(cond, n)], key)) for n in ns)
            lines.append(f"| {cond}（{guess:.2f} / {slip:.2f} / {learn:.2f}） | {label} | {cells} |")
    lines += ["", "起点就会的学生第几题第一次被画像判成会；有误区、被判不会的，画像对着的是不是他常犯的那个：", "",
              "| 条件 | 起点就会：第几题判会（中位数 / 九成人在） | 十题内一直没判会 | 对着的误区对（第 3 / 6 题） |", "|---|---|---|---|"]
    for cond in CONDITIONS:
        first = {}
        for r in rows:
            if r["condition"] == cond and r["truth"] == "会" and r["ours"] and r["student"] not in first:
                first[r["student"]] = r["n"]
        knows = {r["student"] for r in rows if r["condition"] == cond and r["truth"] == "会"}
        firsts = sorted(first.values())
        hit = []
        for n in ns:
            gap = [r for r in by[(cond, n)] if r["truth"] == "有误区" and not r["knows"] and r["ours"] is False]
            hit.append(_pct(sum(r["top"] == M1 for r in gap), len(gap)))
        q = f"{statistics.median(firsts):.0f} / {firsts[int(0.9 * len(firsts)) - 1]}" if firsts else "—"
        lines.append(f"| {cond} | {q} | {_pct(len(knows) - len(first), len(knows))} | {' / '.join(hit)} |")
    return lines


# ---------- 实验三：warm-up 分流 ----------
PRE = ["KP-RAG-001", "KP-RAG-002", "KP-RAG-003", "KP-RAG-004"]      # S02 各知识点的先修里不属于 S02 的
P_GAP, PAGE_GUESS, PROBE_GUESS, SLIP = 0.3, 0.25, 1 / 3, 0.10      # 每个先修 30% 的人真不会；即学即测四选一、诊断题三选一
PAGE_OF = {page["kp"]: pid for pid, page in COURSE.pages.items()}


class Pupil:
    """实验三的模拟学生：自己的数据目录。记事件、warm-up 都调工作台接口背后的同一组函数（Events.record、Warmups）。"""

    def __init__(self, folder):
        self.store = wb.Store(wb.REPO, folder)
        self.store.course = lambda: COURSE                # 课程不变，省得每步重读一遍课程包
        self.events, self.warm = wb.Events(self.store, folder), wb.wu.Warmups(folder)
        self.learner = self.events.open()
        self.learner.tz = timezone(timedelta(hours=8))
        self.day(0)

    def day(self, n):
        ts = (sim.DAY0 + timedelta(days=n)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        self.learner.now = lambda: ts

    def study(self, rng, gaps):
        """学过 S01：每个先修那页的即学即测做 3 次，按真相答；做错选到的选项对应 M1、M2 或没登记的。"""
        for kp in PRE:
            codes = [m["code"] for m in COURSE.kps[kp]["misconceptions"][:2]] + [None]
            for _ in range(3):
                right = rng.random() < (PAGE_GUESS if kp in gaps else 1 - SLIP)
                page = PAGE_OF[kp]
                body = {"page_id": page, "op": "answer", "activity_id": f"ACT-{page[3:6]}-{page[-3:]}",
                        "result": "correct" if right else "incorrect"}
                code = None if right else rng.choice(codes)
                self.events.record({**body, **({"misconception": code} if code else {})})

    def warmup(self, rng, gaps):
        """做 S02 的 warm-up 直到定下去向。返回最后的样子和出了几道题。"""
        _, w = self.warm.start(self.learner, COURSE, sim.tutor, "S02")
        asked = 0
        while w["status"] == "asking":
            q = w["questions"][0]
            kp = sim.KP_OF[q["kp_title"]]
            right = rng.random() < (PROBE_GUESS if kp in gaps else 1 - SLIP)
            text = "对的说法" if right else rng.choice(["误区说法", "无关说法"])
            pick = next(o["i"] for o in q["options"] if o["text"] == text)
            _, out = self.warm.answer(self.learner, COURSE, sim.tutor, "S02", q["item_hash"], pick)
            w, asked = out["warmup"], asked + 1
        return w, asked


def routing(per_cell=200):
    """实验三：没学过 S01、学过 S01 两种条件各 per_cell 人。每人每个先修记一行：真相、考没考、补没补（三种判法）。"""
    rng, rows = random.Random(SEED + 1), []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for cond in ("没学过 S01", "学过 S01"):
            for k in range(per_cell):
                gaps = {kp for kp in PRE if rng.random() < P_GAP}
                p = Pupil(pathlib.Path(tmp) / f"{cond}{k}")
                try:
                    if cond == "学过 S01":
                        p.study(rng, gaps)
                        p.day(1)                       # 第二天上 S02：前一天做错的题到期了
                    w, asked = p.warmup(rng, gaps)
                finally:
                    p.learner.close()
                res = {(r["kp_id"], r["layer"]): r["result"] for r in w["results"]}
                ours = {r["kp_id"] for r in w["remedial"]}
                known = {kp for kp, _ in res}
                before = ours - known                  # 画像已确认有缺口、不考直接补的
                for kp in PRE:
                    rows.append({"condition": cond, "student": k, "kp": kp, "gap": kp in gaps, "asked": asked, "branch": w["branch"],
                                 "probed": kp in known, "layer1": res.get((kp, 1), ""), "layer2": res.get((kp, 2), ""),
                                 "ours": kp in ours, "one_layer": kp in before or res.get((kp, 1), "correct") != "correct",
                                 "profile_only": kp in before})
    return rows


def routing_report(rows):
    lines = ["### 实验三：warm-up 分流", "",
             f"每人 4 个先修（KP-RAG-001—004）各有 {P_GAP:.0%} 的可能真不会；诊断题三选一，真会的失误率 {SLIP:.0%}。"
             "漏补 = 真不会却没安排补习；冤补 = 真会却被安排补习。按“人 × 先修”算。", "",
             "| 条件 | 判法 | 漏补 | 冤补 | 每人几道题 |", "|---|---|---|---|---|"]
    for cond in dict.fromkeys(r["condition"] for r in rows):
        rs = [r for r in rows if r["condition"] == cond]
        gap, ok = [r for r in rs if r["gap"]], [r for r in rs if not r["gap"]]
        asked = statistics.mean(r["asked"] for r in rs if r["kp"] == PRE[0])
        layer1 = statistics.mean(sum(r["layer1"] != "" for r in rs if r["student"] == s) for s in {r["student"] for r in rs})
        methods = [("两层（现在的做法）", "ours", f"{asked:.2f}"), ("一层：一错就补", "one_layer", f"{layer1:.2f}")]
        methods += [("不考，只看画像", "profile_only", "0")] if cond == "学过 S01" else []
        for label, key, n in methods:
            lines.append(f"| {cond} | {label} | {_pct(sum(not r[key] for r in gap), len(gap))} | {_pct(sum(r[key] for r in ok), len(ok))} | {n} |")
    lines += ["", "按先修分开看（两层，漏补）：", "", "| 条件 | " + " | ".join(PRE) + " |", "|---|" + "---|" * len(PRE)]
    for cond in dict.fromkeys(r["condition"] for r in rows):
        cells = []
        for kp in PRE:
            gap = [r for r in rows if r["condition"] == cond and r["kp"] == kp and r["gap"]]
            probed = sum(r["probed"] for r in rows if r["condition"] == cond and r["kp"] == kp)
            total = sum(1 for r in rows if r["condition"] == cond and r["kp"] == kp)
            cells.append(f"{_pct(sum(not r['ours'] for r in gap), len(gap))}（考到 {_pct(probed, total)}）")
        lines.append(f"| {cond} | " + " | ".join(cells) + " |")
    return lines


def save_csv(rows, path):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", help="把逐条记录存到这个目录")
    ap.add_argument("--n", type=int, help="每格人数")
    args = ap.parse_args()
    logging.disable(logging.WARNING)
    judged = judgement(args.n or 1000)
    routed = routing(args.n or 200)
    print("\n".join(judgement_report(judged) + [""] + routing_report(routed)))
    if args.csv:
        pathlib.Path(args.csv).mkdir(parents=True, exist_ok=True)
        save_csv(judged, pathlib.Path(args.csv) / "judge.csv")
        save_csv(routed, pathlib.Path(args.csv) / "warmup.csv")
