"""我的记录：初问卷、四个记忆库的查看与删除、导出；每次写完存 profile.json 快照（任务书 2.2、4.2、4.3）。"""
import json

import pytest
from test_store import KP, KPS, db, event, rows, store  # noqa: F401  db 是共用的 fixture


def snapshot(db):
    return json.loads(db.snapshot_path.read_text(encoding="utf8"))


def fill(db):
    """四个记忆库各放一点：两道错题、一条问答（带原问题、关联第一道错题）、一条讲法、一条课节摘要。"""
    first = db.add_mistake(kp_id=KP, item={"activity_id": "ACT-S01-003"}, stem_snapshot="题干一", judged_by="auto",
                           source_event_id=db.record_event(event(result="incorrect"))["event_id"])["mistake_id"]
    db.add_mistake(kp_id=KP, item={"item_hash": "ab" * 8}, stem_snapshot="题干二", judged_by="agent",
                   source_event_id=db.record_event(event(result="incorrect"))["event_id"])
    qa = db.add_qa(kp_id=KP, question_summary="问相似度怎么算", mistake_id=first)["qa_id"]
    db.con.execute("UPDATE qa_memory SET question_raw = '余弦相似度到底是啥' WHERE id = ?", (qa,))   # 原问题由工作台写
    db.update_strategy(kp_id=KP, kind="analogy", event="used")
    db.write_session_summary(course_id="RAG", session_id="S01", course_version="0.2.0", started_at="2026-12-02T10:00:00Z")
    return first, qa


def test_basic_profile(db):
    assert db.get_profile() == {"goal": None, "depth": None, "prior_self": {}, "explain_pref": [], "pace": None,
                                "minutes_per_sitting": None, "updated_at": None}
    out = db.set_profile(goal="build", prior_self={"python": 2, "probability": 0}, explain_pref=["code", "example"], minutes_per_sitting=40)
    assert (out["goal"], out["prior_self"], out["explain_pref"], out["minutes_per_sitting"], out["depth"]) == (
        "build", {"python": 2, "probability": 0}, ["code", "example"], 40, None)
    db.set_report_tier("standard")
    assert db.set_profile(goal=None, pace="slow")["goal"] is None and db.get_report_tier()["tier"] == "standard"   # 只改给了的
    assert "report_tier" not in db.get_profile()


@pytest.mark.parametrize("fields", [{"goal": "fun"}, {"depth": 3}, {"pace": "slowly"}, {"minutes_per_sitting": 0}, {"minutes_per_sitting": "40"},
                                    {"explain_pref": ["song"]}, {"explain_pref": ["code", "code"]}, {"prior_self": {"python": 4}},
                                    {"prior_self": {"": 1}}, {"prior_self": ["python"]}, {"report_tier": "standard"}, {"goal": "pass", "x": 1}])
def test_bad_profile_rejected(db, fields):
    with pytest.raises(store.LocalError) as e:
        db.set_profile(**fields)
    assert e.value.code == "LOCAL-422-01" and rows(db, "SELECT * FROM student_profile") == []


def test_memories_listed_and_forgotten(db):
    first, qa = fill(db)
    got = db.memories()
    assert [len(got[k]) for k in ("mistakes", "qa", "strategies", "sessions")] == [2, 1, 1, 1]
    assert got["mistakes"][0]["stem_snapshot"] == "题干二" and got["qa"][0]["question_raw"] == "余弦相似度到底是啥"
    assert db.forget("qa", qa, raw_only=True) == 1 and db.forget("qa", qa, raw_only=True) == 0      # 只删原问题，摘要留着
    assert db.memories()["qa"][0]["question_raw"] is None and db.memories()["qa"][0]["question_summary"] == "问相似度怎么算"
    assert db.forget("mistakes", first) == 1
    assert db.memories()["qa"][0]["mistake_id"] is None and len(db.memories()["mistakes"]) == 1     # 关联置空
    assert db.forget("strategies", f"{KP}/analogy") == 1 and db.forget("sessions") == 1 and db.forget("mistakes") == 1
    assert db.memories() == {"mistakes": [], "qa": db.memories()["qa"], "strategies": [], "sessions": []}
    assert len(rows(db, "SELECT * FROM events")) == 2                                              # 事件表只追加，不跟着删


@pytest.mark.parametrize("args", [("notes", 1), ("mistakes", "1"), ("strategies", KP), ("mistakes", 1, True), ("kp_state", None)])
def test_bad_forget_rejected(db, args):
    fill(db)
    with pytest.raises(store.LocalError):
        db.forget(*args)
    assert [len(v) for v in db.memories().values()] == [2, 1, 1, 1]


def test_export_has_every_table(db):
    fill(db)
    out = db.export_all()
    assert out["db_version"] == store.DB_VERSION and {"events", "kp_state", "mistakes", "qa_memory", "strategies", "sessions",
                                                     "student_profile", "lesson_state", "corrections"} <= set(out["tables"])
    assert out["tables"]["qa_memory"][0]["question_raw"] == "余弦相似度到底是啥" and len(out["tables"]["events"]) == 2
    json.dumps(out, ensure_ascii=False)                                                            # 能直接存成文件


def test_snapshot_after_every_write(db):
    assert not db.snapshot_path.exists()
    db.record_event(event(result="correct"))
    snap = snapshot(db)
    assert snap["version"] == "profile.v0.1" and [k["kp_id"] for k in snap["kps"]] == sorted(KPS)  # 没记录的知识点也列出
    kp = next(k for k in snap["kps"] if k["kp_id"] == KP)
    assert kp == {**db.get_kp_state(kp_ids=[KP])["items"][0]} and kp["evidence_count"] == 1
    assert [(lesson["session_id"], lesson["pinned_version"]) for lesson in snap["lessons"]] == [("S01", event()["version"])]
    db.set_profile(goal="understand")
    assert snapshot(db)["student"]["goal"] == "understand"
    fill(db)
    assert "题干一" not in db.snapshot_path.read_text(encoding="utf8")                              # 快照里没有题干和原问题
    assert "余弦" not in db.snapshot_path.read_text(encoding="utf8")
    assert not list(db.snapshot_path.parent.glob(".profile-*.tmp"))


def test_snapshot_failure_does_not_break_writes(db, monkeypatch):
    monkeypatch.setattr(db, "profile_snapshot", lambda: 1 / 0)
    assert db.record_event(event(result="correct"))["state_changed"] is not None
    assert len(rows(db, "SELECT * FROM events")) == 1 and not db.snapshot_path.exists()


def test_memory_db_has_no_snapshot():
    other = store.Learner(":memory:", KPS)
    other.record_event(event(result="correct"))
    assert other.snapshot_path is None
    other.close()
