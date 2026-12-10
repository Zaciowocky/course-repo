"""学伴问答：SSE 流式回答、上下文包合契约、问答记忆补写原话、提示四级与有缺口时的升级限制、讲法评价。"""
import json
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402  先导入：它把 overlay、learner 加进搜索路径
import ask as ak  # noqa: E402

WRITE = {"X-Workbench": "1"}
PAGE, KP = "PG-S02-001", "KP-RAG-005"


def fake_chat(calls, code="MIS-RAG-005-01", kind="example", fail=False):
    def chat(message, context, tools, course):
        calls.append((message, context))
        yield {"type": "delta", "text": "先看"}
        if fail:
            raise TimeoutError
        yield {"type": "delta", "text": "这一段。"}
        qa = tools.add_qa(kp_id=context["kp_id"], page_id=context["page_id"], question_summary="问上下文怎么拼")["qa_id"]
        tools.update_strategy(kp_id=context["kp_id"], kind="example", event="used")
        yield {"type": "done", "qa_id": qa, "misconception": code, "strategy": kind}
    return chat


@pytest.fixture
def c(tmp_path):
    calls = []
    app = wb.create_app(data_dir=tmp_path, chat=fake_chat(calls))
    client = TestClient(app, base_url="http://127.0.0.1:18090")
    client.calls, client.learner = calls, app.state.events.open()
    yield client
    client.learner.close()


def events_of(r):
    out = []
    for chunk in r.text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in chunk.split("\n"))
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def ask(c, **body):
    return c.post("/api/ask", json={"page_id": PAGE, **body}, headers=WRITE)


def answer(c, result, n=1):
    for _ in range(n):
        c.post("/api/events", json={"page_id": PAGE, "op": "answer", "activity_id": "ACT-S02-001", "result": result}, headers=WRITE)


def test_ask_streams_and_remembers(c):
    answer(c, "incorrect")
    r = ask(c, message="检索到的几段怎么排顺序？")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    got = events_of(r)
    assert [e for e, _ in got] == ["start", "delta", "delta", "done"] and got[1][1]["text"] + got[2][1]["text"] == "先看这一段。"
    done = got[-1][1]
    assert done["misconception"]["code"] == "MIS-RAG-005-01" and done["misconception"]["name"] != "其他错法" and done["strategy"] == "example"
    message, context = c.calls[0]
    assert message == "检索到的几段怎么排顺序？" and not list(ak.CONTEXT.iter_errors(context))
    assert (context["trigger"], context["hint_level"], context["activity"]["activity_id"]) == ("ask", 0, "ACT-S02-001")
    assert context["recent_answers"][0]["result"] == "incorrect" and "检索" not in json.dumps(context, ensure_ascii=False)   # 原话不进上下文包
    qa = c.learner.memories()["qa"][0]
    assert (qa["question_summary"], qa["question_raw"]) == ("问上下文怎么拼", "检索到的几段怎么排顺序？")
    assert c.learner.get_kp_state(kp_ids=[KP])["items"][0]["ask_count"] == 1                       # 提问只记纠结信号
    with pytest.raises(AttributeError):
        ak.Tools(c.learner).forget                                                                 # 学伴够不着删除


def test_hint_ladder_and_gap_limit(c):
    answer(c, "incorrect", n=3)                                                   # 有缺口
    assert c.get(f"/api/ask/{PAGE}").json() == {"hint_level": 0, "next": "定位", "tutor": True, "standin": False}
    levels = [events_of(ask(c, hint=True))[-1][1]["hint_level"] for _ in range(3)]
    assert levels == [1, 2, 3] and c.calls[-1][1]["trigger"] == "hint" and c.calls[-1][0] == ""
    blocked = ask(c, hint=True)
    assert blocked.status_code == 409 and "连续做错 2 次" in blocked.json()["detail"]
    answer(c, "incorrect", n=2)                                                   # 给到第 3 级后连续做错两次
    four = events_of(ask(c, hint=True))[-1][1]
    assert (four["hint_level"], four["next"]) == (4, None)
    assert c.get(f"/api/ask/{PAGE}").json()["hint_level"] == 4
    assert ask(c, hint=True).status_code == 409
    answer(c, "correct")                                                          # 做对：这次记提示后做对，层级归零
    rows = c.learner._rows("SELECT op, result, hint_level FROM events WHERE op IN ('answer', 'hint') ORDER BY rowid")
    assert [r["hint_level"] for r in rows if r["op"] == "answer"] == [None, None, None, 3, 3, 4]
    assert [r["hint_level"] for r in rows if r["op"] == "hint"] == [1, 2, 3, 4]
    assert c.get(f"/api/ask/{PAGE}").json()["hint_level"] == 0
    assert c.learner.get_kp_state(kp_ids=[KP])["items"][0]["correct_with_hint"] == 1


def test_no_gap_limit_when_not_gap(c):
    for _ in range(4):
        last = ask(c, hint=True)
    assert last.status_code == 200 and events_of(last)[-1][1]["hint_level"] == 4      # 没学过的知识点不是有缺口


def test_bad_requests_and_no_tutor(c, tmp_path):
    assert ask(c, message="  ").status_code == 422
    assert ask(c, message="x" * 1001).status_code == 422
    assert c.post("/api/ask", json={"page_id": "PG-S09-001", "message": "问"}, headers=WRITE).status_code == 404
    assert ask(c, message="问", extra=1).status_code == 422 and ask(c, hint="yes").status_code == 422
    assert c.get("/api/ask/PG-S09-001").status_code == 404
    bare = wb.create_app(data_dir=tmp_path / "bare")
    b = TestClient(bare, base_url="http://127.0.0.1:18090")
    assert b.post("/api/ask", json={"page_id": PAGE, "message": "问"}, headers=WRITE).status_code == 503
    assert b.get(f"/api/ask/{PAGE}").json()["tutor"] is False
    assert bare.state.events.open()._rows("SELECT count(*) AS n FROM events")[0]["n"] == 0              # 没接学伴不记提问


def test_tutor_failure_and_unchecked_output(tmp_path):
    calls = []
    app = wb.create_app(data_dir=tmp_path, chat=fake_chat(calls, fail=True))
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    got = events_of(c.post("/api/ask", json={"page_id": PAGE, "message": "问"}, headers=WRITE))
    assert [e for e, _ in got] == ["start", "delta", "error"] and "TimeoutError" in got[-1][1]["message"]
    app2 = wb.create_app(data_dir=tmp_path / "b", chat=fake_chat(calls, code="MIS-RAG-001-01", kind="poem"))
    c2 = TestClient(app2, base_url="http://127.0.0.1:18090")
    done = events_of(c2.post("/api/ask", json={"page_id": PAGE, "message": "问"}, headers=WRITE))[-1][1]
    assert done["misconception"] == {"code": "other", "name": "其他错法"} and done["strategy"] is None   # 别的知识点的误区不认


def test_rate_strategy(c):
    ask(c, message="问")
    out = c.post("/api/ask/rate", json={"kp_id": KP, "kind": "example", "rating": "up"}, headers=WRITE).json()
    assert (out["strategy"]["used_count"], out["strategy"]["rating_up"]) == (1, 1)
    assert c.post("/api/ask/rate", json={"kp_id": KP, "kind": "poem", "rating": "up"}, headers=WRITE).status_code == 422
