"""补充生成的把关：不同模拟画像下补到相应的缺口、必修目标全覆盖、先查复用、越界和不合格都降级为提示。"""
import logging
import pathlib
import sys
import uuid

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402

WRITE = {"X-Workbench": "1"}
COURSE = wb.co.Course(wb.REPO)
PAGE, KP, PRE = "PG-S01-003", "KP-RAG-003", "KP-RAG-001"      # KP-RAG-003 的先修是 KP-RAG-001


def stand_in(brief, covers=None):
    """学伴的替身：按 brief 拼一份最小的合格内容（标题、覆盖全部目标的讲解、一道带误区选项的选择题）。"""
    w = brief["write"]
    code = (w["misconception"] or {}).get("code", "other")
    choice = {"type": "choice", "item_kind": "followup", "is_transfer": False, "stem": f"关于{w['kp_title']}，哪一项对？",
              "options": [{"text": "说法甲", "correct": True}, {"text": "说法乙", "correct": False, "misconception": code}],
              "explanation": "<p>说法甲对。</p>"}
    choice["item_hash"] = wb.co.item_hash(choice)
    covers = w["must_cover"] or list(w["objectives"]) if covers is None else covers
    return {"title": w["kp_title"][:40], "sources": w["sources"][:1],
            "blocks": [{"type": "html", "html": f"<p>{w['kp_title']}</p>", "covers": covers}, choice]}


@pytest.fixture
def client(tmp_path):
    calls = []

    def tutor(brief):
        calls.append(brief)
        return client.write(brief)

    app = wb.create_app(data_dir=tmp_path, tutor=tutor)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.calls, c.write, c.store, c.learner = calls, stand_in, app.state.store, app.state.events.open()
    client = c
    yield c
    c.learner.close()


def answer(client, kp, result, n=1, **over):
    """模拟学生作答 n 次（诊断题，独立作答）。"""
    for _ in range(n):
        e = {"course_id": COURSE.id, "version": COURSE.version, "session_id": "S01", "kp_id": kp, "op": "answer", "result": result,
             "item_kind": "diagnostic", "item_hash": uuid.uuid4().hex[:16], "hint_level": 0, **over}
        client.learner.record_event(e)


def generate(client, **body):
    return client.post("/api/overlays/generate", json={"page_id": PAGE, **body}, headers=WRITE)


@pytest.mark.parametrize("wrong", [0, 2])             # 没作答；有效证据不到 3 次（待确认）
def test_unseen_or_pending_only_diagnose(client, wrong):
    answer(client, KP, "incorrect", wrong, misconception="MIS-RAG-003-02")
    r = generate(client)
    assert r.status_code == 200 and r.json()["outcome"] == "diagnose"
    assert not client.calls and not list(client.store.root.rglob("*.json"))


def test_gap_with_misconception_gets_worked_example(client):
    answer(client, KP, "incorrect", 2, misconception="MIS-RAG-003-01")
    answer(client, KP, "incorrect", 3, misconception="MIS-RAG-003-02")      # 犯得最多的是 -02
    r = generate(client)
    assert r.status_code == 200 and r.json()["outcome"] == "saved"
    ov = r.json()["overlay"]
    assert (ov["id"], ov["kp_id"], ov["kind"], ov["node_id"]) == ("OV-003-01", KP, "worked_example", COURSE.pages[PAGE]["slots"][-1])
    assert ov["trigger"]["reason"] == "misconception" and ov["trigger"]["misconception"] == "MIS-RAG-003-02"
    assert ov["trigger"]["state"] == "gap" and len(ov["trigger"]["event_ids"]) == 5
    assert ov["targets"] == [1, 2] and set(ov["targets"]) <= {c for b in ov["blocks"] for c in b.get("covers", [])}   # 必修目标全覆盖
    brief = client.calls[0]["write"]
    assert brief["must_cover"] == [1, 2] and brief["misconception"]["code"] == "MIS-RAG-003-02" and set(brief["sources"]) <= COURSE.sources
    assert [o["id"] for o in client.get(f"/api/pages/{PAGE}/overlays").json()["overlays"]] == ["OV-003-01"]


def test_prerequisite_gap_patched_first(client):
    answer(client, PRE, "incorrect", 3, misconception="MIS-RAG-001-01")
    answer(client, KP, "incorrect", 3)
    ov = generate(client).json()["overlay"]
    assert (ov["id"], ov["kp_id"], ov["kind"], ov["node_id"]) == ("OV-001-01", PRE, "prerequisite_patch", COURSE.pages[PAGE]["slots"][0])
    assert ov["trigger"] == {**ov["trigger"], "state": "gap", "misconception": "MIS-RAG-001-01"}   # 档位看页面知识点，误区看先修
    assert ov["targets"] == [1, 2]


@pytest.mark.parametrize("transfer,kind", [(False, "variant_practice"), (True, "transfer_task")])
def test_partial_and_transfer(client, transfer, kind):
    answer(client, KP, "correct", 3)
    answer(client, KP, "correct", is_transfer=transfer)
    ov = generate(client).json()["overlay"]
    assert (ov["kind"], ov["trigger"]["state"], ov["trigger"]["reason"]) == (kind, "transfer" if transfer else "partial", "review")
    assert "misconception" not in ov["trigger"]


def test_reuse_before_writing(client):
    answer(client, KP, "incorrect", 3, misconception="MIS-RAG-003-02")
    first = generate(client).json()["overlay"]
    again = generate(client, reason="ask")                   # 原因不在复用键里
    assert again.json()["outcome"] == "reused" and again.json()["overlay"]["id"] == first["id"] and len(client.calls) == 1


def test_out_of_gate_kind_degraded(client, caplog):
    answer(client, KP, "correct", 3)                           # partial 只能出变式练习
    with caplog.at_level(logging.WARNING, logger="workbench.generate"):
        r = generate(client, kind="extend_reading")
    assert r.status_code == 422 and r.json()["degrade_to_hint"] and "越界" in caplog.text
    assert not client.calls and client.store.degraded == 1


@pytest.mark.parametrize("write,rule", [
    (lambda b: stand_in(b, covers=[1]), "coverage"),                        # 必修目标没覆盖全
    (lambda b: {**stand_in(b), "kp_id": "KP-RAG-008"}, "content"),          # 想改外壳
    (lambda b: {**stand_in(b), "sources": ["SRC-999"]}, "sources"),
    (lambda b: 1 / 0, "tutor"),
])
def test_bad_content_degraded(client, write, rule):
    answer(client, KP, "incorrect", 3)
    client.write = write
    r = generate(client)
    assert r.status_code == 422 and r.json()["problems"][0].startswith(rule)
    assert client.store.degraded == 1 and not list(client.store.root.rglob("*.json"))


def test_state_changed_while_writing(client):
    answer(client, KP, "correct", 3)

    def slow(brief):                                          # 学伴写的时候学生又连错几题，掉回 gap
        answer(client, KP, "incorrect", 3)
        return stand_in(brief)
    client.write = slow
    r = generate(client)
    assert r.status_code == 422 and r.json()["problems"][0].startswith("gate")


def test_node_full_and_next_id(client):
    answer(client, KP, "incorrect", 3, misconception="MIS-RAG-003-01")
    ov = generate(client).json()["overlay"]
    for n in (2, 3):                                           # 同一挂点再放两份别的
        assert client.store.save({**ov, "id": f"OV-003-0{n}", "kind": "worked_example", "trigger": {**ov["trigger"], "reason": "ask"},
                                  "title": f"第 {n} 份"}) == []
    answer(client, KP, "incorrect", 4, misconception="MIS-RAG-003-02")      # 犯得最多的换成 -02，复用不上
    assert generate(client).json()["problems"] == [f"{ov['node_id']} 的补充已经到上限 3 份"]
    other = generate(client, node_id=COURSE.pages[PAGE]["slots"][1]).json()["overlay"]
    assert other["id"] == "OV-003-04"


@pytest.mark.parametrize("body,status", [({"page_id": "PG-S09-001"}, 404), ({"node_id": "NODE-S01-001"}, 422),
                                         ({"reason": "gap"}, 422), ({"extra": 1}, 422)])
def test_bad_requests(client, body, status):
    assert generate(client, **body).status_code == status


def test_no_tutor_yet(tmp_path):
    app = wb.create_app(data_dir=tmp_path)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    learner = app.state.events.open()
    for _ in range(3):
        learner.record_event({"course_id": COURSE.id, "version": COURSE.version, "kp_id": KP, "op": "answer", "result": "incorrect",
                              "item_kind": "diagnostic", "item_hash": uuid.uuid4().hex[:16]})
    assert c.post("/api/overlays/generate", json={"page_id": PAGE}, headers=WRITE).status_code == 503
    learner.close()
