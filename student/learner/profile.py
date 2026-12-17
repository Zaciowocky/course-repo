"""画像计算：把一个知识点的事件和更正从头重放一遍，得出 kp_state 与误区列表。

纯计算，不碰数据库。规则全部取自 contracts/profile-rules.yaml，这里不写死数值。
从头重放而不是在旧结果上累加：补发的旧事件、重复计算都不会算错，规则参数改了也能重算。
"""
import math
from datetime import datetime, timedelta, timezone

SIGNALS = {"ask": "ask_count", "revisit": "revisit_count", "answer_change": "answer_change_count"}


# ---------- 时间：库里统一是 UTC 毫秒三位，如 2026-11-27T12:15:00.000Z ----------
def parse_ts(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def format_ts(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


# ---------- 单条作答 ----------
def is_evidence(event, rules):
    """有效证据：计入掌握概率的作答。提问、回跳、改答只是纠结信号。"""
    e = rules["evidence"]
    return (event["op"] == e["op"] and event.get("item_kind") in e["item_kinds"] and event.get("result") in e["results"])


def evidence(events, rules):
    """events（按 [ts, rowid] 排好序）里算数的作答：学伴出的同一道题（item_hash 相同）只算第一次。"""
    key, seen, out = rules["evidence"]["first_answer_only_by"], set(), []
    for e in events:
        item = e.get(key)
        if is_evidence(e, rules) and (item is None or item not in seen):
            out.append(e)
            seen.add(item)
    return out


def hint_level(event, rules):
    level = event.get("hint_level")
    return rules["mastery"]["hint_level_missing"] if level is None else level


def is_independent(event, rules):
    """独立做对：做对，且没用提示。"""
    return event.get("result") == "correct" and hint_level(event, rules) <= rules["mastery"]["correct_max_hint_level"]


# ---------- BKT ----------
def bkt_params(kp, rules):
    m, kp = rules["mastery"], kp or {}
    by_difficulty = m["default_params_by_difficulty"]
    return m["per_kp_params"].get(kp.get("id")) or by_difficulty.get(kp.get("difficulty")) or by_difficulty["进阶"]


def bkt_update(p, correct, params):
    """看到一次对错之后的掌握概率。"""
    know, guess = (1 - params["slip"], params["guess"]) if correct else (params["slip"], 1 - params["guess"])
    seen = p * know / (p * know + (1 - p) * guess)
    return seen + (1 - seen) * params["learn"]


# ---------- 四档 ----------
def decide_state(s, active_misconception, rules):
    """profile-rules.yaml 的 states.decide，自上而下取第一条满足的。"""
    r, p = rules["states"], s["p_mastery"]
    if s["evidence_count"] == 0:
        return "unseen"
    if p < r["gap_below"] or active_misconception:
        return "gap"
    if p >= r["transfer_at_least"] and s["transfer_correct"] >= r["transfer_min_transfer_correct"]:
        return "transfer"
    if p >= r["partial_at_least"] and s["correct_alone"] >= r["partial_min_correct_alone"]:
        return "partial"
    return "gap"


# ---------- 遗忘 ----------
def retention(last_success_at, half_life_days, now):
    if last_success_at is None:
        return None
    days = (parse_ts(now) - parse_ts(last_success_at)).total_seconds() / 86400
    return 2 ** (-max(0.0, days) / half_life_days)      # 学生电脑时钟往回调过时按 0 天算


def next_review_at(last_success_at, half_life_days, rules):
    if last_success_at is None:
        return None
    days = half_life_days * math.log2(1 / rules["forgetting"]["review_when_retention_below"])
    return format_ts(parse_ts(last_success_at) + timedelta(days=days))


# ---------- 重放 ----------
def _timeline(events, corrections):
    """事件与更正按时间排成一条线；同一时刻：先发起更正，再作答，最后结束更正。"""
    items = [(e["ts"], 1, i, "event", e) for i, e in enumerate(events)]
    for i, c in enumerate(corrections):
        if c["direction"] == "lower":
            items.append((c["created_at"], 2, i, "lower", c))
        else:
            items.append((c["created_at"], 0, i, "open", c))
            if c["status"] != "pending":
                items.append((c["resolved_at"], 2, i, "close", c))
    return sorted(items, key=lambda x: x[:3])


def compute(kp, events, corrections, rules, held_state=None):
    """返回 (kp_state 的计算列, 误区 {编码: 行})。

    events 按 [ts, rowid] 排好序；kp 是 knowledge_points.yaml 的条目（找不到传 None，按“进阶”参数算）。
    held_state：知识点改版待复核（kp_changed）时传当前档位，复核前不改档。
    """
    s = dict(state="unseen", pending=1, pending_reason="few_evidence", p_mastery=None, evidence_count=0, attempts=0,
             correct_alone=0, correct_with_hint=0, wrong=0, transfer_attempts=0, transfer_correct=0, recent_hint_max=None,
             ask_count=0, revisit_count=0, answer_change_count=0, long_stay_count=0, half_life_days=None, last_success_at=None)
    params, forget = bkt_params(kp, rules), rules["forgetting"]
    misconceptions, streak, recent_hints, open_corrections = {}, {}, [], set()
    counted = {id(e) for e in evidence(events, rules)}

    for ts, _, _, kind, item in _timeline(events, corrections):
        if kind == "open":
            open_corrections.add(item["id"])
        elif kind == "close":
            open_corrections.discard(item["id"])
        elif kind == "lower":
            if s["p_mastery"] is not None:
                s["p_mastery"] = min(s["p_mastery"], rules["corrections"]["lower"]["p_mastery_cap"])
        elif id(item) not in counted:
            _count_signal(s, item, rules)
            continue
        else:
            right = is_independent(item, rules)
            s["attempts"] += 1
            s["evidence_count"] += 1
            before = params["prior"] if s["p_mastery"] is None else s["p_mastery"]
            s["p_mastery"] = min(bkt_update(before, right, params), rules["mastery"]["p_max"])
            s["correct_alone" if right else "correct_with_hint" if item["result"] == "correct" else "wrong"] += 1
            if item.get("is_transfer"):
                s["transfer_attempts"] += 1
                s["transfer_correct"] += right
            recent_hints = (recent_hints + [hint_level(item, rules)])[-5:]
            s["recent_hint_max"] = max(recent_hints)
            _misconception(misconceptions, streak, item, right, ts, rules)
            if right:
                grown = (s["half_life_days"] * forget["on_success_multiplier"] if s["half_life_days"]
                         else forget["initial_half_life_days"])
                s["half_life_days"], s["last_success_at"] = min(grown, forget["max_half_life_days"]), ts
            elif item["result"] != "correct" and s["half_life_days"]:
                s["half_life_days"] = max(s["half_life_days"] * forget["on_failure_multiplier"], forget["min_half_life_days"])

        # 判档：更正待验证、证据不足时只标待确认，档位保持最近一次确认的
        if open_corrections:
            s["pending"], s["pending_reason"] = 1, "correction"
        elif s["evidence_count"] < rules["states"]["min_evidence"]:
            s["pending"], s["pending_reason"] = 1, "few_evidence"
        else:
            active = any(m["status"] == "active" for m in misconceptions.values())
            s["pending"], s["pending_reason"], s["state"] = 0, None, decide_state(s, active, rules)

    if held_state is not None:
        s["pending"], s["pending_reason"], s["state"] = 1, "kp_changed", held_state
    s["next_review_at"] = next_review_at(s["last_success_at"], s["half_life_days"], rules)
    return s, misconceptions


def _count_signal(s, event, rules):
    if event["op"] in SIGNALS:
        s[SIGNALS[event["op"]]] += 1
    elif event["op"] == "page_leave" and (event.get("duration_s") or 0) >= rules["struggle_signals"]["long_stay_s"]:
        s["long_stay_count"] += 1
    elif event["op"] == "answer" and event.get("result") in rules["evidence"]["results"]:
        s["attempts"] += 1          # 没标题型的、同一道题再答的：只算作答次数


def _misconception(found, streak, event, right, ts, rules):
    code = event.get("misconception")
    if code:
        m = found.setdefault(code, {"count": 0, "first_seen_at": ts})
        m.update(count=m["count"] + 1, last_seen_at=ts, status="active")
        streak[code] = 0
    elif right:
        for code, m in found.items():
            streak[code] += 1
            if streak[code] >= rules["misconceptions"]["resolve_after_correct_alone"]:
                m["status"] = "resolved"
