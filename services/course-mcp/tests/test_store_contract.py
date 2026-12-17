"""仓储契约测试：同一套断言跑 SQLite，设置了 DSN 时再跑一遍 PostgreSQL。

运行 PostgreSQL 版本：
    docker run -d --name course-pg -e POSTGRES_PASSWORD=postgres \
      -e POSTGRES_DB=course -p 55432:5432 postgres:16-alpine
    COURSE_MCP_PG_DSN=postgresql://postgres:postgres@127.0.0.1:55432/course \
      python -m pytest tests/test_store_contract.py -v
"""
import os

import pytest

from store.sqlite_store import SqliteStore
from report_fixtures import report_fixture


def backends():
    items = [pytest.param("sqlite", id="sqlite")]
    if os.environ.get("COURSE_MCP_PG_DSN"):
        items.append(pytest.param("postgres", id="postgres"))
    return items


@pytest.fixture()
def store(request, tmp_path):
    if request.param == "sqlite":
        s = SqliteStore(tmp_path / "contract.db")
    else:
        from store.pg_store import PgStore

        s = PgStore(os.environ["COURSE_MCP_PG_DSN"])
        s.reset_all()
    yield s
    s.close()


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_account_roundtrip(store):
    store.create_account(username="2026101", role="student", student_id="2026101",
                         name="张三", class_name="01班", password_hash="h", salt="s",
                         must_change=1, source="roster")
    account = store.get_account("2026101")
    assert account["name"] == "张三" and account["must_change"] == 1
    store.set_password("2026101", "h2", "s2", must_change=0)
    assert store.get_account("2026101")["must_change"] == 0
    assert [a["username"] for a in store.list_accounts("student")] == ["2026101"]


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_token_roundtrip(store):
    store.add_token("hash1", "2026101", "student", "2026-12-01T00:00:00Z", "2026-12-08T00:00:00Z")
    assert store.get_token("hash1")["role"] == "student"
    store.revoke_token("hash1")
    assert store.get_token("hash1")["revoked"] == 1


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_report_dedupe(store):
    report = report_fixture(1)
    assert store.add_report(report, "2026101", "2026-12-01T08:00:00Z") is True
    assert store.add_report(report, "2026101", "2026-12-01T09:00:00Z") is False


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_latest_per_student_picks_newest_period(store):
    for i, (to, state) in enumerate([("2026-11-26", "gap"), ("2026-11-27", "partial")], start=1):
        report = report_fixture(i, state=state)
        report["period"]["to"] = to
        store.add_report(report, "2026101", f"2026-12-01T0{i}:00:00Z")
    rows = store.latest_per_student()
    assert len(rows) == 1
    assert rows[0]["state"] == "partial"
    assert rows[0]["misconceptions"][0]["code"] == "MIS-RAG-001-01"


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_latest_ignores_other_students(store):
    for i, sid in enumerate(["2026101", "2026102"], start=1):
        store.add_report(report_fixture(i), sid, "2026-12-01T08:00:00Z")
    rows = store.latest_per_student()
    assert {r["student_id"] for r in rows} == {"2026101", "2026102"}


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_content_gap_aggregation(store):
    for i, sid in enumerate(["2026101", "2026102", "2026103"], start=1):
        report = report_fixture(i, content_gaps=[
            {"page_id": "PG-S01-001", "kp_id": "KP-RAG-001", "count": 2}])
        store.add_report(report, sid, "2026-12-01T08:00:00Z")
    gaps = store.content_gap_students()
    assert gaps[0]["page_id"] == "PG-S01-001"
    assert int(gaps[0]["students"]) == 3


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_reading_view_aggregation(store):
    for i, sid in enumerate(["2026101", "2026102"], start=1):
        report = report_fixture(i)
        report["reading"] = {"pages": [
            {"page_id": "PG-S01-001", "kp_id": "KP-RAG-001", "visits": 2, "reveals": i},
            {"page_id": "PG-S01-002", "kp_id": "KP-RAG-002", "visits": 1, "reveals": 0},
        ]}
        store.add_report(report, sid, f"2026-12-01T0{i}:00:00Z")
    rows = {r["page_id"]: r for r in store.reading_view("RAG")}
    assert rows["PG-S01-001"]["students"] == 2
    assert rows["PG-S01-001"]["reveals"] == 3
    assert rows["PG-S01-001"]["visits"] == 4
    assert rows["PG-S01-002"]["reveals"] == 0
    assert "pack_answers" not in rows["PG-S01-001"]          # 纯阅读报告没有放映字段


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_reading_view_sums_deck_fields(store):
    """放映模式（docs/deck-mode.md）每页另报停留、题包作答、提问次数，按页加总。"""
    for i, sid in enumerate(["2026101", "2026102"], start=1):
        report = report_fixture(i)
        report["reading"] = {"pages": [{"page_id": "PG-S01-001", "kp_id": "KP-RAG-001", "visits": 1, "reveals": 1,
                                        "dwell_s": 30 * i, "pack_answers": 3, "pack_correct": i, "asks": i - 1,
                                        "inserted_views": i}]}
        store.add_report(report, sid, f"2026-12-01T0{i}:00:00Z")
    row = store.reading_view("RAG")[0]
    assert (row["dwell_s"], row["pack_answers"], row["pack_correct"], row["asks"], row["inserted_views"]) == (90, 6, 3, 1, 3)


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_audit_roundtrip_and_order(store):
    first = store.add_audit(actor="teacher", actor_role="teacher", action="roster.import",
                            target=None, detail={"created": 2})
    second = store.add_audit(actor="2026101", actor_role="student",
                             action="student.delete_data", target="2026101",
                             detail={"deleted": {"reports": 1}})
    entries = store.list_audit()
    assert [e["audit_id"] for e in entries] == [second, first]  # 同一秒内也按写入先后倒序
    assert entries[0]["detail"] == {"deleted": {"reports": 1}}
    assert [e["audit_id"] for e in store.list_audit(target="2026101")] == [second]
    assert [e["audit_id"] for e in store.list_audit(action="roster.import")] == [first]
    assert len(store.list_audit(limit=1)) == 1


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_delete_student_data_keeps_audit(store):
    store.add_audit(actor="2026101", actor_role="student", action="student.delete_data",
                    target="2026101", detail={})
    store.delete_student_data("2026101")
    store.delete_account("2026101")
    assert len(store.list_audit(target="2026101")) == 1


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_course_versions_order_and_dedupe(store):
    for tag in ("v0.1.0", "v0.1.1", "v0.2.0"):  # 同一秒内连发，靠 ord 排序
        assert store.add_course_version(course_id="RAG", tag=tag, changelog=tag,
                                        migration_required=(tag == "v0.2.0"),
                                        published_by="teacher")
    assert not store.add_course_version(course_id="RAG", tag="v0.1.1", changelog="重复",
                                        migration_required=False, published_by="teacher")
    versions = store.list_course_versions("RAG")
    assert [v["tag"] for v in versions] == ["v0.1.0", "v0.1.1", "v0.2.0"]
    assert [v["migration_required"] for v in versions] == [False, False, True]
    assert store.list_course_versions("OTHER") == []


@pytest.mark.parametrize("store", backends(), indirect=True)
def test_issue_reply_roundtrip(store):
    store.add_issue({"issue_id": "ISS-1", "student_id": "2026101", "course_id": "RAG",
                     "kp_id": "KP-RAG-001", "question": "q", "context": {"a": 1},
                     "status": "pending", "created_at": "2026-12-08T00:00:00Z"})
    assert not store.set_issue_status("ISS-x", status="resolved", reply="r", replied_by="t")
    assert store.set_issue_status("ISS-1", status="resolved", reply="r1", replied_by="t")
    assert store.set_issue_status("ISS-1", status="resolved", reply="r2", replied_by="t")
    [item] = store.list_issues("resolved")
    assert item["reply"] == "r2" and item["context"] == {"a": 1} and item["resolved_at"]
    assert store.list_student_issues("2026101")[0]["issue_id"] == "ISS-1"
    store.delete_student_data("2026101")
    assert store.list_student_issues("2026101") == []

