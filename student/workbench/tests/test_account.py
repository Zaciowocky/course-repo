"""课程服务账号：学号 + 初始密码登录、首次先改密、退出吊销、上报档位。对面是真的课程服务（临时库，不开端口）。"""
import json
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import workbench as wb  # noqa: E402
from course_hub import TEACHER, CourseHub  # noqa: E402

WRITE = {"X-Workbench": "1"}
SID, NEW = "2026101", "MyPass2026"


@pytest.fixture
def course(tmp_path, monkeypatch):
    hub = CourseHub(tmp_path / "hub.db", monkeypatch)
    hub.initial = hub.roster(SID)[SID]
    yield hub
    hub.close()


@pytest.fixture
def client(tmp_path, course):
    app = wb.create_app(data_dir=tmp_path / "student", hub=wb.hb.Hub("http://hub.test", send=course.send))
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.account, c.data, c.initial = app.state.account, tmp_path / "student", course.initial
    yield c
    app.state.events.learner and app.state.events.learner.close()


def post(client, path, **body):
    return client.post(f"/api/account/{path}", json=body, headers=WRITE)


def login(client, password=None):
    return post(client, "login", student_id=SID, password=password or client.initial)


def test_not_configured(tmp_path):
    c = TestClient(wb.create_app(data_dir=tmp_path), base_url="http://127.0.0.1:18090")
    assert c.get("/api/account").json() == {"hub": False, "logged_in": False, "report": {"tier": None, "consent_at": None}}
    r = post(c, "login", student_id=SID, password="x")
    assert r.status_code == 503 and r.json()["code"] == "LOCAL-412-02"


def test_first_login_must_change_password(client, course):
    r = login(client)
    assert r.status_code == 200 and r.json()["must_change_password"] and r.json()["student_id"] == SID
    view = client.get("/api/account").json()
    assert view["logged_in"] and view["hub"] and "token" not in json.dumps([r.json(), view])
    saved = (client.data / "_reports/account.json").read_text(encoding="utf8")
    assert course.initial not in saved and "token" in saved                     # 存 token，不存密码
    with pytest.raises(wb.LocalError, match="初始密码"):
        client.account.token()


@pytest.mark.parametrize("old,new,status,code", [
    ("whatever", "short", 422, "LOCAL-422-01"), (None, None, 422, "LOCAL-422-01"), ("wrong-old-1", NEW, 401, "AUTH-401-04"),
])
def test_change_password_rejected(client, course, old, new, status, code):
    login(client)
    r = post(client, "password", old_password=old or course.initial, new_password=new or course.initial)
    assert r.status_code == status and r.json()["code"] == code
    assert client.get("/api/account").json()["must_change_password"]


def test_change_password_then_token_works(client, course):
    login(client)
    r = post(client, "password", old_password=course.initial, new_password=NEW)
    assert r.status_code == 200 and not r.json()["must_change_password"]
    token = client.account.token()
    assert course.http.get("/tools/get_course_version", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert post(client, "logout").json() == {"logged_in": False}
    assert not (client.data / "_reports/account.json").exists()
    r = course.http.get("/tools/get_course_version", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and r.json()["detail"].startswith("AUTH-401-03")      # 退出时已吊销
    assert login(client, NEW).json()["must_change_password"] is False


def test_wrong_password_and_teacher_refused(client, course):
    r = login(client, "not-my-password")
    assert r.status_code == 401 and r.json()["code"] == "AUTH-401-04"
    r = post(client, "login", student_id=TEACHER[0], password=TEACHER[1])
    assert r.status_code == 422 and "学生账号" in r.json()["message"]
    assert not (client.data / "_reports/account.json").exists()
    rows = course.svc.store.conn.execute("SELECT revoked FROM tokens WHERE username = 'teacher' ORDER BY rowid").fetchall()
    assert [tuple(r) for r in rows] == [(0,), (1,)]               # 第一个是导花名册用的；工作台刚拿到的那个已吊销


def test_offline(client, course):
    course.offline = True
    r = login(client)
    assert r.status_code == 503 and r.json()["code"] == "OFFLINE"
    course.offline = False
    login(client)
    course.offline = True
    assert post(client, "logout").json() == {"logged_in": False}                  # 断网也能退出：本机的删掉


def test_expired_login(client):
    login(client)
    client.account.now = lambda: datetime.now(timezone.utc) + timedelta(days=8)  # 课程服务默认 7 天过期
    assert client.get("/api/account").json()["expired"]
    with pytest.raises(wb.LocalError, match="过期"):
        client.account.token()


def test_report_tier(client, tmp_path):
    assert post(client, "tier", tier="minimal").json()["tier"] == "minimal"
    assert client.get("/api/account").json()["report"]["consent_at"]
    assert post(client, "tier", tier="full").status_code == 422
    assert post(client, "tier", tier=None).json() == {"tier": None, "consent_at": None}   # 撤回授权：不上报
    assert post(client, "tier", tier="standard", extra=1).status_code == 422


def test_hub_client_errors(course):
    with pytest.raises(ValueError):
        wb.hb.Hub("file:///etc/passwd")
    hub = wb.hb.Hub("http://hub.test/", send=course.send)
    with pytest.raises(wb.hb.HubError) as e:
        hub.call("POST", "/auth/login", body={"username": SID})                   # 缺字段：FastAPI 的校验格式
    assert e.value.status == 422 and e.value.code == "HTTP-422" and e.value.message.startswith("请求格式不对")
