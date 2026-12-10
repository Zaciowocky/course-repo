"""越权矩阵：每个接口 × 每种身份，外加同班同学互查、令牌失效与教师账号保护。

现有 test_api / test_roster / test_privacy / test_mcp_protocol 各测了几条代表性的越权；
这里把所有接口按角色铺满，新增接口时只要往下面的表里加一行。
"""
import pytest

import app as svc
from conftest import STUDENT_PASSWORD, TEACHER_PASSWORD, auth, import_students, student_token
from report_fixtures import report_fixture
from security import hash_password

ROSTER_ROW = {"students": [{"student_id": "2026199", "name": "新生"}]}
ISSUE = {"course_id": "RAG", "kp_id": "KP-RAG-001", "question": "为什么"}

# (方法, 路径, 请求体) —— 路径里的 {other} 换成另一名学生的学号
TEACHER_ONLY = [
    ("GET", "/tools/get_class_view", None),
    ("GET", "/tools/list_issues", None),
    ("GET", "/admin/roster", None),
    ("POST", "/admin/roster", ROSTER_ROW),
    ("POST", "/admin/roster/csv", "学号,姓名\n2026199,新生\n"),
    ("GET", "/admin/students/{other}/export", None),
    ("DELETE", "/admin/students/{other}", None),
    ("POST", "/admin/course/versions", {"tag": "v0.9.0", "changelog": "越权发布"}),
    ("POST", "/admin/announcements", {"title": "越权", "body": "越权公告"}),
    ("POST", "/admin/issues/ISS-any", {"reply": "越权回复"}),
]
STUDENT_ONLY = [
    ("POST", "/tools/report_progress", report_fixture(90)),
    ("POST", "/tools/report_issue", ISSUE),
    ("GET", "/me/export", None),
    ("POST", "/me/delete-data", None),
    ("GET", "/me/issues", None),
    ("DELETE", "/me", None),
]
SHARED = [
    ("GET", "/tools/get_course_version", None),
    ("GET", "/tools/get_announcements", None),
    ("GET", "/tools/list_course_versions", None),
]
TEACHER_TOOLS = ["get_class_view", "list_issues", "import_roster", "list_roster",
                 "publish_course_version", "publish_announcement", "update_issue_status"]
STUDENT_TOOLS = ["report_progress", "report_issue", "list_my_issues"]
MCP_ARGS = {
    "import_roster": {"students": [{"student_id": "2026199", "name": "新生"}]},
    "report_progress": {"report": report_fixture(91)},
    "report_issue": {"kp_id": "KP-RAG-001", "question": "为什么"},
    "publish_course_version": {"tag": "v0.9.0", "changelog": "越权发布"},
    "publish_announcement": {"title": "越权", "body": "越权公告"},
    "update_issue_status": {"issue_id": "ISS-any", "reply": "越权回复"},
}
ALL_ROUTES = TEACHER_ONLY + STUDENT_ONLY + SHARED


def send(client, token, method, path, body, other="2026102"):
    path = path.replace("{other}", other)
    kwargs = {"headers": auth(token)}
    if isinstance(body, str):
        kwargs["content"] = body.encode("utf-8")
    elif body is not None:
        kwargs["json"] = body
    return client.request(method, path, **kwargs)


def mcp_call(client, token, name):
    return client.post("/mcp", headers=auth(token), json={
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": name, "arguments": MCP_ARGS.get(name, {})}})


@pytest.fixture()
def classmates(client, teacher_token):
    """同班两名学生 A、B，都已改密；B 先上报一条、求助一条。"""
    created = import_students(client, teacher_token, 2)
    a, b = ({"student_id": c["student_id"], "username": c["username"],
             "token": student_token(client, c["username"], c["initial_password"])}
            for c in created)
    assert client.post("/tools/report_progress", json=report_fixture(2),
                       headers=auth(b["token"])).json()["accepted"] == 1
    client.post("/tools/report_issue", json={**ISSUE, "question": "B 的问题"},
                headers=auth(b["token"]))
    return a, b


def b_data(client, teacher_token, b):
    return client.get(f"/admin/students/{b['student_id']}/export",
                      headers=auth(teacher_token)).json()


# ---------- 角色 × 接口（REST） ----------
@pytest.mark.parametrize("method,path,body", TEACHER_ONLY,
                         ids=[f"{m} {p}" for m, p, _ in TEACHER_ONLY])
def test_student_blocked_from_teacher_routes(client, classmates, method, path, body):
    a, b = classmates
    r = send(client, a["token"], method, path, body, other=b["student_id"])
    assert r.status_code == 403 and "AUTH-403-01" in r.json()["detail"]


@pytest.mark.parametrize("method,path,body", STUDENT_ONLY,
                         ids=[f"{m} {p}" for m, p, _ in STUDENT_ONLY])
def test_teacher_blocked_from_student_routes(client, teacher_token, method, path, body):
    r = send(client, teacher_token, method, path, body)
    assert r.status_code == 403 and "AUTH-403-01" in r.json()["detail"]


@pytest.mark.parametrize("method,path,body", ALL_ROUTES,
                         ids=[f"{m} {p}" for m, p, _ in ALL_ROUTES])
def test_every_route_needs_token(client, method, path, body):
    r = client.request(method, path.replace("{other}", "2026102"),
                       **({"json": body} if isinstance(body, dict) else
                          {"content": body.encode()} if body else {}))
    assert r.status_code == 401


# ---------- 角色 × 工具（MCP） ----------
@pytest.mark.parametrize("name", TEACHER_TOOLS)
def test_student_blocked_from_teacher_tools(client, classmates, name):
    error = mcp_call(client, classmates[0]["token"], name).json()["error"]
    assert error["code"] == -32001


@pytest.mark.parametrize("name", STUDENT_TOOLS)
def test_teacher_blocked_from_student_tools(client, teacher_token, name):
    error = mcp_call(client, teacher_token, name).json()["error"]
    assert error["code"] == -32001


# ---------- 同班同学互查 ----------
def test_classmate_cannot_read_others_data(client, teacher_token, classmates):
    a, b = classmates
    mine = client.get("/me/export", headers=auth(a["token"])).json()
    assert mine["student"]["student_id"] == a["student_id"]
    assert mine["reports"] == [] and mine["issues"] == []
    r = client.get(f"/admin/students/{b['student_id']}/export", headers=auth(a["token"]))
    assert r.status_code == 403


def test_classmate_delete_only_touches_self(client, teacher_token, classmates):
    a, b = classmates
    client.post("/tools/report_progress", json=report_fixture(1), headers=auth(a["token"]))
    assert client.post("/me/delete-data", headers=auth(a["token"])).status_code == 200
    assert client.delete("/me", headers=auth(a["token"])).status_code == 200
    data = b_data(client, teacher_token, b)
    assert len(data["reports"]) == 1 and len(data["issues"]) == 1


def test_report_is_attributed_to_token_owner(client, teacher_token, classmates):
    """报文里没有学号字段（多一个字段直接 422），归属只看令牌。"""
    a, b = classmates
    forged = {**report_fixture(3), "student_id": b["student_id"]}
    assert client.post("/tools/report_progress", json=forged,
                       headers=auth(a["token"])).status_code == 422
    client.post("/tools/report_progress", json=report_fixture(3), headers=auth(a["token"]))
    assert len(b_data(client, teacher_token, b)["reports"]) == 1


def test_classmate_cannot_overwrite_others_report_id(client, teacher_token, classmates):
    """B 的 report_id 被 A 拿到后重放，也只会以 A 的名义被拒，不会改写 B 的数据。"""
    a, b = classmates
    body = client.post("/tools/report_progress", json=report_fixture(2, state="transfer"),
                       headers=auth(a["token"])).json()
    assert body["accepted"] == 0 and "DATA-409-01" in body["errors"][0]
    assert b_data(client, teacher_token, b)["reports"][0]["kp_stats"][0]["state"] == "gap"


def test_classmate_cannot_change_others_password(client, classmates):
    a, b = classmates
    r = client.post("/auth/password", headers=auth(a["token"]),
                    json={"old_password": STUDENT_PASSWORD, "new_password": "Hijack@12345"})
    assert r.status_code == 200  # 只改了 A 自己
    login_b = client.post("/auth/login", json={"username": b["username"],
                                               "password": STUDENT_PASSWORD})
    assert login_b.status_code == 200


# ---------- 未改密 / 吊销 / 删除后的令牌 ----------
def test_must_change_blocks_every_business_route(client, teacher_token):
    created = import_students(client, teacher_token, 1)[0]
    token = client.post("/auth/login", json={"username": created["username"],
                                             "password": created["initial_password"]}).json()["token"]
    for method, path, body in STUDENT_ONLY + SHARED:
        r = send(client, token, method, path, body)
        assert r.status_code == 403 and "AUTH-403-05" in r.json()["detail"], path
    r = client.post("/mcp", headers=auth(token), json={"jsonrpc": "2.0", "id": 1,
                                                        "method": "tools/list"})
    assert r.status_code == 403


@pytest.mark.parametrize("method,path,body", STUDENT_ONLY + SHARED,
                         ids=[f"{m} {p}" for m, p, _ in STUDENT_ONLY + SHARED])
def test_revoked_token_dead_everywhere(client, classmates, method, path, body):
    a, _ = classmates
    client.post("/auth/revoke", headers=auth(a["token"]))
    r = send(client, a["token"], method, path, body)
    assert r.status_code == 401 and "AUTH-401-03" in r.json()["detail"]


def test_token_dead_after_teacher_deletes_student(client, teacher_token, classmates):
    _, b = classmates
    client.delete(f"/admin/students/{b['student_id']}", headers=auth(teacher_token))
    assert client.get("/me/export", headers=auth(b["token"])).status_code == 401
    r = client.post("/mcp", headers=auth(b["token"]), json={"jsonrpc": "2.0", "id": 1,
                                                             "method": "tools/list"})
    assert r.status_code == 401


def test_roster_reset_locks_out_old_token(client, teacher_token, classmates):
    """老师重置某生密码后，该生手里的旧令牌立即不能再干活（回到必须改密状态）。"""
    _, b = classmates
    client.post("/admin/roster", headers=auth(teacher_token), json={
        "students": [{"student_id": b["student_id"], "name": "学生2"}], "reset_existing": True})
    r = client.post("/tools/report_progress", json=report_fixture(5), headers=auth(b["token"]))
    assert r.status_code == 403 and "AUTH-403-05" in r.json()["detail"]
    r = client.post("/auth/password", headers=auth(b["token"]),
                    json={"old_password": STUDENT_PASSWORD, "new_password": "Again@12345"})
    assert r.status_code == 401  # 旧密码已失效，拿着旧令牌也改不回去


# ---------- 教师账号不能被「学生接口」误伤 ----------
@pytest.fixture()
def second_teacher(client):
    password_hash, salt = hash_password(TEACHER_PASSWORD)
    svc.store.create_account(username="teacher2", role="teacher", student_id=None,
                             name="助教", class_name=None, password_hash=password_hash,
                             salt=salt, must_change=0, source="bootstrap")
    return "teacher2"


@pytest.mark.parametrize("target", ["teacher", "teacher2"])
def test_admin_delete_student_cannot_delete_teacher(client, teacher_token, second_teacher, target):
    r = client.delete(f"/admin/students/{target}", headers=auth(teacher_token))
    assert r.status_code == 404
    assert svc.store.get_account(target) is not None


@pytest.mark.parametrize("target", ["teacher", "teacher2"])
def test_roster_reset_cannot_hijack_teacher(client, teacher_token, second_teacher, target):
    before = svc.store.get_account(target)
    r = client.post("/admin/roster", headers=auth(teacher_token), json={
        "students": [{"student_id": target, "name": "冒名"}], "reset_existing": True})
    assert r.status_code == 200
    body = r.json()
    assert body["reset"] == [] and body["created"] == []
    assert body["skipped"][0]["student_id"] == target
    after = svc.store.get_account(target)
    assert after["password_hash"] == before["password_hash"]
    assert after["role"] == "teacher"
