"""放映模式（docs/deck-mode.md）：认出 deck、按画像预生成题包和插页、做题进画像、送出的 deck 带插页。"""
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path[:0] = [str(REPO / "overlay"), str(REPO / "student"), str(HERE.parent)]
import check_overlay as co  # noqa: E402
import deck as dk  # noqa: E402
import standin as si  # noqa: E402
import workbench as wb  # noqa: E402

COURSE = REPO / "courses/llm-chatgpt"
H = {"X-Workbench": "1"}
pytestmark = pytest.mark.skipif(not (COURSE / "materials/chatgpt/deck.html").exists(), reason="没有 LLM 放映课件")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(si, "DELAY", 0)
    app = wb.create_app(COURSE, tmp_path, tutor=si.write, chat=si.chat)
    return TestClient(app, base_url="http://127.0.0.1")


def test_find_deck_from_wrapper_pages():
    d = dk.find(co.Course(COURSE))
    assert d.file == "materials/chatgpt/deck.html"
    assert len(d.slides) == len(d.texts) == 132
    assert d.slides["PG-S01-005"] == 5 and "模型" in d.text("PG-S01-005")
    assert d.first_pages()["KP-LLM-002"] == "PG-S01-013"


def test_frame_marks_pages_before_player_starts():
    d = dk.find(co.Course(COURSE))
    out = dk.frame(d, [])
    assert out.index("工作台：标页") < out.index("function show(") and "wb-slide" in out


def prepare(client, page, kind):
    return client.post("/api/deck/prepare", json={"page_id": page, "kind": kind}, headers=H)


def test_unseen_gets_diagnostic_pack_but_no_insert(client):
    r = prepare(client, "PG-S01-013", "explain_pack")
    ov = r.json()["overlay"]
    assert r.status_code == 200 and ov["kind"] == "explain_pack" and ov["trigger"]["state"] == "unseen"
    choices = [b for b in ov["blocks"] if b["type"] == "choice"]
    assert len(choices) == 3 and {b["item_kind"] for b in choices} == {"diagnostic"}
    assert prepare(client, "PG-S01-013", "explain_pack").json()["outcome"] == "reused"
    assert prepare(client, "PG-S01-013", "insert_slide").status_code == 422      # 未学且先修没缺口：不插页
    assert prepare(client, "PG-S01-014", "insert_slide").status_code == 422      # 不是知识点第一页


def test_wrong_answers_make_gap_then_insert_and_new_pack(client):
    ov = prepare(client, "PG-S01-013", "explain_pack").json()["overlay"]
    for b in (b for b in ov["blocks"] if b["type"] == "choice"):
        wrong = next(i for i, o in enumerate(b["options"]) if not o["correct"])
        r = client.post("/api/events", json={"page_id": "PG-S01-013", "op": "answer", "overlay_id": ov["id"],
                                             "item_hash": b["item_hash"], "option": wrong}, headers=H)
        assert r.status_code == 200
    page = next(p for p in client.get("/api/deck").json()["pages"] if p["page_id"] == "PG-S01-013")
    assert page["tier"] == "gap"
    r = prepare(client, "PG-S01-013", "insert_slide")
    assert r.status_code == 200 and r.json()["overlay"]["kind"] == "insert_slide"
    assert "学伴补充 · 为你加的一页" in client.get("/deck/frame").text
    assert prepare(client, "PG-S01-001", "explain_pack").status_code == 200
    # KP-LLM-003 的第一页：先修 KP-LLM-002 有缺口，但它已经在 013 后面插过，不再插
    assert prepare(client, "PG-S01-022", "insert_slide").status_code == 422
    new = prepare(client, "PG-S01-013", "explain_pack").json()
    assert new["outcome"] == "saved" and new["overlay"]["trigger"]["state"] == "gap"
    shown = client.get("/api/pages/PG-S01-013/overlays").json()["overlays"]
    assert [o["kind"] for o in shown].count("explain_pack") == 1                 # 旧档位的题包换掉了


def test_deck_page_and_index_link(client):
    assert client.get("/deck").status_code == 200
    assert "/deck" in client.get("/").text
    state = client.get("/api/deck").json()
    assert len(state["pages"]) == 132 and state["tutor"] and state["standin"]
    assert client.post("/api/events", json={"page_id": "PG-S01-001", "op": "overlay_reveal"}, headers=H).status_code == 200


def test_report_has_deck_page_stats(client):
    ov = prepare(client, "PG-S01-013", "explain_pack").json()["overlay"]
    client.post("/api/events", json={"page_id": "PG-S01-013", "op": "page_enter"}, headers=H)
    client.post("/api/events", json={"page_id": "PG-S01-013", "op": "overlay_reveal"}, headers=H)
    b = next(b for b in ov["blocks"] if b["type"] == "choice")
    right = next(i for i, o in enumerate(b["options"]) if o["correct"])
    client.post("/api/events", json={"page_id": "PG-S01-013", "op": "answer", "overlay_id": ov["id"],
                                     "item_hash": b["item_hash"], "option": right}, headers=H)
    client.post("/api/events", json={"page_id": "PG-S01-013", "op": "page_leave", "duration_s": 40}, headers=H)
    import report as rp
    state = client.app.state
    course = state.store.course()
    report = rp.build(state.events.open(), course, COURSE, "S01", "standard", {"generated": 1, "degraded_to_hint": 0})
    page = next(p for p in report["reading"]["pages"] if p["page_id"] == "PG-S01-013")
    assert page == {"page_id": "PG-S01-013", "kp_id": "KP-LLM-002", "visits": 1, "reveals": 1,
                    "dwell_s": 40, "pack_answers": 1, "pack_correct": 1, "asks": 0}
    assert [s["kp_id"] for s in report["kp_stats"]] == ["KP-LLM-002"]
    assert any("这页不懂" in line for line in rp.preview(report, course)["lines"])
