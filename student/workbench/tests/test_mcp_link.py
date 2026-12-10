"""联调：学生在工作台作答 → 学伴经本地 MCP server（另一个进程）查到画像变化、记错题；两边同时开着，共用一个 learner.db。"""
import json
import pathlib
import subprocess
import sys
import threading

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402

SERVER = wb.REPO / "student/learner/server.py"
WRITE = {"X-Workbench": "1"}


class Tutor:
    """扮演 Hermes：以子进程启动 MCP server，一行一条 JSON-RPC。"""

    def __init__(self, data):
        self.proc = subprocess.Popen([sys.executable, str(SERVER), "--course", str(wb.REPO), "--data", str(data)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.next_id = 0

    def send(self, method, params=None, notify=False):
        msg = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})}
        if not notify:
            self.next_id += 1
            msg["id"] = self.next_id
        self.proc.stdin.write(json.dumps(msg, ensure_ascii=False).encode("utf8") + b"\n")
        self.proc.stdin.flush()
        if notify:
            return None
        line = []
        reader = threading.Thread(target=lambda: line.append(self.proc.stdout.readline()), daemon=True)
        reader.start()
        reader.join(30)
        if not (line and line[0]):
            self.proc.kill()
            pytest.fail("MCP server 没有回应：" + self.proc.stderr.read().decode("utf8", "replace"))
        reply = json.loads(line[0])
        assert reply["id"] == msg["id"]
        return reply["result"]

    def tool(self, name, **arguments):
        out = self.send("tools/call", {"name": name, "arguments": arguments})
        assert not out["isError"], out["content"][0]["text"]
        return out["structuredContent"]

    def close(self):
        self.proc.stdin.close()
        return self.proc.wait(30)


@pytest.fixture
def both(tmp_path):
    app = wb.create_app(data_dir=tmp_path)
    tutor = Tutor(tmp_path)
    yield TestClient(app, base_url="http://127.0.0.1:18090"), tutor
    if tutor.proc.poll() is None:
        tutor.proc.kill()
    if app.state.events.learner:
        app.state.events.learner.close()


def answer(client, ok, misconception=None):
    body = {"page_id": "PG-S02-001", "op": "answer", "activity_id": "ACT-S02-001", "result": "correct" if ok else "incorrect"}
    r = client.post("/api/events", json={**body, **({"misconception": misconception} if misconception else {})}, headers=WRITE)
    assert r.status_code == 200
    return r.json()["recorded"][0]


def test_answer_in_workbench_then_tutor_sees_it(both):
    client, tutor = both
    hello = tutor.send("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "hermes-agent", "version": "0"}})
    assert hello["serverInfo"]["name"] == "learner"
    tutor.send("notifications/initialized", notify=True)
    assert tutor.tool("get_kp_state", kp_ids=["KP-RAG-005"])["items"][0]["evidence_count"] == 0

    client.post("/api/events", json={"page_id": "PG-S02-001", "op": "page_enter"}, headers=WRITE)
    wrong = answer(client, False, "MIS-RAG-005-01")                              # 学生选了 A

    kp = tutor.tool("get_kp_state", kp_ids=["KP-RAG-005"])["items"][0]
    assert kp["evidence_count"] == 1 and [m["code"] for m in kp["misconceptions_active"]] == ["MIS-RAG-005-01"]
    lesson = tutor.tool("get_lesson_state", course_id="RAG", session_id="S02")["lesson"]
    assert (lesson["current_page_id"], lesson["activity_status"]) == ("PG-S02-001", {"ACT-S02-001": "doing"})

    assert wrong["mistake"]["created"] and wrong["mistake"]["box"] == 1                # 工作台判错时已记进错题本
    mistake = tutor.tool("add_mistake", kp_id="KP-RAG-005", item={"activity_id": "ACT-S02-001"}, stem_snapshot="预算只够放 2 段材料时怎么选",
                         judged_by="auto", misconception="MIS-RAG-005-01", source_event_id=wrong["event_id"])
    assert (mistake["mistake_id"], mistake["created"], mistake["wrong_count"]) == (wrong["mistake"]["mistake_id"], False, 1)   # 学伴再记不重复
    tutor.tool("record_event", course_id="RAG", version="0.2.0", session_id="S02", kp_id="KP-RAG-005", page_id="PG-S02-001", op="ask")

    right = answer(client, True)                                                 # 学伴讲完，学生再答
    assert right["kp_state"]["evidence_count"] == 2
    kp = tutor.tool("get_kp_state", kp_ids=["KP-RAG-005"])["items"][0]
    assert (kp["evidence_count"], kp["ask_count"]) == (2, 1)
    assert tutor.tool("get_lesson_state", course_id="RAG", session_id="S02")["lesson"]["activity_status"] == {"ACT-S02-001": "done"}
    learner = client.app.state.events.learner
    assert [m["id"] for m in learner._rows("SELECT id FROM mistakes")] == [mistake["mistake_id"]]   # 学伴记的，工作台这边看得到
    assert tutor.close() == 0
