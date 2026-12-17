"""PostgreSQL 仓储实现。

与 SqliteStore 实现同一套方法（见 sqlite_store.Store），SQL 只差两处：
占位符用 %s；去重靠 ON CONFLICT DO NOTHING 而不是捕获唯一约束异常。

依赖纯 Python 驱动 pg8000，避免 Windows + Python 3.14 下编译 psycopg。
"""
from __future__ import annotations

import json
import pathlib
import time

import pg8000.dbapi

from store.sqlite_store import (
    ISSUE_SELECT, _audit_row, _issue_row, _version_row, new_audit_id, utcnow,
)

SCHEMA_PATH = pathlib.Path(__file__).parent / "schema.sql"


def _rows(cursor) -> list[dict]:
    columns = [d[0] for d in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


DECK_FIELDS = ("dwell_s", "pack_answers", "pack_correct", "asks", "inserted_views")   # 放映模式每页另报的次数


class PgStore:
    def __init__(self, dsn: str):
        self.dsn = dsn
        cfg = _parse_dsn(dsn)
        self.conn = pg8000.dbapi.connect(
            user=cfg.get("user", "postgres"),
            password=cfg.get("password", ""),
            host=cfg.get("host", "127.0.0.1"),
            port=int(cfg.get("port", 5432)),
            database=cfg.get("dbname", "postgres"),
            timeout=10,
        )
        self.conn.autocommit = True
        self._init_schema()

    # ---------- 初始化 ----------
    def _init_schema(self) -> None:
        script = SCHEMA_PATH.read_text(encoding="utf8")
        statements = [s.strip() for s in script.split(";") if s.strip()]
        cur = self.conn.cursor()
        for statement in statements:
            # 去掉纯注释行，避免 PG 把 "-- xxx" 当成空语句
            lines = [ln for ln in statement.splitlines() if not ln.strip().startswith("--")]
            sql = "\n".join(lines).strip()
            if sql:
                cur.execute(sql)
        cur.close()
        self.conn.commit()

    def ping(self) -> bool:
        cur = self.conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        cur.close()
        return True

    # ---------- 账号 ----------
    def get_account(self, username: str) -> dict | None:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM accounts WHERE username = %s", (username,))
        rows = _rows(cur)
        cur.close()
        return rows[0] if rows else None

    def create_account(self, *, username: str, role: str, student_id: str | None,
                       name: str | None, class_name: str | None,
                       password_hash: str, salt: str, must_change: int,
                       source: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO accounts (username, role, student_id, name, class_name, password_hash,"
            " salt, must_change, source, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            (username, role, student_id, name, class_name, password_hash, salt,
             must_change, source, utcnow()),
        )
        cur.close()

    def list_accounts(self, role: str | None = None) -> list[dict]:
        cur = self.conn.cursor()
        if role:
            cur.execute("SELECT * FROM accounts WHERE role = %s ORDER BY username", (role,))
        else:
            cur.execute("SELECT * FROM accounts ORDER BY username")
        rows = _rows(cur)
        cur.close()
        return rows

    def set_password(self, username: str, password_hash: str, salt: str, must_change: int) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "UPDATE accounts SET password_hash = %s, salt = %s, must_change = %s WHERE username = %s",
            (password_hash, salt, must_change, username),
        )
        cur.close()

    def touch_login(self, username: str, when: str) -> None:
        cur = self.conn.cursor()
        cur.execute("UPDATE accounts SET last_login_at = %s WHERE username = %s", (when, username))
        cur.close()

    # ---------- 令牌 ----------
    def add_token(self, token_hash: str, username: str, role: str,
                  issued_at: str, expires_at: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO tokens (token_hash, username, role, issued_at, expires_at)"
            " VALUES (%s,%s,%s,%s,%s)",
            (token_hash, username, role, issued_at, expires_at),
        )
        cur.close()

    def get_token(self, token_hash: str) -> dict | None:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT t.*, a.student_id, a.name, a.must_change FROM tokens t"
            " LEFT JOIN accounts a ON a.username = t.username WHERE t.token_hash = %s",
            (token_hash,),
        )
        rows = _rows(cur)
        cur.close()
        return rows[0] if rows else None

    def revoke_token(self, token_hash: str) -> None:
        cur = self.conn.cursor()
        cur.execute("UPDATE tokens SET revoked = 1 WHERE token_hash = %s", (token_hash,))
        cur.close()

    # ---------- 上报 ----------
    def add_report(self, report: dict, student_id: str, received_at: str) -> bool:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO reports (report_id, student_id, course_id, course_version,"
            " session_id, tier, period_from, period_to, schema_version, received_at, payload)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
            " ON CONFLICT (report_id) DO NOTHING",
            (
                report["report_id"], student_id, report["course_id"],
                report["course_version"], report["session_id"], report["tier"],
                report["period"]["from"], report["period"]["to"],
                report["schema_version"], received_at,
                json.dumps(report, ensure_ascii=False),
            ),
        )
        if cur.rowcount == 0:
            cur.close()
            return False

        for stat in report.get("kp_stats", []):
            cur.execute(
                "INSERT INTO kp_stats (report_id, kp_id, state, mastery_band, attempts,"
                " correct_alone, correct_with_hint, wrong, hint_level_max, transfer_attempts,"
                " transfer_correct, questions, questions_open, reviews_due, reviews_done, duration_s)"
                " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    report["report_id"], stat["kp_id"], stat["state"],
                    stat.get("mastery_band"), stat.get("attempts", 0),
                    stat.get("correct_alone", 0), stat.get("correct_with_hint", 0),
                    stat.get("wrong", 0), stat.get("hint_level_max"),
                    stat.get("transfer_attempts", 0), stat.get("transfer_correct", 0),
                    stat.get("questions", 0), stat.get("questions_open", 0),
                    stat.get("reviews_due", 0), stat.get("reviews_done", 0),
                    stat.get("duration_s"),
                ),
            )
            for mis in stat.get("misconceptions", []):
                cur.execute(
                    "INSERT INTO misconceptions (report_id, kp_id, code, count) VALUES (%s,%s,%s,%s)",
                    (report["report_id"], stat["kp_id"], mis["code"], mis["count"]),
                )
        for gap in report.get("content_gaps", []):
            cur.execute(
                "INSERT INTO content_gaps (report_id, page_id, kp_id, count) VALUES (%s,%s,%s,%s)",
                (report["report_id"], gap["page_id"], gap["kp_id"], gap["count"]),
            )
        cur.close()
        return True

    def latest_per_student(self) -> list[dict]:
        sql = """
            SELECT * FROM (
                SELECT ks.report_id, ks.kp_id, ks.state, ks.mastery_band, ks.attempts,
                       ks.correct_alone, ks.correct_with_hint, ks.wrong, ks.hint_level_max,
                       ks.transfer_attempts, ks.transfer_correct, ks.questions,
                       ks.questions_open, ks.reviews_due, ks.reviews_done, ks.duration_s,
                       r.student_id, r.tier, r.period_to, r.received_at,
                       ROW_NUMBER() OVER (
                           PARTITION BY r.student_id, ks.kp_id
                           ORDER BY r.period_to DESC, r.received_at DESC
                       ) AS rn
                FROM kp_stats ks
                JOIN reports r ON r.report_id = ks.report_id
            ) t
            WHERE rn = 1
        """
        cur = self.conn.cursor()
        cur.execute(sql)
        rows = _rows(cur)
        if not rows:
            cur.close()
            return rows
        report_ids = tuple({r["report_id"] for r in rows})
        cur.execute(
            "SELECT report_id, kp_id, code, count FROM misconceptions"
            " WHERE report_id = ANY(%s)",
            (list(report_ids),),
        )
        misc: dict[tuple[str, str], list[dict]] = {}
        for m in _rows(cur):
            misc.setdefault((m["report_id"], m["kp_id"]), []).append(
                {"code": m["code"], "count": m["count"]}
            )
        cur.close()
        for row in rows:
            row["misconceptions"] = misc.get((row["report_id"], row["kp_id"]), [])
        return rows

    def content_gap_students(self) -> list[dict]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT cg.page_id, COUNT(DISTINCT r.student_id) AS students,"
            " SUM(cg.count) AS mentions"
            " FROM content_gaps cg JOIN reports r ON r.report_id = cg.report_id"
            " GROUP BY cg.page_id ORDER BY cg.page_id"
        )
        rows = _rows(cur)
        cur.close()
        return rows

    def reading_view(self, course_id: str) -> list[dict]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT student_id, payload FROM reports WHERE course_id = %s ORDER BY received_at",
            (course_id,),
        )
        latest = {row["student_id"]: row["payload"] for row in _rows(cur)}
        cur.close()
        pages: dict[tuple[str, str], dict] = {}
        for student_id, raw in latest.items():
            report = json.loads(raw)
            for item in (report.get("reading") or {}).get("pages", []):
                key = (item["page_id"], item["kp_id"])
                row = pages.setdefault(key, {"page_id": item["page_id"], "kp_id": item["kp_id"],
                                             "students": set(), "visits": 0, "reveals": 0})
                for k in DECK_FIELDS:                     # 放映模式（docs/deck-mode.md）才有
                    if k in item:
                        row[k] = row.get(k, 0) + item[k]
                row["students"].add(student_id)
                row["visits"] += item.get("visits", 0)
                row["reveals"] += item.get("reveals", 0)
        out = []
        for row in pages.values():
            row["students"] = len(row["students"])
            out.append(row)
        return out

    # ---------- 其它 ----------
    def add_issue(self, issue: dict) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO issues (issue_id, student_id, course_id, kp_id, question, context,"
            " status, created_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (
                issue["issue_id"], issue["student_id"], issue["course_id"], issue["kp_id"],
                issue["question"], json.dumps(issue.get("context", {}), ensure_ascii=False),
                issue["status"], issue["created_at"],
            ),
        )
        cur.close()

    def list_issues(self, status: str) -> list[dict]:
        cur = self.conn.cursor()
        cur.execute(ISSUE_SELECT + " WHERE i.status = %s ORDER BY i.created_at", (status,))
        rows = [_issue_row(r) for r in _rows(cur)]
        cur.close()
        return rows

    def list_student_issues(self, student_id: str) -> list[dict]:
        cur = self.conn.cursor()
        cur.execute(ISSUE_SELECT + " WHERE i.student_id = %s ORDER BY i.created_at", (student_id,))
        rows = [_issue_row(r) for r in _rows(cur)]
        cur.close()
        return rows

    def set_issue_status(self, issue_id: str, *, status: str, reply: str | None,
                         replied_by: str) -> bool:
        now = utcnow()
        cur = self.conn.cursor()
        cur.execute("UPDATE issues SET status = %s, resolved_at = %s WHERE issue_id = %s",
                    (status, now if status == "resolved" else None, issue_id))
        if cur.rowcount == 0:
            cur.close()
            return False
        if reply:
            cur.execute(
                "INSERT INTO issue_replies (issue_id, reply, replied_by, replied_at)"
                " VALUES (%s,%s,%s,%s) ON CONFLICT (issue_id) DO UPDATE SET"
                " reply = EXCLUDED.reply, replied_by = EXCLUDED.replied_by,"
                " replied_at = EXCLUDED.replied_at",
                (issue_id, reply, replied_by, now))
        cur.close()
        return True

    # ---------- 课程版本 ----------
    def add_course_version(self, *, course_id: str, tag: str, changelog: str,
                           migration_required: bool, published_by: str) -> bool:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO course_versions (course_id, tag, changelog, migration_required,"
            " published_at, published_by, ord) VALUES (%s,%s,%s,%s,%s,%s,%s)"
            " ON CONFLICT (course_id, tag) DO NOTHING",
            (course_id, tag, changelog, int(bool(migration_required)), utcnow(),
             published_by, time.time_ns()))
        inserted = cur.rowcount > 0
        cur.close()
        return inserted

    def list_course_versions(self, course_id: str) -> list[dict]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT course_id, tag, changelog, migration_required, published_at, published_by"
            " FROM course_versions WHERE course_id = %s ORDER BY ord", (course_id,))
        rows = [_version_row(r) for r in _rows(cur)]
        cur.close()
        return rows

    def add_announcement(self, item: dict) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO announcements (id, course_id, title, body, tag, published_at)"
            " VALUES (%s,%s,%s,%s,%s,%s)",
            (item["id"], item["course_id"], item["title"], item["body"],
             item.get("tag"), item["published_at"]),
        )
        cur.close()

    def list_announcements(self, course_id: str) -> list[dict]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM announcements WHERE course_id = %s ORDER BY published_at DESC",
            (course_id,),
        )
        rows = _rows(cur)
        cur.close()
        return rows

    def count_accounts(self) -> int:
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM accounts")
        value = cur.fetchone()[0]
        cur.close()
        return int(value)

    def reset_all(self) -> None:
        """测试用：清空所有业务表。"""
        cur = self.conn.cursor()
        for table in ("misconceptions", "content_gaps", "kp_stats", "reports",
                      "issues", "issue_replies", "announcements", "tokens", "accounts",
                      "audit_log", "course_versions"):
            cur.execute(f"DELETE FROM {table}")
        cur.close()

    # ---------- 数据主体权利（导出 / 删除） ----------
    def export_student(self, student_id: str) -> dict | None:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT student_id, username, name, class_name, source, created_at, last_login_at"
            " FROM accounts WHERE student_id = %s", (student_id,))
        accounts = _rows(cur)
        if not accounts:
            cur.close()
            return None
        cur.execute("SELECT payload FROM reports WHERE student_id = %s ORDER BY received_at",
                    (student_id,))
        reports = [json.loads(r["payload"]) for r in _rows(cur)]
        cur.execute(
            "SELECT issue_id, course_id, kp_id, question, status, created_at"
            " FROM issues WHERE student_id = %s ORDER BY created_at", (student_id,))
        issues = _rows(cur)
        cur.close()
        return {"student": accounts[0], "reports": reports, "issues": issues}

    def delete_student_data(self, student_id: str) -> dict:
        cur = self.conn.cursor()
        counts = {}
        for table in ("misconceptions", "content_gaps", "kp_stats"):
            cur.execute(
                f"DELETE FROM {table} WHERE report_id IN"
                " (SELECT report_id FROM reports WHERE student_id = %s)", (student_id,))
            counts[table] = cur.rowcount
        cur.execute("DELETE FROM reports WHERE student_id = %s", (student_id,))
        counts["reports"] = cur.rowcount
        cur.execute("DELETE FROM issue_replies WHERE issue_id IN"
                    " (SELECT issue_id FROM issues WHERE student_id = %s)", (student_id,))
        cur.execute("DELETE FROM issues WHERE student_id = %s", (student_id,))
        counts["issues"] = cur.rowcount
        cur.close()
        return counts

    def delete_account(self, username: str) -> bool:
        cur = self.conn.cursor()
        cur.execute("DELETE FROM tokens WHERE username = %s", (username,))
        cur.execute("DELETE FROM accounts WHERE username = %s", (username,))
        deleted = cur.rowcount > 0
        cur.close()
        return deleted

    # ---------- 审计 ----------
    def add_audit(self, *, actor: str, actor_role: str, action: str,
                  target: str | None, detail: dict | None = None) -> str:
        audit_id = new_audit_id()
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO audit_log (audit_id, at, actor, actor_role, action, target, detail)"
            " VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (audit_id, utcnow(), actor, actor_role, action, target,
             json.dumps(detail or {}, ensure_ascii=False, sort_keys=True)),
        )
        cur.close()
        return audit_id

    def list_audit(self, *, action: str | None = None, target: str | None = None,
                   limit: int = 100) -> list[dict]:
        sql, args = "SELECT * FROM audit_log WHERE 1=1", []
        if action:
            sql += " AND action = %s"
            args.append(action)
        if target:
            sql += " AND target = %s"
            args.append(target)
        sql += " ORDER BY audit_id DESC LIMIT %s"
        args.append(int(limit))
        cur = self.conn.cursor()
        cur.execute(sql, tuple(args))
        rows = [_audit_row(r) for r in _rows(cur)]
        cur.close()
        return rows

    def close(self) -> None:
        self.conn.close()


def _parse_dsn(dsn: str) -> dict:
    """支持 postgresql://user:pass@host:port/db 这种 URL 形式。"""
    if dsn.startswith("postgresql://") or dsn.startswith("postgres://"):
        body = dsn.split("://", 1)[1]
        creds, _, hostpart = body.rpartition("@")
        if not creds:
            creds, hostpart = "", body
        user, _, password = creds.partition(":")
        hostport, _, database = hostpart.partition("/")
        host, _, port = hostport.partition(":")
        return {
            "user": user or "postgres",
            "password": password,
            "host": host or "127.0.0.1",
            "port": port or "5432",
            "dbname": database or "postgres",
        }
    # key=value 形式
    out = {}
    for chunk in dsn.split():
        key, _, value = chunk.partition("=")
        out[key] = value
    return out
