"""错题本与复习排期：对照 local-mcp-tools.yaml 与 profile-rules.yaml 的 review。"""
import uuid
from datetime import timedelta, timezone

import pytest
from test_store import KP, KPS, TOOLS, event, rows, store

CST = timezone(timedelta(hours=8))            # 学生本机时区
T = "2026-12-{}:00Z".format                  # T("02T12:00") = 2026-12-02 12:00 UTC = 北京时间 20:00


@pytest.fixture
def db(tmp_path):
    learner = store.Learner(tmp_path / "learner.db", KPS, now=lambda: "2026-12-03T01:00:00.000Z", tz=CST)   # 北京时间 12-03 上午 9 点
    yield learner
    learner.close()


def wrong(db, ts=T("02T12:00"), kp=KP, **over):
    """记一次做错，再记进错题本。"""
    e = db.record_event(event(kp_id=kp, result="incorrect", ts=ts, activity_id=over.pop("activity_id", "ACT-S01-003")))
    item = over.pop("item", {"activity_id": "ACT-S01-003"})
    return db.add_mistake(kp_id=kp, item=item, stem_snapshot="题干", judged_by="auto", source_event_id=e["event_id"], **over)


def review(db, mistake, ts, **over):
    e = db.record_event(event(item_kind="review", ts=ts, **over))
    return db.record_review(mistake_id=mistake, event_id=e["event_id"])["mistake"]


def test_outputs_match_contract(db):
    spec = {name: TOOLS[name]["output"] for name in TOOLS}
    example = TOOLS["add_mistake"]["example"]
    db.record_event(event(event_id=example["source_event_id"], result="incorrect", ts=T("02T12:00")))
    out = db.add_mistake(**example)
    assert set(out) == set(spec["add_mistake"])
    due = db.list_due_reviews(**TOOLS["list_due_reviews"]["example"])
    assert set(due) == set(spec["list_due_reviews"]) and set(due["items"][0]) == set(spec["list_due_reviews"]["items"]["columns"]) | {"p_mastery"}
    assert "student_answer" not in str(due)                       # 学生答案只写入，不返回
    m = review(db, out["mistake_id"], T("03T01:00"))
    assert set(m) == set(spec["record_review"]["mistake"]["columns"])


@pytest.mark.parametrize("name,args", [
    ("add_mistake", {"kp_id": KP, "item": {"activity_id": "ACT-S01-003", "item_hash": "a" * 16}, "stem_snapshot": "题干",
                     "judged_by": "auto", "source_event_id": str(uuid.uuid4())}),
    ("add_mistake", {"kp_id": KP, "item": {}, "stem_snapshot": "题干", "judged_by": "auto", "source_event_id": str(uuid.uuid4())}),
    ("add_mistake", {"kp_id": KP, "item": {"activity_id": "ACT-S01-003"}, "stem_snapshot": "题干", "judged_by": "teacher",
                     "source_event_id": str(uuid.uuid4())}),
    ("list_due_reviews", {"limit": 6}), ("record_review", {"mistake_id": 1}),
])
def test_bad_input_rejected(db, name, args):
    with pytest.raises(store.LocalError) as e:
        getattr(db, name)(**args)
    assert e.value.code == "LOCAL-422-01"


def test_new_mistake_then_same_item_again(db):
    first = wrong(db, student_answer="生成的答案")
    assert (first["created"], first["wrong_count"], first["box"], first["next_review_at"]) == (True, 1, 1, "2026-12-03T12:00:00.000Z")
    review(db, first["mistake_id"], T("03T13:00"))                                      # 升到第 2 盒
    again = wrong(db, ts=T("04T12:00"), misconception="MIS-RAG-003-01")
    assert (again["mistake_id"], again["created"], again["wrong_count"], again["box"]) == (first["mistake_id"], False, 2, 1)
    m, = rows(db, "SELECT * FROM mistakes")
    assert (m["first_wrong_at"], m["next_review_at"], m["student_answer"], m["misconception"]) == (
        "2026-12-02T12:00:00.000Z", "2026-12-05T12:00:00.000Z", "生成的答案", "MIS-RAG-003-01")
    other = wrong(db, item={"item_hash": "a" * 16})                                     # 学伴出的题按内容哈希区分
    assert other["created"] and len(rows(db, "SELECT * FROM mistakes")) == 2


def test_add_mistake_checks_source_event(db):
    with pytest.raises(store.LocalError, match="LOCAL-404-01"):
        db.add_mistake(kp_id=KP, item={"activity_id": "ACT-S01-003"}, stem_snapshot="题干", judged_by="auto", source_event_id=str(uuid.uuid4()))
    e = db.record_event(event(kp_id="KP-RAG-001", result="incorrect"))
    with pytest.raises(store.LocalError, match="LOCAL-422-01"):
        db.add_mistake(kp_id=KP, item={"activity_id": "ACT-S01-003"}, stem_snapshot="题干", judged_by="auto", source_event_id=e["event_id"])
    assert rows(db, "SELECT * FROM mistakes") == []


def test_due_today_uses_local_date_and_priority(db):
    late = wrong(db, ts=T("01T12:00"), item={"item_hash": "1" * 16})["mistake_id"]      # 12-02 就该复习，拖过期了
    today = wrong(db, ts=T("02T12:00"))["mistake_id"]                                    # 北京时间今晚 8 点到期，上午也算今天
    weak = wrong(db, ts=T("02T13:00"), kp="KP-RAG-001", activity_id="ACT-S01-001", item={"activity_id": "ACT-S01-001"})["mistake_id"]
    wrong(db, ts=T("03T12:00"), item={"item_hash": "2" * 16})                            # 明天到期
    for _ in range(3):
        db.record_event(event(ts=T("02T14:00")))                                         # KP-RAG-003 做对几次，KP-RAG-001 掌握概率更低
    ids = lambda **a: [i["id"] for i in db.list_due_reviews(**a)["items"]]              # noqa: E731
    assert ids() == [late, weak, today]
    assert ids(limit=1) == [late] and ids(course_id="NLP") == []
    utc_minus_5 = store.Learner(db.con.execute("PRAGMA database_list").fetchone()[2], KPS, now=db.now, tz=timezone(timedelta(hours=-5)))
    assert [i["id"] for i in utc_minus_5.list_due_reviews()["items"]] == [late]          # 那边还是 12-02 晚上
    utc_minus_5.close()


def test_recurring_misconception_comes_first_when_mastery_ties(db):
    for _ in range(2):
        db.record_event(event(result="incorrect", misconception="MIS-RAG-003-02", ts=T("01T10:00")))
    plain = wrong(db, item={"item_hash": "1" * 16})["mistake_id"]
    recurring = wrong(db, item={"item_hash": "2" * 16}, misconception="MIS-RAG-003-02")["mistake_id"]
    assert [i["id"] for i in db.list_due_reviews()["items"]] == [recurring, plain]


def test_daily_limit_counts_reviews_done_today(db):
    ids = [wrong(db, item={"item_hash": f"{n:016x}"})["mistake_id"] for n in range(7)]
    for ts in (T("02T16:30"), T("02T23:00"), T("02T15:00")):                            # 北京时间 12-03 两次，12-02 一次
        db.record_event(event(item_kind="review", ts=ts))
    out = db.list_due_reviews()
    assert (out["done_today"], out["remaining_today"], len(out["items"])) == (2, 3, 3)
    assert len(db.list_due_reviews(limit=2)["items"]) == 2 and len(ids) == 7


def test_boxes_go_up_on_correct_and_back_on_wrong(db):
    mid = wrong(db)["mistake_id"]
    days = []
    for n in range(4):
        m = review(db, mid, T(f"0{3 + n}T12:00"))
        days.append((m["box"], m["next_review_at"][:10]))
    assert days == [(2, "2026-12-05"), (3, "2026-12-08"), (4, "2026-12-13"), (5, "2026-12-22")]   # 间隔 2、4、8、16 天
    assert review(db, mid, T("07T12:00"), hint_level=2)["box"] == 1                     # 提示后做对按答错算
    m = review(db, mid, T("08T12:00"), result="incorrect")
    assert (m["box"], m["box5_streak"], m["next_review_at"]) == (1, 0, "2026-12-09T12:00:00.000Z")


def test_two_correct_in_box_five_means_mastered(db):
    mid = wrong(db)["mistake_id"]
    for n in range(4):
        review(db, mid, T(f"0{3 + n}T12:00"))
    assert review(db, mid, T("07T12:00"))["box5_streak"] == 1
    assert review(db, mid, T("08T12:00"), result="incorrect")["box5_streak"] == 0        # 断了重数
    for n in range(4):
        review(db, mid, T(f"{10 + n}T12:00"))
    review(db, mid, T("14T12:00"))
    m = review(db, mid, T("15T12:00"))
    assert (m["box"], m["box5_streak"], m["status"], m["next_review_at"]) == (5, 2, "mastered", None)
    assert db.list_due_reviews()["items"] == []
    with pytest.raises(store.LocalError, match="LOCAL-409-01"):
        review(db, mid, T("16T12:00"))
    assert wrong(db, ts=T("16T12:00"))["box"] == 1                                       # 又错了：重新回到复习
    assert rows(db, "SELECT status FROM mistakes") == [{"status": "active"}]


def test_record_review_checks_the_answer(db):
    mid = wrong(db)["mistake_id"]
    for over in ({"item_kind": "check"}, {"kp_id": "KP-RAG-001"}, {"op": "ask", "result": ..., "hint_level": ...}):
        e = db.record_event(event(**{"item_kind": "review", "ts": T("03T12:00"), **over}))
        with pytest.raises(store.LocalError, match="LOCAL-422-01"):
            db.record_review(mistake_id=mid, event_id=e["event_id"])
    for bad in ({"mistake_id": 99, "event_id": e["event_id"]}, {"mistake_id": mid, "event_id": str(uuid.uuid4())}):
        with pytest.raises(store.LocalError, match="LOCAL-404-01"):
            db.record_review(**bad)
    assert rows(db, "SELECT box, box5_streak FROM mistakes") == [{"box": 1, "box5_streak": 0}]
