"""本地 MCP server：stdio 上的 JSON-RPC、14 个工具的列表与调用、出错时的 isError。对照 local-mcp-tools.yaml。"""
import json
import subprocess
import sys

import pytest
from test_store import KP, ROOT, TOOLS, event, store

from learner import server as mcp

SCRIPT = ROOT / "student/learner/server.py"


@pytest.fixture
def srv(tmp_path):
    s = mcp.Server(ROOT, tmp_path)
    s.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}})
    yield s
    s.close()


def call(srv, name, arguments=None, rid=1):
    msg = {"jsonrpc": "2.0", "id": rid, "method": "tools/call", "params": {"name": name}}
    if arguments is not None:
        msg["params"]["arguments"] = arguments
    return srv.handle(msg)


def test_lists_the_tutor_tools_with_contract_schemas(srv):
    tools = {t["name"]: t for t in srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]}
    assert list(tools) == [name for name, t in TOOLS.items() if "tutor" in t["callers"]] and len(tools) == 14
    assert tools["record_event"]["inputSchema"] == store.EVENT_SCHEMA                      # 本来就写了 draft-07
    for name, t in tools.items():
        assert t["inputSchema"]["$schema"] == mcp.DRAFT7 and t["inputSchema"]["type"] == "object"
        if name != "record_event":
            assert t["inputSchema"] == {"$schema": mcp.DRAFT7, **TOOLS[name]["input"]}
        assert t["description"].startswith(TOOLS[name]["when"])
        assert t["annotations"]["readOnlyHint"] is (not TOOLS[name].get("writes"))
    assert tools["get_kp_state"]["annotations"]["readOnlyHint"] and not tools["record_event"]["annotations"]["readOnlyHint"]


def test_workbench_only_tools_are_hidden_from_tutor(tmp_path, monkeypatch):
    monkeypatch.setitem(mcp.TOOLS, "get_lesson_state", {**TOOLS["get_lesson_state"], "callers": ["workbench"]})
    s = mcp.Server(ROOT, tmp_path)
    assert "get_lesson_state" not in [t["name"] for t in s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]]
    assert call(s, "get_lesson_state", {"course_id": "RAG", "session_id": "S01"})["error"]["code"] == -32602
    s.close()


@pytest.mark.parametrize("asked,agreed", [("2025-11-25", "2025-11-25"), ("2025-06-18", "2025-06-18"), ("2024-11-05", "2024-11-05"),
                                          ("2026-07-28", "2025-11-25"), (None, "2025-11-25")])
def test_initialize_agrees_on_a_version(tmp_path, asked, agreed):
    s = mcp.Server(ROOT, tmp_path)
    out = s.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": asked} if asked else {}})["result"]
    assert out["protocolVersion"] == agreed and out["capabilities"] == {"tools": {"listChanged": False}}
    assert out["serverInfo"] == {"name": "learner", "version": mcp.SPEC["version"]}
    s.close()


def test_call_returns_the_same_as_the_function(srv):
    out = call(srv, "record_event", event())["result"]
    assert out["isError"] is False and out["structuredContent"]["counted_as_evidence"]
    assert json.loads(out["content"][0]["text"]) == out["structuredContent"]
    got = call(srv, "get_kp_state", {"kp_ids": [KP]})["result"]["structuredContent"]
    assert got == srv.learner.get_kp_state(kp_ids=[KP]) and got["items"][0]["evidence_count"] == 1
    assert call(srv, "list_uncertain")["result"]["structuredContent"] == srv.learner.list_uncertain()     # 不带 arguments 也行


def test_old_protocol_gets_text_only(tmp_path):
    s = mcp.Server(ROOT, tmp_path)
    s.handle({"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
    out = call(s, "get_kp_state", {"kp_ids": [KP]})["result"]
    assert "structuredContent" not in out and json.loads(out["content"][0]["text"])["items"][0]["kp_id"] == KP
    s.close()


@pytest.mark.parametrize("name,arguments,code", [
    ("get_kp_state", {"kp_ids": ["KP-1"]}, "LOCAL-422-01"), ("record_event", {"op": "answer"}, "LOCAL-422-01"),
    ("record_review", {"mistake_id": 99, "event_id": "0" * 8 + "-0000-4000-8000-" + "0" * 12}, "LOCAL-404-01"),
    ("search_memory", ["qa"], "LOCAL-422-01"), ("apply_correction", {"action": "open", "kp_id": KP, "direction": "lower"}, "LOCAL-404-01"),
])
def test_tool_errors_are_results_with_is_error(srv, name, arguments, code):
    out = call(srv, name, arguments)["result"]
    assert out["isError"] is True and "structuredContent" not in out
    assert json.loads(out["content"][0]["text"])["code"] == code


def test_unusable_db_still_lists_tools(tmp_path):
    (tmp_path / "learner.db").write_bytes(b"not a database" * 100)
    s = mcp.Server(ROOT, tmp_path)
    assert len(s.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]) == 14
    out = call(s, "get_kp_state")["result"]
    assert out["isError"] and json.loads(out["content"][0]["text"])["code"] == "LOCAL-412-01"


@pytest.mark.parametrize("msg,code", [
    ({"jsonrpc": "2.0", "id": 7, "method": "resources/list"}, -32601),
    ({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "delete_everything"}}, -32602),
    ({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": ["get_kp_state"]}, -32602),
    ({"jsonrpc": "1.0", "id": 7, "method": "ping"}, -32600), ([{"jsonrpc": "2.0", "id": 7, "method": "ping"}], -32600),
])
def test_protocol_errors(srv, msg, code):
    out = srv.handle(msg)
    assert out["error"]["code"] == code and out["id"] == (7 if isinstance(msg, dict) else None)


def test_notifications_and_replies_get_no_answer(srv):
    assert srv.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert srv.handle({"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "record_event", "arguments": event()}}) is None
    assert srv.handle({"jsonrpc": "2.0", "id": 3, "result": {}}) is None
    assert srv.handle({"jsonrpc": "2.0", "id": 4, "method": "ping"}) == {"jsonrpc": "2.0", "id": 4, "result": {}}
    assert srv.learner.get_kp_state()["items"] == []                                        # 通知不执行工具


def test_internal_error_is_reported_not_crashing(srv, monkeypatch, capsys):
    monkeypatch.setattr(srv.learner, "list_due_reviews", lambda **a: 1 / 0)
    assert call(srv, "list_due_reviews")["error"]["code"] == -32603
    assert "ZeroDivisionError" in capsys.readouterr().err
    assert call(srv, "get_kp_state")["result"]["isError"] is False


def test_runs_over_stdio(tmp_path):
    """按 Hermes 的方式启动：子进程，一行一条消息，中文原样往返，stdin 关了就退出。"""
    lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}}},
             {"jsonrpc": "2.0", "method": "notifications/initialized"},
             "not json",
             {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "add_qa", "arguments": {"kp_id": KP, "question_summary": "为什么返回片段"}}},
             {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "search_memory", "arguments": {"kinds": ["qa"], "text": "片段"}}}]
    stdin = "\n".join(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False) for x in lines) + "\n\n"
    done = subprocess.run([sys.executable, str(SCRIPT), "--course", str(ROOT), "--data", str(tmp_path)], input=stdin.encode("utf8"),
                          capture_output=True, timeout=60, cwd=tmp_path)
    assert done.returncode == 0, done.stderr.decode("utf8", "replace")
    replies = [json.loads(x) for x in done.stdout.decode("utf8").splitlines()]
    assert [r["id"] for r in replies] == [1, None, 2, 3] and replies[1]["error"]["code"] == -32700
    assert replies[3]["result"]["structuredContent"]["qa"][0]["question_summary"] == "为什么返回片段"
    assert (tmp_path / "learner.db").exists()
