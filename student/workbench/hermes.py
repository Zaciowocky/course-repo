"""工作台这头的 Hermes 学伴：把提问、提示、出题、写补充转发给学伴服务（student/tutor/hermes_tutor.py），接口同替身学伴（standin.py）。

- chat：带上上下文包，再带上这个知识点和这一页的课程内容（标题、教学目标、误区、本页题目；Hermes 环境不读课程包），
  学伴的回答一段段转给 ask.py；回答完学伴给的摘要、误区假设、讲法，由这里用学伴的工具（本地 MCP 的 14 个）写进问答记忆和讲法记忆
- 答案要点（课件折叠在 <details> 里的“答案要点与解析”）到第 4 级“答案讲解”才带给学伴：学伴拿不到，就说不出答案，不只靠提示词管
- 学生画像也带给学伴（问卷、这个知识点的档位、还在犯的误区、有缺口的先修、问过什么、哪种讲法有用）：画像不进上下文包（context.schema.json），
  由这里用学伴的工具查出来；不带学生原话、学号
- 放映课件（deck.py）再带上这一页幻灯片的文字：外壳页里没有内容，不带的话学伴不知道学生在看什么
- write：学伴写回来的题补上 item_hash（check_overlay 的算法）；选项上不是这个知识点登记过的误区编码去掉（学生选它记 other）；
  放映模式的题包，题型按档位规则填，不听模型的；迁移题例外：模型没认定是迁移题就退回重写，不替它打勾
  格式不合契约先让学伴照着问题改一次，内容合不合格仍由各处原有的检查判，不合格照常降级
- start：工作台加 --hermes 时起学伴服务的进程，等它能用；起不来把它的输出带回来
"""
import hashlib
import json
import os
import pathlib
import subprocess
import time
import urllib.error
import urllib.request

import jsonschema

import check_overlay as co
import deck as dk
from learner.store import KINDS
from records import DOMAINS

TUTOR = pathlib.Path(__file__).resolve().parents[1] / "tutor/hermes_tutor.py"
TIMEOUT = 120                 # 一次回答或出题最多等这么久（秒）
PAGE_TEXT = 3000              # 提问时带上的本页文字最多这么长


class TutorError(RuntimeError):
    pass


class _NoAnswer(co._Nodes):
    """节点文字，跳过 <details> 里的：课件把“答案要点与解析”折叠在那里。"""

    def handle_data(self, data):
        if "details" not in self.stack:
            super().handle_data(data)


def about_student(tools, course, kp):
    """回答时要用的画像：只取和这个知识点有关的，编码换成名字，学伴照着决定怎么讲。"""
    state = tools.get_kp_state(kp_ids=[kp["id"]])["items"][0]
    names = {m["code"]: m["name"] for m in kp.get("misconceptions", [])}
    memory = tools.search_memory(kp_id=kp["id"], kinds=["qa", "strategies"], limit=5)
    score = {s["kind"]: s["rating_up"] - s["rating_down"] for s in memory["strategies"]}
    return {**tools.profile, "prior_self": {DOMAINS.get(k, k): v for k, v in tools.profile.get("prior_self", {}).items()},
            "state": "unseen" if state["pending"] else state["state"],
            "misconceptions": [names[m["code"]] for m in state["misconceptions_active"] if m["code"] in names],
            "weak_prerequisites": [course.kps[g["kp_id"]]["title"] for g in tools.get_prereq_gaps(kp_id=kp["id"])["gaps"]
                                   if g["state"] == "gap" and g["kp_id"] in course.kps],
            "asked": [{"question": q["question_summary"], "answer": q["answer_summary"]} for q in memory["qa"][:3]],
            "helped": [k for k, n in score.items() if n > 0], "not_helped": [k for k, n in score.items() if n < 0]}


def _registered(brief):
    """这个知识点登记过的误区编码：诊断题放在 kp 里，变式题在 mistake 里，补充在 write 里。没带就返回 None（不动）。"""
    for part in (brief.get("kp"), brief.get("mistake"), brief.get("write")):
        if isinstance(part, dict) and isinstance(part.get("misconceptions"), dict):
            return set(part["misconceptions"]) | {"other"}
    return None


class Hermes:
    def __init__(self, url, course_dir):
        self.url, self.course_dir = url.rstrip("/"), pathlib.Path(course_dir)

    def _post(self, path, body):
        req = urllib.request.Request(self.url + path, data=json.dumps(body, ensure_ascii=False).encode("utf8"),
                                     headers={"Content-Type": "application/json"})
        try:
            return urllib.request.urlopen(req, timeout=TIMEOUT)
        except urllib.error.HTTPError as e:
            raise TutorError(f"学伴服务回 {e.code}：{e.read().decode('utf8', 'replace')[:200]}") from e
        except OSError as e:
            raise TutorError(f"连不上学伴服务：{e}") from e

    def _activity(self, page, activity_id, answer):
        """这一页写着这个活动编号的节点的文字：题目；answer 为真才带上答案要点与解析。"""
        nodes = (co._Nodes if answer else _NoAnswer)((self.course_dir / page["file"]).read_text(encoding="utf8")).nodes
        texts = (" ".join("".join(n["text"]).split()) for n in nodes.values())
        return next((t[:2000] for t in texts if activity_id in t), None)

    @staticmethod
    def _slide_text(course, page_id):
        """放映课件这一页的文字；不是放映课件返回空。"""
        d = dk.find(course)
        return d.text(page_id)[:PAGE_TEXT] if d else ""

    def chat(self, message, context, tools, course):
        kp = course.kps[context["kp_id"]]
        page = course.pages.get(context.get("page_id"))
        act = (context.get("activity") or {}).get("activity_id")
        answer = context["hint_level"] >= 4                 # 给到“答案讲解”这一级才带答案要点
        body = {"message": message, "context": context, "student": about_student(tools, course, kp),
                "kp": {"title": kp["title"], "objectives": kp["objectives"],
                       "misconceptions": {m["code"]: m["name"] for m in kp.get("misconceptions", [])}},
                "page": {"title": page["title"], "activity": self._activity(page, act, answer) if act else None,
                         "text": "" if act and not answer else self._slide_text(course, page["id"])} if page else None}   # 在做题：整页文字里可能有答案
        meta, event = {}, None
        with self._post("/chat", body) as r:
            for raw in r:
                line = raw.decode("utf8").rstrip("\r\n")
                if line.startswith("event: "):
                    event = line[7:]
                elif line.startswith("data: "):
                    data = json.loads(line[6:])
                    if event == "delta" and isinstance(data.get("text"), str):
                        yield {"type": "delta", "text": data["text"]}
                    elif event == "error":
                        raise TutorError(data.get("message") or "学伴出错")
                    elif event == "done" and isinstance(data, dict):
                        meta = data
        kind = meta.get("strategy") if meta.get("strategy") in KINDS else None
        qa_id = None
        if context["trigger"] == "ask" and message:          # 提问才写问答记忆；要提示不算一次问答
            summary = str(meta.get("question_summary") or f"问「{kp['title']}」的问题")[:200]
            extra = {"answer_summary": str(meta["answer_summary"])[:500]} if meta.get("answer_summary") else {}
            qa_id = tools.add_qa(kp_id=kp["id"], question_summary=summary, resolved=False,
                                 **({"page_id": context["page_id"]} if context.get("page_id") else {}), **extra)["qa_id"]
            if kind:
                tools.update_strategy(kp_id=kp["id"], kind=kind, event="used")
        code = meta.get("misconception")
        yield {"type": "done", "qa_id": qa_id, "misconception": code if isinstance(code, str) else None, "strategy": kind}

    def _write(self, brief, retry=None):
        with self._post("/write", {"brief": brief, **({"retry": retry} if retry else {})}) as r:
            block = json.load(r).get("block")
        if brief["task"] == "overlay" and isinstance(block, dict):    # 补充只收这几个字段（generate.WRITES），模型多写的丢掉
            block = {k: block[k] for k in brief["write"].get("fields", ["title", "sources", "blocks"]) if k in block}
        choices = block.get("blocks", []) if brief["task"] == "overlay" and isinstance(block, dict) else [block]
        known, deck = _registered(brief), brief["write"].get("deck") if brief["task"] == "overlay" else None
        for b in choices:
            if known is not None and isinstance(b, dict) and b.get("type") == "choice" and isinstance(b.get("options"), list):
                for o in b["options"]:              # 学伴自己编的误区编码、正确选项上的编码：去掉，学生选错这一项记 other
                    if isinstance(o, dict) and "misconception" in o and (o.get("correct") is True or not isinstance(o["misconception"], str) or o["misconception"] not in known):
                        del o["misconception"]
            if deck and deck["kind"] == "explain_pack" and isinstance(b, dict) and b.get("type") == "choice":
                b["item_kind"] = brief["write"]["item_kind"]
                if not brief["write"]["is_transfer"]:
                    b["is_transfer"] = False
                if isinstance(b.get("options"), list):       # 模型爱把正确答案放在前两个：按题干打乱，同一道题每次顺序一样
                    b["options"].sort(key=lambda o: hashlib.sha256(f"{b.get('stem')}{o}".encode("utf8")).digest())
            if isinstance(b, dict) and b.get("type") == "choice" and isinstance(b.get("stem"), str) and isinstance(b.get("options"), list):
                try:
                    b["item_hash"] = co.item_hash(b)
                except (KeyError, TypeError, AttributeError):    # 选项格式不对：留给检查去挡
                    pass
        return block

    def write(self, brief):
        """格式不合契约就把哪里不对告诉学伴，让它再写一次；还不对就原样交回，由各处原有的检查降级。"""
        block = self._write(brief)
        problems = shape_problems(brief, block)
        return self._write(brief, {"block": block, "problems": problems}) if problems else block


SHAPES = {t: co.SCHEMA["definitions"][f"{t}_block"] for t in ("html", "steps", "reveal", "choice")}


def shape_problems(brief, block):
    """只查格式（契约 overlay.schema.json、受限 HTML、放映模式的题数题型），内容对不对由原有的检查判。"""
    def check(schema, doc, where):
        v = jsonschema.Draft7Validator({**schema, "definitions": co.SCHEMA["definitions"]})
        return [f"{where}{'.' if where and e.absolute_path else ''}{'.'.join(map(str, e.absolute_path))}: {e.message[:200]}" for e in v.iter_errors(doc)]
    if not isinstance(block, dict):
        return ["要输出一个 JSON 对象"]
    if brief["task"] != "overlay":
        blocks, found = [block], check(SHAPES["choice"], block, "")
    else:
        top = {k: v for k, v in co.SCHEMA["properties"].items() if k in ("title", "sources", "blocks")}
        top["blocks"] = {**top["blocks"], "items": {"type": "object"}}
        found = check({"type": "object", "required": ["title", "sources", "blocks"], "properties": top}, block, "")
        blocks = block["blocks"] if isinstance(block.get("blocks"), list) else []
        for i, b in enumerate(blocks):
            shape = SHAPES.get(b["type"]) if isinstance(b, dict) and isinstance(b.get("type"), str) else None
            found += check(shape, b, f"blocks[{i}]") if shape else [f"blocks[{i}]: type 只能是 {'、'.join(SHAPES)}"]
    if not found:
        found = [f"html: {e}" for b in blocks for t in co._block_html(b) for e in co.html_errors(t)]
    deck = brief["write"].get("deck") if brief["task"] == "overlay" else None
    if deck and not found:
        found = co.deck_errors(deck["kind"], deck["tier"], blocks)
        missing = set(brief["write"]["must_cover"]) - {c for b in blocks for c in b.get("covers", [])}
        found += [f"blocks[{i}]: 正确选项须恰好一个" for i, b in enumerate(blocks) if b["type"] == "choice" and sum(o["correct"] for o in b["options"]) != 1]
        found += [f"covers 少了目标 {'、'.join(map(str, sorted(missing)))}"] if missing else []
    return found[:8]


def start(python, data_dir, port=18100, wait=120):
    """起学伴服务（Hermes 环境的 python 跑 hermes_tutor.py），等 /health 能用。返回 (进程, 地址)。
    密钥由环境变量传过去（工作台自己不读）；学伴服务的输出写在 <data>/_hermes/tutor.log。"""
    home = pathlib.Path(data_dir) / "_hermes"
    home.mkdir(parents=True, exist_ok=True)
    log_path = home / "tutor.log"
    log = open(log_path, "w", encoding="utf8")
    proc = subprocess.Popen([str(python), str(TUTOR), "--port", str(port), "--home", str(home)], stdout=log, stderr=subprocess.STDOUT,
                            env={**os.environ, "PYTHONUTF8": "1"})
    url, deadline = f"http://127.0.0.1:{port}", time.monotonic() + wait
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            log.close()
            tail = log_path.read_text(encoding="utf8", errors="replace").strip().splitlines()[-3:]
            raise TutorError("学伴服务没起来：" + (" / ".join(tail) or f"退出码 {proc.returncode}"))
        try:
            with urllib.request.urlopen(url + "/health", timeout=2) as r:
                if json.load(r).get("ok"):
                    return proc, url
        except OSError:
            pass
        time.sleep(0.5)
    proc.terminate()
    raise TutorError(f"学伴服务 {wait} 秒内没起来，看 {log_path}")
