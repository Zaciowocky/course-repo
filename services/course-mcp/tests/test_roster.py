"""花名册导入与账号登录的测试。"""
from conftest import (
    STUDENT_PASSWORD,
    TEACHER_PASSWORD,
    auth,
    import_students,
    student_token,
)


def test_teacher_login(client):
    r = client.post("/auth/login", json={"username": "teacher", "password": TEACHER_PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == "teacher" and body["token"]


def test_wrong_password_rejected(client):
    r = client.post("/auth/login", json={"username": "teacher", "password": "wrong"})
    assert r.status_code == 401 and "AUTH-401-04" in r.json()["detail"]


def test_import_roster_creates_accounts(client, teacher_token):
    created = import_students(client, teacher_token, 3)
    assert len(created) == 3
    for item in created:
        assert item["username"] == item["student_id"]
        assert len(item["initial_password"]) == 8


def test_import_is_idempotent(client, teacher_token):
    import_students(client, teacher_token, 2)
    again = client.post(
        "/admin/roster",
        json={"students": [{"student_id": "2026101", "name": "学生1"}]},
        headers=auth(teacher_token),
    ).json()
    assert again["created"] == []
    assert again["skipped"][0]["reason"] == "已存在"


def test_reset_existing_issues_new_password(client, teacher_token):
    first = import_students(client, teacher_token, 1)
    old_password = first[0]["initial_password"]
    reset = client.post(
        "/admin/roster",
        json={"students": [{"student_id": "2026101", "name": "学生1"}], "reset_existing": True},
        headers=auth(teacher_token),
    ).json()
    assert reset["reset"][0]["initial_password"] != old_password
    login = client.post("/auth/login", json={"username": "2026101", "password": old_password})
    assert login.status_code == 401


def test_list_roster_shows_status(client, teacher_token):
    import_students(client, teacher_token, 2)
    body = client.get("/admin/roster", headers=auth(teacher_token)).json()
    assert body["total"] == 2
    assert all(item["must_change_password"] is True for item in body["students"])
    assert all(item["last_login_at"] is None for item in body["students"])


def test_student_cannot_import_roster(client, teacher_token):
    created = import_students(client, teacher_token, 1)
    token = student_token(client, created[0]["username"], created[0]["initial_password"])
    r = client.post("/admin/roster",
                    json={"students": [{"student_id": "2026999", "name": "x"}]},
                    headers=auth(token))
    assert r.status_code == 403


def test_first_login_must_change_password(client, teacher_token):
    created = import_students(client, teacher_token, 1)
    login = client.post("/auth/login",
                        json={"username": created[0]["username"],
                              "password": created[0]["initial_password"]})
    token = login.json()["token"]
    assert login.json()["must_change_password"] is True

    blocked = client.post("/tools/report_progress", json={}, headers=auth(token))
    assert blocked.status_code == 403
    assert "AUTH-403-05" in blocked.json()["detail"]


def test_change_password_then_work(client, teacher_token):
    created = import_students(client, teacher_token, 1)
    login = client.post("/auth/login",
                        json={"username": created[0]["username"],
                              "password": created[0]["initial_password"]}).json()
    token = login["token"]

    wrong_old = client.post("/auth/password",
                            json={"old_password": "nope", "new_password": STUDENT_PASSWORD},
                            headers=auth(token))
    assert wrong_old.status_code == 401

    too_short = client.post("/auth/password",
                            json={"old_password": created[0]["initial_password"], "new_password": "123"},
                            headers=auth(token))
    assert too_short.status_code == 422

    ok = client.post("/auth/password",
                     json={"old_password": created[0]["initial_password"],
                           "new_password": STUDENT_PASSWORD},
                     headers=auth(token))
    assert ok.status_code == 200

    after = client.post("/auth/login",
                        json={"username": created[0]["username"], "password": STUDENT_PASSWORD}).json()
    assert after["must_change_password"] is False


def test_revoke_token(client, teacher_token):
    assert client.post("/auth/revoke", headers=auth(teacher_token)).status_code == 200
    r = client.get("/tools/get_course_version", headers=auth(teacher_token))
    assert r.status_code == 401 and "AUTH-401-03" in r.json()["detail"]


def test_readyz(client):
    body = client.get("/readyz").json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"
