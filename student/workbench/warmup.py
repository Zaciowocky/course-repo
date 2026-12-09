"""warm-up 课前诊断分流：开始一节课前用 1—3 道诊断题摸先修，按证据决定先去哪。任务书 2.2、4.2、4.3。

这里定要摸哪些先修、请学伴出诊断题并检查。画像已经能定去向的不出题，直接写进 lesson_state.warmup_branch（取值同 report.schema.json）：
  direct      直接进核心：要摸的先修画像都已确认掌握，或这一课节没有课外的先修
  remedial    插短补习：有先修画像已确认有缺口；先看先修那一页，看完回本课第一页（返回栈）
  skipped     学生跳过
考哪些知识点在这里定，学伴只出题。题目和正确答案只留在后端 <data>/_warmup/<课程>/<课节>.json。
"""
import json
import logging
import pathlib
import threading

import check_overlay as co
import review as rv

MAX_ITEMS = 3                                   # 任务书：1—3 道诊断题
PURPOSE = {1: "课前诊断：看学生还会不会这个先修知识点"}
log = logging.getLogger("workbench.warmup")


def check_probe(block, kp, code, avoid):
    """诊断题的检查：通用选择题检查之外，至少一个错误选项要标登记过的误区，选错了才看得出错在哪。"""
    found = rv.check_choice(block, kp, "diagnostic", code)
    if found[:1] and found[0].startswith("schema"):
        return found
    registered = {m["code"] for m in kp.get("misconceptions", [])}
    if registered and not registered & {o.get("misconception") for o in block["options"]}:
        found.append("diagnostic: 至少一个错误选项要标登记过的误区")
    if block["item_hash"] in avoid:
        found.append("diagnostic: 和以前出过的题重复")
    return found


def plan(learner, course, session_id):
    """这节课要摸的先修：本课节知识点的先修里不属于本课节的。
    画像已确认有缺口的不考、直接补；已确认掌握且没有到期错题的不考；其余按“有到期错题 → 证据少”取前 3 个。
    返回 (要出题的 [{kp_id, code, avoid}], 已确认有缺口的 [kp_id])。"""
    mine = sorted(k for k, kp in course.kps.items() if kp.get("session") == session_id)
    pre = list(dict.fromkeys(p for k in mine for p in course.kps[k].get("prerequisites", []) if p in course.kps and p not in mine))
    if not pre:
        return [], []
    states = {s["kp_id"]: s for s in learner.get_kp_state(kp_ids=pre)["items"]}
    due = {}
    for m in learner.list_due_reviews(course_id=course.id)["items"]:          # 任务书 4.2：错题本用于 warm-up 选题
        due.setdefault(m["kp_id"], m)
    gaps = [k for k in pre if not states[k]["pending"] and states[k]["state"] == "gap"]
    ask = [k for k in pre if k not in gaps and (states[k]["pending"] or k in due)]
    ask.sort(key=lambda k: (k not in due, states[k]["evidence_count"], k))
    return [{"kp_id": k, "code": due[k]["misconception"] if k in due else None,
             "avoid": [due[k]["item_hash"]] if k in due and due[k]["item_hash"] else []} for k in ask[:MAX_ITEMS]], gaps


class Warmups:
    def __init__(self, data_dir):
        self.root, self._lock = pathlib.Path(data_dir) / "_warmup", threading.Lock()

    def _path(self, course, session_id):
        return self.root / course.id / f"{session_id}.json"

    def _load(self, course, session_id):
        try:
            return json.loads(self._path(course, session_id).read_text(encoding="utf8"))
        except (OSError, ValueError):            # 没有或手改坏了：当作还没做
            return None

    @staticmethod
    def _page(course, kp_id=None, session_id=None):
        """知识点所在的页（补习看这一页），或课节的第一页（核心从这里开始）。"""
        ids = sorted(p for p, page in course.pages.items() if page["kp"] == kp_id or p.split("-")[1] == session_id)
        return {"page_id": ids[0], "url": "/" + course.pages[ids[0]]["file"]} if ids else None

    def _view(self, course, session_id, w):
        out = {"session_id": session_id, "status": "new", "core": self._page(course, session_id=session_id)}
        if w is None:
            return out
        title = lambda k: course.kps[k]["title"]          # noqa: E731
        out.update(status="done" if w["next"] else "asking", layer=w["layer"], branch=w["branch"], next=w["next"], problems=w["problems"],
                   questions=[] if w["next"] else [{"kp_title": title(i["kp_id"]), **rv.question(i["block"])}
                                                   for i in w["items"] if i["layer"] == w["layer"] and "result" not in i],
                   results=[{"kp_id": i["kp_id"], "kp_title": title(i["kp_id"]), "layer": i["layer"], "result": i["result"]}
                            for i in w["items"] if "result" in i],
                   remedial=[{"kp_id": k, "kp_title": title(k), **(self._page(course, kp_id=k) or {})} for k in w["remedial"]])
        return out

    def _probe(self, course, tutor, session_id, kp_id, layer, code, avoid):
        """请学伴给一个知识点出一道诊断题，过检查才要。返回 (题, 问题列表)。"""
        kp = course.kps[kp_id]
        brief = {"task": "diagnostic", "purpose": PURPOSE[layer],
                 "context": {"course_id": course.id, "version": course.version, "session_id": session_id, "kp_id": kp_id,
                             "trigger": "warmup", "hint_level": 0},
                 "kp": {"kp_id": kp_id, "kp_title": kp["title"], "objectives": dict(enumerate(kp["objectives"], 1)),
                        "misconceptions": {m["code"]: m["name"] for m in kp.get("misconceptions", [])}},
                 "write": {"block": "choice", "item_kind": "diagnostic", "misconception_option": code if code != "other" else None,
                           "html_tags": co.RULES["html"]["tags"], "avoid_item_hashes": avoid}}
        try:
            block = tutor(brief)
        except Exception as e:                   # 学伴超时、模型出错：这个知识点这次不出
            log.warning("学伴没出诊断题：%s", e)
            return None, [f"tutor: {kp_id} 的诊断题没出出来（{type(e).__name__}）"]
        problems = check_probe(block, kp, code, avoid)
        return (None, [f"{kp_id} {p}" for p in problems]) if problems else (block, [])

    def _finish(self, learner, course, session_id, w, branch=None, nxt=None, remedial=()):
        """把结果写进课节画像；定了下一步就记下来，插短补习时压返回栈。"""
        w.update(branch=branch or w["branch"], next=nxt, remedial=list(dict.fromkeys(remedial)))
        back = {"page_id": self._page(course, session_id=session_id)["page_id"], "activity_id": None} if nxt == "remedial" else None
        result = [{"kp_id": i["kp_id"], "event_id": i["event_id"], "result": i["result"]} for i in w["items"] if "result" in i]
        learner.set_warmup(course.id, session_id, w["version"], result, w["branch"], back)
        rv.save_json(self._path(course, session_id), w)

    def state(self, learner, course, session_id):
        if session_id not in {kp.get("session") for kp in course.kps.values()}:
            return 404, {"detail": "没有这一课节"}
        return 200, self._view(course, session_id, self._load(course, session_id))

    def start(self, learner, course, tutor, session_id):
        """定要摸的先修并请学伴出第一层的题；做过了就原样给。没有要摸的就按画像直接定去向。"""
        with self._lock:
            status, out = self.state(learner, course, session_id)
            if status != 200 or out["status"] != "new":
                return status, out
            ask, gaps = plan(learner, course, session_id)
            if ask and tutor is None:
                return 503, {"detail": "学伴还没接入"}
            w = {"version": course.version, "layer": 1, "items": [], "gaps": gaps, "branch": None, "next": None, "remedial": [], "problems": []}
            for t in ask:
                block, problems = self._probe(course, tutor, session_id, t["kp_id"], 1, t["code"], t["avoid"])
                w["problems"] += problems
                if block:
                    w["items"].append({"kp_id": t["kp_id"], "layer": 1, "avoid": t["avoid"], "block": block})
            if ask and not w["items"]:
                return 422, {"degrade": True, "problems": w["problems"]}
            if w["items"]:
                self._finish(learner, course, session_id, w)
            else:                                # 没有要考的：画像已确认有缺口就补，否则直接进核心
                self._finish(learner, course, session_id, w, "remedial" if gaps else "direct", "remedial" if gaps else "core", gaps)
            return 200, self._view(course, session_id, w)

    def skip(self, learner, course, session_id):
        """学生跳过：记 skipped，直接进核心。"""
        with self._lock:
            status, out = self.state(learner, course, session_id)
            if status != 200:
                return status, out
            if out["status"] == "done":
                return 409, {"detail": "warm-up 已经做完了"}
            w = self._load(course, session_id) or {"version": course.version, "layer": 1, "items": [], "gaps": [], "branch": None,
                                                   "next": None, "remedial": [], "problems": []}
            self._finish(learner, course, session_id, w, w["branch"] or "skipped", "core")
            return 200, self._view(course, session_id, w)
