"""学伴问答：学生在课件页上打字提问或点“给点提示”，工作台拼上下文包、管提示层级、记事件，学伴的回答用 SSE 一段段推给页面。
任务书 2.2（提示四级、误区假设提取；本地 HTTP + JSON，SSE 流式回答）、4.2（问答记忆）；契约 context.schema.json、state-gate.yaml。

- 上下文包照 context.schema.json：课程版本、知识点、页面、这一页的即学即测、最近 5 次作答、提示层级；不含学生原话
- 提示四级（1 定位、2 概念、3 步骤、4 答案讲解）：每点一次升一级；有缺口的知识点，给到第 3 级后这道题连续做错两次才给第 4 级
- 这一页的题做对了，提示层级归零；课件作答事件带上作答前用到的最高级别（events.schema.json 的 hint_level）
- 学伴回答完自己写问答记忆（add_qa），学生原话由工作台补写进 question_raw，只在本机
- 误区假设：学伴猜的误区编码只能是这个知识点登记过的，别的一律记 other
- 学伴：chat(message, context, tools, course) 返回一串 {"type": "delta", "text"}，最后一条 {"type": "done", ...}；
  tools 只有本地 MCP 的 14 个工具。真正的 Hermes 走本地 HTTP，只收 {"message", "context"}，工具经 MCP 调
"""
import json
import logging
import pathlib
import re
import threading

import jsonschema
import review as rv
from learner.store import KINDS, TOOLS

HERE = pathlib.Path(__file__).resolve().parent
CONTEXT = jsonschema.Draft7Validator(json.loads((HERE.parents[1] / "contracts/context.schema.json").read_text(encoding="utf8")))
LEVELS = {1: "定位", 2: "概念", 3: "步骤", 4: "答案讲解"}
STALLED = 2                 # state-gate.yaml：有缺口时连续两次没进展才升到最高一级
MAX_MESSAGE = 1000
log = logging.getLogger("workbench.ask")


class Tools:
    """交给学伴的工具：只有 local-mcp-tools.yaml 的 14 个，删除、导出、学生原话都够不着。另带一份学生自己填的问卷（profile，只读）。"""

    def __init__(self, learner):
        self._learner, self.profile = learner, {k: v for k, v in learner.get_profile().items() if v and k != "updated_at"}

    def __getattr__(self, name):
        if name not in TOOLS:
            raise AttributeError(f"学伴没有 {name} 这个工具")
        return getattr(self._learner, name)


def sse(kind, data):
    return f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class Asks:
    def __init__(self, data_dir, store):
        self.root, self.store, self._lock = pathlib.Path(data_dir) / "_ask", store, threading.Lock()

    def _path(self, course, page_id):
        return self.root / course.id / f"{page_id}.json"

    def _load(self, course, page_id):
        try:
            return json.loads(self._path(course, page_id).read_text(encoding="utf8"))
        except (OSError, ValueError):
            return {"level": 0, "stalled": 0}

    def activity(self, page):
        found = re.search(r"ACT-S\d{2}-\d{3}", (self.store.course_dir / page["file"]).read_text(encoding="utf8"))
        return found.group(0) if found else None

    def state(self, course, page_id):
        """页面打开问答面板时要的：这一页现在给到第几级提示。"""
        if page_id not in course.pages:
            return 404, {"detail": "没有这一页"}
        level = self._load(course, page_id)["level"]
        return 200, {"hint_level": level, "next": LEVELS.get(level + 1)}

    def on_answer(self, course, page_id, activity_id, result):
        """课件作答回来：返回作答前用到的最高提示级别；做对了归零，给到第 3 级后做错记一次没进展。"""
        with self._lock:
            s = self._load(course, page_id)
            if s["level"] == 0:
                return 0
            if result == "correct":
                self._path(course, page_id).unlink(missing_ok=True)
            elif s["level"] >= 3:
                rv.save_json(self._path(course, page_id), {**s, "stalled": s["stalled"] + 1})
            return s["level"]

    def start(self, learner, course, page_id, message, hint):
        """收下一次提问或要提示：定好提示层级、记事件、拼上下文包。返回 (状态码, 出错内容或这一轮的准备)。"""
        page = course.pages.get(page_id)
        if page is None:
            return 404, {"detail": "没有这一页"}
        if not hint and not (isinstance(message, str) and message.strip() and len(message) <= MAX_MESSAGE):
            return 422, {"detail": f"问题写 1—{MAX_MESSAGE} 个字"}
        kp_id, activity = page["kp"], self.activity(page)
        with self._lock:
            s = self._load(course, page_id)
            if hint:
                if s["level"] == 4:
                    return 409, {"detail": "这道题已经给到答案讲解了"}
                level = s["level"] + 1
                gap = learner.get_kp_state(kp_ids=[kp_id])["items"][0]["state"] == "gap"
                if level == 4 and gap and s["stalled"] < STALLED:
                    return 409, {"detail": f"先照第 3 级的步骤自己做一次；这道题连续做错 {STALLED} 次，再给答案讲解"}
                s = {**s, "level": level}
                rv.save_json(self._path(course, page_id), s)
        base = {"course_id": course.id, "version": course.version, "session_id": page["id"][3:6], "kp_id": kp_id, "page_id": page_id}
        learner.record_event({**base, "op": "hint" if hint else "ask", "hint_level": s["level"], **({"activity_id": activity} if activity else {})})
        context = {**base, "trigger": "hint" if hint else "ask", "hint_level": s["level"],
                   "recent_answers": [{k: v for k, v in r.items() if v is not None} for r in learner.recent_answers(kp_id)]}
        if activity:
            lesson = learner.get_lesson_state(course_id=course.id, session_id=base["session_id"])["lesson"] or {}
            status = {"doing": "in_progress", "done": "done"}.get(lesson.get("activity_status", {}).get(activity), "not_started")   # 画像表用 todo / doing / done
            context["activity"] = {"activity_id": activity, "item_kind": "check", "status": status}
        problems = [e.message for e in CONTEXT.iter_errors(context)]
        if problems:                             # 拼出来的包不合契约是工作台的错：不发给学伴
            log.error("上下文包不合 context.schema.json：%s", problems[:3])
            return 500, {"detail": "上下文包没拼对"}
        return 200, {"context": context, "message": "" if hint else message.strip()}

    def stream(self, learner, course, chat, ready):
        """把学伴的回答转成 SSE；回答完核对误区假设、讲法，补写学生原话。学伴出错只结束这一轮。"""
        context, message = ready["context"], ready["message"]
        kp = course.kps[context["kp_id"]]
        yield sse("start", {"hint_level": context["hint_level"], "level_name": LEVELS.get(context["hint_level"]), "trigger": context["trigger"]})
        done = {}
        try:
            for part in chat(message, context, Tools(learner), course):
                if part.get("type") == "delta" and isinstance(part.get("text"), str):
                    yield sse("delta", {"text": part["text"]})
                elif part.get("type") == "done":
                    done = part
        except Exception as e:                   # 模型超时、断线：这一轮到此为止，已经记的提问照样算
            log.warning("学伴没答完：%s", e)
            yield sse("error", {"message": f"学伴这次没答完（{type(e).__name__}），过一会儿再问"})
            return
        names = {m["code"]: m["name"] for m in kp.get("misconceptions", [])}
        code = done.get("misconception")
        if code is not None and code not in names:
            code = "other"
        kind = done.get("strategy") if done.get("strategy") in KINDS else None
        qa_id = done.get("qa_id")
        if type(qa_id) is int and message:
            learner.keep_raw(qa_id, message)
        yield sse("done", {"hint_level": context["hint_level"], "next": LEVELS.get(context["hint_level"] + 1), "qa_id": qa_id,
                           "misconception": code and {"code": code, "name": names.get(code, "其他错法")}, "strategy": kind,
                           "kp_id": context["kp_id"]})

    @staticmethod
    def rate(learner, course, kp_id, kind, rating):
        """学生说这种讲法有用 / 没用（讲法记忆的学生评价）。"""
        if kp_id not in course.kps or kind not in KINDS or rating not in ("up", "down"):
            return 422, {"detail": "kp_id、kind（讲法）、rating（up / down）不对"}
        return 200, learner.update_strategy(kp_id=kp_id, kind=kind, event="rating", rating=rating)
