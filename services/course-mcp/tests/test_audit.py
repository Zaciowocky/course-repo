"""审计日志：删除、改密、吊销、花名册导入与教师导出都要留痕，且不记敏感内容。"""
import json

import pytest

from conftest import STUDENT_PASSWORD, auth, import_students, student_token
from report_fixtures import report_fixture


def audit(client, teacher_token, **params):
    r = client.get("/admin/audit", params=params, headers=auth(teacher_token))
    assert r.status_code == 200, r.text
    return r.json()["entries"]


@pytest.fixture()
def student(client, teacher_token):
    created = import_students(client, teacher_token, 1)[0]
    token = student_token(client, created["username"], created["initial_password"])
    return {"student_id": created["student_id"], "username": created["username"],
            "initial_password": created["initial_password"], "token": token}


def test_roster_import_and_first_password_change_are_audited(client, teacher_token, student):
    entries = audit(client, teacher_token)
    actions = [e["action"] for e in entries]
    assert actions == ["auth.password_change", "roster.import"]  # 新的在前

    change, roster = entries
    assert change["actor"] == student["username"]
    assert change["actor_role"] == "student"
    assert change["target"] == student["username"]
    assert change["detail"] == {"was_initial": True}
    assert roster["actor"] == "teacher"
    assert roster["detail"]["created"] == 1


def test_roster_reset_lists_ids_but_never_passwords(client, teacher_token, student):
    r = client.post("/admin/roster", json={"students": [
        {"student_id": student["student_id"], "name": "学生1"}], "reset_existing": True},
        headers=auth(teacher_token))
    new_password = r.json()["reset"][0]["initial_password"]

    entry = audit(client, teacher_token, action="roster.import")[0]
    assert entry["detail"]["reset"] == 1
    assert entry["detail"]["reset_student_ids"] == [student["student_id"]]

    dump = json.dumps(audit(client, teacher_token), ensure_ascii=False)
    for secret in (new_password, student["initial_password"], STUDENT_PASSWORD):
        assert secret not in dump


def test_revoke_is_audited(client, teacher_token, student):
    client.post("/auth/revoke", headers=auth(student["token"]))
    entry = audit(client, teacher_token, action="auth.revoke")[0]
    assert entry["actor"] == student["username"]


def test_student_delete_data_is_audited_and_survives(client, teacher_token, student):
    client.post("/tools/report_progress", json=report_fixture(1), headers=auth(student["token"]))
    client.post("/tools/report_issue", json={
        "course_id": "RAG", "kp_id": "KP-RAG-001", "question": "这句求助原文不应进审计"},
        headers=auth(student["token"]))
    r = client.post("/me/delete-data", headers=auth(student["token"]))
    assert r.status_code == 200

    entry = audit(client, teacher_token, action="student.delete_data")[0]
    assert entry["target"] == student["student_id"]
    assert entry["detail"]["deleted"]["reports"] == 1
    assert entry["detail"]["deleted"]["issues"] == 1
    assert "这句求助原文" not in json.dumps(audit(client, teacher_token), ensure_ascii=False)


def test_student_delete_account_leaves_trace(client, teacher_token, student):
    r = client.delete("/me", headers=auth(student["token"]))
    assert r.json()["account_removed"] is True

    entries = audit(client, teacher_token, target=student["student_id"])
    assert entries[0]["action"] == "student.delete_account"
    assert entries[0]["detail"]["account_removed"] is True


def test_teacher_export_and_delete_are_audited(client, teacher_token, student):
    client.post("/tools/report_progress", json=report_fixture(2), headers=auth(student["token"]))
    sid = student["student_id"]
    client.get(f"/admin/students/{sid}/export", headers=auth(teacher_token))
    client.delete(f"/admin/students/{sid}", headers=auth(teacher_token))

    actions = [e["action"] for e in audit(client, teacher_token, target=sid)]
    assert actions[:2] == ["admin.delete_student", "admin.export_student"]
    export = audit(client, teacher_token, action="admin.export_student")[0]
    assert export["actor"] == "teacher"
    assert export["detail"] == {"reports": 1, "issues": 0}


def test_failed_actions_are_not_audited(client, teacher_token, student):
    r = client.delete("/admin/students/9999999", headers=auth(teacher_token))
    assert r.status_code == 404
    r = client.post("/auth/password", json={"old_password": "wrong-password",
                                            "new_password": "Another@12345"},
                    headers=auth(student["token"]))
    assert r.status_code == 401
    assert audit(client, teacher_token, action="admin.delete_student") == []
    assert len(audit(client, teacher_token, action="auth.password_change")) == 1


def test_student_cannot_read_audit(client, student):
    r = client.get("/admin/audit", headers=auth(student["token"]))
    assert r.status_code == 403


def test_audit_rejects_unknown_action_and_bad_limit(client, teacher_token):
    assert client.get("/admin/audit", params={"action": "nope"},
                      headers=auth(teacher_token)).status_code == 422
    assert client.get("/admin/audit", params={"limit": 0},
                      headers=auth(teacher_token)).status_code == 422
