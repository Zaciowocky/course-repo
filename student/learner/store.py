"""learner.db 的读写。函数名与 contracts/local-mcp-tools.yaml 的工具名一致，本地 MCP server 与工作台后端共用。

两个进程可能同时写：写操作都在 BEGIN IMMEDIATE 事务里，SQLite 让后来的排队等。
"""
import contextlib
import json
import pathlib
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timezone

import jsonschema
import yaml

from . import profile
from .knowledge import kp_rev

CONTRACTS = pathlib.Path(__file__).resolve().parents[2] / "contracts"
SQL = (CONTRACTS / "learner.sql").read_text(encoding="utf8")
RULES = yaml.safe_load((CONTRACTS / "profile-rules.yaml").read_text(encoding="utf8"))
EVENT_SCHEMA = json.loads((CONTRACTS / "events.schema.json").read_text(encoding="utf8"))
EVENT_FIELDS = list(EVENT_SCHEMA["properties"])
KNOWN_OPS = set(EVENT_SCHEMA["properties"]["op"]["enum"])
MAX_STAY = EVENT_SCHEMA["properties"]["duration_s"]["maximum"]
DB_VERSION = re.search(r"-- version: (\S+)", SQL).group(1)


class LocalError(Exception):
    """带错误码的失败，错误码见 local-mcp-tools.yaml 的 errors。"""

    def __init__(self, code, message):
        super().__init__(f"{code} {message}")
        self.code, self.message = code, message


def utc_now():
    return profile.format_ts(datetime.now(timezone.utc))


def connect(path):
    """打开 learner.db；新文件就按 learner.sql 建表，版本不兼容就拒绝（LOCAL-412-01）。"""
    con = sqlite3.connect(path, timeout=10, isolation_level=None, check_same_thread=False)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA recursive_triggers = ON")
        if not con.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
            try:
                con.executescript(f"BEGIN IMMEDIATE;\n{SQL}\nCOMMIT;")
            except sqlite3.OperationalError:            # 另一个进程刚好先建好了
                if con.in_transaction:
                    con.execute("ROLLBACK")
        row = con.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()
        found = row["value"] if row else None
    except sqlite3.DatabaseError as e:
        con.close()
        raise LocalError("LOCAL-412-01", f"不是能用的 learner.db：{e}") from e
    if found is None or found.split(".")[:2] != DB_VERSION.split(".")[:2]:
        con.close()
        raise LocalError("LOCAL-412-01", f"learner.db 版本 {found}，本程序需要 {DB_VERSION}")
    return con


class Learner:
    def __init__(self, path, knowledge, now=utc_now):
        self.con, self.kps, self.now = connect(path), knowledge, now
        self._lock = threading.RLock()      # 工作台后端会从多个线程调用

    def close(self):
        self.con.close()

    @contextlib.contextmanager
    def writing(self):
        with self._lock:
            self.con.execute("BEGIN IMMEDIATE")
            try:
                yield self.con
            except BaseException:
                self.con.execute("ROLLBACK")
                raise
            self.con.execute("COMMIT")

    # ---------- record_event ----------
    def record_event(self, event):
        event, ignored = self._normalize(event)
        with self.writing() as con:
            if con.execute("SELECT 1 FROM events WHERE event_id = ?", (event["event_id"],)).fetchone():
                return self._event_result(event, duplicate=True, ignored=ignored)
            row = {k: int(v) if isinstance(v, bool) else v for k, v in event.items()}
            con.execute(f"INSERT INTO events ({', '.join(row)}) VALUES ({', '.join(':' + k for k in row)})", row)
            if ignored:                     # 未识别的 op：入库，不参与计算
                return self._event_result(event, ignored=True)
            counted = profile.is_evidence(event, RULES)
            changed = self.recompute(event["kp_id"], "event", event=event if counted else None)
            return self._event_result(event, counted=counted, changed=changed)

    def _normalize(self, event):
        if not isinstance(event, dict):
            raise LocalError("LOCAL-422-01", "事件应为对象")
        event = {k: v for k, v in event.items() if v is not None}
        if isinstance(event.get("duration_s"), int) and event["duration_s"] > MAX_STAY:
            event["duration_s"] = MAX_STAY
        if any(isinstance(v, str) and not v.isprintable() for v in event.values()):      # 正则的 $ 放过结尾换行
            raise LocalError("LOCAL-422-01", "字段里有换行或控制字符")
        op = event.get("op")
        ignored = isinstance(op, str) and op not in KNOWN_OPS and bool(re.fullmatch(r"[a-z][a-z_]{0,31}", op))
        error = next(jsonschema.Draft7Validator(EVENT_SCHEMA).iter_errors({**event, "op": "interact"} if ignored else event), None)
        if error:
            raise LocalError("LOCAL-422-01", f"{'/'.join(map(str, error.path)) or '事件'}：{error.message}")
        event.setdefault("event_id", str(uuid.uuid4()))
        try:
            event["ts"] = profile.format_ts(profile.parse_ts(event["ts"])) if "ts" in event else self.now()
        except (ValueError, OverflowError) as e:
            raise LocalError("LOCAL-422-01", f"ts：{e}") from e
        return event, ignored

    def _event_result(self, event, duplicate=False, ignored=False, counted=False, changed=False):
        row = self.con.execute("SELECT * FROM kp_state WHERE kp_id = ?", (event["kp_id"],)).fetchone()
        state = dict(row) if row else {"kp_id": event["kp_id"], "state": "unseen", "pending": 1, "pending_reason": "few_evidence",
                                       "p_mastery": None, "evidence_count": 0}
        columns = ("kp_id", "state", "pending", "pending_reason", "p_mastery", "evidence_count")
        return {"event_id": event["event_id"], "duplicate": duplicate, "ignored": ignored, "counted_as_evidence": counted,
                "state_changed": changed, "kp_state": {k: state[k] for k in columns}}

    # ---------- 画像重算：在调用方的事务里执行 ----------
    def recompute(self, kp_id, updated_by, event=None, correction_id=None):
        """重放该知识点的全部事件与更正，写回画像；状态或待确认标记变化时写一行 evidence。返回有没有变化。"""
        con, now = self.con, self.now()
        old = con.execute("SELECT * FROM kp_state WHERE kp_id = ?", (kp_id,)).fetchone()
        events, kp = [dict(r) for r in con.execute("SELECT * FROM events WHERE kp_id = ? ORDER BY ts, rowid", (kp_id,))], self.kps.get(kp_id)
        corrections = [dict(r) for r in con.execute("SELECT * FROM corrections WHERE kp_id = ?", (kp_id,))]
        held = old["state"] if old and old["pending_reason"] == "kp_changed" else None
        new, misconceptions = profile.compute(kp, events, corrections, RULES, held)
        new.update(course_version=events[-1]["version"] if events else old["course_version"], kp_rev=kp_rev(kp) if kp else None)
        if event is None and correction_id is None and old:      # 只来了纠结信号：判定结果和它依据的版本原样不动
            new.update({k: old[k] for k in ("state", "pending", "pending_reason", "p_mastery", "course_version", "kp_rev")})
        new.update(kp_id=kp_id, retention=profile.retention(new["last_success_at"], new["half_life_days"], now),
                   prereq_gaps=json.dumps(self._prereq_gaps(kp_id)), updated_at=now, updated_by=updated_by)
        con.execute(f"INSERT INTO kp_state ({', '.join(new)}) VALUES ({', '.join(':' + k for k in new)}) "
                    f"ON CONFLICT (kp_id) DO UPDATE SET {', '.join(f'{k} = excluded.{k}' for k in new if k != 'kp_id')}", new)
        for code, m in misconceptions.items():
            con.execute("INSERT INTO kp_misconceptions (kp_id, code, count, first_seen_at, last_seen_at, status) "
                        "VALUES (:kp_id, :code, :count, :first_seen_at, :last_seen_at, :status) ON CONFLICT (kp_id, code) DO UPDATE "
                        "SET count = excluded.count, first_seen_at = excluded.first_seen_at, "
                        "last_seen_at = excluded.last_seen_at, status = excluded.status", {"kp_id": kp_id, "code": code, **m})
        before = (old["state"], old["pending"]) if old else ("unseen", 1)
        if (new["state"], new["pending"]) == before:
            return False
        self._write_evidence(kp_id, before[0], new, events, event, correction_id, now)
        if new["state"] != before[0]:
            for other, entry in self.kps.items():               # 以它为先修的知识点，先修缺口跟着变
                if kp_id in entry.get("prerequisites", []):
                    con.execute("UPDATE kp_state SET prereq_gaps = ? WHERE kp_id = ?", (json.dumps(self._prereq_gaps(other)), other))
        return True

    def _prereq_gaps(self, kp_id):
        wanted = (self.kps.get(kp_id) or {}).get("prerequisites", [])
        gaps = {r["kp_id"] for r in self.con.execute("SELECT kp_id FROM kp_state WHERE state = 'gap'")}
        return [k for k in wanted if k in gaps]

    def _write_evidence(self, kp_id, state_before, new, events, event, correction_id, now):
        used = {i for r in self.con.execute("SELECT event_ids FROM evidence WHERE kp_id = ?", (kp_id,)) for i in json.loads(r["event_ids"])}
        ids = [e["event_id"] for e in events if profile.is_evidence(e, RULES) and e["event_id"] not in used]
        self.con.execute(
            "INSERT INTO evidence (kp_id, event_ids, correction_id, kind, result, state_before, state_after, pending_after, "
            "p_mastery_after, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (kp_id, json.dumps(ids), correction_id, "correction" if correction_id else event["item_kind"],
             event["result"] if event else None, state_before, new["state"], new["pending"], new["p_mastery"], now))
