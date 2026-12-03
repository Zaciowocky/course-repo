"""测试用的报文样例，SQLite 与 PostgreSQL 两个后端共用。"""


def report_fixture(n: int = 1, state: str = "gap", content_gaps: list | None = None) -> dict:
    data = {
        "schema_version": "report.v0.2",
        "report_id": f"01936b2e-6c4a-7d3e-9f10-{n:012x}",
        "course_id": "RAG",
        "course_version": "v0.1.0",
        "session_id": "S01",
        "tier": "standard",
        "period": {"from": "2026-11-27", "to": "2026-11-27"},
        "progress": {"pages_total": 8, "pages_done": 6},
        "kp_stats": [{
            "kp_id": "KP-RAG-001",
            "state": state,
            "mastery_band": "low",
            "attempts": 4,
            "correct_alone": 1,
            "correct_with_hint": 2,
            "wrong": 1,
            "hint_level_max": 2,
            "misconceptions": [{"code": "MIS-RAG-001-01", "count": 2}],
            "duration_s": 600,
        }],
    }
    if content_gaps is not None:
        data["content_gaps"] = content_gaps
    return data
