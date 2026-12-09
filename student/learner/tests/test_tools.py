"""画像查询与学生更正：对照 local-mcp-tools.yaml 与 profile-rules.yaml 的 corrections。"""
import json
import uuid

import pytest
from test_store import KP, KPS, TOOLS, db, event, rows, store  # noqa: F401  db 是共用的 fixture

from learner.knowledge import kp_rev

T = "2026-12-02T{}:00Z".format


def columns(db, table):
    return {r[1] for r in db.con.execute(f"PRAGMA table_info({table})")}


def test_outputs_match_contract(db):
    db.record_event(event())
    spec = {name: TOOLS[name]["output"] for name in TOOLS}
    items = db.get_kp_state(kp_ids=[KP, "KP-RAG-004"])["items"]
    assert [set(i) for i in items] == [columns(db, "kp_state") | {"misconceptions_active"}] * 2
    assert set(db.list_uncertain()["items"][0]) == set(spec["list_uncertain"]["items"]["columns"])
    gaps = db.get_prereq_gaps(kp_id="KP-RAG-004", depth=2)
    assert set(gaps) == set(spec["get_prereq_gaps"]) and set(gaps["gaps"][0]) == set(spec["get_prereq_gaps"]["gaps"]["columns"]) | {"depth"}
    assert set(db.get_lesson_state(course_id="RAG", session_id="S01")["lesson"]) == columns(db, "lesson_state")
    out = db.apply_correction(action="open", kp_id=KP, direction="higher")
    assert set(out) == set(spec["apply_correction"]) and set(out["kp_state"]) == set(spec["apply_correction"]["kp_state"]["columns"])
    for name in ("get_kp_state", "list_uncertain", "get_prereq_gaps", "get_lesson_state", "apply_correction"):
        getattr(db, name)(**TOOLS[name]["example"])


@pytest.mark.parametrize("name,args", [
    ("get_kp_state", {"kp_ids": []}), ("get_kp_state", {"kp_ids": ["KP-1"]}), ("get_kp_state", {"x": 1}),
    ("list_uncertain", {"limit": 0}), ("list_uncertain", {"session_id": "S1"}),
    ("get_prereq_gaps", {}), ("get_prereq_gaps", {"kp_id": KP, "depth": 4}), ("get_lesson_state", {"course_id": "RAG"}),
    ("apply_correction", {"action": "open", "kp_id": KP}), ("apply_correction", {"action": "resolve", "correction_id": 1}),
    ("apply_correction", {"action": "open", "kp_id": KP, "direction": "higher", "reason": "长" * 501}),
])
def test_bad_input_rejected(db, name, args):
    db.record_event(event())
    with pytest.raises(store.LocalError) as e:
        getattr(db, name)(**args)
    assert e.value.code == "LOCAL-422-01" and rows(db, "SELECT * FROM corrections") == []


def test_kp_state_reads_rows_and_fills_untouched(db):
    for _ in range(3):
        db.record_event(event(kp_id="KP-RAG-001", result="incorrect", misconception="MIS-RAG-001-01"))
    for over in ({"result": "incorrect", "misconception": "MIS-RAG-003-01"}, {}, {}):
        db.record_event(event(**over))                                                            # 误区犯过又纠正了
    mine, blank = db.get_kp_state(kp_ids=[KP, "KP-RAG-002"])["items"]
    assert mine["prereq_gaps"] == ["KP-RAG-001"] and mine["misconceptions_active"] == []        # JSON 列读出来是列表
    assert (blank["kp_id"], blank["state"], blank["pending"], blank["pending_reason"], blank["p_mastery"], blank["evidence_count"]) == (
        "KP-RAG-002", "unseen", 1, "few_evidence", None, 0)
    assert blank["prereq_gaps"] == ["KP-RAG-001"] and blank["kp_rev"] == kp_rev(KPS["KP-RAG-002"])
    every = db.get_kp_state()["items"]
    assert [i["kp_id"] for i in every] == ["KP-RAG-001", KP]                                      # 不传 = 已有记录的全部
    assert [(m["code"], m["count"]) for m in every[0]["misconceptions_active"]] == [("MIS-RAG-001-01", 3)]


def test_uncertain_current_session_first_then_fewest_evidence(db):
    for kp, n in (("KP-RAG-001", 2), (KP, 1), ("KP-RAG-004", 3)):
        for _ in range(n):
            db.record_event(event(kp_id=kp, ts=T("12:00")))
    for _ in range(2):
        db.record_event(event(kp_id="KP-RAG-005", session_id="S02", ts=T("12:10")))             # 最近在学 S02
    ids = lambda out: [i["kp_id"] for i in out["items"]]                                          # noqa: E731
    assert ids(db.list_uncertain()) == ["KP-RAG-005", KP, "KP-RAG-001"]                           # KP-RAG-004 已定档
    assert ids(db.list_uncertain(limit=2)) == ["KP-RAG-005", KP]
    assert ids(db.list_uncertain(course_id="RAG", session_id="S01")) == [KP, "KP-RAG-001"]
    assert ids(db.list_uncertain(course_id="NLP")) == []


def test_prereq_gaps_by_depth(db):
    for _ in range(3):                  # 作答写定时间：同一毫秒里“先发起更正、再作答”，用真时钟会偶尔把更正排到作答前
        db.record_event(event(kp_id="KP-RAG-001", result="incorrect", ts=T("12:00")))             # 有缺口
        db.record_event(event(ts=T("12:00")))                                                     # KP-RAG-003 已定档 partial，不算缺口
    gaps = lambda **a: [(g["kp_id"], g["state"], g["depth"]) for g in db.get_prereq_gaps(**a)["gaps"]]   # noqa: E731
    assert gaps(kp_id="KP-RAG-008") == [("KP-RAG-001", "gap", 1), ("KP-RAG-005", "unseen", 1)]
    # 第 2 层经 KP-RAG-003 又到 KP-RAG-001，只按第 1 层报一次
    assert gaps(kp_id="KP-RAG-008", depth=3) == [("KP-RAG-001", "gap", 1), ("KP-RAG-005", "unseen", 1), ("KP-RAG-002", "unseen", 2)]
    assert gaps(kp_id="KP-RAG-001") == [] and gaps(kp_id="KP-XYZ-001") == []
    db.apply_correction(action="open", kp_id=KP, direction="higher")
    assert gaps(kp_id="KP-RAG-004") == [(KP, "partial", 1)]                                       # 档位不低，但在等验证


def test_lesson_state(db):
    assert db.get_lesson_state(course_id="RAG", session_id="S01") == {"lesson": None}
    db.record_event(event())
    lesson = db.get_lesson_state(course_id="RAG", session_id="S01")["lesson"]
    assert lesson["activity_status"] == {"ACT-S01-003": "doing"} and lesson["stuck"] == [] and lesson["warmup_result"] is None


def open_higher(db, **over):
    db.now = lambda: "2026-12-02T13:00:00.000Z"
    for _ in range(3):
        db.record_event(event(result="incorrect", ts=T("12:00")))
    return db.apply_correction(action="open", kp_id=KP, direction="higher", **over)


def evidence(db):
    return rows(db, "SELECT kind, correction_id, result, state_before, state_after, pending_after, event_ids FROM evidence ORDER BY id")


def test_higher_correction_waits_for_probe_then_accepts(db):
    out = open_higher(db, reason="上次是手滑")
    assert (out["status"], out["probe_required"], out["kp_state"]["state"]) == ("pending", True, "gap")
    assert (out["kp_state"]["pending"], out["kp_state"]["pending_reason"]) == (1, "correction") and "手滑" not in json.dumps(out)
    cid = out["correction_id"]
    assert db.apply_correction(action="open", kp_id=KP, direction="higher")["correction_id"] == cid     # 不重复发起
    probe = db.record_event(event(ts=T("13:05"), item_kind="followup"))
    assert probe["kp_state"]["pending"] == 1                                                      # 记了作答，还没结算
    db.now = lambda: "2026-12-02T13:10:00.000Z"
    done = db.apply_correction(action="resolve", correction_id=cid, probe_event_id=probe["event_id"])
    assert (done["status"], done["probe_required"], done["kp_state"]["pending"]) == ("accepted", False, 0)
    c, = rows(db, "SELECT * FROM corrections")
    assert (c["reason"], c["probe_event_id"], c["probe_result"], c["probe_activity_id"], c["resolved_at"]) == (
        "上次是手滑", probe["event_id"], "correct", "ACT-S01-003", "2026-12-02T13:10:00.000Z")
    opened, resolved = evidence(db)[-2:]
    assert (opened["kind"], opened["correction_id"], opened["result"], opened["pending_after"]) == ("correction", cid, None, 1)
    assert (resolved["kind"], resolved["result"], resolved["pending_after"]) == ("correction", "correct", 0)
    assert json.loads(resolved["event_ids"]) == [probe["event_id"]]
    with pytest.raises(store.LocalError, match="LOCAL-409-01"):
        db.apply_correction(action="resolve", correction_id=cid, probe_event_id=probe["event_id"])


@pytest.mark.parametrize("over", [{"result": "incorrect"}, {"hint_level": 2}])
def test_higher_correction_rejected_by_probe(db, over):
    cid = open_higher(db)["correction_id"]
    probe = db.record_event(event(ts=T("13:05"), **over))
    done = db.apply_correction(action="resolve", correction_id=cid, probe_event_id=probe["event_id"])
    assert (done["status"], done["kp_state"]["state"], done["kp_state"]["pending"]) == ("rejected", "gap", 0)
    assert state_count(db) == 4                                                                   # 验证题照常计入


def state_count(db):
    return rows(db, "SELECT evidence_count FROM kp_state WHERE kp_id = ?", KP)[0]["evidence_count"]


def test_lower_correction_applies_at_once(db):
    ids = [db.record_event(event())["event_id"] for _ in range(4)]
    out = db.apply_correction(action="open", kp_id=KP, direction="lower")
    assert (out["status"], out["probe_required"], out["kp_state"]["state"], out["kp_state"]["p_mastery"]) == ("accepted", False, "gap", 0.5)
    last = evidence(db)[-1]
    assert (last["kind"], last["state_before"], last["state_after"], last["result"]) == ("correction", "partial", "gap", None)
    with pytest.raises(store.LocalError, match="LOCAL-409-01"):
        db.apply_correction(action="resolve", correction_id=out["correction_id"], probe_event_id=ids[0])


def test_correction_errors_change_nothing(db):
    with pytest.raises(store.LocalError, match="LOCAL-404-01"):
        db.apply_correction(action="open", kp_id="KP-RAG-004", direction="lower")                 # 没有记录，无从更正
    cid = open_higher(db)["correction_id"]
    early = db.record_event(event(ts=T("12:30")))
    other = db.record_event(event(kp_id="KP-RAG-001", ts=T("13:05")))
    ask = db.record_event(event(op="ask", result=..., item_kind=..., hint_level=..., ts=T("13:06")))
    for probe in (early, other, ask):
        with pytest.raises(store.LocalError, match="LOCAL-422-01"):
            db.apply_correction(action="resolve", correction_id=cid, probe_event_id=probe["event_id"])
    for bad in ({"correction_id": 99, "probe_event_id": early["event_id"]}, {"correction_id": cid, "probe_event_id": str(uuid.uuid4())}):
        with pytest.raises(store.LocalError, match="LOCAL-404-01"):
            db.apply_correction(action="resolve", **bad)
    assert rows(db, "SELECT status, probe_event_id FROM corrections") == [{"status": "pending", "probe_event_id": None}]
