"""上报的草稿与发件箱：预览即所发、确认后发送、断网留着补报、report_id 去重、拒收不重发、22:00 补报。对面是真的课程服务。"""
import json
import pathlib
import sys
import threading
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import workbench as wb  # noqa: E402
from course_hub import CourseHub  # noqa: E402

WRITE = {"X-Workbench": "1"}
COURSE = wb.co.Course(wb.REPO)
SID, NEW = "2026101", "MyPass2026"


@pytest.fixture
def course(tmp_path, monkeypatch):
    hub = CourseHub(tmp_path / "hub.db", monkeypatch)
    hub.initial = hub.roster(SID)[SID]
    hub.publish(f"v{COURSE.version}")     # 课程服务首版是 v0.1.0，课程已到 0.2.0；教师发布新版
    yield hub
    hub.close()


@pytest.fixture
def client(tmp_path, course):
    app = wb.create_app(data_dir=tmp_path / "student", hub=wb.hb.Hub("http://hub.test", send=course.send))
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.data, c.box = tmp_path / "student" / "_reports", app.state.outbox
    assert post(c, "account/login", student_id=SID, password=course.initial).status_code == 200
    assert post(c, "account/password", old_password=course.initial, new_password=NEW).status_code == 200
    assert post(c, "account/tier", tier="standard").status_code == 200
    for body in ({"page_id": "PG-S01-001", "op": "page_enter"}, {"page_id": "PG-S01-001", "op": "answer", "activity_id": "ACT-S01-001",
                 "result": "correct"}, {"page_id": "PG-S01-001", "op": "page_leave", "duration_s": 120}):
        assert post(c, "events", **body).status_code == 200
    yield c
    app.state.events.learner.close()


def post(client, path, **body):
    return client.post(f"/api/{path}", json=body, headers=WRITE)


def preview(client, session="S01"):
    r = post(client, f"report/{session}/preview")
    assert r.status_code == 200, r.text
    return r.json()


def confirm(client, view, session="S01"):
    return post(client, f"report/{session}/confirm", report_id=view["report_id"])


def received(course):
    return [json.loads(p) for p, in course.svc.store.conn.execute("SELECT payload FROM reports ORDER BY rowid")]


def test_what_you_see_is_what_is_sent(client, course):
    view = preview(client)
    assert view["tier"] == "standard" and view["lines"][1].startswith("课节进度：4 页里完成 1 页")
    draft = json.loads((client.data / "drafts/S01.json").read_text(encoding="utf8"))
    r = confirm(client, view)
    assert r.status_code == 200 and r.json()["pending"] == [] and r.json()["last"]["sent"] == 1
    assert received(course) == [draft] and not (client.data / "drafts/S01.json").exists()
    assert client.get("/api/report").json()["sent"][0]["report_id"] == view["report_id"]


def test_minimal_tier_sent_minimal(client, course):
    post(client, "account/tier", tier="minimal")
    confirm(client, preview(client))
    assert all(set(s) == {"kp_id", "state"} for s in received(course)[0]["kp_stats"])


def test_confirm_needs_the_previewed_report(client, course):
    first = preview(client)
    second = preview(client)                                 # 又看了一遍：只认最新那份
    assert confirm(client, first).json()["code"] == "LOCAL-409-03"
    post(client, "account/tier", tier="minimal")             # 看完改了档位：要重新看
    assert confirm(client, second).json()["code"] == "LOCAL-409-03"
    assert post(client, "report/..%2fx/confirm", report_id=second["report_id"]).status_code in (404, 422)
    assert received(course) == []


def test_no_tier_no_preview(client):
    post(client, "account/tier", tier=None)
    r = post(client, "report/S01/preview")
    assert r.status_code == 422 and r.json()["code"] == "LOCAL-409-02"
    post(client, "account/tier", tier="standard")
    assert post(client, "report/S09/preview").json()["code"] == "LOCAL-404-01"


def test_offline_then_resend(client, course):
    course.offline = True
    view = preview(client)
    state = confirm(client, view).json()
    assert [p["report_id"] for p in state["pending"]] == [view["report_id"]] and state["last"]["error"]["code"] == "OFFLINE"
    assert state["pending"][0]["tries"] == 0                  # 连课程版本都没问到
    course.offline = False
    state = post(client, "report/flush").json()
    assert state["pending"] == [] and state["last"]["sent"] == 1 and len(received(course)) == 1


def test_resent_after_crash_is_deduplicated(client, course):
    """发出去了、还没来得及移到 sent/ 就断电：下次再发，课程服务按 report_id 认出来，不重复计。"""
    confirm(client, preview(client))
    item = next((client.data / "sent").glob("*.json"))
    wb.rv.save_json(client.data / "outbox" / item.name, {**json.loads(item.read_text(encoding="utf8")), "tries": 0})
    item.unlink()
    state = post(client, "report/flush").json()
    assert state["last"]["sent"] == 1 and state["sent"][0]["note"].startswith("DATA-409-01") and len(received(course)) == 1


def test_rejected_not_retried(client, course):
    # 教师发布了要求迁移的新版：旧版本的报告服务不收
    course.publish("v9.0.0", migration_required=True)
    state = confirm(client, preview(client)).json()
    assert state["pending"] == [] and state["rejected"][0]["note"].startswith("DATA-422-03")
    assert post(client, "report/flush").json()["last"]["rejected"] == 0


@pytest.mark.parametrize("trouble,code", [
    ("logout", "LOCAL-401-01"), ("consent", "LOCAL-409-02"), ("format", "LOCAL-409-04"), ("revoked", "AUTH-401-03"),
])
def test_kept_until_fixed(client, course, monkeypatch, trouble, code):
    """断网时确认的报告在发件箱里；来网后遇到这些情况也留着，等学生处理。"""
    course.offline = True
    confirm(client, preview(client))
    course.offline = False
    if trouble == "logout":
        post(client, "account/logout")
    elif trouble == "consent":                                # 确认后又撤回了授权
        post(client, "account/tier", tier=None)
    elif trouble == "format":
        monkeypatch.setattr(course.svc, "REPORT_SCHEMA_VERSION", "report.v0.3")
    else:
        course.http.post("/auth/revoke", headers={"Authorization": f"Bearer {client.app.state.account.token()}"})
    state = post(client, "report/flush").json()
    assert len(state["pending"]) == 1 and state["last"]["error"]["code"] == code and received(course) == []


def test_withdraw_pending(client, course):
    course.offline = True
    view = preview(client)
    confirm(client, view)
    assert client.delete(f"/api/report/outbox/{view['report_id']}", headers=WRITE).json() == {"withdrawn": view["report_id"]}
    assert client.delete(f"/api/report/outbox/{view['report_id']}", headers=WRITE).status_code == 404
    assert client.delete("/api/report/outbox/..%2f..%2faccount", headers=WRITE).status_code == 404
    course.offline = False
    assert post(client, "report/flush").json()["pending"] == [] and received(course) == []


@pytest.mark.parametrize("hhmm,hours", [((21, 0), 1), ((22, 0), 24), ((23, 30), 22.5), ((0, 0), 22)])
def test_seconds_until_22(hhmm, hours):
    now = datetime(2026, 12, 9, *hhmm, tzinfo=timezone(timedelta(hours=8)))
    assert wb.ob.seconds_until(now) == hours * 3600


def test_keep_sending_flushes_then_waits(client, course):
    course.offline = True
    confirm(client, preview(client))
    course.offline, stop = False, threading.Event()
    stop.set()                                               # 已经叫停：补报一次就返回
    wb.ob.keep_sending(client.box, stop)
    assert client.box.state()["pending"] == [] and len(received(course)) == 1
