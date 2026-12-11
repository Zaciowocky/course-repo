"""工作台记学习事件：页面只给页面 ID、操作和作答结果，其余按课程清单补；写进 learner.db。"""
import json
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402

WRITE = {"X-Workbench": "1"}
COURSE = wb.co.Course(wb.REPO)


@pytest.fixture
def client(tmp_path):
    app = wb.create_app(data_dir=tmp_path)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.data = tmp_path
    yield c
    if app.state.events.learner:
        app.state.events.learner.close()


def post(client, **event):
    return client.post("/api/events", json=event, headers=WRITE)


def rows(client, sql="SELECT * FROM events ORDER BY rowid"):
    learner = client.app.state.events.open()
    return [dict(r) for r in learner.con.execute(sql)]


def test_multi_kp_answer_attributed_by_activity():
    page = {"kp": "KP-DEMO-001", "activities": [
        {"id": "ACT-S01-001", "kp": "KP-DEMO-001"},
        {"id": "ACT-S01-002", "kp": "KP-DEMO-002"}]}
    assert wb.kp_for_event(page, {"op": "answer", "activity_id": "ACT-S01-002"}) == "KP-DEMO-002"
    assert wb.kp_for_event(page, {"op": "page_enter"}) == "KP-DEMO-001"
    with pytest.raises(wb.LocalError):
        wb.kp_for_event(page, {"op": "answer", "activity_id": "ACT-S01-999"})
    assert wb.kp_for_event({"kp": "KP-DEMO-001"},
                           {"op": "answer", "activity_id": "ACT-S01-001"}) == "KP-DEMO-001"


def test_page_enter_filled_from_manifest(client):
    r = post(client, page_id="PG-S02-001", op="page_enter")
    assert r.status_code == 200 and len(r.json()["recorded"]) == 1
    e, = rows(client)
    page = COURSE.pages["PG-S02-001"]
    assert (e["course_id"], e["version"], e["kp_id"], e["session_id"], e["page_id"], e["op"]) == (
        COURSE.id, COURSE.version, page["kp"], "S02", "PG-S02-001", "page_enter")
    assert e["ts"].endswith("Z") and len(e["event_id"]) == 36
    lesson = client.app.state.events.learner.get_lesson_state(course_id=COURSE.id, session_id="S02")["lesson"]
    assert lesson["current_page_id"] == "PG-S02-001"


def test_answer_becomes_check_evidence(client):
    """课件 PG-S02-001 的即学即测：选 A 派发 MIS-RAG-005-01，选对派发 null。"""
    wrong = post(client, page_id="PG-S02-001", op="answer", activity_id="ACT-S02-001", result="incorrect", misconception="MIS-RAG-005-01")
    out = wrong.json()["recorded"][0]
    assert out["counted_as_evidence"] and out["kp_state"]["kp_id"] == "KP-RAG-005" and out["kp_state"]["evidence_count"] == 1
    post(client, page_id="PG-S02-001", op="answer", activity_id="ACT-S02-001", result="correct", misconception="MIS-RAG-005-01")
    assert rows(client, "SELECT op, activity_id, result, misconception, item_kind, done, hint_level FROM events") == [
        {"op": "answer", "activity_id": "ACT-S02-001", "result": "incorrect", "misconception": "MIS-RAG-005-01", "item_kind": "check", "done": 0,
         "hint_level": None},
        {"op": "answer", "activity_id": "ACT-S02-001", "result": "correct", "misconception": None, "item_kind": "check", "done": 1,
         "hint_level": None}]
    lesson = client.app.state.events.learner.get_lesson_state(course_id=COURSE.id, session_id="S02")["lesson"]
    assert lesson["activity_status"] == {"ACT-S02-001": "done"}


@pytest.mark.parametrize("sent,stored", [("MIS-XXX-999-01", "other"), (None, "other"), ("other", "other"),
                                         ("MIS-RAG-001-01", "MIS-RAG-001-01")])        # 别的知识点登记过的也照记
def test_unregistered_misconception_becomes_other(client, sent, stored):
    post(client, page_id="PG-S02-001", op="answer", activity_id="ACT-S02-001", result="incorrect", misconception=sent)
    assert rows(client, "SELECT misconception FROM events") == [{"misconception": stored}]


def test_revisit_only_when_coming_back_from_another_page(client):
    ops = []
    for page in ("PG-S01-001", "PG-S01-001", "PG-S01-002", "PG-S01-001", "PG-S01-003"):     # 刷新不算；跳回 001 算
        ops.append([r["kp_state"]["kp_id"] for r in post(client, page_id=page, op="page_enter").json()["recorded"]])
    assert [len(o) for o in ops] == [1, 1, 1, 2, 1]
    assert rows(client, "SELECT page_id, op FROM events WHERE op = 'revisit'") == [{"page_id": "PG-S01-001", "op": "revisit"}]
    assert rows(client, "SELECT revisit_count FROM kp_state WHERE kp_id = 'KP-RAG-001'") == [{"revisit_count": 1}]
    learner = client.app.state.events.learner
    assert learner.is_revisit("RAG", "PG-S01-002") and not learner.is_revisit("NLP", "PG-S01-002")   # 页面 ID 按课程区分


def test_page_leave_duration_and_long_stay(client):
    post(client, page_id="PG-S01-003", op="page_leave", duration_s=5000)
    post(client, page_id="PG-S01-003", op="page_leave", duration_s=30)
    assert [r["duration_s"] for r in rows(client)] == [3600, 30]                              # 超过上限按 3600 记
    assert rows(client, "SELECT long_stay_count, evidence_count FROM kp_state") == [{"long_stay_count": 1, "evidence_count": 0}]


@pytest.mark.parametrize("event,status", [
    ({"page_id": "PG-S09-999", "op": "page_enter"}, 404),
    ({"op": "page_enter"}, 404),
    ({"page_id": "PG-S01-001", "op": "ask"}, 422),                                           # 提问由学伴记
    ({"page_id": "PG-S01-001", "op": "page_enter", "kp_id": "KP-RAG-008"}, 422),             # 知识点由工作台定
    ({"page_id": "PG-S01-001", "op": "page_enter", "ts": "2026-01-01T00:00:00Z"}, 422),
    ({"page_id": "PG-S01-001", "op": "page_enter", "course_id": "NLP"}, 422),
    ({"page_id": "PG-S02-001", "op": "answer", "result": "correct"}, 422),                    # 没有活动 ID
    ({"page_id": "PG-S02-001", "op": "answer", "activity_id": "ACT-1", "result": "correct"}, 422),
    ({"page_id": "PG-S02-001", "op": "answer", "activity_id": "ACT-S02-001", "result": "right"}, 422),
    ({"page_id": "PG-S01-001", "op": "page_leave", "duration_s": -1}, 422),
    ({"page_id": "PG-S01-001", "op": "page_leave", "duration_s": "60"}, 422),
    ({"page_id": "PG-S01-001", "op": "page_enter", "misconception": "other"}, 422),
])
def test_bad_events_rejected_and_nothing_written(client, event, status):
    r = client.post("/api/events", json=event, headers=WRITE)
    assert r.status_code == status
    if status == 422:
        assert r.json()["code"] == "LOCAL-422-01"
    assert rows(client) == []


def test_needs_workbench_header_and_json(client):
    assert client.post("/api/events", json={"page_id": "PG-S01-001", "op": "page_enter"}).status_code == 403
    for body in (b"", b"[]", b"not json"):
        assert client.post("/api/events", content=body, headers=WRITE).status_code == 400
    assert not (client.data / "learner.db").exists()                                          # 还没记过就不建库


def test_broken_learner_db_only_stops_recording(client):
    (client.data / "learner.db").write_bytes(b"not a database" * 100)
    r = post(client, page_id="PG-S01-003", op="page_enter")
    assert r.status_code == 503 and r.json()["code"] == "LOCAL-412-01"
    assert client.get("/materials/S01/pg-003.html").status_code == 200
    assert client.get("/api/pages/PG-S01-003/overlays").status_code == 200
    assert client.get("/wb/events.js").status_code == 200


def test_every_page_loads_the_event_script(client):
    for page in COURSE.pages.values():
        body = client.get("/" + page["file"]).text
        assert f'<script src="/wb/events.js" data-wb-page="{page["id"]}" defer></script>' in body
    js = client.get("/wb/events.js").text
    assert "course:answer" in js and "X-Workbench" in js and json.dumps("/api/events") in js
