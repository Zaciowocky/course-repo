"""错题回顾：今天到期的错题请学伴出变式题，检查后给学生做，按对错换盒。任务书 4.2 错题回顾规则。

- 排期、每日上限、换盒都在 student/learner（list_due_reviews、record_review），这里只管出题和作答
- 变式题：同一知识点、同一误区，换数据或情境，不重复原题（profile-rules.yaml review.variant）
- 学伴出的题先过检查才给学生；正确答案只留在后端，页面只拿到题干和选项
- 当天出好的题存在 <data>/_review/<课程>/<错题 ID>.json，刷新不重出；做过的题记进 used，以后不再出
"""
import html
import json
import logging
import os
import pathlib
import random
import re
import tempfile

import jsonschema

import check_overlay as co

CHOICE = {"$ref": "#/definitions/choice_block", "definitions": co.SCHEMA["definitions"]}    # 与补充里的选择题同一形状
log = logging.getLogger("workbench.review")


def _norm(text):
    return " ".join(str(text or "").split())


def _plain(fragment):
    """受限 HTML（已过白名单）转成纯文字，页面按文字显示。块级标签之间留空格，行内标签直接去掉。"""
    spaced = re.sub(r"</?(p|br|li|ul|ol|pre|blockquote|table|tr|td|th)\b[^>]*>", " ", fragment)
    return _norm(html.unescape(re.sub(r"<[^>]*>", "", spaced)))


def check_choice(block, kp, item_kind, code=None):
    """学伴出的选择题的通用检查（复习变式题、warm-up 诊断题共用）：code 是必须有错误选项对着的误区。返回问题列表。"""
    found = [f"schema: {e.message}" for e in jsonschema.Draft7Validator(CHOICE).iter_errors(block)]
    if found:
        return found
    say = lambda rule, ok, msg: ok or found.append(f"{rule}: {msg}")   # noqa: E731
    right = [o for o in block["options"] if o["correct"]]
    say("choice", len(right) == 1 and "misconception" not in right[0], "正确选项须恰好一个，且不带误区编码")
    say("choice", block["item_hash"] == co.item_hash(block), "item_hash 与题目内容不一致")
    say("choice", block["item_kind"] == item_kind, f"这道题的 item_kind 须是 {item_kind}")
    codes = {o.get("misconception") for o in block["options"]} - {None}
    say("misconception", codes <= {m["code"] for m in kp.get("misconceptions", [])} | {"other"}, f"误区编码不属于 {kp['id']}")
    say("misconception", code in (None, "other") or code in codes, f"要有一个错误选项对着误区 {code}")
    found.extend(f"html: {e}" for e in co.html_errors(block["explanation"]))
    return found


def check_variant(block, mistake, kp, used):
    """返回问题列表，空才给学生做。"""
    found = check_choice(block, kp, "review", mistake["misconception"])
    if found[:1] and found[0].startswith("schema"):
        return found
    if block["item_hash"] in {mistake["item_hash"], *used}:
        found.append("variant: 和原题或以前出过的变式题重复")
    if _norm(block["stem"]) in _norm(mistake["stem_snapshot"]):
        found.append("variant: 题干照抄了原题")
    return found


def question(block):
    """给页面的样子：只有题干和选项，不带对错、误区和讲解。"""
    order = list(range(len(block["options"])))
    random.Random(block["item_hash"]).shuffle(order)          # 每次一样，但正确答案不总在第一个
    return {"item_hash": block["item_hash"], "stem": block["stem"], "options": [{"i": i, "text": block["options"][i]["text"]} for i in order]}


def snapshot(block):
    """选择题记进错题本的题干快照：题干加 A、B、C… 各选项。"""
    return "\n".join([block["stem"], *(f"{chr(65 + k)}. {o['text']}" for k, o in enumerate(block["options"]))])


def save_json(path, record):
    """先写临时文件再改名，断电不会留半份。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf8", newline="\n") as f:
        json.dump(record, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


class Reviews:
    def __init__(self, data_dir):
        self.root = pathlib.Path(data_dir) / "_review"

    def _path(self, course, mistake_id):
        return self.root / course.id / f"{int(mistake_id)}.json"

    def _load(self, course, mistake_id):
        try:
            return json.loads(self._path(course, mistake_id).read_text(encoding="utf8"))
        except (OSError, ValueError):            # 没有或手改坏了：当作没出过
            return {"used": [], "today": None}

    def _save(self, course, mistake_id, record):
        save_json(self._path(course, mistake_id), record)

    @staticmethod
    def _names(course):
        return {m["code"]: m["name"] for kp in course.kps.values() for m in kp.get("misconceptions", [])}

    def due(self, learner, course):
        """今天要复习的错题（每日上限、排序由 list_due_reviews 定），不带题干快照。"""
        out, day, names = learner.list_due_reviews(course_id=course.id), learner._today()[0], self._names(course)
        items = []
        for m in out["items"]:
            today = self._load(course, m["id"])["today"]
            items.append({"mistake_id": m["id"], "kp_id": m["kp_id"], "kp_title": course.kps.get(m["kp_id"], {}).get("title"),
                          "misconception": {"code": m["misconception"], "name": names.get(m["misconception"])} if m["misconception"] else None,
                          "box": m["box"], "next_review_at": m["next_review_at"], "ready": bool(today and today["day"] == day)})
        return {"items": items, "done_today": out["done_today"], "remaining_today": out["remaining_today"]}

    @staticmethod
    def _question(mistake_id, block):
        return {"mistake_id": mistake_id, **question(block)}

    def prepare(self, learner, course, tutor, mistake_id):
        """给一道今天到期的错题出变式题（当天出过就直接给）。返回 (HTTP 状态码, 响应体)。"""
        m = next((x for x in learner.list_due_reviews(course_id=course.id)["items"] if x["id"] == mistake_id), None)
        if m is None:
            return 404, {"detail": "今天没有这道要复习的错题"}
        record, day = self._load(course, mistake_id), learner._today()[0]
        if record["today"] and record["today"]["day"] == day:
            return 200, self._question(mistake_id, record["today"]["block"])
        if tutor is None:
            return 503, {"detail": "学伴还没接入"}
        kp, code = course.kps[m["kp_id"]], m["misconception"]
        brief = {"task": "variant",
                 "mistake": {"kp_id": kp["id"], "kp_title": kp["title"], "objectives": dict(enumerate(kp["objectives"], 1)),
                             "stem_snapshot": m["stem_snapshot"], "answer_ref": m["answer_ref"],
                             "misconception": {"code": code, "name": self._names(course).get(code)} if code else None,
                             "misconceptions": {x["code"]: x["name"] for x in kp.get("misconceptions", [])}},   # 别的错误选项只能对着这些
                 "write": {"block": "choice", "item_kind": "review", "misconception_option": code if code != "other" else None,
                           "html_tags": co.RULES["html"]["tags"], "avoid_item_hashes": [h for h in [m["item_hash"], *record["used"]] if h]}}
        try:
            block = tutor(brief)
        except Exception as e:                   # 学伴超时、模型出错：这次不出
            log.warning("学伴没出变式题：%s", e)
            return 422, {"degrade_to_hint": True, "problems": [f"tutor: 学伴没出出来（{type(e).__name__}）"]}
        problems = check_variant(block, m, kp, record["used"])
        if problems:
            return 422, {"degrade_to_hint": True, "problems": problems}
        record["today"] = {"day": day, "kp_id": kp["id"], "block": block}
        self._save(course, mistake_id, record)
        return 200, self._question(mistake_id, block)

    def answer(self, learner, course, mistake_id, item_hash, option):
        """学生交答案：后端判对错，记复习作答事件，再按对错换盒。"""
        record, day = self._load(course, mistake_id), learner._today()[0]
        today = record["today"]
        if not today or today["day"] != day or today["block"]["item_hash"] != item_hash:
            return 404, {"detail": "这道变式题不在今天的复习里"}
        if today.get("answered"):
            return 409, {"detail": "这道题已经做过了"}
        block = today["block"]
        if type(option) is not int or not 0 <= option < len(block["options"]):
            return 422, {"detail": "选项序号不对"}
        picked = block["options"][option]
        event = {"course_id": course.id, "version": course.version, "kp_id": today["kp_id"], "op": "answer", "item_kind": "review",
                 "item_hash": item_hash, "is_transfer": block["is_transfer"], "result": "correct" if picked["correct"] else "incorrect"}
        session = course.kps.get(today["kp_id"], {}).get("session")
        if session:
            event["session_id"] = session
        if not picked["correct"]:
            event["misconception"] = picked.get("misconception", "other")
        recorded = learner.record_event(event)
        mistake = learner.record_review(mistake_id=mistake_id, event_id=recorded["event_id"])["mistake"]
        today["answered"] = True
        record["used"].append(item_hash)
        self._save(course, mistake_id, record)
        return 200, {"result": event["result"], "feedback": picked.get("feedback"), "correct_option": next(i for i, o in enumerate(block["options"]) if o["correct"]),
                     "explanation": _plain(block["explanation"]), "mistake": mistake}
