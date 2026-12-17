"""仓储层：接口约定 + SQLite 实现。

上层（app.py）只依赖这个接口，换 PostgreSQL 时新增一个实现即可。
表结构见 store/schema.sql。
"""
from __future__ import annotations

import json
import pathlib
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Protocol


def new_audit_id() -> str:
    """按时间可排序的审计 ID：两库都按它倒序，同一秒内也保持写入先后。"""
    return f"AUD-{time.time_ns():020d}-{uuid.uuid4().hex[:6]}"


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


DECK_FIELDS = ("dwell_s", "pack_answers", "pack_correct", "asks", "inserted_views")   # 放映模式每页另报的次数


class Store(Protocol):
    # 账号
    def get_account(self, username: str) -> dict | None: ...
    def create_account(self, *, username: str, role: str, student_id: str | None,
                       name: str | None, class_name: str | None,
                       password_hash: str, salt: str, must_change: int,
                       source: str) -> None: ...
    def list_accounts(self, role: str | None = None) -> list[dict]: ...
    def set_password(self, username: str, password_hash: str, salt: str,
                     must_change: int) -> None: ...
    def touch_login(self, username: str, when: str) -> None: ...

    # 令牌
    def add_token(self, token_hash: str, username: str, role: str,
                  issued_at: str, expires_at: str) -> None: ...
    def get_token(self, token_hash: str) -> dict | None: ...
    def revoke_token(self, token_hash: str) -> None: ...

    # 上报
    def add_report(self, report: dict, student_id: str, received_at: str) -> bool: ...
    def latest_per_student(self) -> list[dict]: ...
    def content_gap_students(self) -> list[dict]: ...
    def reading_view(self, course_id: str) -> list[dict]: ...

    # 其它
    def add_issue(self, issue: dict) -> None: ...
    def list_issues(self, status: str) -> list[dict]: ...
    def list_announcements(self, course_id: str) -> list[dict]: ...
    def ping(self) -> bool: ...

    # 审计
    def add_audit(self, *, actor: str, actor_role: str, action: str,
                  target: str | None, detail: dict | None = None) -> str: ...
    def list_audit(self, *, action: str | None = None, target: str | None = None,
                   limit: int = 100) -> list[dict]: ...

    # 课程版本
    def add_course_version(self, *, course_id: str, tag: str, changelog: str,
                           migration_required: bool, published_by: str) -> bool: ...
    def list_course_versions(self, course_id: str) -> list[dict]: ...

    # 求助处理
    def set_issue_status(self, issue_id: str, *, status: str, reply: str | None,
                         replied_by: str) -> bool: ...
    def list_student_issues(self, student_id: str) -> list[dict]: ...


class SqliteStore:
    """单文件 SQLite；测试用临时文件，生产可换 PostgreSQL 实现。"""

    def __init__(self, path: str | pathlib.Path):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        schema = (pathlib.Path(__file__).parent / "schema.sql").read_text(encoding="utf8")
        self.conn.executescript(schema)
        self.conn.commit()

    # ---------- 账号 ----------
    def get_account(self, username: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM accounts WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None

    def create_account(self, *, username: str, role: str, student_id: str | None,
                       name: str | None, class_name: str | None,
                       password_hash: str, salt: str, must_change: int,
                       source: str) -> None:
        self.conn.execute(
            "INSERT INTO accounts (username, role, student_id, name, class_name, password_hash,"
            " salt, must_change, source, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (username, role, student_id, name, class_name, password_hash, salt,
             must_change, source, utcnow()),
        )
        self.conn.commit()

    def list_accounts(self, role: str | None = None) -> list[dict]:
        sql = "SELECT * FROM accounts"
        args: tuple = ()
        if role:
            sql += " WHERE role = ?"
            args = (role,)
        return [dict(r) for r in self.conn.execute(sql + " ORDER BY username", args)]

    def set_password(self, username: str, password_hash: str, salt: str, must_change: int) -> None:
        self.conn.execute(
            "UPDATE accounts SET password_hash = ?, salt = ?, must_change = ? WHERE username = ?",
            (password_hash, salt, must_change, username),
        )
        self.conn.commit()

    def touch_login(self, username: str, when: str) -> None:
        self.conn.execute("UPDATE accounts SET last_login_at = ? WHERE username = ?", (when, username))
        self.conn.commit()

    # ---------- 令牌 ----------
    def add_token(self, token_hash: str, username: str, role: str,
                  issued_at: str, expires_at: str) -> None:
        self.conn.execute(
            "INSERT INTO tokens (token_hash, username, role, issued_at, expires_at)"
            " VALUES (?,?,?,?,?)",
            (token_hash, username, role, issued_at, expires_at),
        )
        self.conn.commit()

    def get_token(self, token_hash: str) -> dict | None:
        row = self.conn.execute(
            "SELECT t.*, a.student_id, a.name, a.must_change FROM tokens t"
            " LEFT JOIN accounts a ON a.username = t.username WHERE t.token_hash = ?",
            (token_hash,),
        ).fetchone()
        return dict(row) if row else None

    def revoke_token(self, token_hash: str) -> None:
        self.conn.execute("UPDATE tokens SET revoked = 1 WHERE token_hash = ?", (token_hash,))
        self.conn.commit()

    # ---------- 上报 ----------
    def add_report(self, report: dict, student_id: str, received_at: str) -> bool:
        """写入上报与其明细；report_id 重复时返回 False（靠主键去重）。"""
        try:
            self.conn.execute(
                "INSERT INTO reports (report_id, student_id, course_id, course_version,"
                " session_id, tier, period_from, period_to, schema_version, received_at, payload)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    report["report_id"], student_id, report["course_id"],
                    report["course_version"], report["session_id"], report["tier"],
                    report["period"]["from"], report["period"]["to"],
                    report["schema_version"], received_at,
                    json.dumps(report, ensure_ascii=False),
                ),
            )
        except sqlite3.IntegrityError:
            self.conn.rollback()
            return False

        for stat in report.get("kp_stats", []):
            self.conn.execute(
                "INSERT INTO kp_stats (report_id, kp_id, state, mastery_band, attempts,"
                " correct_alone, correct_with_hint, wrong, hint_level_max, transfer_attempts,"
                " transfer_correct, questions, questions_open, reviews_due, reviews_done, duration_s)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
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
                self.conn.execute(
                    "INSERT INTO misconceptions (report_id, kp_id, code, count) VALUES (?,?,?,?)",
                    (report["report_id"], stat["kp_id"], mis["code"], mis["count"]),
                )
        for gap in report.get("content_gaps", []):
            self.conn.execute(
                "INSERT INTO content_gaps (report_id, page_id, kp_id, count) VALUES (?,?,?,?)",
                (report["report_id"], gap["page_id"], gap["kp_id"], gap["count"]),
            )
        self.conn.commit()
        return True

    def latest_per_student(self) -> list[dict]:
        """每名学生、每个知识点只取 period_to 最新、同日期后到的一条。"""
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
            )
            WHERE rn = 1
        """
        rows = [dict(r) for r in self.conn.execute(sql)]
        if not rows:
            return rows
        report_ids = tuple({r["report_id"] for r in rows})
        placeholders = ",".join("?" * len(report_ids))
        misc: dict[tuple[str, str], list[dict]] = {}
        for m in self.conn.execute(
            f"SELECT report_id, kp_id, code, count FROM misconceptions WHERE report_id IN ({placeholders})",
            report_ids,
        ):
            misc.setdefault((m["report_id"], m["kp_id"]), []).append(
                {"code": m["code"], "count": m["count"]}
            )
        for row in rows:
            row["misconceptions"] = misc.get((row["report_id"], row["kp_id"]), [])
        return rows

    def content_gap_students(self) -> list[dict]:
        sql = """
            SELECT cg.page_id,
                   COUNT(DISTINCT r.student_id) AS students,
                   SUM(cg.count) AS mentions
            FROM content_gaps cg
            JOIN reports r ON r.report_id = cg.report_id
            GROUP BY cg.page_id
            ORDER BY cg.page_id
        """
        return [dict(r) for r in self.conn.execute(sql)]

    def reading_view(self, course_id: str) -> list[dict]:
        """纯阅读页的展开/浏览统计：取每名学生最新一份报告里的 reading.pages。"""
        rows = self.conn.execute(
            "SELECT student_id, payload FROM reports WHERE course_id = ? ORDER BY received_at", (course_id,)
        ).fetchall()
        latest = {row["student_id"]: row["payload"] for row in rows}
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
        self.conn.execute(
            "INSERT INTO issues (issue_id, student_id, course_id, kp_id, question, context,"
            " status, created_at) VALUES (?,?,?,?,?,?,?,?)",
            (
                issue["issue_id"], issue["student_id"], issue["course_id"], issue["kp_id"],
                issue["question"], json.dumps(issue.get("context", {}), ensure_ascii=False),
                issue["status"], issue["created_at"],
            ),
        )
        self.conn.commit()

    def list_issues(self, status: str) -> list[dict]:
        rows = self.conn.execute(ISSUE_SELECT + " WHERE i.status = ? ORDER BY i.created_at",
                                 (status,))
        return [_issue_row(dict(r)) for r in rows]

    def list_student_issues(self, student_id: str) -> list[dict]:
        rows = self.conn.execute(ISSUE_SELECT + " WHERE i.student_id = ? ORDER BY i.created_at",
                                 (student_id,))
        return [_issue_row(dict(r)) for r in rows]

    def set_issue_status(self, issue_id: str, *, status: str, reply: str | None,
                         replied_by: str) -> bool:
        now = utcnow()
        cur = self.conn.execute(
            "UPDATE issues SET status = ?, resolved_at = ? WHERE issue_id = ?",
            (status, now if status == "resolved" else None, issue_id))
        if cur.rowcount == 0:
            self.conn.rollback()
            return False
        if reply:
            self.conn.execute(
                "INSERT INTO issue_replies (issue_id, reply, replied_by, replied_at)"
                " VALUES (?,?,?,?) ON CONFLICT (issue_id) DO UPDATE SET"
                " reply = excluded.reply, replied_by = excluded.replied_by,"
                " replied_at = excluded.replied_at",
                (issue_id, reply, replied_by, now))
        self.conn.commit()
        return True

    def add_announcement(self, item: dict) -> None:
        self.conn.execute(
            "INSERT INTO announcements (id, course_id, title, body, tag, published_at)"
            " VALUES (?,?,?,?,?,?)",
            (item["id"], item["course_id"], item["title"], item["body"],
             item.get("tag"), item["published_at"]),
        )
        self.conn.commit()

    def list_announcements(self, course_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM announcements WHERE course_id = ? ORDER BY published_at DESC",
            (course_id,),
        )
        return [dict(r) for r in rows]

    def reset_all(self) -> None:
        """测试用：清空所有业务表。"""
        for table in ("misconceptions", "content_gaps", "kp_stats", "reports",
                      "issues", "issue_replies", "announcements", "tokens", "accounts",
                      "audit_log", "course_versions"):
            self.conn.execute(f"DELETE FROM {table}")
        self.conn.commit()

    def ping(self) -> bool:
        self.conn.execute("SELECT 1").fetchone()
        return True

    def count_accounts(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]

    # ---------- 数据主体权利（导出 / 删除） ----------
    def export_student(self, student_id: str) -> dict | None:
        account = self.conn.execute(
            "SELECT student_id, username, name, class_name, source, created_at, last_login_at"
            " FROM accounts WHERE student_id = ?", (student_id,)
        ).fetchone()
        if not account:
            return None
        reports = [
            json.loads(r["payload"]) for r in self.conn.execute(
                "SELECT payload FROM reports WHERE student_id = ? ORDER BY received_at",
                (student_id,))
        ]
        issues = [dict(r) for r in self.conn.execute(
            "SELECT issue_id, course_id, kp_id, question, status, created_at"
            " FROM issues WHERE student_id = ? ORDER BY created_at", (student_id,))]
        return {"student": dict(account), "reports": reports, "issues": issues}

    def delete_student_data(self, student_id: str) -> dict:
        counts = {}
        report_ids = [r["report_id"] for r in self.conn.execute(
            "SELECT report_id FROM reports WHERE student_id = ?", (student_id,))]
        for table in ("misconceptions", "content_gaps", "kp_stats"):
            n = 0
            for rid in report_ids:
                cur = self.conn.execute(f"DELETE FROM {table} WHERE report_id = ?", (rid,))
                n += cur.rowcount
            counts[table] = n
        counts["reports"] = self.conn.execute(
            "DELETE FROM reports WHERE student_id = ?", (student_id,)).rowcount
        self.conn.execute(
            "DELETE FROM issue_replies WHERE issue_id IN"
            " (SELECT issue_id FROM issues WHERE student_id = ?)", (student_id,))
        counts["issues"] = self.conn.execute(
            "DELETE FROM issues WHERE student_id = ?", (student_id,)).rowcount
        self.conn.commit()
        return counts

    def delete_account(self, username: str) -> bool:
        self.conn.execute("DELETE FROM tokens WHERE username = ?", (username,))
        cur = self.conn.execute("DELETE FROM accounts WHERE username = ?", (username,))
        self.conn.commit()
        return cur.rowcount > 0

    # ---------- 课程版本 ----------
    def add_course_version(self, *, course_id: str, tag: str, changelog: str,
                           migration_required: bool, published_by: str) -> bool:
        try:
            self.conn.execute(
                "INSERT INTO course_versions (course_id, tag, changelog, migration_required,"
                " published_at, published_by, ord) VALUES (?,?,?,?,?,?,?)",
                (course_id, tag, changelog, int(bool(migration_required)), utcnow(),
                 published_by, time.time_ns()))
        except sqlite3.IntegrityError:
            self.conn.rollback()
            return False
        self.conn.commit()
        return True

    def list_course_versions(self, course_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT course_id, tag, changelog, migration_required, published_at, published_by"
            " FROM course_versions WHERE course_id = ? ORDER BY ord", (course_id,))
        return [_version_row(dict(r)) for r in rows]

    # ---------- 审计 ----------
    def add_audit(self, *, actor: str, actor_role: str, action: str,
                  target: str | None, detail: dict | None = None) -> str:
        audit_id = new_audit_id()
        self.conn.execute(
            "INSERT INTO audit_log (audit_id, at, actor, actor_role, action, target, detail)"
            " VALUES (?,?,?,?,?,?,?)",
            (audit_id, utcnow(), actor, actor_role, action, target,
             json.dumps(detail or {}, ensure_ascii=False, sort_keys=True)),
        )
        self.conn.commit()
        return audit_id

    def list_audit(self, *, action: str | None = None, target: str | None = None,
                   limit: int = 100) -> list[dict]:
        sql, args = "SELECT * FROM audit_log WHERE 1=1", []
        if action:
            sql += " AND action = ?"
            args.append(action)
        if target:
            sql += " AND target = ?"
            args.append(target)
        sql += " ORDER BY audit_id DESC LIMIT ?"
        args.append(int(limit))
        return [_audit_row(dict(r)) for r in self.conn.execute(sql, args)]

    def close(self) -> None:
        self.conn.close()


ISSUE_SELECT = (
    "SELECT i.*, r.reply, r.replied_by, r.replied_at FROM issues i"
    " LEFT JOIN issue_replies r ON r.issue_id = i.issue_id"
)


def _issue_row(row: dict) -> dict:
    row["context"] = json.loads(row.get("context") or "{}")
    return row


def _version_row(row: dict) -> dict:
    row["migration_required"] = bool(row["migration_required"])
    return row


def _audit_row(row: dict) -> dict:
    row["detail"] = json.loads(row.get("detail") or "{}")
    return row
