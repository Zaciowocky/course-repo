"""工作台首页的数据（home.py）：接着上次那一页、今天先做什么、各章学到哪。"""
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402
import standin as si  # noqa: E402
from learner.profile import format_ts  # noqa: E402

LLM = HERE.parents[1] / "courses/llm-chatgpt"
H = {"X-Workbench": "1"}


def open_home(course, data):
    app = wb.create_app(course, data, tutor=si.write, chat=si.chat)
    return app, TestClient(app, base_url="http://127.0.0.1")


@pytest.fixture
def llm(tmp_path):
    return open_home(LLM, tmp_path)


def enter(c, *pages):
    for p in pages:
        assert c.post("/api/events", json={"page_id": p, "op": "page_enter"}, headers=H).status_code == 200


def view(app):
    return wb.home.view(app.state.store, app.state.events.open(), app.state.reviews)


def test_resume_is_the_last_page_not_the_cover(llm):
    """放映每次都从封面开始：看过别的页，“上次看到这里”就不能被封面盖掉。"""
    app, c = llm
    assert view(app)["resume"]["page"] == "PG-S01-001" and view(app)["resume"]["ts"] is None
    enter(c, "PG-S01-001", "PG-S01-009", "PG-S01-001")
    r = view(app)["resume"]
    assert (r["page"], r["slide"], r["at"], r["title"], r["href"]) == ("PG-S01-009", 9, 8, '"无状态"到底多严重', "/deck#PG-S01-009")
    assert view(app)["chapters"][0]["read"].count(True) == 2


def test_inserted_slides_shift_the_position(llm, monkeypatch):
    """前面插了学伴插页，这一页在放映里的序号要往后数。"""
    app, c = llm
    enter(c, "PG-S01-014")
    load = app.state.store.load
    monkeypatch.setattr(app.state.store, "load", lambda course, p: ([{"kind": "insert_slide"}], []) if p == "PG-S01-013" else load(course, p))
    assert view(app)["resume"]["at"] == 14


def test_today_lists_reviews_then_gaps(llm):
    app, _ = llm
    learner = app.state.events.open()
    assert [x[3] for x in wb.home.todo(view(app))] == ["ask"]                                       # 新学生：先填问卷
    for n in range(6):
        out = learner.record_event({"course_id": "LLM", "version": "0.1.0", "session_id": "S01", "page_id": "PG-S01-022", "kp_id": "KP-LLM-003", "op": "answer",
                                    "item_kind": "check", "activity_id": f"ACT-S01-{n:03}", "result": "incorrect", "misconception": "MIS-LLM-003-02"})
    learner.add_mistake(kp_id="KP-LLM-003", judged_by="auto", source_event_id=out["event_id"], item={"activity_id": "ACT-S01-005"},
                        answer_ref="ACT-S01-005", stem_snapshot="题", misconception="MIS-LLM-003-02")
    learner.now = lambda: format_ts(datetime.now(timezone.utc) + timedelta(days=2))     # 过两天：错题到期了
    learner.set_profile(goal="pass")
    v = view(app)
    assert [x["tier"] for x in v["chapters"][:4]] == ["new", "new", "gap", "new"]
    assert [(href, cls) for href, _, _, cls in wb.home.todo(v)] == [("/review", "review"), ("/deck#PG-S01-022", "gap")]
    assert "以为把上下文窗口做到一百万" in wb.home.todo(v)[1][2]


def test_web_course_lists_every_page(tmp_path):
    app, c = open_home(wb.REPO, tmp_path)
    enter(c, "PG-S01-003")
    v = view(app)
    assert [len(s["rows"]) for s in v["sessions"]] == [4, 4] and v["resume"]["href"] == "/materials/S01/pg-003.html"
    assert wb.home.view(app.state.store, None, app.state.reviews)["resume"]["ts"] is None            # 学习记录打不开：只列目录
