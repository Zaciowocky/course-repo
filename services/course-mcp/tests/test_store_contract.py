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
