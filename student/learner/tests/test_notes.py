"""问答记忆、讲法记忆、课节摘要：对照 local-mcp-tools.yaml 与 profile-rules.yaml 的 strategies。"""
import pytest
from test_store import KP, TOOLS, db, event, rows, store  # noqa: F401  db 是共用的 fixture

T = "2026-12-02T{}:00Z".format
NOTES = ("add_qa", "search_memory", "update_strategy", "write_session_summary", "get_session_summary")


def columns(db, table):
    return {r[1] for r in db.con.execute(f"PRAGMA table_info({table})")}


def test_outputs_match_contract(db):
    out = {name: getattr(db, name)(**TOOLS[name]["example"]) for name in NOTES}
    spec = {name: TOOLS[name]["output"] for name in NOTES}
    assert all(set(out[n]) == set(spec[n]) for n in ("add_qa", "update_strategy", "write_session_summary", "get_session_summary"))
    assert set(out["search_memory"]) == {"qa", "strategies"}                              # 只返回要的库
    assert set(out["search_memory"]["qa"][0]) == set(spec["search_memory"]["qa"]["columns"])
    again = db.search_memory(**TOOLS["search_memory"]["example"])                          # 讲法记完之后再查
    assert set(out["update_strategy"]["strategy"]) == columns(db, "strategies") == set(again["strategies"][0])
    assert set(out["get_session_summary"]["summary"]) == columns(db, "sessions")
    db.add_mistake(kp_id=KP, item={"activity_id": "ACT-S01-003"}, stem_snapshot="题干", judged_by="auto",
                   source_event_id=db.record_event(event(result="incorrect"))["event_id"])
    found = db.search_memory(kinds=["mistakes", "sessions"])
    assert set(found["mistakes"][0]) == set(spec["search_memory"]["mistakes"]["columns"])
    assert set(found["sessions"][0]) == set(spec["search_memory"]["sessions"]["columns"])


@pytest.mark.parametrize("name,args", [
    ("add_qa", {"question_summary": "问了什么"}), ("add_qa", {"kp_id": KP, "question_summary": "长" * 201}),
    ("add_qa", {"kp_id": KP, "question_summary": "问", "struggle": ["ask"]}), ("add_qa", {"kp_id": KP, "question_summary": "问", "question_raw": "原话"}),
    ("search_memory", {"kinds": []}), ("search_memory", {"text": "长" * 51}),
    ("update_strategy", {"kp_id": KP, "kind": "analogy", "event": "rating"}), ("update_strategy", {"kp_id": KP, "kind": "song", "event": "used"}),
    ("write_session_summary", {"course_id": "RAG", "session_id": "S01", "course_version": "v0.1.0"}),
    ("write_session_summary", {"course_id": "RAG", "session_id": "S01", "course_version": "v0.1.0", "started_at": "2026-02-30T00:00:00Z"}),
    ("write_session_summary", {"course_id": "RAG", "session_id": "S01", "course_version": "v0.1.0", "started_at": T("12:00"), "ended_at": T("11:00")}),
    ("write_session_summary", {"course_id": "RAG", "session_id": "S01", "course_version": "v0.1.0", "started_at": T("12:00"), "next_start": {}}),
    ("get_session_summary", {}),
])
def test_bad_input_rejected(db, name, args):
    with pytest.raises(store.LocalError) as e:
        getattr(db, name)(**args)
    assert e.value.code == "LOCAL-422-01"
    assert all(rows(db, f"SELECT * FROM {t}") == [] for t in ("qa_memory", "strategies", "sessions"))


def test_qa_create_then_update_only_given_fields(db):
    qa = db.add_qa(kp_id=KP, page_id="PG-S01-003", question_summary="为什么返回片段", struggle=["revisit"])["qa_id"]
    db.con.execute("UPDATE qa_memory SET question_raw = '学生原话' WHERE id = ?", (qa,))          # 工作台补写原话
    assert db.add_qa(qa_id=qa, resolved=True, followup={"item_hash": "a" * 16}, followup_result="correct") == {"qa_id": qa}
    row, = rows(db, "SELECT * FROM qa_memory")
    assert (row["question_summary"], row["page_id"], row["struggle"], row["question_raw"]) == ("为什么返回片段", "PG-S01-003", '["revisit"]', "学生原话")
    assert (row["resolved"], row["followup_item_hash"], row["followup_activity_id"], row["followup_result"]) == (1, "a" * 16, None, "correct")
    for bad in ({"qa_id": 99, "resolved": True}, {"kp_id": KP, "question_summary": "问", "mistake_id": 7}):
        with pytest.raises(store.LocalError, match="LOCAL-404-01"):
            db.add_qa(**bad)
    assert len(rows(db, "SELECT * FROM qa_memory")) == 1


def test_search_filters_and_newest_first(db):
    db.now = lambda: "2026-12-02T10:00:00.000Z"
    old = db.add_qa(kp_id=KP, question_summary="余弦相似度为什么是负数", answer_summary="看方向", resolved=True)["qa_id"]
    db.now = lambda: "2026-12-02T11:00:00.000Z"
    new = db.add_qa(kp_id=KP, question_summary="top-k 选多少", answer_summary="看相似度分布")["qa_id"]
    db.add_qa(kp_id="KP-RAG-001", question_summary="什么是检索")
    db.con.execute("UPDATE qa_memory SET question_raw = '余弦到底是啥' WHERE id = ?", (new,))
    ids = lambda **a: [r["id"] for r in db.search_memory(kinds=["qa"], **a)["qa"]]       # noqa: E731
    assert ids(kp_id=KP) == [new, old] and ids(kp_id=KP, limit=1) == [new]
    assert ids(text="相似度") == [new, old] and ids(text="余弦") == [old]                  # 只查摘要，不查学生原话
    assert ids(kp_id=KP, unresolved_only=True) == [new]
    assert "question_raw" not in str(db.search_memory(kinds=["qa", "mistakes", "strategies", "sessions"]))


def test_search_sessions_and_strategies(db):
    db.write_session_summary(course_id="RAG", session_id="S01", course_version="v0.1.0", kp_ids=[KP], stuck_summary="分不清检索和生成",
                             started_at=T("10:00"), ended_at=T("11:00"))
    db.write_session_summary(course_id="RAG", session_id="S02", course_version="v0.1.0", kp_ids=["KP-RAG-005"], started_at=T("12:00"))
    db.update_strategy(kp_id=KP, kind="analogy", event="used")
    db.update_strategy(kp_id="KP-RAG-001", kind="example", event="used")
    found = db.search_memory(kp_id=KP, kinds=["sessions", "strategies"])
    assert [s["kp_ids"] for s in found["sessions"]] == [[KP]] and [s["kind"] for s in found["strategies"]] == ["analogy"]
    assert [s["session_id"] for s in db.search_memory(kinds=["sessions"], text="检索")["sessions"]] == ["S01"]
    assert [s["session_id"] for s in db.search_memory(kinds=["sessions"], unresolved_only=True)["sessions"]] == ["S02"]   # 还没结束
    assert len(db.search_memory(kinds=["strategies"], text="随便")["strategies"]) == 2     # 讲法没有文字，不按 text 过滤


def test_strategy_used_and_rating(db):
    db.now = lambda: "2026-12-02T12:00:00.000Z"
    db.update_strategy(kp_id=KP, kind="analogy", event="used")
    s = db.update_strategy(kp_id=KP, kind="analogy", event="used")["strategy"]
    assert (s["used_count"], s["awaiting_outcome"], s["last_used_at"], s["success_after"]) == (2, 1, "2026-12-02T12:00:00.000Z", 0)
    db.update_strategy(kp_id=KP, kind="analogy", event="rating", rating="up")
    s = db.update_strategy(kp_id=KP, kind="diagram", event="rating", rating="down")["strategy"]
    assert (s["used_count"], s["rating_down"], s["awaiting_outcome"], s["last_used_at"]) == (0, 1, 0, None)
    assert rows(db, "SELECT kind, rating_up, used_count FROM strategies ORDER BY kind") == [
        {"kind": "analogy", "rating_up": 1, "used_count": 2}, {"kind": "diagram", "rating_up": 0, "used_count": 0}]


@pytest.mark.parametrize("over,success", [({}, 1), ({"hint_level": 2}, 0), ({"result": "incorrect"}, 0)])
def test_strategy_settles_on_next_evidence(db, over, success):
    db.now = lambda: "2026-12-02T12:00:00.000Z"
    db.update_strategy(kp_id=KP, kind="analogy", event="used")
    db.record_event(event(ts=T("11:00")))                                               # 讲解之前的补发作答，不算
    db.record_event(event(kp_id="KP-RAG-001", ts=T("12:01")))                           # 别的知识点，不算
    db.record_event(event(op="ask", result=..., item_kind=..., hint_level=..., ts=T("12:01")))
    assert rows(db, "SELECT awaiting_outcome FROM strategies") == [{"awaiting_outcome": 1}]
    db.record_event(event(**over, ts=T("12:05")))
    db.record_event(event(ts=T("12:06")))                                               # 已经结算过，不再算
    assert rows(db, "SELECT success_after, awaiting_outcome FROM strategies") == [{"success_after": success, "awaiting_outcome": 0}]


def test_session_summary_latest_first(db):
    assert db.get_session_summary(course_id="RAG") == {"summary": None}
    first = db.write_session_summary(course_id="RAG", session_id="S01", course_version="v0.1.0", todo=["做完测验"],
                                     next_start={"page_id": "PG-S01-004"}, started_at="2026-12-02T19:00:00+08:00")["summary_id"]
    later = db.write_session_summary(course_id="RAG", session_id="S02", course_version="v0.1.0", started_at=T("12:00"))["summary_id"]
    s = db.get_session_summary(course_id="RAG", session_id="S01")["summary"]
    assert (s["id"], s["started_at"], s["todo"], s["next_start"], s["kp_ids"], s["ended_at"]) == (
        first, "2026-12-02T11:00:00.000Z", ["做完测验"], {"page_id": "PG-S01-004"}, [], None)
    assert db.get_session_summary(course_id="RAG")["summary"]["id"] == later
    assert db.get_session_summary(course_id="NLP") == {"summary": None}
