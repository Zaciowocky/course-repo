"""上报页面与“我的数据”：导出、清空自己在课程服务上的数据（契约 mcp-tools.yaml data_rights）。对面是真的课程服务。"""
import json
import pathlib
import sys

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
    hub.svc.COURSE["latest_tag"] = f"v{COURSE.version}"
    yield hub
    hub.close()


@pytest.fixture
def client(tmp_path, course):
    app = wb.create_app(data_dir=tmp_path / "student", hub=wb.hb.Hub("http://hub.test", send=course.send))
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.data = tmp_path / "student" / "_reports"
    yield c
    app.state.events.learner and app.state.events.learner.close()


def post(client, path, **body):
    return client.post(f"/api/{path}", json=body, headers=WRITE)


def ready(client, course):
    """登录、改密、选标准档、学一页、发一份报告。"""
    post(client, "account/login", student_id=SID, password=course.initial)
    post(client, "account/password", old_password=course.initial, new_password=NEW)
    post(client, "account/tier", tier="standard")
    post(client, "events", page_id="PG-S01-001", op="page_enter")
    view = post(client, "report/S01/preview").json()
    assert post(client, "report/S01/confirm", report_id=view["report_id"]).json()["last"]["sent"] == 1
    return view["report_id"]


def test_export_my_data(client, course):
    report_id = ready(client, course)
    r = client.get("/api/account/export")
    assert r.status_code == 200 and r.json()["student"]["student_id"] == SID
    assert [x["report_id"] for x in r.json()["reports"]] == [report_id] and "token" not in r.text


def test_wipe_my_data_needs_confirm(client, course):
    ready(client, course)
    assert post(client, "account/delete-data").status_code == 422                       # 没带 confirm
    r = post(client, "account/delete-data", confirm="yes")
    assert r.status_code == 422 and r.json()["code"] == "LOCAL-422-01"
    r = post(client, "account/delete-data", confirm=True)
    assert r.status_code == 200 and r.json()["deleted"]["reports"] == 1
    assert client.get("/api/account/export").json()["reports"] == []
    assert client.get("/api/account").json()["logged_in"]                                # 账号保留
    assert len(client.get("/api/report").json()["sent"]) == 1                            # 本机的记录不动


def test_my_data_needs_changed_password(client, course):
    assert client.get("/api/account/export").json()["code"] == "LOCAL-401-01"
    post(client, "account/login", student_id=SID, password=course.initial)
    r = post(client, "account/delete-data", confirm=True)
    assert r.status_code == 403 and r.json()["code"] == "LOCAL-403-05"
    course.offline = True
    post(client, "account/password", old_password=course.initial, new_password=NEW)
    assert client.get("/api/account").json()["must_change_password"]                    # 断网没改成
    assert course.svc.store.conn.execute("SELECT count(*) FROM reports").fetchone()[0] == 0


def test_report_page_served_and_linked(client):
    page = client.get("/report?session=S01")
    assert page.status_code == 200 and '<script src="/wb/report.js">' in page.text
    assert client.get("/wb/report.js").status_code == 200
    index = client.get("/").text
    assert "/report?session=S01" in index and "/report?session=S02" in index and 'href="/report"' in index
    js = (HERE / "static/report.js").read_text(encoding="utf8")
    assert "innerHTML" not in js and "token" not in js.replace("拿不到 token", "")             # 纯文字显示；页面碰不到 token


def test_page_endpoints_without_hub(tmp_path):
    c = TestClient(wb.create_app(data_dir=tmp_path), base_url="http://127.0.0.1:18090")
    assert c.get("/api/account/export").json()["code"] == "LOCAL-412-02"
    assert json.loads(c.get("/api/report").text)["pending"] == []
