"""课程同步接到工作台上：三个接口、开工作台时自动换、首页的版本。同步本身见 test_sync.py。"""
import pathlib
import sys

from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))
import workbench as wb  # noqa: E402
from test_sync import NEW, OLD, learn, on_disk, publish, w  # noqa: E402,F401

WRITE = {"X-Workbench": "1"}


def open_app(course, data):
    app = wb.create_app(course_dir=course, data_dir=data)
    return app, TestClient(app, base_url="http://127.0.0.1:18090")


def test_check_and_switch_from_the_page(w):
    app, c = open_app(w.course, w.data)
    assert c.get("/api/course").json()["current"] == OLD and 'id="course"' in c.get("/").text
    c.post("/api/events", json={"page_id": "PG-S01-001", "op": "page_enter"}, headers=WRITE)
    publish(w.pack, NEW)
    assert c.post("/api/course/check", headers=WRITE).json()["downloaded"] == f"v{NEW}"
    assert c.post("/api/course/switch", json={"confirm": "yes"}, headers=WRITE).status_code == 422
    assert c.post("/api/course/switch", json={"now": True}, headers=WRITE).status_code == 422
    r = c.post("/api/course/switch", json={}, headers=WRITE)
    assert r.status_code == 409 and r.json()["busy"] == [{"session_id": "S01", "done": 0, "total": 4}]
    r = c.post("/api/course/switch", json={"confirm": True}, headers=WRITE)
    assert r.status_code == 200 and r.json()["to"] == NEW and r.json()["rebind"]["review"] == 0
    assert c.get("/").text.count(f"RAG v{NEW}") == 1
    app.state.events.learner.close()


def test_switches_when_the_workbench_opens(w):
    app, c = open_app(w.course, w.data)
    assert app.state.synced is None and wb.sync_note(app.state.synced) is None
    publish(w.pack, NEW)
    c.post("/api/course/check", headers=WRITE)
    app, c = open_app(w.course, w.data)                         # 没有学到一半的课节：开工作台就换上
    assert app.state.synced["to"] == NEW and wb.sync_note(app.state.synced).startswith(f"课程从 {OLD} 换到了 {NEW}")
    assert c.get("/api/course").json()["switched"]["to"] == NEW
    assert wb.sync_note({"detail": "OSError"}) == "换版本没做成（OSError），下次启动再试"


def test_at_start_switches_once_lessons_are_done(w):
    learn(w, "PG-S01-001")
    publish(w.pack, NEW)
    w.sync.check()
    assert w.sync.at_start() is None and on_disk(w) == OLD     # 学到一半：开工作台也不换
    for page in ("PG-S01-002", "PG-S01-003", "PG-S01-004"):
        learn(w, page, "incorrect")
        assert w.sync.at_start() is None                        # 做错不算做完
        learn(w, page)
    assert w.sync.at_start()["to"] == NEW and on_disk(w) == NEW
    assert w.sync.at_start() is None


def test_dev_course_is_left_alone(tmp_path):
    app, c = open_app(wb.REPO, tmp_path / "data")
    assert app.state.synced is None and not c.get("/api/course").json()["enabled"]
    assert c.post("/api/course/check", headers=WRITE).status_code == 409
    assert c.post("/api/course/switch", json={"confirm": True}, headers=WRITE).status_code == 409
