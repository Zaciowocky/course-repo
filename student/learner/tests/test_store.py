"""learner.db 读写与 record_event：对照 contracts/learner.sql、local-mcp-tools.yaml。"""
import json
import multiprocessing
import pathlib
import sqlite3
import sys
import threading
import uuid

import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "student"))
from learner import store  # noqa: E402
from learner.knowledge import load_knowledge  # noqa: E402

TOOLS = {t["name"]: t for t in yaml.safe_load((ROOT / "contracts/local-mcp-tools.yaml").read_text(encoding="utf8"))["tools"]}
KPS = load_knowledge(ROOT)
KP = "KP-RAG-003"       # 先修 KP-RAG-001


@pytest.fixture
def db(tmp_path):
    learner = store.Learner(tmp_path / "learner.db", KPS)
    yield learner
    learner.close()


def event(**over):
    e = {"course_id": "RAG", "version": "v0.2.0", "session_id": "S01", "kp_id": KP, "page_id": "PG-S01-003",
         "activity_id": "ACT-S01-003", "op": "answer", "result": "correct", "hint_level": 0, "item_kind": "check"}
    return {k: v for k, v in {**e, **over}.items() if v is not ...}


def rows(db, sql, *args):
    return [dict(r) for r in db.con.execute(sql, args)]


def state(db, kp=KP):
    return rows(db, "SELECT * FROM kp_state WHERE kp_id = ?", kp)[0]


def test_output_matches_contract(db):
    out = db.record_event(event())
    spec = TOOLS["record_event"]["output"]
    assert set(out) == set(spec) and set(out["kp_state"]) == set(spec["kp_state"]["columns"])
    example = TOOLS["record_event"]["example"]
    assert db.record_event(example)["counted_as_evidence"]


def test_event_stored_in_utc_with_id_filled(db):
    out = db.record_event(event(ts="2026-12-02T20:15:00+08:00"))
    assert rows(db, "SELECT event_id, ts FROM events") == [{"event_id": out["event_id"], "ts": "2026-12-02T12:15:00.000Z"}]
    assert uuid.UUID(out["event_id"])
    db.now = lambda: "2026-12-03T12:15:00.000Z"
    db.record_event(event(op="revisit", result=..., item_kind=...))
    assert state(db)["retention"] == pytest.approx(0.5)                      # 半衰期 1 天，过了 1 天


def test_replay_counts_once(db):
    e = event(event_id=str(uuid.uuid4()))
    first, again = db.record_event(e), db.record_event(e)
    assert not first["duplicate"] and again["duplicate"] and not again["counted_as_evidence"]
    assert again["kp_state"] == first["kp_state"] and state(db)["attempts"] == 1


def test_state_change_writes_one_evidence_row_with_its_events(db):
    ids = [db.record_event(event())["event_id"] for _ in range(2)]
    assert rows(db, "SELECT * FROM evidence") == []
    out = db.record_event(event())
    assert out["state_changed"] and out["kp_state"]["state"] == "partial"
    row, = rows(db, "SELECT * FROM evidence")
    assert json.loads(row["event_ids"]) == ids + [out["event_id"]]
    assert (row["state_before"], row["state_after"], row["pending_after"], row["kind"], row["result"]) == (
        "unseen", "partial", 0, "check", "correct")
    assert not db.record_event(event())["state_changed"]
    last = db.record_event(event(result="incorrect", misconception="MIS-RAG-003-01"))
    assert last["kp_state"]["state"] == "gap"
    second = rows(db, "SELECT * FROM evidence ORDER BY id")[1]
    assert len(json.loads(second["event_ids"])) == 2 and second["state_before"] == "partial"     # 只列上次变化之后的
    assert rows(db, "SELECT code, count, status FROM kp_misconceptions") == [
        {"code": "MIS-RAG-003-01", "count": 1, "status": "active"}]


def test_late_event_is_placed_by_time(db):
    for minute, result in ((10, "correct"), (20, "correct"), (30, "correct")):
        db.record_event(event(ts=f"2026-12-02T12:{minute}:00Z", result=result))
    db.record_event(event(ts="2026-12-02T12:05:00Z", result="incorrect"))
    late = state(db)["p_mastery"]
    other = store.Learner(":memory:", KPS)
    for minute, result in ((5, "incorrect"), (10, "correct"), (20, "correct"), (30, "correct")):
        other.record_event(event(ts=f"2026-12-02T12:{minute:02d}:00Z", result=result))
    assert late == state(other)["p_mastery"]


def test_signals_do_not_touch_judgement(db):
    for _ in range(3):
        db.record_event(event())
    before = state(db)
    out = db.record_event(event(op="ask", result=..., item_kind=..., hint_level=...))
    assert not out["counted_as_evidence"] and not out["state_changed"]
    after = state(db)
    assert after["ask_count"] == 1
    assert all(after[k] == before[k] for k in ("state", "pending", "p_mastery", "evidence_count", "half_life_days"))
    first = db.record_event(event(kp_id="KP-RAG-001", op="page_enter", result=..., item_kind=..., activity_id=...))["kp_state"]
    assert (first["state"], first["pending"], first["p_mastery"]) == ("unseen", 1, None)


def test_signal_keeps_version_until_next_evidence(db):
    """课程升级后只翻了页：判定和它依据的版本不变，否则看不出哪些知识点要复核。"""
    db.record_event(event())
    before = state(db)
    db.kps = {**KPS, KP: {**KPS[KP], "difficulty": "挑战"}}
    keys = ("p_mastery", "course_version", "kp_rev")
    db.record_event(event(op="revisit", version="v0.3.0", result=..., item_kind=...))
    assert [state(db)[k] for k in keys] == [before[k] for k in keys]
    db.record_event(event(version="v0.3.0"))
    assert state(db)["course_version"] == "v0.3.0" and state(db)["kp_rev"] != before["kp_rev"]
    db.record_event(event(ts="2026-01-01T00:00:00Z"))                        # 补发的旧版本作答不把版本改回去
    assert state(db)["course_version"] == "v0.3.0"


def test_unknown_op_stored_but_ignored(db):
    out = db.record_event(event(op="scroll_deep", result=..., item_kind=...))
    assert out["ignored"] and len(rows(db, "SELECT * FROM events")) == 1 and rows(db, "SELECT * FROM kp_state") == []
    db.record_event(event())
    assert state(db)["attempts"] == 1


@pytest.mark.parametrize("bad", [
    {"kp_id": "KP-1"}, {"kp_id": KP + "\n"}, {"version": ...}, {"question": "学生原话"}, {"op": "学生原话"}, {"op": "DROP TABLE"},
    {"result": "maybe"}, {"hint_level": 5}, {"misconception": "MIS-RAG-003-01"}, {"ts": "2026-12-02"},
    {"ts": "2026-02-30T00:00:00Z"}, {"ts": "2026-12-02T00:00:00+25:00"}, {"ts": "0001-01-01T00:00:00+08:00"},
    {"event_id": "x"}, {"op": "revisit", "page_id": ..., "result": ...}, {"duration_s": -1}, {"duration_s": "60"},
])
def test_bad_event_rejected_and_nothing_written(db, bad):
    with pytest.raises(store.LocalError) as e:
        db.record_event(event(**bad))
    assert e.value.code == "LOCAL-422-01" and rows(db, "SELECT * FROM events") == []
    assert {c["code"] for c in yaml.safe_load((ROOT / "contracts/local-mcp-tools.yaml").read_text(encoding="utf8"))["errors"]} >= {e.value.code}


def test_long_duration_is_capped(db):
    db.record_event(event(op="page_leave", duration_s=99999, result=..., item_kind=..., hint_level=...))
    assert rows(db, "SELECT duration_s FROM events") == [{"duration_s": 3600}] and state(db)["long_stay_count"] == 1


def test_failure_rolls_back_everything(db, monkeypatch):
    monkeypatch.setattr(db, "_event_result", lambda *a, **k: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        db.record_event(event())
    assert rows(db, "SELECT * FROM events") == [] and rows(db, "SELECT * FROM kp_state") == []
    monkeypatch.undo()
    assert db.record_event(event())["counted_as_evidence"]


def test_lesson_state(db):
    enter = dict(op="page_enter", result=..., item_kind=..., hint_level=..., activity_id=...)
    db.record_event(event(**enter, ts="2026-12-02T12:00:00Z"))
    db.record_event(event(ts="2026-12-02T12:10:00Z"))
    db.record_event(event(ts="2026-12-02T12:11:00Z", done=True))
    db.record_event(event(ts="2026-12-02T12:12:00Z"))
    db.record_event(event(**{**enter, "page_id": "PG-S01-001"}, ts="2026-12-02T11:00:00Z"))    # 补发的旧翻页
    lesson, = rows(db, "SELECT * FROM lesson_state")
    assert (lesson["current_page_id"], lesson["current_activity_id"], lesson["pinned_version"]) == ("PG-S01-003", "ACT-S01-003", "v0.2.0")
    assert json.loads(lesson["activity_status"]) == {"ACT-S01-003": "done"} and lesson["updated_at"] == "2026-12-02T12:12:00.000Z"
    db.record_event(event(session_id=..., kp_id="KP-RAG-001"))
    assert len(rows(db, "SELECT * FROM lesson_state")) == 1


def test_prereq_gaps_follow_the_prerequisite(db):
    db.record_event(event())
    for _ in range(3):
        db.record_event(event(kp_id="KP-RAG-001", result="incorrect"))
    assert json.loads(state(db)["prereq_gaps"]) == ["KP-RAG-001"]
    for _ in range(6):
        db.record_event(event(kp_id="KP-RAG-001"))
    assert json.loads(state(db)["prereq_gaps"]) == []


def test_reopen_keeps_data_and_wrong_versions_refused(tmp_path):
    path = tmp_path / "learner.db"
    first = store.Learner(path, KPS)
    first.record_event(event())
    first.close()
    second = store.Learner(path, KPS)
    assert state(second)["attempts"] == 1
    second.con.execute("UPDATE meta SET value = '9.0.0'")
    second.close()
    (tmp_path / "text.db").write_text("不是数据库" * 500, encoding="utf8")
    sqlite3.connect(tmp_path / "other.db").execute("CREATE TABLE t (x)").connection.close()
    for name in ("learner.db", "text.db", "other.db"):
        with pytest.raises(store.LocalError, match="LOCAL-412-01"):
            store.Learner(tmp_path / name, KPS)


def _worker(path, n):
    learner = store.Learner(path, KPS)
    for _ in range(n):
        learner.record_event(event())
    learner.close()


def test_two_processes_can_write_at_once(tmp_path):
    path = str(tmp_path / "learner.db")
    jobs = [multiprocessing.get_context("spawn").Process(target=_worker, args=(path, 15)) for _ in range(3)]
    [j.start() for j in jobs], [j.join(60) for j in jobs]
    assert [j.exitcode for j in jobs] == [0, 0, 0]
    learner = store.Learner(path, KPS)
    assert state(learner)["attempts"] == 45 and len(rows(learner, "SELECT * FROM evidence")) == 1
    learner.close()


def test_interrupted_creation_leaves_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "SQL", store.SQL + " SELECT * FROM nowhere;")
    with pytest.raises(store.LocalError):
        store.Learner(tmp_path / "learner.db", KPS)
    monkeypatch.undo()
    store.Learner(tmp_path / "learner.db", KPS).close()


def test_many_open_a_new_file_at_once(tmp_path):
    """工作台和学伴第一次同时打开：只建一次表，谁都不报错。"""
    for n in range(20):
        path, barrier, errors = tmp_path / f"{n}.db", threading.Barrier(6), []

        def work():
            barrier.wait()
            try:
                learner = store.Learner(path, KPS)
                learner.record_event(event())
                learner.close()
            except Exception as e:      # noqa: BLE001
                errors.append(e)
        threads = [threading.Thread(target=work) for _ in range(6)]
        [t.start() for t in threads], [t.join() for t in threads]
        assert errors == []


def test_one_learner_shared_by_threads(db):
    threads = [threading.Thread(target=lambda: [db.record_event(event()) for _ in range(20)]) for _ in range(4)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert state(db)["attempts"] == 80


# ---------- 同一道题只算第一次（profile-rules.yaml 的 first_answer_only_by） ----------
def made(n, **over):
    """学伴出的第 n 道题。"""
    return event(activity_id=..., item_kind="followup", item_hash=f"{n:016x}", **over)


def test_same_made_question_counts_once(db):
    outs = [db.record_event(made(1)) for _ in range(6)]
    assert [o["counted_as_evidence"] for o in outs] == [True] + [False] * 5
    s = state(db)
    assert (s["state"], s["pending"], s["evidence_count"], s["correct_alone"], s["attempts"]) == ("unseen", 1, 1, 1, 6)
    db.record_event(made(2)), db.record_event(made(3))
    assert (state(db)["state"], state(db)["evidence_count"]) == ("partial", 3)          # 三道不同的题才够判档
    assert len(db.recent_evidence(KP)) == 3


def test_answering_again_after_explanation_changes_nothing(db):
    db.record_event(made(1, result="incorrect", misconception="MIS-RAG-003-02"))
    before = state(db)["p_mastery"]
    assert not db.record_event(made(1))["counted_as_evidence"]                           # 看过解析再答对
    assert state(db)["p_mastery"] == before and state(db)["correct_alone"] == 0


def test_first_answer_is_by_time_not_arrival(db):
    """离线补发：先到的是第二次作答，后到的才是第一次。"""
    db.record_event(made(1, ts="2026-12-02T10:00:00Z"))
    assert db.record_event(made(1, ts="2026-12-02T09:00:00Z", result="incorrect"))["counted_as_evidence"]
    assert (state(db)["wrong"], state(db)["correct_alone"], state(db)["evidence_count"]) == (1, 0, 1)


def test_courseware_activity_still_counts_every_time(db):
    assert [db.record_event(event())["counted_as_evidence"] for _ in range(3)] == [True] * 3


# ---------- 0.1.1 新增的列：旧数据库打开时补上 ----------
def old_db(path):
    """0.1.0 建的 learner.db（events 没有 overlay_id），里面已有一条作答。"""
    sql = store.SQL.replace("'schema_version', '0.1.1'", "'schema_version', '0.1.0'")
    cut = sql.index("  overlay_id    TEXT")
    sql = sql[:cut] + sql[sql.index(") STRICT;", cut):]
    sql = sql.replace("  misconception TEXT,                         -- MIS 编码或 other，只出现在做错的作答上\n)",
                      "  misconception TEXT                          -- MIS 编码或 other，只出现在做错的作答上\n)")
    con = sqlite3.connect(path)
    con.executescript(sql)
    con.execute("INSERT INTO events (event_id, ts, course_id, version, kp_id, op, result, item_kind) "
                "VALUES ('old', '2026-12-01T10:00:00.000Z', 'RAG', 'v0.2.0', ?, 'answer', 'correct', 'check')", (KP,))
    con.commit()
    assert "overlay_id" not in {r[1] for r in con.execute("PRAGMA table_info(events)")}
    con.close()


def test_old_database_gets_new_column_and_keeps_records(tmp_path):
    path = tmp_path / "learner.db"
    old_db(path)
    learner = store.Learner(path, KPS)
    learner.record_event(event(op="page_enter", result=..., item_kind=..., activity_id=..., overlay_id="OV-003-01"))
    assert rows(learner, "SELECT event_id, overlay_id FROM events ORDER BY ts")[0] == {"event_id": "old", "overlay_id": None}
    assert rows(learner, "SELECT count(*) AS n FROM events WHERE overlay_id = 'OV-003-01'") == [{"n": 1}]
    assert rows(learner, "SELECT value FROM meta WHERE key = 'schema_version'") == [{"value": store.DB_VERSION}]
    with pytest.raises(sqlite3.DatabaseError, match="只追加"):                           # 触发器还在
        learner.con.execute("DELETE FROM events")
    learner.close()


def test_old_database_opened_by_several_at_once(tmp_path):
    for n in range(10):
        path, barrier, errors = tmp_path / f"{n}.db", threading.Barrier(5), []
        old_db(path)

        def work():
            barrier.wait()
            try:
                store.Learner(path, KPS).close()
            except Exception as e:      # noqa: BLE001
                errors.append(e)
        threads = [threading.Thread(target=work) for _ in range(5)]
        [t.start() for t in threads], [t.join() for t in threads]
        assert errors == []


def test_overlay_reveal_is_a_known_signal(db):
    out = db.record_event(event(op="overlay_reveal", result=..., item_kind=..., activity_id=...))
    assert not out["ignored"] and not out["counted_as_evidence"]
    for bad in (event(op="overlay_reveal", page_id=..., result=..., item_kind=...), event(overlay_id="OV-003-01", page_id=...)):
        with pytest.raises(store.LocalError):                                            # 两样都要说是哪一页
            db.record_event(bad)
