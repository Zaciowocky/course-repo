"""上报、越权与班级视图的测试。"""
import pytest

import app as svc
from conftest import STUDENT_PASSWORD, auth, import_students, student_token


def rid(n: int) -> str:
    return f"01936b2e-6c4a-7d3e-9f10-{n:012x}"


def report_payload(n=1, kp="KP-RAG-001", state="gap", version="v0.1.0", tier="standard", **over):
    stat = {"kp_id": kp, "state": state}
    if tier == "standard":
        stat.update({
            "mastery_band": "low", "attempts": 4, "correct_alone": 1,
            "correct_with_hint": 2, "wrong": 1, "hint_level_max": 2,
            "misconceptions": [{"code": "MIS-RAG-001-01", "count": 2}],
            "duration_s": 600,
        })
    data = {
        "schema_version": "report.v0.2",
        "report_id": rid(n),
        "course_id": "RAG",
        "course_version": version,
        "session_id": "S01",
        "tier": tier,
        "period": {"from": "2026-11-27", "to": "2026-11-27"},
        "progress": {"pages_total": 8, "pages_done": 6,
                     "warmup_branch": "remedial", "study_seconds": 1800},
        "kp_stats": [stat],
    }
    data.update(over)
    return data


@pytest.fixture()
def one_student(client, teacher_token):
    created = import_students(client, teacher_token, 1)
    token = student_token(client, created[0]["username"], created[0]["initial_password"])
    return {"student_id": created[0]["student_id"], "token": token}


def test_requires_token(client):
    assert client.get("/tools/get_course_version").status_code == 401
    assert client.get("/tools/get_course_version", headers=auth("nope")).status_code == 401


def test_student_cannot_read_class_view(client, one_student):
    assert client.get("/tools/get_class_view", headers=auth(one_student["token"])).status_code == 403
    assert client.get("/tools/list_issues", headers=auth(one_student["token"])).status_code == 403


def test_teacher_cannot_report(client, teacher_token):
    r = client.post("/tools/report_progress", json=report_payload(), headers=auth(teacher_token))
    assert r.status_code == 403


def test_standard_report_accepted(client, one_student):
    r = client.post("/tools/report_progress", json=report_payload(), headers=auth(one_student["token"]))
    assert r.status_code == 200 and r.json()["accepted"] == 1


def test_minimal_report_accepted(client, one_student):
    r = client.post("/tools/report_progress", json=report_payload(tier="minimal"),
                    headers=auth(one_student["token"]))
    assert r.json()["accepted"] == 1


@pytest.mark.parametrize("patch", [{"question_text": "学生原话"}, {"events": [{"op": "answer"}]}])
def test_free_text_rejected(client, one_student, patch):
    r = client.post("/tools/report_progress", json=report_payload(**patch),
                    headers=auth(one_student["token"]))
    assert r.status_code == 422
    assert "DATA-422-01" in r.json()["detail"]


def test_missing_period_rejected(client, one_student):
    data = report_payload()
    data.pop("period")
    r = client.post("/tools/report_progress", json=data, headers=auth(one_student["token"]))
    assert r.status_code == 422 and "period" in r.json()["detail"]


def test_wrong_schema_version_rejected(client, one_student):
    r = client.post("/tools/report_progress", json=report_payload(schema_version="report.v0.1"),
                    headers=auth(one_student["token"]))
    assert r.status_code == 422


def test_duplicate_report_id(client, one_student):
    first = client.post("/tools/report_progress", json=report_payload(),
                        headers=auth(one_student["token"])).json()
    second = client.post("/tools/report_progress", json=report_payload(),
                         headers=auth(one_student["token"])).json()
    assert first["accepted"] == 1
    assert second["accepted"] == 0 and "DATA-409-01" in second["errors"][0]


def test_course_version_mismatch(client, one_student):
    r = client.post("/tools/report_progress", json=report_payload(version="v9.9.9"),
                    headers=auth(one_student["token"])).json()
    assert r["accepted"] == 0 and "DATA-422-03" in r["errors"][0]


def test_course_version_exposed(client, one_student):
    body = client.get("/tools/get_course_version", headers=auth(one_student["token"])).json()
    assert body["report_schema_version"] == "report.v0.2"


def test_class_view_suppresses_small_sample(client, teacher_token, one_student):
    client.post("/tools/report_progress", json=report_payload(), headers=auth(one_student["token"]))
    row = client.get("/tools/get_class_view", headers=auth(teacher_token)).json()["kp_stats"][0]
    assert row["suppressed"] is True and "distribution" not in row


def test_min_sample_env_override():
    import os
    old = os.environ.get("COURSE_MCP_MIN_SAMPLE")
    try:
        os.environ["COURSE_MCP_MIN_SAMPLE"] = "2"
        assert svc._min_sample_from_env() == 2
        os.environ["COURSE_MCP_MIN_SAMPLE"] = "0"
        with pytest.raises(ValueError):
            svc._min_sample_from_env()
    finally:
        if old is None:
            os.environ.pop("COURSE_MCP_MIN_SAMPLE", None)
        else:
            os.environ["COURSE_MCP_MIN_SAMPLE"] = old


def test_class_view_honours_configured_min_sample(client, teacher_token, monkeypatch):
    monkeypatch.setattr(svc, "MIN_SAMPLE", 2)
    created = import_students(client, teacher_token, 2)
    tokens = [student_token(client, item["username"], item["initial_password"])
              for item in created]
    client.post("/tools/report_progress", json=report_payload(n=1), headers=auth(tokens[0]))
    first = client.get("/tools/get_class_view", headers=auth(teacher_token)).json()
    assert first["min_sample"] == 2
    assert first["kp_stats"][0]["suppressed"] is True
    client.post("/tools/report_progress", json=report_payload(n=2), headers=auth(tokens[1]))
    body = client.get("/tools/get_class_view", headers=auth(teacher_token)).json()
    assert body["kp_stats"][0]["students"] == 2
    assert body["kp_stats"][0]["suppressed"] is False


def test_class_view_marks_low_mastery(client, teacher_token):
    created = import_students(client, teacher_token, 5)
    for i, item in enumerate(created, start=1):
        token = student_token(client, item["username"], item["initial_password"])
        client.post("/tools/report_progress", json=report_payload(n=i, state="gap"),
                    headers=auth(token))
    row = client.get("/tools/get_class_view", headers=auth(teacher_token)).json()["kp_stats"][0]
    assert row["students"] == 5 and row["suppressed"] is False
    assert row["unmastered_ratio"] == 1.0
    assert "unmastered_high" in row["markers"]
    assert "misconception_common" in row["markers"]


def test_class_view_counts_content_gaps(client, teacher_token):
    created = import_students(client, teacher_token, 3)
    for i, item in enumerate(created, start=1):
        token = student_token(client, item["username"], item["initial_password"])
        payload = report_payload(n=i, content_gaps=[
            {"page_id": "PG-S01-001", "kp_id": "KP-RAG-001", "count": 2}])
        client.post("/tools/report_progress", json=payload, headers=auth(token))
    gaps = client.get("/tools/get_class_view", headers=auth(teacher_token)).json()["content_gaps"]
    assert gaps[0]["page_id"] == "PG-S01-001" and gaps[0]["students"] == 3


def test_class_view_shows_reading_pages(client, teacher_token):
    created = import_students(client, teacher_token, 2)
    for i, item in enumerate(created, start=1):
        token = student_token(client, item["username"], item["initial_password"])
        payload = report_payload(n=i, kp_stats=[], reading={"pages": [
            {"page_id": "PG-S01-001", "kp_id": "KP-RAG-001", "visits": 2, "reveals": i}]})
        client.post("/tools/report_progress", json=payload, headers=auth(token))
    rows = client.get("/tools/get_class_view", headers=auth(teacher_token)).json()["reading_pages"]
    assert rows == [{"page_id": "PG-S01-001", "kp_id": "KP-RAG-001",
                     "students": 2, "visits": 4, "reveals": 3}]


def test_class_view_uses_latest_per_student(client, teacher_token, one_student):
    for i, state in enumerate(["gap", "partial"], start=1):
        payload = report_payload(n=i, state=state)
        payload["period"]["to"] = f"2026-11-2{6 + i}"
        client.post("/tools/report_progress", json=payload, headers=auth(one_student["token"]))
    rows = client.get("/tools/get_class_view", headers=auth(teacher_token)).json()["kp_stats"]
    assert rows[0]["students"] == 1


def test_teacher_sees_issue(client, teacher_token, one_student):
    client.post("/tools/report_issue", headers=auth(one_student["token"]), json={
        "course_id": "RAG", "kp_id": "KP-RAG-001", "question": "检索结果为什么没被用上？"})
    issues = client.get("/tools/list_issues", headers=auth(teacher_token)).json()["issues"]
    assert len(issues) == 1 and issues[0]["kp_id"] == "KP-RAG-001"


def test_healthz(client):
    assert client.get("/healthz").json()["ok"] is True


def test_issues_in_same_second_do_not_collide(client, teacher_token, monkeypatch):
    """issue_id 曾经只用秒级时间戳，同一秒两人求助会撞主键报 500。"""
    import app as svc

    monkeypatch.setattr(svc, "_now_epoch", lambda: 1765180800.0)
    ids = []
    for created in import_students(client, teacher_token, 2):
        token = student_token(client, created["username"], created["initial_password"])
        r = client.post("/tools/report_issue", headers=auth(token), json={
            "course_id": "RAG", "kp_id": "KP-RAG-001", "question": "同一秒"})
        assert r.status_code == 200, r.text
        ids.append(r.json()["issue_id"])
    assert len(set(ids)) == 2
