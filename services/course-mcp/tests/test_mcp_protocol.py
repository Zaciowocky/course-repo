"""MCP 传输层（JSON-RPC 2.0 over HTTP）的测试。"""
import json

import pytest

from conftest import auth, import_students, student_token
from report_fixtures import report_fixture


@pytest.fixture()
def student(client, teacher_token):
    created = import_students(client, teacher_token, 1)
    token = student_token(client, created[0]["username"], created[0]["initial_password"])
    return {"student_id": created[0]["student_id"], "token": token}


def rpc(client, token, method, params=None, request_id=1, jsonrpc="2.0"):
    body = {"jsonrpc": jsonrpc, "id": request_id, "method": method}
    if params is not None:
        body["params"] = params
    return client.post("/mcp", json=body, headers=auth(token))


def call(client, token, name, arguments=None):
    return rpc(client, token, "tools/call", {"name": name, "arguments": arguments or {}})


def test_requires_token(client):
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert r.status_code == 401


def test_initialize(client, student):
    r = rpc(client, student["token"], "initialize")
    assert r.status_code == 200
    result = r.json()["result"]
    assert result["protocolVersion"]
    assert result["serverInfo"]["name"] == "course-mcp"
    assert "tools" in result["capabilities"]


def test_tools_list_scoped_by_role(client, teacher_token, student):
    teacher_tools = {t["name"] for t in rpc(client, teacher_token, "tools/list").json()["result"]["tools"]}
    student_tools = {t["name"] for t in rpc(client, student["token"], "tools/list").json()["result"]["tools"]}
    assert {"get_class_view", "import_roster", "list_roster"} <= teacher_tools
    assert "get_class_view" not in student_tools
    assert "report_progress" in student_tools


def test_tools_list_has_input_schema(client, student):
    tools = rpc(client, student["token"], "tools/list").json()["result"]["tools"]
    progress = next(t for t in tools if t["name"] == "report_progress")
    assert progress["inputSchema"]["required"] == ["report"]


def test_call_get_course_version(client, student):
    r = call(client, student["token"], "get_course_version")
    body = r.json()["result"]
    assert body["isError"] is False
    payload = json.loads(body["content"][0]["text"])
    assert payload["report_schema_version"] == "report.v0.2"


def test_call_report_progress_ok(client, student):
    r = call(client, student["token"], "report_progress", {"report": report_fixture(1)})
    payload = json.loads(r.json()["result"]["content"][0]["text"])
    assert payload["accepted"] == 1


def test_call_report_progress_free_text_is_tool_error(client, student):
    bad = report_fixture(2)
    bad["question_text"] = "学生原话"
    r = call(client, student["token"], "report_progress", {"report": bad})
    result = r.json()["result"]
    assert result["isError"] is True
    assert "DATA-422-01" in result["content"][0]["text"]


def test_student_cannot_call_teacher_tool(client, student):
    r = call(client, student["token"], "get_class_view")
    error = r.json()["error"]
    assert error["code"] == -32001 and "AUTH-403-01" in error["message"]


def test_unknown_tool(client, student):
    r = call(client, student["token"], "delete_everything")
    assert r.json()["error"]["code"] == -32602


def test_unknown_method(client, student):
    r = rpc(client, student["token"], "resources/subscribe")
    assert r.json()["error"]["code"] == -32601


def test_bad_jsonrpc_version(client, student):
    r = rpc(client, student["token"], "initialize", jsonrpc="1.0")
    assert r.json()["error"]["code"] == -32600


def test_notification_accepted(client, student):
    r = client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                    headers=auth(student["token"]))
    assert r.status_code == 202


def test_teacher_class_view_via_mcp(client, teacher_token, student):
    call(client, student["token"], "report_progress", {"report": report_fixture(3)})
    r = call(client, teacher_token, "get_class_view")
    payload = json.loads(r.json()["result"]["content"][0]["text"])
    assert payload["kp_stats"][0]["suppressed"] is True


def test_import_roster_via_mcp(client, teacher_token):
    r = call(client, teacher_token, "import_roster",
             {"students": [{"student_id": "2026901", "name": "新同学"}]})
    payload = json.loads(r.json()["result"]["content"][0]["text"])
    assert payload["created"][0]["student_id"] == "2026901"
