"""补充里的练习与课件即学即测的作答：对错由工作台判，判错的记进错题本。"""
import json
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402

WRITE = {"X-Workbench": "1"}
SAMPLE = json.loads((wb.REPO / "overlay/samples/OV-003-01.json").read_text(encoding="utf8"))   # 挂在 PG-S01-003，讲 KP-RAG-003
CHOICE = next(b for b in SAMPLE["blocks"] if b["type"] == "choice")
RIGHT, WRONG, OTHER = 0, 1, 2                     # 选项：对的、误区 MIS-RAG-003-02、other


@pytest.fixture
def client(tmp_path):
    app = wb.create_app(data_dir=tmp_path)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    assert app.state.store.save(dict(SAMPLE)) == []
    c.learner = app.state.events.open()
    yield c
    c.learner.close()


def post(client, **body):
    return client.post("/api/events", json=body, headers=WRITE)


def pick(client, option, ov=SAMPLE["id"], item=CHOICE["item_hash"]):
    return post(client, page_id=SAMPLE["page_id"], op="answer", overlay_id=ov, item_hash=item, option=option)


def rows(client, sql):
    return [dict(r) for r in client.learner.con.execute(sql)]


def test_wrong_pick_judged_from_overlay_and_kept_as_mistake(client):
    r = pick(client, WRONG)
    assert r.status_code == 200
    out = r.json()["recorded"][0]
    assert out["counted_as_evidence"] and out["mistake"]["created"] and out["mistake"]["box"] == 1
    e, = rows(client, "SELECT kp_id, page_id, op, result, misconception, item_kind, item_hash, is_transfer, activity_id FROM events")
    assert e == {"kp_id": SAMPLE["kp_id"], "page_id": SAMPLE["page_id"], "op": "answer", "result": "incorrect", "misconception": "MIS-RAG-003-02",
                 "item_kind": CHOICE["item_kind"], "item_hash": CHOICE["item_hash"], "is_transfer": 0, "activity_id": None}
    m, = rows(client, "SELECT kp_id, activity_id, item_hash, stem_snapshot, student_answer, answer_ref, judged_by, misconception FROM mistakes")
    assert (m["kp_id"], m["activity_id"], m["item_hash"], m["judged_by"], m["misconception"]) == (
        SAMPLE["kp_id"], None, CHOICE["item_hash"], "auto", "MIS-RAG-003-02")
    assert m["stem_snapshot"].startswith(CHOICE["stem"] + "\nA. ") and all(o["text"] in m["stem_snapshot"] for o in CHOICE["options"])
    assert (m["student_answer"], m["answer_ref"]) == (CHOICE["options"][WRONG]["text"], CHOICE["options"][RIGHT]["text"])
    pick(client, OTHER)                                                       # 再错：同一道题只累加
    assert rows(client, "SELECT wrong_count, misconception FROM mistakes") == [{"wrong_count": 2, "misconception": "other"}]


def test_right_pick_no_mistake(client):
    out = pick(client, RIGHT).json()["recorded"][0]
    assert "mistake" not in out and out["kp_state"]["evidence_count"] == 1
    assert rows(client, "SELECT result, misconception FROM events") == [{"result": "correct", "misconception": None}]
    assert rows(client, "SELECT * FROM mistakes") == []


def test_prerequisite_patch_answer_counts_for_its_own_kp(client):
    patch = {**SAMPLE, "id": "OV-001-02", "kind": "prerequisite_patch", "kp_id": "KP-RAG-001",
             "kp_rev": wb.co.kp_rev(wb.co.Course(wb.REPO).kps["KP-RAG-001"]), "trigger": {**SAMPLE["trigger"], "reason": "gap"}, "targets": [1]}
    patch["trigger"].pop("misconception")
    patch["blocks"] = [{**CHOICE, "covers": [1, 2], "options": [{k: v for k, v in o.items() if k != "misconception"} for o in CHOICE["options"]]}]
    assert client.app.state.store.save(patch) == []
    pick(client, WRONG, ov="OV-001-02")
    assert rows(client, "SELECT kp_id, session_id, misconception FROM events") == [{"kp_id": "KP-RAG-001", "session_id": "S01", "misconception": "other"}]


@pytest.mark.parametrize("body", [
    {"overlay_id": "OV-003-09", "item_hash": CHOICE["item_hash"], "option": 0},          # 没有这份补充
    {"overlay_id": SAMPLE["id"], "item_hash": "0" * 16, "option": 0},                    # 补充里没有这道题
    {"overlay_id": SAMPLE["id"], "item_hash": CHOICE["item_hash"], "option": 3},
    {"overlay_id": SAMPLE["id"], "item_hash": CHOICE["item_hash"], "option": True},
    {"overlay_id": SAMPLE["id"], "item_hash": CHOICE["item_hash"], "option": "0"},
    {"overlay_id": SAMPLE["id"], "item_hash": CHOICE["item_hash"], "option": 1, "result": "correct"},   # 对错页面说了不算
    {"overlay_id": SAMPLE["id"], "item_hash": CHOICE["item_hash"], "option": 1, "misconception": "other"},
    {"overlay_id": SAMPLE["id"], "item_hash": CHOICE["item_hash"], "option": 1, "activity_id": "ACT-S01-003"},
])
def test_bad_practice_answers_rejected(client, body):
    assert post(client, page_id=SAMPLE["page_id"], op="answer", **body).status_code == 422
    assert rows(client, "SELECT * FROM events") == []


def test_overlay_fields_only_on_answers_and_shown_overlays(client):
    assert post(client, page_id=SAMPLE["page_id"], op="page_enter", overlay_id=SAMPLE["id"]).status_code == 422
    assert post(client, page_id="PG-S01-001", op="answer", overlay_id=SAMPLE["id"], item_hash=CHOICE["item_hash"], option=0).status_code == 422
    path = next(client.app.state.store.root.rglob(f"{SAMPLE['id']}.json"))
    path.write_text(json.dumps({**SAMPLE, "status": "disabled"}, ensure_ascii=False), encoding="utf8")     # 停用了就不再收作答
    assert pick(client, RIGHT).status_code == 422


def test_course_quiz_wrong_kept_with_page_text(client):
    body = {"page_id": "PG-S02-001", "op": "answer", "activity_id": "ACT-S02-001"}
    out = post(client, **body, result="incorrect", misconception="MIS-RAG-005-01").json()["recorded"][0]
    assert out["mistake"]["created"]
    m, = rows(client, "SELECT kp_id, activity_id, item_hash, stem_snapshot, answer_ref, misconception, student_answer FROM mistakes")
    assert (m["kp_id"], m["activity_id"], m["item_hash"], m["answer_ref"], m["misconception"], m["student_answer"]) == (
        "KP-RAG-005", "ACT-S02-001", None, "ACT-S02-001", "MIS-RAG-005-01", None)
    assert m["stem_snapshot"].startswith("三、即学即测（ACT-S02-001） 题目：") and len(m["stem_snapshot"]) <= 2000
    assert "mistake" not in post(client, **body, result="correct").json()["recorded"][0]
    post(client, **body, result="incorrect")
    assert rows(client, "SELECT wrong_count, misconception FROM mistakes") == [{"wrong_count": 2, "misconception": "other"}]
