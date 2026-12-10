"""替身学伴（--standin）：出的题、写的补充都要过工作台的检查，问答能流式回答并写记忆。"""
import json
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402
import standin as si  # noqa: E402

WRITE = {"X-Workbench": "1"}
PAGE = "PG-S02-001"


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(si, "DELAY", 0)
    app = wb.create_app(data_dir=tmp_path, tutor=si.write, chat=si.chat)
    client = TestClient(app, base_url="http://127.0.0.1:18090")
    client.learner = app.state.events.open()
    yield client
    client.learner.close()


def post(c, url, body=None):
    return c.post(url, json=body or {}, headers=WRITE)


def answer(c, result, code=None, n=1):
    for _ in range(n):
        post(c, "/api/events", {"page_id": PAGE, "op": "answer", "activity_id": "ACT-S02-001", "result": result,
                                **({"misconception": code} if code else {})})


def test_warmup_and_correction_questions(c):
    w = post(c, "/api/warmup/S02/start").json()
    assert w["status"] == "asking" and "替身出题" in w["questions"][0]["stem"]
    while w["status"] == "asking":
        q = w["questions"][0]
        w = post(c, "/api/warmup/S02/answer", {"item_hash": q["item_hash"], "option": q["options"][0]["i"]}).json()["warmup"]
    assert w["status"] in ("done", "remedial")
    answer(c, "incorrect", n=3)
    out = post(c, "/api/me/corrections", {"kp_id": "KP-RAG-005", "direction": "higher"}).json()
    assert out["question"] and "替身出题" in out["question"]["stem"]


def test_overlay_and_review_variant(c):
    answer(c, "incorrect", "MIS-RAG-005-01", n=3)
    post(c, "/api/events", {"page_id": PAGE, "op": "page_enter"})
    ov = post(c, "/api/overlays/generate", {"page_id": PAGE}).json()
    assert ov["outcome"] == "saved" and "替身写的" in ov["overlay"]["blocks"][0]["html"]
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1, hours=1)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    c.learner.now = lambda: tomorrow
    due = c.get("/api/reviews").json()["items"]
    v = post(c, f"/api/reviews/{due[0]['mistake_id']}/variant")
    assert v.status_code == 200 and "替身出题" in v.json()["stem"]


def test_ask_and_hints(c):
    answer(c, "incorrect", "MIS-RAG-005-01")
    r = post(c, "/api/ask", {"page_id": PAGE, "message": "上下文是不是越长越好？"})
    chunks = [json.loads(part.split("data: ", 1)[1]) for part in r.text.strip().split("\n\n")]
    text = "".join(ch.get("text", "") for ch in chunks)
    assert "替身学伴" in text and chunks[-1]["misconception"]["code"] == "MIS-RAG-005-01" and chunks[-1]["strategy"] == "example"
    mem = c.learner.memories()
    assert mem["qa"][0]["question_raw"] == "上下文是不是越长越好？" and mem["strategies"][0]["kind"] == "example"
    hint = post(c, "/api/ask", {"page_id": PAGE, "hint": True}).text
    assert "第 1 级提示（定位）" in "".join(json.loads(p.split("data: ", 1)[1]).get("text", "") for p in hint.strip().split("\n\n"))
    assert len(c.learner.memories()["qa"]) == 1                                  # 提示不写问答记忆
    assert c.get(f"/api/ask/{PAGE}").json()["standin"] is True


def test_guess():
    names = {"MIS-1": "认为上下文塞得越长越好", "MIS-2": "以为位置无所谓"}
    assert si.guess("上下文越长越好吗", {"recent_answers": []}, names) == "MIS-1"
    assert si.guess("怎么拼接", {"recent_answers": []}, names) is None
    assert si.guess("", {"recent_answers": [{"misconception": "MIS-2"}]}, names) == "MIS-2"
