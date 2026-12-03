"""数据主体权利：导出与删除的测试。"""
import pytest

from conftest import auth, import_students, student_token
from report_fixtures import report_fixture


@pytest.fixture()
def student(client, teacher_token):
    created = import_students(client, teacher_token, 1)
    token = student_token(client, created[0]["username"], created[0]["initial_password"])
    return {"student_id": created[0]["student_id"], "username": created[0]["username"],
            "token": token}


def test_student_exports_own_data(client, student):
    client.post("/tools/report_progress", json=report_fixture(1), headers=auth(student["token"]))
    client.post("/tools/report_issue", json={
        "course_id": "RAG", "kp_id": "KP-RAG-001", "question": "为什么"},
        headers=auth(student["token"]))
    body = client.get("/me/export", headers=auth(student["token"])).json()
    assert body["student"]["student_id"] == student["student_id"]
    assert len(body["reports"]) == 1
    assert body["issues"][0]["question"] == "为什么"


def test_export_only_contains_own_reports(client, teacher_token, student):
    other = import_students(client, teacher_token, 2)[-1]  # 2026101 已存在，只会新建 2026102
    other_token = student_token(client, other["username"], other["initial_password"])
    client.post("/tools/report_progress", json=report_fixture(2), headers=auth(other_token))
    client.post("/tools/report_progress", json=report_fixture(1), headers=auth(student["token"]))
    body = client.get("/me/export", headers=auth(student["token"])).json()
    assert len(body["reports"]) == 1
    assert body["reports"][0]["report_id"].endswith("001")


def test_teacher_can_export_student(client, teacher_token, student):
    client.post("/tools/report_progress", json=report_fixture(3), headers=auth(student["token"]))
    body = client.get(f"/admin/students/{student['student_id']}/export",
                      headers=auth(teacher_token)).json()
    assert body["student"]["student_id"] == student["student_id"]
    assert len(body["reports"]) == 1


def test_student_cannot_export_others(client, student):
    r = client.get("/admin/students/2026999/export", headers=auth(student["token"]))
    assert r.status_code == 403


def test_export_unknown_student(client, teacher_token):
    r = client.get("/admin/students/9999999/export", headers=auth(teacher_token))
    assert r.status_code == 404


def test_delete_data_keeps_account(client, teacher_token, student):
    client.post("/tools/report_progress", json=report_fixture(4), headers=auth(student["token"]))
    r = client.post("/me/delete-data", headers=auth(student["token"]))
    assert r.status_code == 200
    assert r.json()["deleted"]["reports"] == 1
    # 账号仍在，仍能登录
    assert client.get("/me/export", headers=auth(student["token"])).json()["reports"] == []
    roster = client.get("/admin/roster", headers=auth(teacher_token)).json()
    assert any(item["student_id"] == student["student_id"] for item in roster["students"])


def test_delete_account_removes_login(client, student):
    client.post("/tools/report_progress", json=report_fixture(5), headers=auth(student["token"]))
    r = client.delete("/me", headers=auth(student["token"]))
    assert r.status_code == 200
    assert r.json()["account_removed"] is True
    # 令牌随账号一起失效
    assert client.get("/me/export", headers=auth(student["token"])).status_code == 401
    login = client.post("/auth/login", json={"username": student["username"],
                                             "password": "Student@12345"})
    assert login.status_code == 401


def test_teacher_deletes_student(client, teacher_token, student):
    client.post("/tools/report_progress", json=report_fixture(6), headers=auth(student["token"]))
    r = client.delete(f"/admin/students/{student['student_id']}", headers=auth(teacher_token))
    assert r.status_code == 200
    roster = client.get("/admin/roster", headers=auth(teacher_token)).json()
    assert not any(item["student_id"] == student["student_id"] for item in roster["students"])


def test_deleted_data_not_in_class_view(client, teacher_token, student):
    client.post("/tools/report_progress", json=report_fixture(7), headers=auth(student["token"]))
    client.post("/me/delete-data", headers=auth(student["token"]))
    view = client.get("/tools/get_class_view", headers=auth(teacher_token)).json()
    assert view["kp_stats"] == []
