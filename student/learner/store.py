"""learner.db 的读写。函数名与 contracts/local-mcp-tools.yaml 的工具名一致，本地 MCP server 与工作台后端共用。

两个进程可能同时写：写操作都在 BEGIN IMMEDIATE 事务里，SQLite 让后来的排队等。
每次写完在 learner.db 旁边存一份画像快照 profile.json（任务书 4.3），学伴读快照即可。
"""
import contextlib
import json
import logging
import os
import pathlib
import re
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone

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
ADDED_COLUMNS = [("events", "overlay_id", "TEXT")]               # 0.1.0 之后新增的列（learner.sql 里标了“新增”）
JSON_COLUMNS = set(re.findall(r"json_valid\((\w+)\)", SQL))     # 存 JSON 文本的列，读出时还原
TOOLS = {t["name"]: t for t in yaml.safe_load((CONTRACTS / "local-mcp-tools.yaml").read_text(encoding="utf8"))["tools"]}
KINDS = TOOLS["update_strategy"]["input"]["properties"]["kind"]["enum"]                  # 讲法类型
CHOICES = {"goal": ["pass", "understand", "build"], "depth": ["overview", "standard", "deep"], "pace": ["slow", "normal", "fast"]}   # learner.sql
BASIC = ["goal", "depth", "prior_self", "explain_pref", "pace", "minutes_per_sitting"]  # 初问卷的几项（不含上报授权）
MEMORIES = {"mistakes": "mistakes", "qa": "qa_memory", "strategies": "strategies", "sessions": "sessions"}
SNAPSHOT_VERSION = "profile.v0.1"
log = logging.getLogger("learner")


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
    try:
        _add_columns(con)
    except sqlite3.DatabaseError as e:
        con.close()
        raise LocalError("LOCAL-412-01", f"learner.db 升级到 {DB_VERSION} 没成功：{e}") from e
    return con


def _add_columns(con):
    """旧版本建的 learner.db 缺后来新增的列：补上，已有的记录不动。另一个进程可能同时在补，所以拿到写锁后再看一遍。"""
    missing = lambda: [(t, c, kind) for t, c, kind in ADDED_COLUMNS   # noqa: E731
                       if c not in {r["name"] for r in con.execute(f"PRAGMA table_info({t})")}]
    if not missing():
        return
    con.execute("BEGIN IMMEDIATE")
    try:
        for table, column, kind in missing():
            con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
        con.execute("UPDATE meta SET value = ? WHERE key = 'schema_version'", (DB_VERSION,))
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")


class Learner:
    def __init__(self, path, knowledge, now=utc_now, tz=None):
        """tz：学生本机时区，算“今天”用；None = 跟随系统。"""
        self.con, self.kps, self.now, self.tz = connect(path), knowledge, now, tz
        self._lock = threading.RLock()      # 工作台后端会从多个线程调用
        self.snapshot_path = None if str(path) == ":memory:" else pathlib.Path(path).with_name("profile.json")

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
            self._snapshot()

    def _snapshot(self):
        """写完存一份 profile.json，先写临时文件再改名；写不成只记日志，不影响 learner.db，下次写完再存。"""
        if self.snapshot_path is None:
            return
        tmp = self.snapshot_path.with_name(f".profile-{uuid.uuid4().hex}.tmp")
        try:
            tmp.write_text(json.dumps(self.profile_snapshot(), ensure_ascii=False, indent=1), encoding="utf8")
            os.replace(tmp, self.snapshot_path)
        except Exception as e:                  # 快照只是 learner.db 的副本，出什么错都不能让已提交的写入报错
            log.warning("profile.json 没存成（%s）", e)
            tmp.unlink(missing_ok=True)

    def profile_snapshot(self):
        """画像快照：基础画像（初问卷）、各知识点（还没记录的也列出）、各课节。只有判断和统计，没有聊天原文和题干。"""
        rows = {r["kp_id"]: r for r in self.get_kp_state()["items"]}
        kps = [rows.pop(k, None) or {**self._blank(k), "misconceptions_active": []} for k in sorted(self.kps)] + list(rows.values())
        return {"version": SNAPSHOT_VERSION, "generated_at": self.now(), "student": self.get_profile(), "kps": kps,
                "lessons": self._rows("SELECT * FROM lesson_state ORDER BY course_id, session_id")}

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
            counted = any(e["event_id"] == event["event_id"] for e in self._evidence(event["kp_id"]))
            changed = self.recompute(event["kp_id"], "event", event=event if counted else None)
            if counted:
                self._settle_strategies(event)
            self._update_lesson(event)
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
        event["ts"] = self._utc(event["ts"], "ts") if "ts" in event else self.now()
        return event, ignored

    @staticmethod
    def _utc(text, field):
        try:
            return profile.format_ts(profile.parse_ts(text))
        except (ValueError, OverflowError) as e:
            raise LocalError("LOCAL-422-01", f"{field}：{e}") from e

    def _event_result(self, event, duplicate=False, ignored=False, counted=False, changed=False):
        row = self.con.execute("SELECT * FROM kp_state WHERE kp_id = ?", (event["kp_id"],)).fetchone()
        state = dict(row) if row else {"kp_id": event["kp_id"], "state": "unseen", "pending": 1, "pending_reason": "few_evidence",
                                       "p_mastery": None, "evidence_count": 0}
        columns = ("kp_id", "state", "pending", "pending_reason", "p_mastery", "evidence_count")
        return {"event_id": event["event_id"], "duplicate": duplicate, "ignored": ignored, "counted_as_evidence": counted,
                "state_changed": changed, "kp_state": {k: state[k] for k in columns}}

    def _kp_events(self, kp_id):
        return self._rows("SELECT * FROM events WHERE kp_id = ? ORDER BY ts, rowid", kp_id)

    def _evidence(self, kp_id):
        """这个知识点算数的作答，按发生先后。"""
        return profile.evidence(self._kp_events(kp_id), RULES)

    # ---------- 画像重算：在调用方的事务里执行 ----------
    def recompute(self, kp_id, updated_by, event=None, correction_id=None):
        """重放该知识点的全部事件与更正，写回画像；状态或待确认标记变化时写一行 evidence。返回有没有变化。"""
        con, now = self.con, self.now()
        old = con.execute("SELECT * FROM kp_state WHERE kp_id = ?", (kp_id,)).fetchone()
        events, kp = self._kp_events(kp_id), self.kps.get(kp_id)
        corrections = [dict(r) for r in con.execute("SELECT * FROM corrections WHERE kp_id = ?", (kp_id,))]
        changed = old is not None and old["pending_reason"] == "kp_changed"     # 改版待复核：新版本上有效作答一次才解除
        valid = profile.evidence(events, RULES)
        rechecked = changed and any(e["version"].lstrip("v") == old["course_version"].lstrip("v") for e in valid)   # 版本号带不带 v 都算同一个
        held = old["state"] if changed and not rechecked else None
        new, misconceptions = profile.compute(kp, events, corrections, RULES, held)
        version = old["course_version"] if held is not None or not events else events[-1]["version"]   # 待复核时记着要在哪个版本上复核
        new.update(course_version=version, kp_rev=kp_rev(kp) if kp else None)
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
        ids = [e["event_id"] for e in profile.evidence(events, RULES) if e["event_id"] not in used]
        self.con.execute(
            "INSERT INTO evidence (kp_id, event_ids, correction_id, kind, result, state_before, state_after, pending_after, "
            "p_mastery_after, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (kp_id, json.dumps(ids), correction_id, "correction" if correction_id else event["item_kind"],
             event["result"] if event else None, state_before, new["state"], new["pending"], new["p_mastery"], now))

    # ---------- 事件带来的其他更新 ----------
    def _update_lesson(self, event):
        if "session_id" not in event:
            return
        key, ts = (event["course_id"], event["session_id"]), event["ts"]
        self.con.execute("INSERT OR IGNORE INTO lesson_state (course_id, session_id, pinned_version, started_at, updated_at) "
                         "VALUES (?, ?, ?, ?, ?)", (*key, event["version"], ts, ts))
        row = self.con.execute("SELECT * FROM lesson_state WHERE course_id = ? AND session_id = ?", key).fetchone()
        late = ts < row["updated_at"]                           # 补发的旧事件不把“当前位置”往回拨
        status, sets = json.loads(row["activity_status"]), {"updated_at": max(ts, row["updated_at"])}
        if event["op"] == "page_enter" and not late:
            sets["current_page_id"] = event.get("page_id")
            stack = json.loads(row["return_stack"])
            if stack and stack[-1]["page_id"] == event.get("page_id"):      # 补习完回到了该回的页：出栈
                sets["return_stack"] = json.dumps(stack[:-1])
        if event["op"] == "answer" and "activity_id" in event:
            if status.get(event["activity_id"]) != "done":
                status[event["activity_id"]] = "done" if event.get("done") else "doing"
            sets["activity_status"] = json.dumps(status, ensure_ascii=False)
            if not late:
                sets["current_activity_id"] = event["activity_id"]
        self.con.execute(f"UPDATE lesson_state SET {', '.join(f'{k} = ?' for k in sets)} WHERE course_id = ? AND session_id = ?",
                         (*sets.values(), *key))

    # ---------- 工具的输入与读取 ----------
    def _input(self, tool, args):
        """按 local-mcp-tools.yaml 的 input 校验，补上默认值。"""
        schema = TOOLS[tool]["input"]
        error = next(jsonschema.Draft7Validator(schema).iter_errors(args), None)
        if error:
            raise LocalError("LOCAL-422-01", f"{'/'.join(map(str, error.path)) or tool}：{error.message}")
        return {**{k: v["default"] for k, v in schema["properties"].items() if "default" in v}, **args}

    def _rows(self, sql, *params):
        with self._lock:
            rows = self.con.execute(sql, params).fetchall()
        return [{k: json.loads(r[k]) if k in JSON_COLUMNS and r[k] is not None else r[k] for k in r.keys()} for r in rows]

    # ---------- 画像查询 ----------
    def get_kp_state(self, **args):
        ids = self._input("get_kp_state", args).get("kp_ids")
        rows = {r["kp_id"]: r for r in self._rows("SELECT * FROM kp_state ORDER BY kp_id")}
        active = self._rows("SELECT kp_id, code, count, last_seen_at FROM kp_misconceptions WHERE status = 'active' ORDER BY last_seen_at")
        items = [rows.get(k) or self._blank(k) for k in ids] if ids else list(rows.values())
        for item in items:
            item["misconceptions_active"] = [{k: m[k] for k in ("code", "count", "last_seen_at")} for m in active if m["kp_id"] == item["kp_id"]]
        return {"items": items}

    def _blank(self, kp_id):
        """还没有任何记录的知识点：没有事件可重放，就是 unseen、待确认。"""
        kp = self.kps.get(kp_id)
        return {**profile.compute(kp, [], [], RULES)[0], "kp_id": kp_id, "course_version": None, "kp_rev": kp_rev(kp) if kp else None,
                "retention": None, "prereq_gaps": self._prereq_gaps(kp_id), "updated_at": None, "updated_by": None}

    def list_uncertain(self, **args):
        """待确认的知识点：当前课节优先，其次有效证据少的优先。传了 session_id 就只看这一课节。"""
        a = self._input("list_uncertain", args)
        session_of = lambda r: (self.kps.get(r["kp_id"]) or {}).get("session")       # noqa: E731
        latest = self._rows("SELECT session_id FROM lesson_state ORDER BY updated_at DESC LIMIT 1")
        current = a.get("session_id") or (latest[0]["session_id"] if latest else None)
        rows = [r for r in self._rows("SELECT kp_id, state, pending_reason, evidence_count, p_mastery FROM kp_state WHERE pending = 1")
                if r["kp_id"].split("-")[1] == a.get("course_id", r["kp_id"].split("-")[1])
                and session_of(r) == a.get("session_id", session_of(r))]
        rows.sort(key=lambda r: (session_of(r) != current, r["evidence_count"], r["kp_id"]))
        return {"items": rows[:a["limit"]]}

    def get_prereq_gaps(self, **args):
        """沿先修关系往上查 depth 层，返回没学、有缺口或还待确认的；同一知识点只按最近的一层报一次。"""
        a = self._input("get_prereq_gaps", args)
        states = {r["kp_id"]: r for r in self._rows("SELECT kp_id, state, pending, p_mastery FROM kp_state")}
        gaps, seen, layer = [], {a["kp_id"]}, [a["kp_id"]]
        for depth in range(1, a["depth"] + 1):
            layer = [p for k in layer for p in (self.kps.get(k) or {}).get("prerequisites", [])]
            layer = [p for p in dict.fromkeys(layer) if p not in seen]
            seen.update(layer)
            for p in layer:
                s = states.get(p) or {"kp_id": p, "state": "unseen", "pending": 1, "p_mastery": None}
                if s["state"] in ("unseen", "gap") or s["pending"]:
                    gaps.append({**s, "depth": depth})
        return {"kp_id": a["kp_id"], "gaps": gaps}

    def get_lesson_state(self, **args):
        a = self._input("get_lesson_state", args)
        rows = self._rows("SELECT * FROM lesson_state WHERE course_id = ? AND session_id = ?", a["course_id"], a["session_id"])
        return {"lesson": rows[0] if rows else None}

    # ---------- 学生更正（profile-rules.yaml 的 corrections） ----------
    def apply_correction(self, **args):
        a = self._input("apply_correction", args)
        with self.writing() as con:
            cid = self._open_correction(a) if a["action"] == "open" else self._resolve_correction(a)
            c = con.execute("SELECT kp_id, status FROM corrections WHERE id = ?", (cid,)).fetchone()
            state = con.execute("SELECT kp_id, state, pending, pending_reason, p_mastery FROM kp_state WHERE kp_id = ?", (c["kp_id"],))
            return {"correction_id": cid, "status": c["status"], "probe_required": c["status"] == "pending", "kp_state": dict(state.fetchone())}

    def _open_correction(self, a):
        kp_id, now = a["kp_id"], self.now()
        if not self.con.execute("SELECT 1 FROM kp_state WHERE kp_id = ?", (kp_id,)).fetchone():
            raise LocalError("LOCAL-404-01", f"{kp_id} 还没有学习记录，没有可更正的判断")
        if a["direction"] == "higher":
            waiting = self.con.execute("SELECT id FROM corrections WHERE kp_id = ? AND status = 'pending'", (kp_id,)).fetchone()
            if waiting:                     # 已经在等验证题：不重复发起
                return waiting["id"]
        status, resolved_at = ("accepted", now) if a["direction"] == "lower" else ("pending", None)
        cid = self.con.execute("INSERT INTO corrections (kp_id, direction, reason, status, created_at, resolved_at) VALUES (?, ?, ?, ?, ?, ?)",
                               (kp_id, a["direction"], a.get("reason"), status, now, resolved_at)).lastrowid
        self.recompute(kp_id, "correction", correction_id=cid)
        return cid

    def _resolve_correction(self, a):
        c = self.con.execute("SELECT * FROM corrections WHERE id = ?", (a["correction_id"],)).fetchone()
        probe = self.con.execute("SELECT * FROM events WHERE event_id = ?", (a["probe_event_id"],)).fetchone()
        if c is None or probe is None:
            raise LocalError("LOCAL-404-01", "更正或验证题作答不存在")
        if c["status"] != "pending":
            raise LocalError("LOCAL-409-01", f"更正 {c['id']} 已经结束（{c['status']}）")
        probe = dict(probe)
        if probe["kp_id"] != c["kp_id"] or probe["ts"] < c["created_at"] or not profile.is_evidence(probe, RULES):
            raise LocalError("LOCAL-422-01", "验证题须是更正之后、同一知识点上的有效作答")
        status = "accepted" if profile.is_independent(probe, RULES) else "rejected"
        self.con.execute("UPDATE corrections SET probe_activity_id = ?, probe_item_hash = ?, probe_event_id = ?, probe_result = ?, "
                         "status = ?, resolved_at = ? WHERE id = ?", (probe["activity_id"], probe["item_hash"], probe["event_id"],
                                                                       probe["result"], status, self.now(), c["id"]))
        self.recompute(c["kp_id"], "correction", event=probe, correction_id=c["id"])
        return c["id"]

    # ---------- 错题本（profile-rules.yaml 的 review） ----------
    def _event(self, event_id):
        row = self.con.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
        if row is None:
            raise LocalError("LOCAL-404-01", f"作答事件 {event_id} 不存在")
        return dict(row)

    def _due_after(self, ts, box):
        return profile.format_ts(profile.parse_ts(ts) + timedelta(days=RULES["review"]["box_intervals_days"][box - 1]))

    def _today(self):
        """学生本机时区的今天，换成库里的 UTC 时间串：[今天零点, 明天零点)。"""
        start = profile.parse_ts(self.now()).astimezone(self.tz).replace(hour=0, minute=0, second=0, microsecond=0)
        return profile.format_ts(start), profile.format_ts(start + timedelta(days=1))

    def add_mistake(self, **args):
        """新错题进第 1 盒；同一道题再错只累加次数、回第 1 盒。排期从出错那次作答的时间算起。
        首次出错的那次作答再记一遍不重复累加（课件和补充里的题，工作台判错时已经记过）。"""
        a = self._input("add_mistake", args)
        item, now = a["item"], self.now()
        with self.writing() as con:
            source = self._event(a["source_event_id"])
            if source["kp_id"] != a["kp_id"]:
                raise LocalError("LOCAL-422-01", "source_event_id 不是这个知识点上的作答")
            due = self._due_after(source["ts"], 1)
            old = con.execute("SELECT id, source_event_id FROM mistakes WHERE kp_id = ? AND activity_id IS ? AND item_hash IS ?",
                              (a["kp_id"], item.get("activity_id"), item.get("item_hash"))).fetchone()
            if old and old["source_event_id"] == source["event_id"]:
                mid = old["id"]
            elif old:
                con.execute("UPDATE mistakes SET wrong_count = wrong_count + 1, box = 1, box5_streak = 0, status = 'active', next_review_at = ?, "
                            "student_answer = coalesce(?, student_answer), misconception = coalesce(?, misconception), "
                            "hint_level = coalesce(?, hint_level), updated_at = ? WHERE id = ?",
                            (due, a.get("student_answer"), a.get("misconception"), a.get("hint_level"), now, old["id"]))
                mid = old["id"]
            else:
                mid = con.execute(
                    "INSERT INTO mistakes (kp_id, activity_id, item_hash, stem_snapshot, student_answer, answer_ref, judged_by, misconception, "
                    "hint_level, first_wrong_at, next_review_at, source_event_id, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (a["kp_id"], item.get("activity_id"), item.get("item_hash"), a["stem_snapshot"], a.get("student_answer"), a.get("answer_ref"),
                     a["judged_by"], a.get("misconception"), a.get("hint_level"), source["ts"], due, source["event_id"], now)).lastrowid
            m = con.execute("SELECT wrong_count, box, next_review_at FROM mistakes WHERE id = ?", (mid,)).fetchone()
            return {"mistake_id": mid, "created": old is None, **dict(m)}

    def list_due_reviews(self, **args):
        """今天到期的错题。排序：拖过期的 → 知识点掌握概率低的 → 误区犯得多的。今天做过的复习计入每日上限。"""
        a = self._input("list_due_reviews", args)
        start, end = self._today()
        done = self._rows("SELECT count(*) AS n FROM events WHERE op = 'answer' AND item_kind = 'review' AND ts >= ? AND ts < ?", start, end)[0]["n"]
        remaining = max(0, RULES["review"]["daily_max"] - done)
        rows = [r for r in self._rows(
            "SELECT m.id, m.kp_id, m.activity_id, m.item_hash, m.stem_snapshot, m.answer_ref, m.misconception, m.box, m.next_review_at, "
            "s.p_mastery, coalesce(c.count, 0) AS recur FROM mistakes m LEFT JOIN kp_state s ON s.kp_id = m.kp_id "
            "LEFT JOIN kp_misconceptions c ON c.kp_id = m.kp_id AND c.code = m.misconception "
            "WHERE m.status = 'active' AND m.next_review_at < ?", end) if r["kp_id"].split("-")[1] == a.get("course_id", r["kp_id"].split("-")[1])]
        rows.sort(key=lambda r: (r["next_review_at"] >= start, r["p_mastery"] or 0, -r["recur"], r["next_review_at"], r["id"]))
        items = [{k: v for k, v in r.items() if k != "recur"} for r in rows[:min(a["limit"], remaining)]]
        return {"items": items, "done_today": done, "remaining_today": remaining}

    def record_review(self, **args):
        """复习变式题做完后换盒：独立做对升一盒，否则回第 1 盒；第 5 盒连续做对满数标记已掌握。"""
        a = self._input("record_review", args)
        with self.writing() as con:
            m = con.execute("SELECT * FROM mistakes WHERE id = ?", (a["mistake_id"],)).fetchone()
            if m is None:
                raise LocalError("LOCAL-404-01", f"错题 {a['mistake_id']} 不存在")
            e = self._event(a["event_id"])
            if m["status"] != "active":
                raise LocalError("LOCAL-409-01", f"错题 {m['id']} 已经掌握")
            if e["kp_id"] != m["kp_id"] or e["item_kind"] != "review" or not profile.is_evidence(e, RULES):
                raise LocalError("LOCAL-422-01", "复习作答须是同一知识点上 item_kind = review 的有效作答")
            if profile.is_independent(e, RULES):
                box, streak = min(m["box"] + 1, 5), m["box5_streak"] + 1 if m["box"] == 5 else 0
            else:
                box, streak = 1, 0
            mastered = streak >= RULES["review"]["mastered_after_box5_correct"]
            con.execute("UPDATE mistakes SET box = ?, box5_streak = ?, status = ?, next_review_at = ?, updated_at = ? WHERE id = ?",
                        (box, streak, "mastered" if mastered else "active", None if mastered else self._due_after(e["ts"], box), self.now(), m["id"]))
            return {"mistake": dict(con.execute("SELECT id, box, box5_streak, status, next_review_at FROM mistakes WHERE id = ?", (m["id"],)).fetchone())}

    # ---------- 问答记忆 ----------
    def add_qa(self, **args):
        """不传 qa_id 新建一条；传了就只更新给出的字段。学生原话不经这里。"""
        a = self._input("add_qa", args)
        cols = {k: a[k] for k in ("kp_id", "page_id", "question_summary", "answer_summary", "followup_result", "mistake_id") if k in a}
        if "resolved" in a:
            cols["resolved"] = int(a["resolved"])
        if "struggle" in a:
            cols["struggle"] = json.dumps(a["struggle"])
        if "followup" in a:
            cols.update(followup_activity_id=a["followup"].get("activity_id"), followup_item_hash=a["followup"].get("item_hash"))
        now = self.now()
        with self.writing() as con:
            if "mistake_id" in a and not con.execute("SELECT 1 FROM mistakes WHERE id = ?", (a["mistake_id"],)).fetchone():
                raise LocalError("LOCAL-404-01", f"错题 {a['mistake_id']} 不存在")
            if "qa_id" not in a:
                cols.update(created_at=now, updated_at=now)
                return {"qa_id": con.execute(f"INSERT INTO qa_memory ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", list(cols.values())).lastrowid}
            cols["updated_at"] = now
            if not con.execute(f"UPDATE qa_memory SET {', '.join(f'{k} = ?' for k in cols)} WHERE id = ?", (*cols.values(), a["qa_id"])).rowcount:
                raise LocalError("LOCAL-404-01", f"问答 {a['qa_id']} 不存在")
            return {"qa_id": a["qa_id"]}

    def search_memory(self, **args):
        """按知识点、摘要里的子串查四个记忆库，各取最新的 limit 条。没有文字列的讲法记忆不按 text 过滤。"""
        a = self._input("search_memory", args)
        kinds = {"mistakes": ("mistakes", "first_wrong_at", "status = 'active'", ["stem_snapshot"]),
                 "qa": ("qa_memory", "created_at", "resolved = 0", ["question_summary", "answer_summary"]),
                 "strategies": ("strategies", "updated_at", "awaiting_outcome = 1", []),
                 "sessions": ("sessions", "started_at", "ended_at IS NULL", ["stuck_summary"])}
        out = {}
        for kind in a["kinds"]:
            table, order, unresolved, text_columns = kinds[kind]
            where, params = [], []
            if "kp_id" in a:
                where.append("EXISTS (SELECT 1 FROM json_each(kp_ids) WHERE value = ?)" if kind == "sessions" else "kp_id = ?")
                params.append(a["kp_id"])
            if "text" in a and text_columns:
                where.append("(" + " OR ".join(f"instr({c}, ?) > 0" for c in text_columns) + ")")
                params += [a["text"]] * len(text_columns)
            if a["unresolved_only"]:
                where.append(unresolved)
            columns = TOOLS["search_memory"]["output"][kind]["columns"]
            out[kind] = self._rows(f"SELECT {'*' if columns == 'all' else ', '.join(columns)} FROM {table} "
                                   f"{'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY {order} DESC LIMIT ?", *params, a["limit"])
        return out

    # ---------- 讲法记忆（profile-rules.yaml 的 strategies） ----------
    def update_strategy(self, **args):
        """used：用了一次、等下一次有效作答结算；rating：学生点了有用 / 没用。"""
        a = self._input("update_strategy", args)
        sets = ("used_count = used_count + 1, awaiting_outcome = 1, last_used_at = :now" if a["event"] == "used"
                else f"rating_{a['rating']} = rating_{a['rating']} + 1")
        key = {"kp_id": a["kp_id"], "kind": a["kind"], "now": self.now()}
        with self.writing() as con:
            con.execute("INSERT INTO strategies (kp_id, kind, updated_at) VALUES (:kp_id, :kind, :now) ON CONFLICT DO NOTHING", key)
            con.execute(f"UPDATE strategies SET {sets}, updated_at = :now WHERE kp_id = :kp_id AND kind = :kind", key)
            return {"strategy": self._rows("SELECT * FROM strategies WHERE kp_id = ? AND kind = ?", a["kp_id"], a["kind"])[0]}

    def _settle_strategies(self, event):
        """讲完等结果的讲法，用这次有效作答结算；比讲解还早的补发作答不算。"""
        self.con.execute("UPDATE strategies SET success_after = success_after + ?, awaiting_outcome = 0, updated_at = ? "
                         "WHERE kp_id = ? AND awaiting_outcome = 1 AND last_used_at <= ?",
                         (int(profile.is_independent(event, RULES)), self.now(), event["kp_id"], event["ts"]))

    # ---------- 课节摘要 ----------
    def write_session_summary(self, **args):
        a = self._input("write_session_summary", args)
        row = {k: a.get(k) for k in ("course_id", "session_id", "course_version", "stuck_summary")}
        row.update(kp_ids=json.dumps(a.get("kp_ids", [])), todo=json.dumps(a.get("todo", []), ensure_ascii=False),
                   next_start=json.dumps(a["next_start"]) if "next_start" in a else None, started_at=self._utc(a["started_at"], "started_at"),
                   ended_at=self._utc(a["ended_at"], "ended_at") if "ended_at" in a else None)
        if row["ended_at"] and row["ended_at"] < row["started_at"]:
            raise LocalError("LOCAL-422-01", "ended_at 早于 started_at")
        with self.writing() as con:
            return {"summary_id": con.execute(f"INSERT INTO sessions ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})", list(row.values())).lastrowid}

    def get_session_summary(self, **args):
        """这门课（或这一课节）最近一次学习的摘要。"""
        a = self._input("get_session_summary", args)
        rows = self._rows("SELECT * FROM sessions WHERE course_id = ? AND session_id = coalesce(?, session_id) ORDER BY started_at DESC, id DESC LIMIT 1",
                          a["course_id"], a.get("session_id"))
        return {"summary": rows[0] if rows else None}

    # ---------- 工作台自用，不开放给学伴 ----------
    def is_revisit(self, course_id, page_id):
        """进这一页算不算回跳：以前进过，且上一次进的是别的页（刷新不算）。要在记这次 page_enter 之前问。"""
        entered = "FROM events WHERE op = 'page_enter' AND overlay_id IS NULL"                 # 看学伴插页不算进过那一页
        last = self._rows(f"SELECT course_id, page_id {entered} ORDER BY ts DESC, rowid DESC LIMIT 1")
        seen = self._rows(f"SELECT 1 {entered} AND course_id = ? AND page_id = ? LIMIT 1", course_id, page_id)
        return bool(seen) and (last[0]["course_id"], last[0]["page_id"]) != (course_id, page_id)

    def pages_read(self, course_id):
        """这门课看过的页和最近一次打开的时间：{页面 ID: ts}。工作台首页用；看学伴插页不算。"""
        return {r["page_id"]: r["ts"] for r in self._rows(
            "SELECT page_id, max(ts) AS ts FROM events WHERE op = 'page_enter' AND overlay_id IS NULL AND page_id IS NOT NULL "
            "AND course_id = ? GROUP BY page_id", course_id)}

    def set_warmup(self, course_id, session_id, version, result, branch, return_to=None):
        """写课节画像的 warm-up 结果与分流去向；插短补习时把补习完要回的页压进返回栈（进到那一页时出栈）。"""
        now = self.now()
        with self.writing() as con:
            con.execute("INSERT OR IGNORE INTO lesson_state (course_id, session_id, pinned_version, started_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?)", (course_id, session_id, version, now, now))
            row = con.execute("SELECT return_stack, updated_at FROM lesson_state WHERE course_id = ? AND session_id = ?",
                              (course_id, session_id)).fetchone()
            stack = json.loads(row["return_stack"])
            if return_to and stack[-1:] != [return_to]:
                stack.append(return_to)
            con.execute("UPDATE lesson_state SET warmup_result = ?, warmup_branch = ?, return_stack = ?, updated_at = ? "
                        "WHERE course_id = ? AND session_id = ?",
                        (json.dumps(result), branch, json.dumps(stack), max(now, row["updated_at"]), course_id, session_id))

    def recent_evidence(self, kp_id, misconception=None, limit=10):
        """这个知识点最近的有效作答事件 ID（新的在前），生成补充时填触发证据。给了误区编码就先取犯这个误区的那几次。"""
        rows = self._evidence(kp_id)[::-1]
        rows.sort(key=lambda r: misconception is not None and r["misconception"] != misconception)   # 稳定排序，组内仍是新的在前
        return [r["event_id"] for r in rows[:limit]]

    def report_numbers(self, course_id, version, session_id, kp_ids, stay_cap):
        """上报要的、kp_state 里没有的数字，都是这门课这个版本从头到现在累计的。kp_ids 是这一课节的知识点，
        这一课节里练到的别的知识点（如 warm-up 摸的先修）排在后面。每次页面停留先截到 stay_cap 秒再加。"""
        version_rows = "FROM events WHERE course_id = ? AND version = ?"
        extra = self._rows(f"SELECT DISTINCT kp_id {version_rows} AND session_id = ? ORDER BY kp_id", course_id, version, session_id)
        kps = list(dict.fromkeys([*kp_ids, *(r["kp_id"] for r in extra)]))
        marks = ", ".join("?" * len(kps))
        out = {k: {"first_ts": None, "hint_level_max": None, "duration_s": 0, "reviews_done": 0, "reviews_due": 0, "questions_open": 0} for k in kps}
        for r in self._rows("SELECT kp_id, min(ts) AS first_ts, "
                            "max(CASE WHEN op = 'answer' AND result IN ('correct', 'incorrect', 'partial') THEN coalesce(hint_level, 0) END) AS hint_level_max, "
                            "coalesce(sum(CASE WHEN op = 'page_leave' THEN min(coalesce(duration_s, 0), ?) END), 0) AS duration_s, "
                            f"sum(op = 'answer' AND item_kind = 'review') AS reviews_done {version_rows} AND kp_id IN ({marks}) GROUP BY kp_id",
                            stay_cap, course_id, version, *kps):
            out[r["kp_id"]].update({k: r[k] for k in ("first_ts", "hint_level_max", "duration_s", "reviews_done")})
        for column, sql in (("reviews_due", "mistakes WHERE status = 'active' AND next_review_at < ?"), ("questions_open", "qa_memory WHERE resolved = 0")):
            due = (self._today()[1],) if column == "reviews_due" else ()
            for r in self._rows(f"SELECT kp_id, count(*) AS n FROM {sql} AND kp_id IN ({marks}) GROUP BY kp_id", *due, *kps):
                out[r["kp_id"]][column] = r["n"]
        lesson = self._rows(f"SELECT coalesce(sum(CASE WHEN op = 'page_leave' THEN min(coalesce(duration_s, 0), ?) END), 0) AS stay, "
                            f"json_group_array(DISTINCT CASE WHEN op = 'page_enter' AND overlay_id IS NULL THEN page_id END) AS entered {version_rows} AND session_id = ?",
                            stay_cap, course_id, version, session_id)[0]
        return {"kps": out, "study_seconds": lesson["stay"], "pages_entered": sorted(p for p in json.loads(lesson["entered"]) if p)}

    def kp_versions(self):
        """画像里每个知识点依据的课程版本和知识点指纹，改版后对照迁移清单用：{知识点 ID: (版本, 指纹)}。"""
        return {r["kp_id"]: (r["course_version"], r["kp_rev"]) for r in self._rows("SELECT kp_id, course_version, kp_rev FROM kp_state")}

    def mark_kp_changed(self, version, checked, changed):
        """对照过迁移清单的知识点（profile-rules.yaml pending_when.kp_changed）：course_version、kp_rev 改为当前的；
        changed 里的再标待复核，档位不动。一个事务里做完。"""
        now = self.now()
        with self.writing() as con:
            for kp_id in checked:
                rev = kp_rev(self.kps[kp_id]) if kp_id in self.kps else None
                con.execute("UPDATE kp_state SET course_version = ?, kp_rev = ?, updated_at = ?, updated_by = 'migration' WHERE kp_id = ?",
                            (version, rev, now, kp_id))
            for kp_id in changed:
                con.execute("UPDATE kp_state SET pending = 1, pending_reason = 'kp_changed' WHERE kp_id = ?", (kp_id,))

    def lessons(self, course_id):
        """这门课已开始的各课节：固定的版本和各活动状态。课程同步看有没有学到一半的。"""
        return self._rows("SELECT session_id, pinned_version, activity_status FROM lesson_state WHERE course_id = ? ORDER BY session_id",
                          course_id)

    def repin(self, course_id, session_ids, version):
        """学生确认学到一半也换版本：这几节课改固定在新版本。"""
        with self.writing() as con:
            con.executemany("UPDATE lesson_state SET pinned_version = ? WHERE course_id = ? AND session_id = ?",
                            [(version, course_id, s) for s in session_ids])

    # ---------- 我的记录（任务书 2.2、4.2：学生查看、导出、删除；4.3：基础画像来自初问卷，学生可改） ----------
    def get_profile(self):
        """初问卷：学习目标、期望深度、各先修领域自述基础 0—3、讲解偏好、节奏、每次可用时间。没填过的是空值。"""
        rows = self._rows(f"SELECT {', '.join(BASIC)}, updated_at FROM student_profile WHERE id = 1")
        return rows[0] if rows else {**dict.fromkeys(BASIC), "prior_self": {}, "explain_pref": [], "updated_at": None}

    def reading_stats(self, course_id, version, session_id, deck=False):
        """纯阅读页的浏览与展开次数；overlay_reveal 是学生按“有疑惑”（放映模式里是“这页不懂”）按钮留下的信号。
        deck=True（放映模式，docs/deck-mode.md）再加：停留秒数、题包作答与答对次数、向学伴提问次数、学伴插页浏览次数。看学伴插页不算在这一页的浏览和停留里。"""
        rows = self.con.execute(
            "SELECT page_id, op, COUNT(*) AS n, COALESCE(SUM(duration_s), 0) AS secs, "
            "SUM(CASE WHEN op = 'answer' AND result = 'correct' THEN 1 ELSE 0 END) AS n_right FROM events "
            "WHERE course_id = ? AND version = ? AND session_id = ? AND page_id IS NOT NULL "
            "AND (op IN ('overlay_reveal', 'ask') OR (op IN ('page_enter', 'page_leave') AND overlay_id IS NULL) "
            "OR (op = 'answer' AND item_hash IS NOT NULL)) "
            "GROUP BY page_id, op",
            (course_id, version, session_id),
        ).fetchall()
        pages = {}
        for row in rows:
            page = pages.setdefault(row["page_id"], {"page_id": row["page_id"], "visits": 0, "reveals": 0,
                                                     **({"dwell_s": 0, "pack_answers": 0, "pack_correct": 0, "asks": 0} if deck else {})})
            if row["op"] in ("page_enter", "overlay_reveal"):
                page["visits" if row["op"] == "page_enter" else "reveals"] = row["n"]
            elif deck and row["op"] == "page_leave":
                page["dwell_s"] = min(row["secs"], 86400)
            elif deck and row["op"] == "answer":
                page["pack_answers"], page["pack_correct"] = row["n"], row["n_right"]
            elif deck and row["op"] == "ask":
                page["asks"] = row["n"]
        if deck:                                   # 学伴插页的浏览单独计数，记在插页的锚点页上
            for row in self.con.execute(
                    "SELECT page_id, COUNT(*) AS n FROM events WHERE course_id = ? AND version = ? AND session_id = ? "
                    "AND op = 'page_enter' AND overlay_id IS NOT NULL AND page_id IS NOT NULL GROUP BY page_id",
                    (course_id, version, session_id)).fetchall():
                page = pages.setdefault(row["page_id"], {"page_id": row["page_id"], "visits": 0, "reveals": 0, "dwell_s": 0,
                                                         "pack_answers": 0, "pack_correct": 0, "asks": 0})
                page["inserted_views"] = row["n"]
            for page in pages.values():
                page.setdefault("inserted_views", 0)
        return sorted(pages.values(), key=lambda p: p["page_id"])

    def set_profile(self, **fields):
        """学生填或改初问卷：只改给了的几项，给 None 清空（prior_self、explain_pref 给空的）。"""
        def ok(k, v):
            if k in CHOICES:
                return v is None or v in CHOICES[k]
            if k == "minutes_per_sitting":
                return v is None or (type(v) is int and 1 <= v <= 600)
            if k == "explain_pref":
                return isinstance(v, list) and len(set(v)) == len(v) and set(v) <= set(KINDS)
            if k == "prior_self":
                return isinstance(v, dict) and len(v) <= 20 and all(
                    isinstance(d, str) and 0 < len(d) <= 40 and type(n) is int and 0 <= n <= 3 for d, n in v.items())
            return False
        bad = [k for k, v in fields.items() if not ok(k, v)]
        if bad:
            raise LocalError("LOCAL-422-01", f"初问卷这几项不对：{'、'.join(bad)}")
        now = self.now()
        with self.writing() as con:
            con.execute("INSERT OR IGNORE INTO student_profile (id, updated_at) VALUES (1, ?)", (now,))
            values = [json.dumps(v, ensure_ascii=False) if k in JSON_COLUMNS else v for k, v in fields.items()]
            con.execute(f"UPDATE student_profile SET {''.join(f'{k} = ?, ' for k in fields)}updated_at = ? WHERE id = 1", (*values, now))
        return self.get_profile()

    def memories(self):
        """四个记忆库的全部记录（新的在前），学生翻看用。"""
        order = {"mistakes": "updated_at DESC, id DESC", "qa": "created_at DESC, id DESC", "strategies": "updated_at DESC, kp_id, kind",
                 "sessions": "started_at DESC, id DESC"}
        return {kind: self._rows(f"SELECT * FROM {table} ORDER BY {order[kind]}") for kind, table in MEMORIES.items()}

    def forget(self, kind, key=None, raw_only=False):
        """学生删记忆：key 为 None 删这一类全部；问答记忆可以只删原问题、留摘要（raw_only）。
        key：错题、问答、课节摘要用 id，讲法用 "知识点 ID/讲法类型"。返回删了（或清了原文）几条。"""
        if kind not in MEMORIES or (raw_only and kind != "qa"):
            raise LocalError("LOCAL-422-01", "只能删错题本（mistakes）、问答记忆（qa）、讲法记忆（strategies）、课节摘要（sessions）；只删原文只对问答记忆")
        if kind == "strategies":
            where, params = ("kp_id = ? AND kind = ?", str(key).split("/", 1)) if key is not None else ("1", [])
            if key is not None and len(params) != 2:
                raise LocalError("LOCAL-422-01", "讲法记忆用“知识点 ID/讲法类型”指明哪一条")
        elif key is None:
            where, params = "1", []
        elif type(key) is int:
            where, params = "id = ?", [key]
        else:
            raise LocalError("LOCAL-422-01", "错题、问答、课节摘要用数字 id 指明哪一条")
        with self.writing() as con:
            table = MEMORIES[kind]
            if raw_only:
                return con.execute(f"UPDATE qa_memory SET question_raw = NULL, updated_at = ? WHERE {where} AND question_raw IS NOT NULL",
                                   (self.now(), *params)).rowcount
            return con.execute(f"DELETE FROM {table} WHERE {where}", params).rowcount     # 删错题时问答里的关联置空（外键）

    def recent_answers(self, kp_id, limit=5):
        """这个知识点最近几次作答（新的在前），学伴的上下文包用；没填提示级别的按 0（profile-rules.yaml 的 hint_level_missing）。"""
        return self._rows("SELECT event_id, kp_id, activity_id, item_hash, coalesce(result, 'none') AS result, coalesce(hint_level, 0) AS hint_level, "
                          "misconception FROM events WHERE kp_id = ? AND op = 'answer' ORDER BY ts DESC, rowid DESC LIMIT ?", kp_id, limit)

    def keep_raw(self, qa_id, text):
        """学生这一轮问的原话补写进问答记忆（只在本机，学伴读不到；“我的记录”里能看能删）。"""
        with self.writing() as con:
            return con.execute("UPDATE qa_memory SET question_raw = ? WHERE id = ?", (str(text)[:2000], qa_id)).rowcount

    def open_corrections(self):
        """还没结束的更正（“我其实会了”在等验证题）：{知识点 ID: {id, direction, created_at}}。"""
        rows = self._rows("SELECT id, kp_id, direction, created_at FROM corrections WHERE status = 'pending' ORDER BY id")
        return {r.pop("kp_id"): r for r in rows}

    def export_all(self):
        """导出本机全部学习数据：learner.db 每张表原样（JSON 列还原），学生自己下载保存。"""
        tables = [r["name"] for r in self._rows("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {"exported_at": self.now(), "db_version": DB_VERSION, "tables": {t: self._rows(f"SELECT * FROM {t}") for t in tables}}

    def get_report_tier(self):
        """基础画像里的上报档位与授权时间；tier 为 None = 还没授权，不上报。"""
        rows = self._rows("SELECT report_tier, report_consent_at FROM student_profile WHERE id = 1")
        return {"tier": rows[0]["report_tier"], "consent_at": rows[0]["report_consent_at"]} if rows else {"tier": None, "consent_at": None}

    def set_report_tier(self, tier):
        """学生选上报档位：standard（标准）/ minimal（最少）；None = 撤回授权，不再上报。"""
        if tier not in (None, "standard", "minimal"):
            raise LocalError("LOCAL-422-01", "档位只能是 standard（标准）、minimal（最少）或不上报")
        now = self.now()
        with self.writing() as con:
            con.execute("INSERT OR IGNORE INTO student_profile (id, updated_at) VALUES (1, ?)", (now,))
            con.execute("UPDATE student_profile SET report_tier = ?, report_consent_at = ?, updated_at = ? WHERE id = 1",
                        (tier, now if tier else None, now))
        return self.get_report_tier()
