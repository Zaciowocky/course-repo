"""画像计算：逐条对照 contracts/profile-rules.yaml 与任务书 4.3。"""
import copy
import itertools
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from learner import profile as pf  # noqa: E402
from learner.knowledge import kp_rev, load_knowledge  # noqa: E402
import yaml  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[3]
RULES = yaml.safe_load((ROOT / "contracts/profile-rules.yaml").read_text(encoding="utf8"))
KP = {"id": "KP-RAG-001", "difficulty": "入门"}


def at(minute, day=1):
    return f"2026-12-{day:02d}T{minute // 60:02d}:{minute % 60:02d}:00.000Z"


def answers(*specs):
    """specs：C 独立做对，T 迁移题独立做对，H 提示后做对，W 做错，P 部分对，M 做错且命中误区。"""
    make = {"C": dict(result="correct", hint_level=0), "T": dict(result="correct", hint_level=0, is_transfer=1),
            "H": dict(result="correct", hint_level=2), "W": dict(result="incorrect", hint_level=0),
            "P": dict(result="partial", hint_level=1), "M": dict(result="incorrect", misconception="MIS-RAG-001-01")}
    return [{"op": "answer", "item_kind": "check", "ts": at(i), **make[c]} for i, c in enumerate("".join(specs))]


def run(*specs, corrections=(), rules=RULES, kp=KP, held=None):
    return pf.compute(kp, answers(*specs), list(corrections), rules, held)


def fix(direction, created, status="accepted", resolved=None, id=1):
    return {"id": id, "direction": direction, "status": status, "created_at": created, "resolved_at": resolved}


def test_bkt_formula_by_hand():
    p = {"prior": 0.3, "learn": 0.25, "guess": 0.2, "slip": 0.1}
    assert pf.bkt_update(0.3, True, p) == pytest.approx(0.27 / 0.41 + (1 - 0.27 / 0.41) * 0.25)
    assert pf.bkt_update(0.3, False, p) == pytest.approx(0.03 / 0.59 + (1 - 0.03 / 0.59) * 0.25)


def test_params_by_difficulty_and_override():
    assert pf.bkt_params(KP, RULES)["prior"] == 0.30
    assert pf.bkt_params({"difficulty": "挑战"}, RULES)["prior"] == 0.10
    assert pf.bkt_params(None, RULES)["prior"] == 0.20          # 知识库里找不到：按进阶
    rules = copy.deepcopy(RULES)
    rules["mastery"]["per_kp_params"]["KP-RAG-001"] = {"prior": 0.5, "learn": 0.1, "guess": 0.1, "slip": 0.1}
    assert pf.bkt_params(KP, rules)["prior"] == 0.5


def test_hint_and_partial_count_as_wrong_in_bkt():
    same = {run(x)[0]["p_mastery"] for x in "HWP"}
    assert len(same) == 1 and same.pop() < run("C")[0]["p_mastery"]


def test_counters():
    s, _ = run("CTHWPC")
    assert (s["attempts"], s["evidence_count"], s["correct_alone"], s["correct_with_hint"], s["wrong"]) == (6, 6, 3, 1, 2)
    assert (s["transfer_attempts"], s["transfer_correct"], s["recent_hint_max"]) == (1, 1, 2)
    assert run("HCCCCC")[0]["recent_hint_max"] == 0             # 只看近 5 次


def test_less_than_three_is_pending_and_keeps_unseen():
    for n in range(3):
        s, _ = run("C" * n)
        assert (s["state"], s["pending"], s["pending_reason"]) == ("unseen", 1, "few_evidence")
    s, _ = run("CCC")
    assert (s["state"], s["pending"], s["pending_reason"]) == ("partial", 0, None)


@pytest.mark.parametrize("spec,state", [
    ("WWW", "gap"), ("CCC", "partial"), ("HHH", "gap"),
    ("CCCCC", "partial"),               # 概率够高但没做过迁移题
    ("CCCCT", "transfer"), ("CCCCTM", "gap"), ("CCCCTMCC", "transfer"),
])
def test_states(spec, state):
    assert run(spec)[0]["state"] == state


def test_high_probability_without_independent_success_is_gap():
    rules = copy.deepcopy(RULES)
    rules["mastery"]["default_params_by_difficulty"]["入门"] = {"prior": 0.9, "learn": 0.9, "guess": 0.2, "slip": 0.1}
    s, _ = run("HHH", rules=rules)
    assert s["p_mastery"] >= 0.6 and s["state"] == "gap"


def test_thresholds_follow_rules():
    s = dict(evidence_count=3, transfer_correct=1, correct_alone=1)
    decide = lambda p, active=False: pf.decide_state({**s, "p_mastery": p}, active, RULES)   # noqa: E731
    assert [decide(p) for p in (0.599, 0.6, 0.949, 0.95)] == ["gap", "partial", "partial", "transfer"]
    assert decide(0.99, True) == "gap"


def test_misconception_resolves_after_two_then_comes_back():
    assert run("M")[1]["MIS-RAG-001-01"]["status"] == "active"
    assert run("MC")[1]["MIS-RAG-001-01"]["status"] == "active"
    assert run("MCHC")[1]["MIS-RAG-001-01"]["status"] == "resolved"       # 中间提示后做对不算，也不清零
    again = run("MCCM")[1]["MIS-RAG-001-01"]
    assert (again["status"], again["count"], again["first_seen_at"], again["last_seen_at"]) == ("active", 2, at(0), at(3))
    assert run("MCM" + "C")[1]["MIS-RAG-001-01"]["status"] == "active"    # 再犯之后重新数


def test_signals_never_change_mastery():
    base, _ = run("CCW")
    extra = [{"op": op, "ts": at(50)} for op in ("ask", "revisit", "answer_change", "page_enter", "hint", "interact")]
    extra += [{"op": "page_leave", "ts": at(51), "duration_s": d} for d in (599, 600, 3600)]
    extra += [{"op": "answer", "ts": at(52), "result": "incorrect"}, {"op": "answer", "ts": at(53), "result": "none", "item_kind": "check"}]
    s, _ = pf.compute(KP, answers("CCW") + extra, [], RULES)
    assert (s["ask_count"], s["revisit_count"], s["answer_change_count"], s["long_stay_count"], s["attempts"]) == (1, 1, 1, 2, 4)
    for k in ("p_mastery", "state", "pending", "evidence_count", "wrong"):
        assert s[k] == base[k]


def test_missing_hint_level_means_no_hint():
    e = {"op": "answer", "item_kind": "check", "result": "correct", "ts": at(0)}
    assert pf.is_independent(e, RULES) and not pf.is_independent({**e, "hint_level": 1}, RULES)


def test_order_of_arrival_does_not_matter():
    """补发的旧事件：到得晚也算在它发生的位置。"""
    events = answers("WCMC")
    for e in events:
        e["event_id"] = e["ts"]
    results = [pf.compute(KP, sorted(p, key=lambda e: e["ts"]), [], RULES) for p in itertools.permutations(events)]
    assert all(r == results[0] for r in results)


def test_long_streak_can_still_come_down():
    s, _ = run("C" * 40)
    assert s["p_mastery"] == RULES["mastery"]["p_max"]
    assert run("C" * 40 + "W" * 6)[0]["state"] == "gap"


def test_higher_correction_holds_state_until_resolved():
    open_ = fix("higher", at(10), "pending")
    s, _ = run("WWW", corrections=[open_])
    assert (s["state"], s["pending"], s["pending_reason"]) == ("gap", 1, "correction")
    events = answers("WWW") + [{**answers("C")[0], "ts": at(20)}]
    s, _ = pf.compute(KP, events, [open_], RULES)
    assert s["state"] == "gap" and s["pending"] == 1 and s["evidence_count"] == 4      # 验证题计入，但还没定档
    s, _ = pf.compute(KP, events, [fix("higher", at(10), "accepted", at(20))], RULES)
    assert s["pending"] == 0


def test_lower_correction_caps_then_recovers():
    s, _ = run("CCCC", corrections=[fix("lower", at(30))])
    assert s["p_mastery"] == 0.5 and s["state"] == "gap"
    events = answers("CCCC") + [{**answers("C")[0], "ts": at(40)}]
    assert pf.compute(KP, events, [fix("lower", at(30))], RULES)[0]["state"] == "partial"
    s, _ = run("C", corrections=[fix("lower", at(30))])
    assert s["p_mastery"] == 0.5 and (s["state"], s["pending"]) == ("unseen", 1)        # 不足 3 次仍待确认
    s, _ = run("", corrections=[fix("lower", at(30))])
    assert s["p_mastery"] is None and s["state"] == "unseen"


def test_kp_changed_holds_state():
    s, _ = run("CCC", held="gap")
    assert (s["state"], s["pending"], s["pending_reason"]) == ("gap", 1, "kp_changed") and s["evidence_count"] == 3


def test_forgetting():
    assert run("W")[0]["half_life_days"] is None and run("H")[0]["last_success_at"] is None
    assert [run("C" * n)[0]["half_life_days"] for n in (1, 2, 3, 10)] == [1, 2, 4, 60]
    assert run("CCW")[0]["half_life_days"] == 1 and run("CCH")[0]["half_life_days"] == 2
    assert run("CWWWW")[0]["half_life_days"] == 0.5
    s, _ = run("C")
    assert pf.retention(s["last_success_at"], 1, at(0, day=2)) == pytest.approx(0.5)
    assert pf.retention(at(0, day=2), 1, at(0)) == 1            # 时钟往回调过
    assert pf.retention(s["last_success_at"], 1, s["next_review_at"]) == pytest.approx(0.7, abs=1e-4)


def test_ts_round_trip():
    assert pf.format_ts(pf.parse_ts("2026-11-27T20:15:00.1239+08:00")) == "2026-11-27T12:15:00.123Z"
    assert pf.format_ts(pf.parse_ts("2026-11-27T07:15:00-05:00")) == "2026-11-27T12:15:00.000Z"


def test_kp_rev_ignores_location_and_matches_overlay_checker():
    kps = load_knowledge(ROOT)
    kp = kps["KP-RAG-003"]
    assert kp_rev({**kp, "session": "S99", "pages": []}) == kp_rev(kp) != kp_rev({**kp, "difficulty": "挑战"})
    sys.path.insert(0, str(ROOT / "overlay"))
    checker = pytest.importorskip("check_overlay", reason="检查器还没合并")
    assert all(kp_rev(k) == checker.kp_rev(k) for k in kps.values())
