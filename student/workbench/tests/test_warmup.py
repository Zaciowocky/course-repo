"""warm-up 课前诊断分流：按画像定摸哪些先修，学伴出诊断题，后端判分，按证据分流（几种模拟画像各走一遍）。"""
import json
import pathlib
import sys
from datetime import timedelta, timezone

import jsonschema
import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402

WRITE = {"X-Workbench": "1"}
COURSE = wb.co.Course(wb.REPO)
CONTEXT = json.loads((wb.REPO / "contracts/context.schema.json").read_text(encoding="utf8"))
NOW = "2026-12-09T04:00:00.000Z"
TITLE = {k: kp["title"] for k, kp in COURSE.kps.items()}


def probe(brief, n=0, **over):
    """学伴的替身：给 brief 里的知识点出一道诊断题，错误选项对着要求的误区（没要求就用第一个登记的）。"""
    kp = brief["context"]["kp_id"]
    code = brief["write"]["misconception_option"] or next(iter(brief["kp"]["misconceptions"]))
    block = {"type": "choice", "item_kind": "diagnostic", "is_transfer": False, "stem": f"{brief['kp']['kp_title']}：哪种说法对？（{brief['purpose'][:4]}{n}）",
             "options": [{"text": f"{kp} 的对的说法", "correct": True, "feedback": "对"},
                         {"text": f"{kp} 的误区说法", "correct": False, "misconception": code, "feedback": "这是常见误区"},
                         {"text": f"{kp} 的无关说法", "correct": False}],
             "explanation": "<p>看<strong>分工</strong>。</p>"}
    block.update(over)
    block["item_hash"] = wb.co.item_hash(block)
    return block


@pytest.fixture
def client(tmp_path):
    briefs = []

    def tutor(brief):
        briefs.append(brief)
        return c.write(brief)

    app = wb.create_app(data_dir=tmp_path, tutor=tutor)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.briefs, c.write, c.learner = briefs, probe, app.state.events.open()
    c.learner.tz, c.learner.now = timezone(timedelta(hours=8)), lambda: NOW
    yield c
    c.learner.close()


def history(c, kp, *results, code=None, ts="2026-12-01T04:00:00.000Z"):
    """之前在课件里做过的题（模拟画像）；返回最后一次的事件 ID。"""
    page = COURSE.kps[kp]["pages"][0]
    for k, r in enumerate(results):
        e = {"course_id": "RAG", "version": COURSE.version, "session_id": page[3:6], "kp_id": kp, "page_id": page,
             "activity_id": f"ACT-{page[3:6]}-00{k + 1}", "op": "answer", "item_kind": "check", "result": r, "ts": ts}
        last = c.learner.record_event({**e, "misconception": code} if code and r != "correct" else e)["event_id"]
    return last


def start(c, session="S02"):
    return c.post(f"/api/warmup/{session}/start", headers=WRITE)


def lesson(c, session="S02"):
    return c.learner.get_lesson_state(course_id="RAG", session_id=session)["lesson"]


def mastered(c, *kps):
    for kp in kps:
        history(c, kp, "correct", "correct", "correct")                                          # 三次独立做对：确认掌握


def test_new_student_gets_three_probes(client):
    w = start(client).json()
    assert w["status"] == "asking" and [q["kp_title"] for q in w["questions"]] == [TITLE[k] for k in ("KP-RAG-001", "KP-RAG-002", "KP-RAG-003")]
    assert "correct" not in json.dumps(w) and "misconception" not in json.dumps(w)               # 页面拿不到答案
    for brief in client.briefs:
        jsonschema.validate(brief["context"], CONTEXT)
        assert brief["context"]["trigger"] == "warmup" and brief["write"]["item_kind"] == "diagnostic"
    assert start(client).json() == w and len(client.briefs) == 3                                 # 再进来不重出
    assert (lesson(client)["warmup_branch"], lesson(client)["warmup_result"]) == (None, [])


def test_confirmed_profile_not_probed(client):
    history(client, "KP-RAG-002", "incorrect", "incorrect", "incorrect")                        # 三次都错：确认有缺口
    mastered(client, "KP-RAG-001")
    start(client)
    assert [b["context"]["kp_id"] for b in client.briefs] == ["KP-RAG-003", "KP-RAG-004"]       # 已确认的都不考


@pytest.mark.parametrize("gap", [False, True])
def test_profile_decides_without_probes(client, gap):
    mastered(client, "KP-RAG-001", "KP-RAG-003", "KP-RAG-004")
    history(client, "KP-RAG-002", *(["incorrect"] * 3 if gap else ["correct"] * 3))
    w = start(client).json()
    assert (w["status"], w["questions"], client.briefs, lesson(client)["warmup_result"]) == ("done", [], [], [])
    assert (w["branch"], w["next"]) == (("remedial", "remedial") if gap else ("direct", "core"))
    assert w["core"] == {"page_id": "PG-S02-001", "url": "/materials/S02/pg-001.html"}
    assert w["remedial"] == ([{"kp_id": "KP-RAG-002", "kp_title": TITLE["KP-RAG-002"], "page_id": "PG-S01-002", "url": "/materials/S01/pg-002.html"}]
                             if gap else [])
    assert lesson(client)["return_stack"] == ([{"page_id": "PG-S02-001", "activity_id": None}] if gap else [])
    for page in ("PG-S01-002", "PG-S02-001"):                                                   # 补习完回到本课第一页：出栈
        client.post("/api/events", json={"page_id": page, "op": "page_enter"}, headers=WRITE)
    assert lesson(client)["return_stack"] == []


def test_due_mistake_steers_probe(client):
    source = history(client, "KP-RAG-003", "incorrect", code="MIS-RAG-003-02", ts="2026-12-08T04:00:00.000Z")
    client.learner.add_mistake(kp_id="KP-RAG-003", item={"activity_id": "ACT-S01-001"}, stem_snapshot="原题", judged_by="auto",
                               misconception="MIS-RAG-003-02", source_event_id=source)
    start(client)
    assert [b["context"]["kp_id"] for b in client.briefs] == ["KP-RAG-003", "KP-RAG-001", "KP-RAG-002"]   # 有到期错题的先考
    assert client.briefs[0]["write"]["misconception_option"] == "MIS-RAG-003-02"


def test_first_session_has_no_prerequisite(client):
    w = start(client, "S01").json()
    assert (w["status"], w["branch"], w["next"], client.briefs) == ("done", "direct", "core", [])


def test_skip(client):
    assert client.get("/api/warmup/S02").json()["status"] == "new"
    out = client.post("/api/warmup/S02/skip", headers=WRITE).json()
    assert (out["branch"], out["next"]) == ("skipped", "core") and lesson(client)["warmup_branch"] == "skipped"
    assert client.post("/api/warmup/S02/skip", headers=WRITE).status_code == 409 and start(client).json()["status"] == "done"
    assert client.get("/api/warmup/S09").status_code == 404 and start(client, "S09").status_code == 404


def test_bad_probes_dropped(client):
    bad = {"KP-RAG-001": {"options": [{"text": "甲", "correct": True}, {"text": "乙", "correct": False, "misconception": "other"}]},
           "KP-RAG-002": {"item_kind": "review"}}
    client.write = lambda b: probe(b, **bad.get(b["context"]["kp_id"], {}))
    w = start(client).json()
    assert len(w["questions"]) == 1 and [p.split(":")[0] for p in w["problems"]] == ["KP-RAG-001 diagnostic", "KP-RAG-002 choice"]


def test_tutor_failure_and_missing(client, tmp_path):
    client.write = lambda b: 1 / 0
    r = start(client)
    assert r.status_code == 422 and r.json()["problems"][0].startswith("tutor")
    assert client.get("/api/warmup/S02").json()["status"] == "new"                              # 没出出题：还能再开始或跳过
    none = wb.create_app(data_dir=tmp_path / "x")
    assert TestClient(none, base_url="http://127.0.0.1:18090").post("/api/warmup/S02/start", headers=WRITE).status_code == 503
    none.state.events.learner.close()
