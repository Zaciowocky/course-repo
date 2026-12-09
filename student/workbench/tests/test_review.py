"""错题回顾与变式题：到期的错题请学伴出变式题，检查后给学生做，后端判对错并换盒。"""
import json
import pathlib
import sys
from datetime import timedelta, timezone

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402

WRITE = {"X-Workbench": "1"}
COURSE = wb.co.Course(wb.REPO)
KP, CODE = "KP-RAG-005", "MIS-RAG-005-01"
NOW, DAY = "2026-12-09T04:00:00.000Z", timedelta(days=1)
STEM = "检索到了 5 段材料，上下文预算只够放 2 段。最合理的做法是？"


def variant(brief, n=0, **over):
    """学伴的替身：出一道带误区选项的复习选择题；n 换题，over 改字段（改完不重算 item_hash 时用 keep_hash）。"""
    code = brief["write"]["misconception_option"]
    block = {"type": "choice", "item_kind": "review", "is_transfer": False, "stem": f"预算只够放 3 段、检索到 8 段时怎么选？（{n}）",
             "options": [{"text": "按相关性挑 3 段放在开头", "correct": True, "feedback": "对"},
                         {"text": "8 段全塞进去", "correct": False, "misconception": code or "other", "feedback": "越长越好是误区"}],
             "explanation": "<p>预算有限时按<strong>相关性</strong>挑。</p>"}
    keep = over.pop("keep_hash", False)
    block.update(over)
    block["item_hash"] = block.get("item_hash") if keep else wb.co.item_hash(block)
    return block


@pytest.fixture
def client(tmp_path):
    briefs = []

    def tutor(brief):
        briefs.append(brief)
        return c.write(brief)

    app = wb.create_app(data_dir=tmp_path, tutor=tutor)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.briefs, c.write, c.learner = briefs, variant, app.state.events.open()
    c.learner.tz = timezone(timedelta(hours=8))
    clock(c, NOW)
    c.mistake = wrong(c)
    yield c
    c.learner.close()


def clock(client, now):
    client.learner.now = lambda: now


def wrong(client, ts="2026-12-07T04:00:00.000Z", **over):
    """两天前课件题做错，进了错题本（今天到期）。"""
    e = client.learner.record_event({"course_id": COURSE.id, "version": COURSE.version, "session_id": "S02", "kp_id": KP, "page_id": "PG-S02-001",
                                     "activity_id": "ACT-S02-001", "op": "answer", "item_kind": "check", "result": "incorrect", "misconception": CODE,
                                     "ts": ts})
    return client.learner.add_mistake(kp_id=KP, item={"activity_id": "ACT-S02-001"}, stem_snapshot=f"三、即学即测（ACT-S02-001） 题目：{STEM} 答案：C。",
                                      student_answer="全塞进去", answer_ref="ACT-S02-001", judged_by="auto", misconception=CODE,
                                      source_event_id=e["event_id"], **over)["mistake_id"]


def prepare(client, mid=None):
    return client.post(f"/api/reviews/{mid or client.mistake}/variant", headers=WRITE)


def answer(client, q, option_text, mid=None):
    i = next(o["i"] for o in q["options"] if o["text"] == option_text)
    return client.post(f"/api/reviews/{mid or client.mistake}/answer", json={"item_hash": q["item_hash"], "option": i}, headers=WRITE)


def test_due_list_then_variant_without_answers(client):
    due = client.get("/api/reviews").json()
    assert (due["done_today"], due["remaining_today"]) == (0, 5)
    item, = due["items"]
    assert item == {**item, "mistake_id": client.mistake, "kp_id": KP, "box": 1, "ready": False}
    assert item["misconception"]["code"] == CODE and item["misconception"]["name"] and "stem_snapshot" not in item
    r = prepare(client)
    assert r.status_code == 200
    q = r.json()
    assert q["stem"].startswith("预算只够放 3 段") and sorted(o["i"] for o in q["options"]) == [0, 1]
    assert "correct" not in json.dumps(q) and "misconception" not in json.dumps(q)            # 页面拿不到答案
    brief, = client.briefs
    assert brief["task"] == "variant" and brief["write"]["misconception_option"] == CODE and STEM in brief["mistake"]["stem_snapshot"]
    assert "全塞进去" not in json.dumps(brief, ensure_ascii=False)                              # 学生答案不给学伴
    assert prepare(client).json() == q and len(client.briefs) == 1                              # 当天再要不重出
    assert client.get("/api/reviews").json()["items"][0]["ready"]


@pytest.mark.parametrize("pick,result,box", [("按相关性挑 3 段放在开头", "correct", 2), ("8 段全塞进去", "incorrect", 1)])
def test_answer_judged_by_backend_then_box_moves(client, pick, result, box):
    q = prepare(client).json()
    r = answer(client, q, pick)
    assert r.status_code == 200
    out = r.json()
    assert (out["result"], out["mistake"]["box"], out["mistake"]["status"]) == (result, box, "active")
    assert out["correct_option"] == 0 and out["explanation"] == "预算有限时按相关性挑。"
    e = dict(client.learner.con.execute("SELECT kp_id, session_id, item_kind, item_hash, result, misconception FROM events ORDER BY rowid DESC").fetchone())
    assert e == {"kp_id": KP, "session_id": "S02", "item_kind": "review", "item_hash": q["item_hash"], "result": result,
                 "misconception": None if result == "correct" else CODE}
    due = client.get("/api/reviews").json()
    assert (due["items"], due["done_today"]) == ([], 1)                                         # 做完今天就不再推
    assert answer(client, q, pick).status_code in (404, 409)


def test_next_time_new_variant_not_repeated(client):
    q = prepare(client).json()
    answer(client, q, "8 段全塞进去")                                                             # 错了：明天回来
    clock(client, "2026-12-10T04:00:00.000Z")
    r = prepare(client)
    assert r.status_code == 422 and r.json()["problems"] == ["variant: 和原题或以前出过的变式题重复"]
    assert client.briefs[-1]["write"]["avoid_item_hashes"] == [q["item_hash"]]
    client.write = lambda b: variant(b, n=1)
    assert prepare(client).json()["item_hash"] != q["item_hash"]


@pytest.mark.parametrize("over,rule", [
    ({"item_kind": "followup"}, "choice"),
    ({"item_hash": "0" * 16, "keep_hash": True}, "choice"),
    ({"options": [{"text": "甲", "correct": True}, {"text": "乙", "correct": True}]}, "choice"),
    ({"stem": STEM}, "variant"),                                                                  # 照抄原题
    ({"options": [{"text": "甲", "correct": True}, {"text": "乙", "correct": False, "misconception": "other"}]}, "misconception"),   # 没对着原来的误区
    ({"options": [{"text": "甲", "correct": True}, {"text": "乙", "correct": False, "misconception": "MIS-RAG-001-01"}]}, "misconception"),
    ({"explanation": "<p onclick=x>看</p>"}, "html"),
    ({"stem": ""}, "schema"),
])
def test_bad_variants_not_given(client, over, rule):
    client.write = lambda b: variant(b, **over)
    r = prepare(client)
    assert r.status_code == 422 and r.json()["degrade_to_hint"] and any(p.startswith(rule) for p in r.json()["problems"])
    assert not client.get("/api/reviews").json()["items"][0]["ready"]


def test_tutor_failure_and_missing(client, tmp_path):
    client.write = lambda b: 1 / 0
    assert prepare(client).json()["problems"][0].startswith("tutor")
    app = wb.create_app(data_dir=tmp_path)                                                       # 同一个库，没接学伴
    no_tutor = TestClient(app, base_url="http://127.0.0.1:18090")
    app.state.events.open().now = client.learner.now
    assert no_tutor.post(f"/api/reviews/{client.mistake}/variant", headers=WRITE).status_code == 503
    app.state.events.learner.close()


def test_bad_requests(client):
    assert prepare(client, mid=99).status_code == 404                                            # 没有这道错题
    q = prepare(client).json()
    url = f"/api/reviews/{client.mistake}/answer"
    for body, status in [({"item_hash": "0" * 16, "option": 0}, 404), ({"item_hash": q["item_hash"], "option": 5}, 422),
                         ({"item_hash": q["item_hash"], "option": True}, 422), ({"item_hash": q["item_hash"]}, 422),
                         ({"item_hash": q["item_hash"], "option": 0, "result": "correct"}, 422)]:
        assert client.post(url, json=body, headers=WRITE).status_code == status
    assert client.post(url, json={"item_hash": q["item_hash"], "option": 0}).status_code == 403                    # 写操作要带头


def test_not_due_yet(client):
    clock(client, "2026-12-07T06:00:00.000Z")                                                    # 出错当天还没到期
    assert client.get("/api/reviews").json()["items"] == [] and prepare(client).status_code == 404


def test_review_page_served(client):
    page = client.get("/review")
    assert page.status_code == 200 and '<script src="/wb/review.js">' in page.text
    assert client.get("/wb/review.js").status_code == 200 and 'href="/review"' in client.get("/").text


def test_explanation_as_plain_text():
    assert wb.rv._plain("<p>甲<strong>乙</strong> &lt;b&gt;</p><p>丙</p><ul><li>丁</li><li>戊</li></ul>") == "甲乙 <b> 丙 丁 戊"
