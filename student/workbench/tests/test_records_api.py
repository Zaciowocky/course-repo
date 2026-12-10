"""我的记录：/api/me 看画像与记忆、改初问卷、删记忆、导出；更正（没懂直接采纳，会了做验证题）。"""
import json
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))
import workbench as wb  # noqa: E402
from test_warmup import probe  # noqa: E402

WRITE = {"X-Workbench": "1"}
KP = "KP-RAG-005"                         # PG-S02-001：唯一派发 course:answer 的课件页
PAGE = "PG-S02-001"


def open_app(data, tutor=None):
    app = wb.create_app(data_dir=data, tutor=tutor)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.learner = app.state.events.open()
    return c


@pytest.fixture
def c(tmp_path):
    briefs = []
    client = open_app(tmp_path, lambda brief: briefs.append(brief) or probe(brief, len(briefs)))
    client.briefs = briefs
    yield client
    client.learner.close()


def answer(c, result, code=None, n=1):
    for _ in range(n):
        c.post("/api/events", json={"page_id": PAGE, "op": "answer", "activity_id": "ACT-S02-001", "result": result,
                                    **({"misconception": code} if code else {})}, headers=WRITE)


def kp(c, kp_id=KP):
    return next(k for k in c.get("/api/me").json()["kps"] if k["kp_id"] == kp_id)


def test_view_and_profile(c):
    me = c.get("/api/me").json()
    assert me["profile"]["goal"] is None and len(me["kps"]) == 8 and all(not k["seen"] and k["state_name"] == "未接触" for k in me["kps"])
    assert me["memories"] == {"mistakes": [], "qa": [], "strategies": [], "sessions": []} and "python" in me["domains"]
    out = c.post("/api/me/profile", json={"goal": "build", "explain_pref": ["code"], "prior_self": {"python": 3}}, headers=WRITE).json()
    assert (out["goal"], out["explain_pref"], out["prior_self"]) == ("build", ["code"], {"python": 3})
    assert c.post("/api/me/profile", json={"report_tier": "standard"}, headers=WRITE).status_code == 422
    bad = c.post("/api/me/profile", json={"goal": "fun"}, headers=WRITE)
    assert bad.status_code == 422 and bad.json()["code"] == "LOCAL-422-01"
    assert c.get("/me").status_code == 200 and "我的记录" in c.get("/me").text
    answer(c, "incorrect", "MIS-RAG-005-01")
    k = kp(c)
    assert k["seen"] and k["misconceptions"] == [{"code": "MIS-RAG-005-01", "name": k["misconceptions"][0]["name"], "count": 1}]
    assert k["misconceptions"][0]["name"] != "其他错法" and len(c.get("/api/me").json()["memories"]["mistakes"]) == 1


def test_lower_is_accepted_at_once(c):
    answer(c, "correct", n=3)
    assert kp(c)["state"] == "partial"
    out = c.post("/api/me/corrections", json={"kp_id": KP, "direction": "lower", "reason": "其实是蒙的"}, headers=WRITE).json()
    assert out["status"] == "accepted" and out["question"] is None and out["kp_state"]["p_mastery"] <= 0.5
    assert kp(c)["state"] == "gap" and c.briefs == []


@pytest.mark.parametrize("right", [True, False])
def test_higher_needs_a_probe(c, right):
    answer(c, "incorrect", "MIS-RAG-005-01", n=3)
    out = c.post("/api/me/corrections", json={"kp_id": KP, "direction": "higher"}, headers=WRITE).json()
    q = out["question"]
    assert out["status"] == "pending" and q and kp(c)["pending_reason"] == "correction" and kp(c)["question"] == q
    brief = c.briefs[0]
    assert (brief["task"], brief["context"]["trigger"], brief["write"]["prefer_transfer"]) == ("diagnostic", "ask", True)
    assert c.post("/api/me/corrections", json={"kp_id": KP, "direction": "higher"}, headers=WRITE).json()["question"] == q   # 不重出
    pick = next(o["i"] for o in q["options"] if o["text"].endswith("对的说法" if right else "误区说法"))
    done = c.post(f"/api/me/corrections/{KP}/answer", json={"item_hash": q["item_hash"], "option": pick}, headers=WRITE).json()
    assert (done["result"], done["status"]) == (("correct", "accepted") if right else ("incorrect", "rejected"))
    assert kp(c)["correction"] is None and kp(c)["question"] is None and len(c.briefs) == 1
    assert len(c.get("/api/me").json()["memories"]["mistakes"]) == (1 if right else 2)        # 验证题做错也进错题本
    again = c.post(f"/api/me/corrections/{KP}/answer", json={"item_hash": q["item_hash"], "option": pick}, headers=WRITE)
    assert again.status_code == 404


def test_probe_retried_when_tutor_fails(tmp_path):
    calls = []

    def flaky(brief):
        calls.append(brief)
        if len(calls) == 1:
            raise TimeoutError
        return probe(brief, len(calls))
    c = open_app(tmp_path, flaky)
    answer(c, "incorrect", n=3)
    out = c.post("/api/me/corrections", json={"kp_id": KP, "direction": "higher"}, headers=WRITE).json()
    assert out["question"] is None and "TimeoutError" in out["problems"][0] and kp(c)["correction"]["direction"] == "higher"
    assert c.post(f"/api/me/corrections/{KP}/probe", headers=WRITE).json()["question"] is not None
    assert c.post("/api/me/corrections/KP-RAG-001/probe", headers=WRITE).status_code == 404     # 没在等验证
    c.learner.close()


def test_without_tutor(tmp_path):
    c = open_app(tmp_path)
    answer(c, "correct", n=3)
    out = c.post("/api/me/corrections", json={"kp_id": KP, "direction": "higher"}, headers=WRITE)
    assert out.status_code == 503 and "学伴还没接入" in out.json()["detail"]
    assert kp(c)["correction"] is None and not kp(c)["pending"]                                 # 出不了验证题就不开
    assert c.post("/api/me/corrections", json={"kp_id": KP, "direction": "lower"}, headers=WRITE).json()["status"] == "accepted"
    unseen = c.post("/api/me/corrections", json={"kp_id": "KP-RAG-001", "direction": "lower"}, headers=WRITE)
    assert unseen.status_code == 422 and unseen.json()["code"] == "LOCAL-404-01"                 # 还没学过，没有可更正的
    assert c.post("/api/me/corrections", json={"kp_id": "KP-RAG-999", "direction": "lower"}, headers=WRITE).status_code == 404
    assert c.post("/api/me/corrections", json={"kp_id": KP, "direction": "up"}, headers=WRITE).status_code == 422
    c.learner.close()


def test_forget_and_export(c):
    answer(c, "incorrect", "MIS-RAG-005-01")
    c.learner.add_qa(kp_id=KP, question_summary="问上下文怎么拼")
    mistake = c.get("/api/me").json()["memories"]["mistakes"][0]["id"]
    assert c.post("/api/me/forget", json={"kind": "mistakes", "key": mistake}, headers=WRITE).json() == {"removed": 1}
    assert c.post("/api/me/forget", json={"kind": "qa"}, headers=WRITE).json() == {"removed": 1}
    assert c.post("/api/me/forget", json={"kind": "events"}, headers=WRITE).status_code == 422
    assert c.post("/api/me/forget", json={"key": 1}, headers=WRITE).status_code == 422
    r = c.get("/api/me/export")
    assert r.status_code == 200 and r.headers["content-disposition"].startswith('attachment; filename="learning-data-')
    assert len(r.json()["tables"]["events"]) == 1 and r.json()["tables"]["mistakes"] == []
    assert json.loads((c.learner.snapshot_path).read_text(encoding="utf8"))["version"] == "profile.v0.1"
