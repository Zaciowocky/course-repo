"""进度上报的报告生成：从 learner.db 算 report.v0.2 的数字、按档位裁剪、按契约校验，以及给学生看的中文预览。"""
import json
import pathlib
import re
import sys
from datetime import timedelta, timezone

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402

rp = wb.rp
WRITE = {"X-Workbench": "1"}
COURSE = wb.co.Course(wb.REPO)
NOW = "2026-12-09T04:00:00.000Z"                    # 本机（东八区）12-09 中午
SAMPLE = json.loads((wb.REPO / "overlay/samples/OV-003-01.json").read_text(encoding="utf8"))
SECRET = "我总觉得检索到的就一定对"                    # 学生的原话：只进本地问答记忆


@pytest.fixture
def client(tmp_path):
    app = wb.create_app(data_dir=tmp_path)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.store, c.data, c.learner = app.state.store, tmp_path, app.state.events.open()
    c.learner.tz = timezone(timedelta(hours=8))
    yield c
    c.learner.close()


def at(client, ts):
    client.learner.now = lambda: ts


def page(client, ts, **body):
    """经工作台接口记一条页面操作（和学生在页面上点的一样）。"""
    at(client, ts)
    r = client.post("/api/events", json=body, headers=WRITE)
    assert r.status_code == 200, r.text


def direct(client, ts, **event):
    """页面给不了的（提示级别、提问、warm-up 诊断题）直接记进 learner.db。"""
    base = {"course_id": COURSE.id, "version": COURSE.version, "session_id": "S01", "ts": ts}
    client.learner.record_event({**base, **event})


def studied(client):
    """12-07 上午学了 S01 的前两页：第 1 页即学即测做对（停留 15 分钟，按 10 分钟算），第 2 页做错、犯了误区、问了一个问题。"""
    page(client, "2026-12-07T02:00:00.000Z", page_id="PG-S01-001", op="page_enter")
    page(client, "2026-12-07T02:01:00.000Z", page_id="PG-S01-001", op="answer", activity_id="ACT-S01-001", result="correct")
    page(client, "2026-12-07T02:15:00.000Z", page_id="PG-S01-001", op="page_leave", duration_s=900)
    page(client, "2026-12-07T02:16:00.000Z", page_id="PG-S01-002", op="page_enter")
    direct(client, "2026-12-07T02:18:00.000Z", kp_id="KP-RAG-002", page_id="PG-S01-002", op="ask")
    direct(client, "2026-12-07T02:19:00.000Z", kp_id="KP-RAG-002", page_id="PG-S01-002", op="answer", item_kind="check",
           result="correct", hint_level=2)
    page(client, "2026-12-07T02:20:00.000Z", page_id="PG-S01-002", op="answer", activity_id="ACT-S01-002", result="incorrect",
         misconception="MIS-RAG-002-01")
    page(client, "2026-12-07T02:25:00.000Z", page_id="PG-S01-002", op="page_leave", duration_s=300)
    client.learner.add_qa(kp_id="KP-RAG-002", page_id="PG-S01-002", question_summary=SECRET, resolved=False)
    at(client, NOW)


def build(client, session="S01", tier="standard"):
    return rp.build(client.learner, COURSE, wb.REPO, session, tier, client.store.tally.get(COURSE, session))


def test_standard_report_counts(client):
    studied(client)
    r = build(client)
    assert rp.VALIDATOR.is_valid(r) and re.fullmatch(r"[0-9a-f-]{36}", r["report_id"])
    assert (r["course_id"], r["course_version"], r["session_id"], r["tier"]) == ("RAG", f"v{COURSE.version}", "S01", "standard")
    assert r["period"] == {"from": "2026-12-07", "to": "2026-12-09"}
    # 4 页里第 1 页进过且即学即测做对了；第 2 页的还没做对；停留 900 秒按 600 算
    assert r["progress"] == {"pages_total": 4, "pages_done": 1, "study_seconds": 900}
    stats = {s["kp_id"]: s for s in r["kp_stats"]}
    assert list(stats) == ["KP-RAG-001", "KP-RAG-002", "KP-RAG-003", "KP-RAG-004"]
    one, two = stats["KP-RAG-001"], stats["KP-RAG-002"]
    assert (one["attempts"], one["correct_alone"], one["hint_level_max"], one["duration_s"]) == (1, 1, 0, 600)
    assert (two["attempts"], two["correct_with_hint"], two["wrong"], two["hint_level_max"], two["duration_s"]) == (2, 1, 1, 2, 300)
    assert two["misconceptions"] == [{"code": "MIS-RAG-002-01", "count": 1}]
    assert (two["questions"], two["questions_open"], two["reviews_due"], two["reviews_done"]) == (1, 1, 1, 0)   # 做错的题昨天起到期
    assert stats["KP-RAG-004"] == {"kp_id": "KP-RAG-004", "state": "unseen", "attempts": 0, "correct_alone": 0, "correct_with_hint": 0,
                                   "wrong": 0, "transfer_attempts": 0, "transfer_correct": 0, "misconceptions": [], "questions": 0,
                                   "questions_open": 0, "reviews_due": 0, "reviews_done": 0, "duration_s": 0}   # 没作答：没有掌握区间和提示级别
    assert r["overlay_stats"] == {"generated": 0, "degraded_to_hint": 0}


def test_minimal_report_only_progress_and_states(client):
    studied(client)
    r = build(client, tier="minimal")
    assert rp.VALIDATOR.is_valid(r) and "overlay_stats" not in r and "content_gaps" not in r
    assert all(set(s) == {"kp_id", "state"} for s in r["kp_stats"]) and len(r["kp_stats"]) == 4
    assert r["progress"] == build(client)["progress"]


def test_no_raw_text_or_exact_times(client):
    studied(client)
    for tier in rp.TIERS:
        text = json.dumps(build(client, tier=tier), ensure_ascii=False)
        assert SECRET not in text and "即学即测" not in text                        # 问题摘要、错题本的题干快照都不出去
        assert not re.search(r"\d{2}:\d{2}", text)                                  # 没有精确时间


def test_warmup_prereq_and_branch_in_report(client):
    """S02 课前 warm-up 摸了先修 KP-RAG-002：它也进 S02 的报告，排在本课节的知识点后面。"""
    direct(client, "2026-12-08T01:00:00.000Z", session_id="S02", kp_id="KP-RAG-002", op="answer", item_kind="diagnostic",
           item_hash="0123456789abcdef", result="correct")
    client.learner.set_warmup(COURSE.id, "S02", COURSE.version, [], "direct")
    at(client, NOW)
    r = build(client, "S02")
    assert [s["kp_id"] for s in r["kp_stats"]] == ["KP-RAG-005", "KP-RAG-006", "KP-RAG-007", "KP-RAG-008", "KP-RAG-002"]
    assert r["progress"]["warmup_branch"] == "direct" and r["progress"]["pages_done"] == 0
    assert r["period"] == {"from": "2026-12-08", "to": "2026-12-09"}


def test_overlay_tally_per_session_survives_restart(client, tmp_path):
    assert client.post("/api/overlays", json=SAMPLE, headers=WRITE).status_code == 200
    assert client.post("/api/overlays", json={**SAMPLE, "status": "disabled"}, headers=WRITE).status_code == 422
    assert client.post("/api/overlays", json={**SAMPLE, "page_id": "../../x"}, headers=WRITE).status_code == 422
    again = wb.create_app(data_dir=tmp_path).state.store                              # 重开工作台
    assert again.tally.get(COURSE, "S01") == {"generated": 1, "degraded_to_hint": 1}
    assert again.tally.get(COURSE, "S02") == {"generated": 0, "degraded_to_hint": 0} and again.degraded == 2
    studied(client)
    assert build(client)["overlay_stats"] == {"generated": 1, "degraded_to_hint": 1}


def test_cannot_build(client):
    with pytest.raises(LookupError):
        build(client, "S09")
    with pytest.raises(wb.LocalError, match="还没开始学"):
        build(client, "S02")
    studied(client)
    with pytest.raises(wb.LocalError, match="档位"):
        build(client, tier="full")


@pytest.mark.parametrize("p,name", [(None, None), (0.0, "low"), (0.59, "low"), (0.6, "mid"), (0.949, "mid"), (0.95, "high"), (1.0, "high")])
def test_mastery_band(p, name):
    assert rp.band(p) == name


def test_preview_says_what_goes_out(client):
    studied(client)
    r = build(client)
    view = rp.preview(r, COURSE)
    assert view["report_id"] == r["report_id"] and "标准档" in view["lines"][0] and "2026-12-07 至 2026-12-09" in view["lines"][0]
    assert view["lines"][1] == "课节进度：4 页里完成 1 页；学习约 15 分钟"
    assert view["lines"][2] == "个性化补充：生成 0 份，降级为提示 0 次"
    two = next(k for k in view["kps"] if k["kp_id"] == "KP-RAG-002")
    assert two["title"] == COURSE.kps["KP-RAG-002"]["title"]
    assert "作答 2 次（独立做对 0、提示后做对 1、做错 1），最高用到第 2 级提示" in two["text"]
    assert "误区「把相关性当成正确性」1 次" in two["text"] and "提问 1 次（没解决 1）" in two["text"]
    assert view["withheld"].startswith("不会发出去：聊天和提问的原文")
    small = rp.preview(build(client, tier="minimal"), COURSE)
    assert "最少档" in small["lines"][0] and len(small["lines"]) == 2
    assert [k["text"] for k in small["kps"]] == [rp.STATE_TEXT[s["state"]] for s in build(client, tier="minimal")["kp_stats"]]
