"""放映模式（docs/deck-mode.md）：认出 deck、按画像预生成题包和插页、做题进画像、送出的 deck 带插页。"""
import pathlib
import re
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
                    "dwell_s": 40, "pack_answers": 1, "pack_correct": 1, "asks": 0, "inserted_views": 0}
    assert [s["kp_id"] for s in report["kp_stats"]] == ["KP-LLM-002"]
    assert any("这页不懂" in line for line in rp.preview(report, course)["lines"])


def broken(change):
    """替身学伴写好后再改一下：看写入前检查拦不拦。"""
    def tutor(brief):
        out = si.write(brief)
        change([b for b in out["blocks"] if b["type"] == "choice"], out)
        for b in out["blocks"]:
            if b["type"] == "choice":
                b["item_hash"] = co.item_hash(b)
        return out
    return tutor


@pytest.mark.parametrize("change,problem", [
    (lambda qs, out: [q.update(is_transfer=True) for q in qs], "is_transfer"),           # 会让没学过的直接进“可迁移”
    (lambda qs, out: qs[1].update(item_kind="followup"), "item_kind"),
    (lambda qs, out: out["blocks"].remove(qs[0]), "3 道"),
    (lambda qs, out: qs[1].update(stem=qs[0]["stem"], options=qs[0]["options"]), "重复"),
], ids=["transfer", "item_kind", "too_few", "same_question"])
def test_pack_must_match_the_tier(tmp_path, change, problem):
    c = TestClient(wb.create_app(COURSE, tmp_path, tutor=broken(change)), base_url="http://127.0.0.1")
    r = prepare(c, "PG-S01-013", "explain_pack")
    assert r.status_code == 422 and any(p.startswith("deck:") and problem in p for p in r.json()["problems"])


def test_pack_need_not_cover_every_objective(tmp_path):
    """一个知识点讲十几页，一页的题包只围绕这一页。"""
    strip = broken(lambda qs, out: [b.pop("covers", None) for b in out["blocks"]])
    c = TestClient(wb.create_app(COURSE, tmp_path, tutor=strip), base_url="http://127.0.0.1")
    assert prepare(c, "PG-S01-013", "explain_pack").json()["outcome"] == "saved"


def test_insert_slide_views_are_recorded_apart_from_the_page(client):
    ov = prepare(client, "PG-S01-013", "explain_pack").json()["overlay"]
    for b in (b for b in ov["blocks"] if b["type"] == "choice"):
        wrong = next(i for i, o in enumerate(b["options"]) if not o["correct"])
        client.post("/api/events", json={"page_id": "PG-S01-013", "op": "answer", "overlay_id": ov["id"],
                                         "item_hash": b["item_hash"], "option": wrong}, headers=H)
    ins = prepare(client, "PG-S01-022", "insert_slide").json()["overlay"]                # KP-LLM-003 第一页后面，补先修 KP-LLM-002
    see = lambda op, **more: client.post("/api/events", json={"page_id": "PG-S01-022", "op": op, **more}, headers=H)   # noqa: E731
    assert see("page_enter", overlay_id=ins["id"]).status_code == 200
    assert see("page_leave", overlay_id=ins["id"], duration_s=20).status_code == 200
    learner = client.app.state.events.open()
    rows = learner._rows("SELECT op, kp_id, overlay_id, duration_s FROM events WHERE page_id = 'PG-S01-022' ORDER BY rowid")
    assert rows == [{"op": "page_enter", "kp_id": "KP-LLM-002", "overlay_id": ins["id"], "duration_s": None},
                    {"op": "page_leave", "kp_id": "KP-LLM-002", "overlay_id": ins["id"], "duration_s": 20}]
    version = client.app.state.store.course().version
    page = next(p for p in learner.reading_stats("LLM", version, "S01", deck=True) if p["page_id"] == "PG-S01-022")
    assert (page["visits"], page["dwell_s"], page["inserted_views"]) == (0, 0, 1)        # 只看了插页，不算看过第 22 页
    assert "PG-S01-022" not in {p["page_id"] for p in learner.reading_stats("LLM", version, "S01")}    # 纯阅读口径不变
    assert learner.report_numbers("LLM", version, "S01", [], 600)["pages_entered"] == []
    for bad in ({"op": "page_enter", "overlay_id": "OV-002-99"}, {"op": "overlay_reveal", "overlay_id": ins["id"]},
                {"op": "page_enter", "overlay_id": ins["id"], "option": 0}):
        assert client.post("/api/events", json={"page_id": "PG-S01-022", **bad}, headers=H).status_code == 422


# ---------- 目录和显示 ----------
def test_index_lists_chapters_not_slides(client):
    """132 页不能列 132 行：连着讲同一个知识点的页是一章，点开从这一章第一页放。"""
    assert prepare(client, "PG-S01-014", "explain_pack").status_code == 200
    text = client.get("/").text
    assert text.count("<li class='ch ") == 14 and "href='/deck#PG-S01-013'" in text and "第 13—21 页" in text
    assert text.count("<b>从续写到对话") == 1 and text.count("1 份补充") == 1             # 第 14 页的补充算在这一章里


def test_chapters_follow_the_slides():
    class D:
        slides = {"a": 1, "b": 2, "c": 3, "d": 4}
    pages = [{"id": i, "kp": k} for i, k in (("d", "K1"), ("b", "K1"), ("c", "K2"), ("a", "K1"))]
    assert [[p["id"] for p in g] for g in wb.home.deck_chapters(D, pages)] == [["a", "b"], ["c"], ["d"]]


def test_slide_is_not_squeezed_before_scaling(client):
    """放映框比 1280 窄时，幻灯片要整体缩小，不能先被挤窄（两边会被切掉）。"""
    frame = client.get("/deck/frame").text
    assert "#stage{flex:none}" in frame and frame.index("#stage{flex:none}") > frame.index("#stage{width:1280px")


def test_deck_state_marks_pages_already_read(client):
    """进度条按“看过没有”上色：以前看过的页，下次打开放映页还算看过。"""
    assert not any(p["read"] for p in client.get("/api/deck").json()["pages"])
    client.post("/api/events", json={"page_id": "PG-S01-009", "op": "page_enter"}, headers=H)
    assert [p["page_id"] for p in client.get("/api/deck").json()["pages"] if p["read"]] == ["PG-S01-009"]


def test_deck_page_has_every_element_the_script_uses(client):
    """改版面时容易漏：deck.js 按 id 取的元素，deck.html 里都要有。"""
    html, js = client.get("/deck").text, client.get("/wb/deck.js").text
    wanted = set(re.findall(r'\$\("([\w-]+)"\)', js))
    assert {"rail", "ask", "quick", "side"} <= wanted
    assert sorted(i for i in wanted if f'id="{i}"' not in html) == []


def test_answer_format_is_loaded_before_the_panels(client):
    """放映页和网页版的问学伴都用 answer.js 排版，要先于面板脚本载入。"""
    assert client.get("/wb/answer.js").status_code == 200
    for url, panel in (("/deck", "/wb/deck.js"), ("/materials/S01/pg-017.html", "/wb/tutor.js")):
        text = client.get(url).text
        assert 0 < text.index("/wb/answer.js") < text.index(panel)


def test_chapters_that_need_no_insert_are_not_counted_as_degraded(client):
    """打开放映页会逐章问要不要插页：不用插的不算“降级为提示”；学伴真写坏了才算，这个数要上报。"""
    state = client.app.state
    tally = lambda: state.store.tally.get(state.store.course(), "S01")   # noqa: E731
    firsts = client.get("/api/deck").json()["first_pages"].values()
    assert {prepare(client, p, "insert_slide").status_code for p in firsts} == {422}
    assert tally() == {"generated": 0, "degraded_to_hint": 0}


def test_broken_pack_is_still_counted_as_degraded(tmp_path):
    app = wb.create_app(COURSE, tmp_path, tutor=broken(lambda qs, out: qs[1].update(item_kind="followup")), chat=si.chat)
    c = TestClient(app, base_url="http://127.0.0.1")
    assert prepare(c, "PG-S01-013", "explain_pack").status_code == 422
    assert app.state.store.tally.get(app.state.store.course(), "S01") == {"generated": 0, "degraded_to_hint": 1}


# ---------- 老师改了这一页的字：旧补充不再展示，重新生成 ----------
def test_pack_is_regenerated_after_the_slide_text_changes(tmp_path, monkeypatch):
    import shutil
    course = tmp_path / "course"
    shutil.copytree(COURSE, course, ignore=shutil.ignore_patterns("_overlay", "__pycache__"))
    monkeypatch.setattr(si, "DELAY", 0)
    c = TestClient(wb.create_app(course, tmp_path / "data", tutor=si.write, chat=si.chat), base_url="http://127.0.0.1")
    old = prepare(c, "PG-S01-005", "explain_pack").json()["overlay"]
    assert old["page_hash"] == dk.find(co.Course(course)).page_hash("PG-S01-005")
    assert prepare(c, "PG-S01-005", "explain_pack").json()["outcome"] == "reused"
    deck = course / "materials/chatgpt/deck.html"
    text = deck.read_text(encoding="utf8")
    assert text.count("8 个里只有 2 个是模型自带的") == 1
    deck.write_text(text.replace("8 个里只有 2 个是模型自带的", "8 个里只有 2 个是模型本身就会的"), encoding="utf8")
    overlays = c.get("/api/pages/PG-S01-005/overlays").json()
    assert overlays["overlays"] == [] and "这一页的内容改了" in overlays["skipped"][0]["reasons"][0]
    new = prepare(c, "PG-S01-005", "explain_pack").json()
    assert new["outcome"] == "saved" and new["overlay"]["page_hash"] != old["page_hash"]
    assert [o["id"] for o in c.get("/api/pages/PG-S01-005/overlays").json()["overlays"]] == [new["overlay"]["id"]]
    assert c.get("/api/pages/PG-S01-005/overlays").json()["skipped"] == []           # 旧的那份删掉了
    assert prepare(c, "PG-S01-006", "explain_pack").json()["overlay"]["page_hash"] == dk.find(co.Course(course)).page_hash("PG-S01-006")
