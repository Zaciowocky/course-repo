"""我的记录：学生看自己的画像和记忆、改初问卷、删记忆、导出、发起更正。任务书 2.2、4.2、4.3。

- 画像和记忆都在本机 learner.db，经 student/learner 读写；这里只整理成页面要的样子
- 更正按 profile-rules.yaml 的 corrections：“我其实没懂”直接采纳；“我其实会了”先标待确认，请学伴出 1 道验证题，
  后端判分、记作答事件（判错进错题本），按对错采纳或驳回。题目和正确答案只留在后端 <data>/_correction/<课程>/<知识点>.json
"""
import json
import logging
import pathlib
import threading

import check_overlay as co
import review as rv
import warmup as wu
from learner.store import BASIC  # noqa: F401  初问卷的几项，接口按它校验

STATES = {"unseen": "未接触", "gap": "有缺口", "partial": "初步掌握", "transfer": "可迁移"}
DOMAINS = {"python": "Python 编程", "linear_algebra": "向量与矩阵", "probability": "概率统计", "llm": "大模型基础"}   # 课程包没列，先用这几个
KIND_NAMES = {"example": "例子", "analogy": "类比", "diagram": "图示", "code": "代码", "counterexample": "反例"}
PURPOSE = "更正验证：学生说自己其实已经会了这个知识点，出一道题核实，优先迁移题（换个情境用）"
log = logging.getLogger("workbench.records")


class Records:
    def __init__(self, data_dir):
        self.root, self._lock = pathlib.Path(data_dir) / "_correction", threading.Lock()

    def _path(self, course, kp_id):
        return self.root / course.id / f"{kp_id}.json"

    def _load(self, course, kp_id):
        try:
            return json.loads(self._path(course, kp_id).read_text(encoding="utf8"))
        except (OSError, ValueError):
            return None

    def view(self, learner, course):
        """页面要的全部：初问卷（和可选的取值）、各知识点的画像、四个记忆库。"""
        states = {s["kp_id"]: s for s in learner.get_kp_state(kp_ids=list(course.kps))["items"]}
        waiting = learner.open_corrections()
        kps = []
        for kp_id, kp in course.kps.items():
            s, names = states[kp_id], {m["code"]: m["name"] for m in kp.get("misconceptions", [])}
            probe = self._load(course, kp_id) if kp_id in waiting else None
            kps.append({"kp_id": kp_id, "title": kp["title"], "session": kp.get("session"), "core": bool(kp.get("core")),
                        "state": s["state"], "state_name": STATES[s["state"]], "p_mastery": s["p_mastery"], "pending": bool(s["pending"]),
                        "pending_reason": s["pending_reason"], "evidence_count": s["evidence_count"], "seen": s["updated_at"] is not None,
                        "misconceptions": [{"code": m["code"], "name": names.get(m["code"], "其他错法"), "count": m["count"]}
                                           for m in s["misconceptions_active"]],
                        "correction": waiting.get(kp_id), "question": rv.question(probe["block"]) if probe and probe.get("block") else None})
        return {"profile": learner.get_profile(), "domains": DOMAINS, "kinds": KIND_NAMES, "kps": kps, "memories": learner.memories()}

    def _probe(self, course, tutor, kp_id, avoid):
        kp = course.kps[kp_id]
        brief = {"task": "diagnostic", "purpose": PURPOSE,
                 "context": {"course_id": course.id, "version": course.version, "session_id": kp["session"], "kp_id": kp_id,
                             "trigger": "ask", "hint_level": 0},
                 "kp": {"kp_id": kp_id, "kp_title": kp["title"], "objectives": dict(enumerate(kp["objectives"], 1)),
                        "misconceptions": {m["code"]: m["name"] for m in kp.get("misconceptions", [])}},
                 "write": {"block": "choice", "item_kind": "diagnostic", "misconception_option": None, "prefer_transfer": True,
                           "html_tags": co.RULES["html"]["tags"], "avoid_item_hashes": avoid}}
        try:
            block = tutor(brief)
        except Exception as e:                   # 学伴超时、模型出错：这次不出，学生可以再点
            log.warning("学伴没出验证题：%s", e)
            return None, [f"tutor: 验证题没出出来（{type(e).__name__}），过一会儿再点“出验证题”"]
        problems = wu.check_probe(block, kp, None, avoid)
        return (None, problems) if problems else (block, [])

    def correct(self, learner, course, tutor, kp_id, direction, reason=None):
        """发起更正。“没懂”当场采纳；“会了”标待确认并出验证题（已经在等的就接着用那道题）。"""
        if kp_id not in course.kps:
            return 404, {"detail": "没有这个知识点"}
        if direction not in ("higher", "lower"):
            return 422, {"detail": "direction 只能是 higher（我其实会了）或 lower（我其实没懂）"}
        if direction == "higher" and tutor is None:      # 出不了验证题就不开，免得一直停在待确认
            return 503, {"detail": "学伴还没接入：说“我其实会了”要做一道验证题，现在出不了"}
        out = learner.apply_correction(action="open", kp_id=kp_id, direction=direction, **({"reason": reason} if reason else {}))
        if not out["probe_required"]:
            return 200, {"status": out["status"], "kp_state": out["kp_state"], "question": None}
        return self.probe(learner, course, tutor, kp_id)

    def probe(self, learner, course, tutor, kp_id):
        """“会了”的验证题：已经出过、还没做的照旧给；没出过或上次没出成的请学伴出。"""
        with self._lock:
            waiting = learner.open_corrections().get(kp_id)
            if waiting is None or waiting["direction"] != "higher":
                return 404, {"detail": "这个知识点没有在等验证的更正"}
            if tutor is None:
                return 503, {"detail": "学伴还没接入，验证题出不了"}
            c = self._load(course, kp_id)
            if c and c["correction_id"] == waiting["id"] and c.get("block"):
                return 200, {"status": "pending", "question": rv.question(c["block"]), "problems": []}
            used = c.get("used", []) if c and c["correction_id"] == waiting["id"] else []
            block, problems = self._probe(course, tutor, kp_id, used)
            rv.save_json(self._path(course, kp_id), {"correction_id": waiting["id"], "kp_id": kp_id, "block": block,
                                                    "used": used + ([block["item_hash"]] if block else [])})
            return 200, {"status": "pending", "question": rv.question(block) if block else None, "problems": problems}

    def answer(self, learner, course, kp_id, item_hash, option):
        """做验证题：后端判分、记诊断作答（判错进错题本），再按对错结束更正。"""
        with self._lock:
            c = self._load(course, kp_id)
            block = c.get("block") if c else None
            if block is None or block["item_hash"] != item_hash:
                return 404, {"detail": "这道验证题不在等你做"}
            if type(option) is not int or not 0 <= option < len(block["options"]):
                return 422, {"detail": "选项序号不对"}
            picked, right = block["options"][option], next(o for o in block["options"] if o["correct"])
            event = {"course_id": course.id, "version": course.version, "session_id": course.kps[kp_id]["session"], "kp_id": kp_id,
                     "op": "answer", "item_kind": "diagnostic", "item_hash": item_hash, "is_transfer": block["is_transfer"],
                     "result": "correct" if picked["correct"] else "incorrect"}
            if not picked["correct"]:
                event["misconception"] = picked.get("misconception", "other")
            recorded = learner.record_event(event)
            if not picked["correct"]:
                learner.add_mistake(kp_id=kp_id, item={"item_hash": item_hash}, stem_snapshot=rv.snapshot(block), student_answer=picked["text"],
                                    answer_ref=right["text"], judged_by="auto", misconception=event["misconception"],
                                    source_event_id=recorded["event_id"])
            out = learner.apply_correction(action="resolve", correction_id=c["correction_id"], probe_event_id=recorded["event_id"])
            self._path(course, kp_id).unlink(missing_ok=True)
            return 200, {"result": event["result"], "feedback": picked.get("feedback"), "correct_option": block["options"].index(right),
                         "explanation": rv._plain(block["explanation"]), "status": out["status"], "kp_state": out["kp_state"]}

    @staticmethod
    def forget(learner, course, kind, key=None, raw_only=False):
        return {"removed": learner.forget(kind, key, raw_only)}

    @staticmethod
    def set_profile(learner, course, fields):
        return learner.set_profile(**fields)
