"""工作台转发给 Hermes 学伴服务：回答流式转给页面、学伴给的摘要写进问答记忆、出的题补上 item_hash、学伴服务起不来时说清原因。
学伴服务用一个假的（标准库 http.server），不连模型、不要密钥；Hermes 那头见 student/tutor/check_tutor.py。"""
import json
import pathlib
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402  先导入：它把 overlay、learner 加进搜索路径
import check_overlay as co  # noqa: E402
import hermes as hm  # noqa: E402

WRITE = {"X-Workbench": "1"}
PAGE, KP = "PG-S02-001", "KP-RAG-005"
META = {"question_summary": "问上下文怎么组装", "answer_summary": "讲了首尾放关键片段", "misconception": "MIS-RAG-005-01", "strategy": "example"}
CHOICE = {"type": "choice", "item_kind": "diagnostic", "is_transfer": False, "stem": "上下文只够放 2 段，怎么选？",
          "options": [{"text": "按相关性选 2 段放首尾", "correct": True}, {"text": "全塞进去", "correct": False, "misconception": "MIS-RAG-005-01"}],
          "explanation": "<p>预算有限，要挑。</p>"}


BAD = {"type": "choice", "item_kind": "followup", "stem": "哪种做法更合理？", "options": ["全塞进去", "放首尾"], "answer": 1, "explain": "放首尾。"}


class Fake(BaseHTTPRequestHandler):
    seen, meta, fail, blocks = [], META, False, []

    def log_message(self, *a):
        pass

    def _json(self, code, body):
        data = json.dumps(body, ensure_ascii=False).encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._json(200, {"ok": True})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Fake.seen.append((self.path, body))
        if self.path == "/write":
            return self._json(200, {"block": Fake.blocks.pop(0) if Fake.blocks else dict(CHOICE)})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        parts = [("delta", {"text": "先看"}), ("delta", {"text": "这一段。"})]
        parts.append(("error", {"message": "模型超时"}) if Fake.fail else ("done", Fake.meta if body["context"]["trigger"] == "ask" else {}))
        for event, data in parts:
            self.wfile.write(f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf8"))
            self.wfile.flush()


@pytest.fixture
def tutor():
    Fake.seen, Fake.meta, Fake.fail, Fake.blocks = [], META, False, []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield hm.Hermes(f"http://127.0.0.1:{server.server_port}", wb.REPO)
    server.shutdown()


@pytest.fixture
def c(tmp_path, tutor):
    app = wb.create_app(data_dir=tmp_path, chat=tutor.chat, tutor=tutor.write)
    client = TestClient(app, base_url="http://127.0.0.1:18090")
    client.learner = app.state.events.open()
    yield client
    client.learner.close()


def events_of(r):
    out = []
    for chunk in r.text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in chunk.split("\n"))
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def test_ask_goes_to_hermes_and_is_remembered(c):
    r = c.post("/api/ask", json={"page_id": PAGE, "message": "上下文是不是越长越好？"}, headers=WRITE)
    events = events_of(r)
    assert [e for e, _ in events] == ["start", "delta", "delta", "done"]
    done = events[-1][1]
    assert done["misconception"] == {"code": "MIS-RAG-005-01", "name": "认为上下文塞得越长越好"} and done["strategy"] == "example"
    path, body = Fake.seen[0]
    assert path == "/chat" and body["message"] == "上下文是不是越长越好？" and body["context"]["kp_id"] == KP
    assert body["kp"]["misconceptions"]["MIS-RAG-005-01"] == "认为上下文塞得越长越好" and body["kp"]["objectives"]
    activity = body["page"]["activity"]
    assert "ACT-S02-001" in activity and "最合理的做法" in activity          # 本页题目带给学伴
    assert "答案" not in activity and "按相关性" not in activity              # 答案要点没到第 4 级不给
    qa = c.learner.memories()["qa"][0]
    assert qa["id"] == done["qa_id"] and qa["question_summary"] == "问上下文怎么组装" and qa["answer_summary"] == "讲了首尾放关键片段"
    assert qa["question_raw"] == "上下文是不是越长越好？"


def test_hint_is_not_a_question(c):
    events = events_of(c.post("/api/ask", json={"page_id": PAGE, "hint": True}, headers=WRITE))
    assert events[-1][0] == "done" and events[-1][1]["hint_level"] == 1 and events[-1][1]["qa_id"] is None
    assert Fake.seen[0][1]["context"]["trigger"] == "hint" and Fake.seen[0][1]["context"]["hint_level"] == 1
    assert c.learner.memories()["qa"] == []


def test_answer_key_only_at_level_four(c):
    for _ in range(4):
        events_of(c.post("/api/ask", json={"page_id": PAGE, "hint": True}, headers=WRITE))
    levels = [body["context"]["hint_level"] for _, body in Fake.seen]
    keyed = ["按相关性" in body["page"]["activity"] for _, body in Fake.seen]
    assert levels == [1, 2, 3, 4] and keyed == [False, False, False, True]
    events_of(c.post("/api/ask", json={"page_id": PAGE, "message": "为什么选它？"}, headers=WRITE))   # 给过答案讲解后再问，照样带
    assert "答案" in Fake.seen[-1][1]["page"]["activity"]


def test_unknown_misconception_and_strategy_are_dropped(c):
    Fake.meta = {**META, "misconception": "MIS-XXX", "strategy": "poem"}
    done = events_of(c.post("/api/ask", json={"page_id": PAGE, "message": "为什么？"}, headers=WRITE))[-1][1]
    assert done["misconception"]["name"] == "其他错法" and done["strategy"] is None


def test_tutor_error_ends_the_turn(c):
    Fake.fail = True
    events = events_of(c.post("/api/ask", json={"page_id": PAGE, "message": "为什么？"}, headers=WRITE))
    assert events[-1][0] == "error" and [e for e, _ in events].count("delta") == 2


def test_write_adds_item_hash(tutor):
    block = tutor.write({"task": "diagnostic", "kp": {}, "write": {}})
    assert block["item_hash"] == co.item_hash(CHOICE)
    assert Fake.seen[0][0] == "/write"


def test_write_drops_made_up_misconceptions(tutor):
    made_up = {**CHOICE, "options": [{**CHOICE["options"][0], "misconception": ""}, CHOICE["options"][1],
                                     {"text": "随机选 2 段", "correct": False, "misconception": "MIS-RAG-002-01"}]}
    Fake.blocks = [json.loads(json.dumps(made_up))]
    block = tutor.write({"task": "variant", "mistake": {"misconceptions": {"MIS-RAG-005-01": "认为上下文塞得越长越好"}}, "write": {}})
    assert [o.get("misconception") for o in block["options"]] == [None, "MIS-RAG-005-01", None]
    Fake.blocks = [{"title": "补一段", "sources": ["SRC-005"], "blocks": [json.loads(json.dumps(made_up))]}]
    block = tutor.write({"task": "overlay", "write": {"fields": ["title", "sources", "blocks"], "misconceptions": {}}})
    assert [o.get("misconception") for o in block["blocks"][0]["options"]] == [None, None, None]
    Fake.blocks = [{**CHOICE, "options": [*CHOICE["options"], made_up["options"][2]]}]
    assert tutor.write({"task": "variant", "write": {}})["options"][2]["misconception"] == "MIS-RAG-002-01"   # 没带登记表：不动


def test_bad_shape_is_sent_back_once(tutor):
    Fake.blocks = [BAD]
    assert tutor.write({"task": "variant", "write": {}}) == {**CHOICE, "item_hash": co.item_hash(CHOICE)}
    (_, first), (_, second) = Fake.seen
    assert "retry" not in first and second["retry"]["block"] == BAD
    assert any("options.0" in p and "is not of type 'object'" in p for p in second["retry"]["problems"])
    Fake.seen, Fake.blocks = [], [BAD, BAD]
    assert tutor.write({"task": "variant", "write": {}}) == BAD and len(Fake.seen) == 2    # 只改一次，还不对交给原有的检查降级


def test_overlay_shape_problems():
    good = {"title": "补一段", "sources": ["SRC-005"], "blocks": [{"type": "html", "html": "<p>先挑再放。</p>", "covers": [1]}]}
    brief = {"task": "overlay", "write": {"fields": ["title", "sources", "blocks"]}}
    assert hm.shape_problems(brief, good) == []
    found = hm.shape_problems(brief, {**good, "blocks": [good["blocks"][0], BAD, {"type": "video"}]})
    assert any(p.startswith("blocks[1].options.0") for p in found) and any(p.startswith("blocks[2]: type 只能是") for p in found)
    assert hm.shape_problems(brief, {**good, "blocks": [{"type": "html", "html": "<script>x</script>"}]})[0].startswith("html:")
    assert hm.shape_problems(brief, {**good, "blocks": [{"type": ["html"]}]})


def test_overlay_drops_extra_fields(tutor):
    Fake.blocks = [{"title": "补一段", "sources": ["SRC-005"], "blocks": [{"type": "html", "html": "<p>先挑再放。</p>"}], "kind": "x"}]
    block = tutor.write({"task": "overlay", "write": {"fields": ["title", "sources", "blocks"]}})
    assert set(block) == {"title", "sources", "blocks"} and len(Fake.seen) == 1


def test_unreachable_tutor():
    with pytest.raises(hm.TutorError, match="连不上"):
        hm.Hermes("http://127.0.0.1:9", wb.REPO).write({"task": "diagnostic"})


def test_start_reports_why_it_failed(tmp_path, monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(hm.TutorError, match="DEEPSEEK_API_KEY"):
        hm.start(sys.executable, tmp_path, port=18199, wait=30)


# ---------- 放映模式：插页、题包、提问带本页文字 ----------
LLM = wb.REPO / "courses/llm-chatgpt"
H = {"X-Workbench": "1"}


@pytest.fixture
def deck(tmp_path, tutor):
    return TestClient(wb.create_app(LLM, tmp_path, tutor=tutor.write, chat=hm.Hermes(tutor.url, LLM).chat), base_url="http://127.0.0.1")


def question(n, **over):
    return {"type": "choice", "item_kind": "followup", "is_transfer": True, "stem": f"第 {n} 个问题？",
            "options": [{"text": "对的", "correct": True}, {"text": "错的", "correct": False}, {"text": "也错", "correct": False}],
            "explanation": "<p>讲清为什么。</p>", **over}


def pack(*questions):
    return {"title": "没看懂就做这几道", "sources": ["SRC-001"], "blocks": [*questions, {"type": "reveal", "summary": "这页要点", "html": "<p>要点</p>"}]}


def prepare(client, kind="explain_pack", page="PG-S01-018"):
    return client.post("/api/deck/prepare", json={"page_id": page, "kind": kind}, headers=H)


def test_pack_question_kind_comes_from_the_rules(deck):
    """没学过的学生要诊断题：模型自己填成巩固题、迁移题不算数。"""
    Fake.blocks = [pack(question(1), question(2), question(3))]
    r = prepare(deck)
    assert r.status_code == 200 and len(Fake.seen) == 1, r.text
    assert {(b["item_kind"], b["is_transfer"]) for b in r.json()["overlay"]["blocks"] if b["type"] == "choice"} == {("diagnostic", False)}


@pytest.mark.parametrize("first,problem", [
    (pack(question(1), question(2)), "3 道"), (pack(question(1), question(1), question(3)), "重复"),
    (pack(question(1), question(2), question(3, options=[{"text": "甲", "correct": True}, {"text": "乙", "correct": True}, {"text": "丙", "correct": False}])), "恰好一个"),
], ids=["too_few", "same", "two_right"])
def test_wrong_pack_is_sent_back_once(deck, first, problem):
    Fake.blocks = [first, pack(question(1), question(2), question(3))]
    assert prepare(deck).json()["outcome"] == "saved"
    assert len(Fake.seen) == 2 and any(problem in p for p in Fake.seen[1][1]["retry"]["problems"])


def test_transfer_must_be_declared_by_the_tutor(tutor):
    """迁移题做对会升到“可迁移”：模型没说是迁移题，不能替它打勾。"""
    brief = {"task": "overlay", "write": {"deck": {"kind": "explain_pack", "tier": "transfer"}, "must_cover": [], "item_kind": "followup", "is_transfer": True}}
    Fake.blocks = [pack(question(1, is_transfer=False)), pack(question(1))]
    assert tutor.write(brief)["blocks"][0]["is_transfer"] is True and len(Fake.seen) == 2


def test_options_are_shuffled_the_same_way_every_time(tutor):
    brief = {"task": "overlay", "write": {"deck": {"kind": "explain_pack", "tier": "unseen"}, "must_cover": [], "item_kind": "diagnostic", "is_transfer": False}}
    order = []
    for _ in range(2):
        Fake.blocks = [pack(*(question(n) for n in range(30)))]
        order.append([next(i for i, o in enumerate(b["options"]) if o["correct"]) for b in tutor._write(brief)["blocks"][:-1]])
    assert order[0] == order[1] and set(order[0]) == {0, 1, 2}


def test_insert_slide_must_cover_objectives(tutor):
    slide = {"title": "补一页", "sources": ["SRC-001"], "blocks": [{"type": "html", "html": "<p>x</p>"}]}
    brief = {"task": "overlay", "write": {"deck": {"kind": "insert_slide", "tier": "gap"}, "must_cover": [1, 2]}}
    Fake.blocks = [slide, {**slide, "blocks": [{"type": "html", "html": "<p>x</p>", "covers": [1, 2]}]}]
    assert tutor.write(brief)["blocks"][0]["covers"] == [1, 2]
    assert Fake.seen[1][1]["retry"]["problems"] == ["covers 少了目标 1、2"]


def test_asking_on_a_slide_sends_its_text(deck, c):
    deck.post("/api/ask", json={"page_id": "PG-S01-018", "message": "这页没看懂"}, headers=H)
    assert "max_tokens" in Fake.seen[-1][1]["page"]["text"]
    c.post("/api/ask", json={"page_id": PAGE, "message": "这页没看懂"}, headers=H)         # 不是放映课件：没有整页文字
    assert Fake.seen[-1][1]["page"]["text"] == ""


# ---------- 回答时带上画像 ----------
def test_profile_goes_with_the_question(c):
    c.post("/api/me/profile", json={"goal": "build", "explain_pref": ["code"], "prior_self": {"python": 3}}, headers=WRITE)
    for _ in range(3):
        c.post("/api/events", json={"page_id": PAGE, "op": "answer", "activity_id": "ACT-S02-001", "result": "incorrect", "misconception": "MIS-RAG-005-01"}, headers=WRITE)
    c.post("/api/ask", json={"page_id": PAGE, "message": "我叫小明，这题为什么不对？"}, headers=WRITE)
    c.learner.update_strategy(kp_id=KP, kind="example", event="rating", rating="down")
    c.post("/api/ask", json={"page_id": PAGE, "message": "再讲讲"}, headers=WRITE)
    body = Fake.seen[-1][1]
    s = body["student"]
    assert (s["state"], s["goal"], s["explain_pref"], s["prior_self"]) == ("gap", "build", ["code"], {"Python 编程": 3})
    assert s["misconceptions"] == ["认为上下文塞得越长越好"] and s["not_helped"] == ["example"] and s["helped"] == []
    assert s["asked"] == [{"question": "问上下文怎么组装", "answer": "讲了首尾放关键片段"}]
    assert "小明" not in json.dumps(body, ensure_ascii=False)                     # 以前的原话只在本机，不再发出去
    assert "student" not in body["context"] and "goal" not in body["context"]      # 画像不进上下文包（context.schema.json）


def test_new_student_is_not_assumed_to_have_gaps(c):
    c.post("/api/ask", json={"page_id": PAGE, "message": "为什么？"}, headers=WRITE)
    s = Fake.seen[-1][1]["student"]
    assert s["state"] == "unseen" and s["misconceptions"] == s["weak_prerequisites"] == s["asked"] == []
