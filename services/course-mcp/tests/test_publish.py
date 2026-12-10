"""教师发布新版课件、发公告、回复求助——三端联通里「中枢 → 学生」的那一半。"""
import pytest

from conftest import auth, import_students, student_token
from report_fixtures import report_fixture


@pytest.fixture()
def student(client, teacher_token):
    created = import_students(client, teacher_token, 1)[0]
    return {"student_id": created["student_id"],
            "token": student_token(client, created["username"], created["initial_password"])}


def publish(client, teacher_token, tag, migration=False, **extra):
    return client.post("/admin/course/versions", headers=auth(teacher_token), json={
        "tag": tag, "changelog": f"{tag} 的变更", "migration_required": migration, **extra})


def report(n, version):
    return {**report_fixture(n), "course_version": version}


# ---------- 版本 ----------
def test_initial_version_is_seeded(client, student):
    body = client.get("/tools/get_course_version", headers=auth(student["token"])).json()
    assert body["latest_tag"] == "v0.1.0"
    assert body["accepted_versions"] == ["v0.1.0"]
    assert body["report_schema_version"] == "report.v0.2"


def test_publish_updates_version_and_announces(client, teacher_token, student):
    r = publish(client, teacher_token, "v0.1.1")
    assert r.status_code == 200, r.text
    assert r.json()["latest_tag"] == "v0.1.1"
    assert r.json()["announcement"]["title"] == "课件已更新到 v0.1.1"

    seen = client.get("/tools/get_course_version", headers=auth(student["token"])).json()
    assert seen["latest_tag"] == "v0.1.1" and seen["changelog"] == "v0.1.1 的变更"
    anns = client.get("/tools/get_announcements", headers=auth(student["token"])).json()
    assert anns["announcements"][0]["tag"] == "v0.1.1"
    versions = client.get("/tools/list_course_versions", headers=auth(student["token"])).json()
    assert [v["tag"] for v in versions["versions"]] == ["v0.1.0", "v0.1.1"]


def test_publish_without_announcement(client, teacher_token, student):
    publish(client, teacher_token, "v0.1.1", announce=False)
    anns = client.get("/tools/get_announcements", headers=auth(student["token"])).json()
    assert anns["announcements"] == []


def test_minor_release_still_accepts_old_reports(client, teacher_token, student):
    """小修版：还没刷新课件的学生照样能上报，新版上报也收。"""
    publish(client, teacher_token, "v0.1.1")
    for n, version in ((1, "v0.1.0"), (2, "v0.1.1")):
        body = client.post("/tools/report_progress", json=report(n, version),
                           headers=auth(student["token"])).json()
        assert body["accepted"] == 1, body


def test_migration_release_rejects_older_reports(client, teacher_token, student):
    publish(client, teacher_token, "v0.1.1")
    publish(client, teacher_token, "v0.2.0", migration=True)
    publish(client, teacher_token, "v0.2.1")
    info = client.get("/tools/get_course_version", headers=auth(student["token"])).json()
    assert info["accepted_versions"] == ["v0.2.0", "v0.2.1"]
    assert info["migration_required"] is False  # 只说最新一版本身

    old = client.post("/tools/report_progress", json=report(1, "v0.1.1"),
                      headers=auth(student["token"])).json()
    assert old["accepted"] == 0 and "DATA-422-03" in old["errors"][0] and "v0.2.1" in old["errors"][0]
    new = client.post("/tools/report_progress", json=report(2, "v0.2.0"),
                      headers=auth(student["token"])).json()
    assert new["accepted"] == 1


def test_unknown_version_rejected(client, student):
    body = client.post("/tools/report_progress", json=report(1, "v9.9.9"),
                       headers=auth(student["token"])).json()
    assert body["accepted"] == 0 and "DATA-422-03" in body["errors"][0]


@pytest.mark.parametrize("tag,code", [
    ("v0.1.0", 409),      # 与当前相同
    ("v0.0.9", 409),      # 比当前旧
    ("0.2.0", 422),       # 缺 v
    ("v1.2", 422),
    ("v1.2.3-beta", 422),
])
def test_publish_rejects_bad_tags(client, teacher_token, tag, code):
    assert publish(client, teacher_token, tag).status_code == code


def test_publish_requires_changelog(client, teacher_token):
    r = client.post("/admin/course/versions", headers=auth(teacher_token),
                    json={"tag": "v0.1.1", "changelog": "  "})
    assert r.status_code == 422


def test_version_compare_is_numeric(client, teacher_token):
    publish(client, teacher_token, "v0.9.0")
    assert publish(client, teacher_token, "v0.10.0").status_code == 200  # 字符串比较会错判


def test_publish_is_audited(client, teacher_token):
    publish(client, teacher_token, "v0.2.0", migration=True)
    entries = client.get("/admin/audit", headers=auth(teacher_token)).json()["entries"]
    actions = [(e["action"], e["target"]) for e in entries[:2]]
    assert ("course.publish", "v0.2.0") in actions
    publish_entry = next(e for e in entries if e["action"] == "course.publish")
    assert publish_entry["detail"] == {"from": "v0.1.0", "migration_required": True}


# ---------- 公告 ----------
def test_teacher_announcement_visible_to_student(client, teacher_token, student):
    r = client.post("/admin/announcements", headers=auth(teacher_token),
                    json={"title": "周三停课", "body": "改到周五同一时间"})
    assert r.status_code == 200
    anns = client.get("/tools/get_announcements", headers=auth(student["token"])).json()
    assert anns["announcements"][0]["title"] == "周三停课"


@pytest.mark.parametrize("payload", [
    {"title": "", "body": "x"}, {"title": "x", "body": ""}, {"title": "长" * 101, "body": "x"},
])
def test_announcement_validation(client, teacher_token, payload):
    assert client.post("/admin/announcements", headers=auth(teacher_token),
                       json=payload).status_code == 422


# ---------- 求助回复 ----------
def ask(client, student, question="为什么相似度高不等于语义相同"):
    return client.post("/tools/report_issue", headers=auth(student["token"]), json={
        "course_id": "RAG", "kp_id": "KP-RAG-003", "question": question}).json()["issue_id"]


def test_teacher_replies_and_student_sees_it(client, teacher_token, student):
    issue_id = ask(client, student)
    mine = client.get("/me/issues", headers=auth(student["token"])).json()["issues"]
    assert mine[0]["status"] == "pending" and mine[0]["reply"] is None
    assert "student_id" not in mine[0]

    r = client.post(f"/admin/issues/{issue_id}", headers=auth(teacher_token),
                    json={"reply": "看 PG-S01-003 新加的辨析小节"})
    assert r.json() == {"issue_id": issue_id, "status": "resolved", "replied": True}

    mine = client.get("/me/issues", headers=auth(student["token"])).json()["issues"]
    assert mine[0]["status"] == "resolved"
    assert mine[0]["reply"] == "看 PG-S01-003 新加的辨析小节"
    assert mine[0]["replied_by"] == "teacher" and mine[0]["resolved_at"]

    pending = client.get("/tools/list_issues", headers=auth(teacher_token)).json()["issues"]
    resolved = client.get("/tools/list_issues", params={"status": "resolved"},
                          headers=auth(teacher_token)).json()["issues"]
    assert pending == [] and resolved[0]["reply"].startswith("看 PG-S01-003")


def test_reopen_and_edit_reply(client, teacher_token, student):
    issue_id = ask(client, student)
    client.post(f"/admin/issues/{issue_id}", headers=auth(teacher_token), json={"reply": "第一版"})
    client.post(f"/admin/issues/{issue_id}", headers=auth(teacher_token),
                json={"status": "pending", "reply": "改一下"})
    mine = client.get("/me/issues", headers=auth(student["token"])).json()["issues"][0]
    assert mine["status"] == "pending" and mine["resolved_at"] is None and mine["reply"] == "改一下"


def test_close_without_reply(client, teacher_token, student):
    issue_id = ask(client, student)
    r = client.post(f"/admin/issues/{issue_id}", headers=auth(teacher_token), json={})
    assert r.json()["replied"] is False
    assert client.get("/me/issues", headers=auth(student["token"])).json()["issues"][0]["reply"] is None


def test_unknown_issue_404(client, teacher_token):
    r = client.post("/admin/issues/ISS-nope", headers=auth(teacher_token), json={"reply": "x"})
    assert r.status_code == 404 and "DATA-404-03" in r.json()["detail"]


def test_student_only_sees_own_issues(client, teacher_token, student):
    ask(client, student, "我的问题")
    other = import_students(client, teacher_token, 2)[-1]
    other_token = student_token(client, other["username"], other["initial_password"])
    ask(client, {"token": other_token}, "别人的问题")
    mine = client.get("/me/issues", headers=auth(student["token"])).json()["issues"]
    assert [i["question"] for i in mine] == ["我的问题"]


def test_deleting_student_data_removes_replies(client, teacher_token, student):
    issue_id = ask(client, student)
    client.post(f"/admin/issues/{issue_id}", headers=auth(teacher_token), json={"reply": "回复"})
    client.post("/me/delete-data", headers=auth(student["token"]))
    assert client.get("/me/issues", headers=auth(student["token"])).json()["issues"] == []
    import app as svc
    assert svc.store.conn.execute("SELECT COUNT(*) FROM issue_replies").fetchone()[0] == 0


# ---------- MCP ----------
def rpc(client, token, name, arguments):
    return client.post("/mcp", headers=auth(token), json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": name, "arguments": arguments}}).json()


def test_publish_via_mcp(client, teacher_token, student):
    result = rpc(client, teacher_token, "publish_course_version",
                 {"tag": "v0.1.1", "changelog": "MCP 发布"})["result"]
    assert result["isError"] is False
    issue_id = ask(client, student)
    result = rpc(client, teacher_token, "update_issue_status",
                 {"issue_id": issue_id, "reply": "MCP 回复"})["result"]
    assert result["isError"] is False
    mine = rpc(client, student["token"], "list_my_issues", {})["result"]
    assert "MCP 回复" in mine["content"][0]["text"]
