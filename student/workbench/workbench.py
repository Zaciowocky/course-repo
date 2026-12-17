"""学生工作台后端：打开课件 + 插入补充 + 记学习事件。任务书 2.2、4.5。

- 只监听 127.0.0.1；原始课件只读，送出时在末尾加两行脚本，磁盘上的文件不变
- 补充只存本机 <data>/_overlay/<课程>/<页面>/<OV-id>.json
- 写入前、展示前都用 overlay/check_overlay.py 检查，不合格就不写入、不展示
- 学伴生成补充前后的把关在 generate.py：按画像定补什么、先查复用、写完再核档位
- 错题回顾在 review.py：到期的错题请学伴出变式题，检查后给学生做，按对错换盒
- warm-up 在 warmup.py：开课前请学伴出诊断题摸先修，后端判分，按证据分流（直接进核心 / 插短补习 / 先做区分性诊断）
- 进页、离页、作答（课件的即学即测与补充里的练习）记进本机 <data>/learner.db，经 student/learner 写入（与本地 MCP server 共用）；判错的进错题本
- 进度上报在 report.py：按档位算一节课的统计数字（只有数字，不带原文），生成给学生看的中文预览；补充的生成与降级按课节记在本机
- 课程服务的账号在 account.py（学号 + 初始密码登录、首次先改密，本机只存 token），收发在 hub.py；上报档位存在基础画像里
- 上报的草稿与发件箱在 outbox.py：确认过的报告原样排队发，断网留着，开工作台时和每天 22:00 补报
- /report 页面：登录改密、选档位、预览确认、看发件箱，导出或清空自己在课程服务上的数据
- 课程换了版本：开工作台时按迁移清单处理本机的补充（挂回 / 复核 / 停用）和画像（标待复核），见 rebind.py；
  学伴按新内容重写的补充写入后，同一节点同一种类待复核的旧补充停用
- 课程同步在 sync.py：查新版本、下载，没有学到一半的课节才换（或学生确认），换完再绑定
- /me“我的记录”在 records.py：看画像和四个记忆库、改初问卷、删记忆、导出，发起更正（“会了”要做验证题）
- 学伴问答在 ask.py：提问、提示四级，回答用 SSE 推给页面；课件作答带上作答前用到的提示级别
- 学伴：hermes.py 转发给 Hermes 学伴服务（--hermes / --tutor），standin.py 是替身（--standin）

检查器和契约用工作台自带的，课程包只读 course/ 与 materials/（换版本时只用 git 切到老师发布的 tag），不执行课程包里的代码。
"""
import argparse
import collections
import html
import itertools
import json
import logging
import os
import pathlib
import re
import sys
import tempfile
import threading

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "overlay"))
import check_overlay as co  # noqa: E402
import generate as gen  # noqa: E402
import rebind as rb  # noqa: E402
import review as rv  # noqa: E402
import warmup as wu  # noqa: E402

sys.path.insert(0, str(REPO / "student"))
from learner.knowledge import load_knowledge  # noqa: E402
from learner.store import Learner, LocalError  # noqa: E402
import report as rp  # noqa: E402
import account as acct  # noqa: E402
import hub as hb  # noqa: E402
import outbox as ob  # noqa: E402
import records as rc  # noqa: E402
import ask as ak  # noqa: E402
import sync as sy  # noqa: E402
import deck as dk  # noqa: E402

PORT = 18090
INJECT = ('<script src="/wb/overlay.js" data-wb-page="{page}" defer></script>\n'
          '<script src="/wb/events.js" data-wb-page="{page}" defer></script>\n'
          '<script src="/wb/tutor.js" data-wb-page="{page}" defer></script>\n')
INJECT_READING = ('<script src="/wb/overlay.js" data-wb-page="{page}" data-wb-reading="1" defer></script>\n'
                  '<script src="/wb/events.js" data-wb-page="{page}" defer></script>\n'
                  '<script src="/wb/tutor.js" data-wb-page="{page}" defer></script>\n')
STATIC = {"overlay.js", "events.js", "index.js", "index.css", "review.js", "warmup.js", "report.js", "me.js", "tutor.js", "deck.js", "deck.css"}
PAGE_OPS = {"page_enter", "page_leave", "answer", "overlay_reveal"}   # 页面能记的操作，其余由学伴记
PAGE_FIELDS = {"page_id", "op", "activity_id", "result", "misconception", "duration_s", "overlay_id", "item_hash", "option"}
OVERLAY_FIELDS = {"overlay_id", "item_hash", "option"}                # 补充里的练习：页面只说哪份补充、哪道题、选了第几个
INSERT_OPS = {"page_enter", "page_leave"}                             # 看学伴插页：进页、离页带上 overlay_id
LIMIT = co.RULES["insert"]["max_active_per_node"]
BLOCKS = {d["properties"]["type"]["const"] for name, d in co.SCHEMA["definitions"].items() if name.endswith("_block")}
log = logging.getLogger("workbench")


class Store:
    """本机的补充文件。目录和文件名都由已登记的 ID 拼出来，不接受外部路径。"""

    def __init__(self, course_dir, data_dir):
        self.course_dir = pathlib.Path(course_dir).resolve()
        self.root = pathlib.Path(data_dir) / "_overlay"
        self._cached = None
        self.tally = rp.Tally(data_dir)         # 按课节记补充生成了几份、降级为提示几次，上报 overlay_stats 用

    @property
    def degraded(self):
        """降级为提示的总次数（各课节加起来）。"""
        return self.tally.total("degraded_to_hint")

    def count(self, page_id, key):
        self.tally.add(self.course(), str(page_id), key)

    def course(self):
        """当前课程。解析一次要读全部页面，所以按 course/ 与 materials/ 下文件的修改时间缓存，任何文件变了就重读。"""
        stamp = self._stamp()
        if self._cached is None or self._cached[0] != stamp:
            self._cached = (stamp, co.Course(self.course_dir))
        return self._cached[1]

    def _stamp(self):
        out = []
        for top in ("course", "materials"):
            for dirpath, _, names in os.walk(self.course_dir / top):
                for name in names:
                    st = os.stat(os.path.join(dirpath, name))
                    out.append((dirpath, name, st.st_mtime_ns, st.st_size))
        return tuple(sorted(out))

    def folder(self, course, page_id):
        return self.root / course.id / page_id

    def load(self, course, page_id):
        """返回 (能展示的补充, 没展示的及原因)。坏文件不影响其他补充。"""
        shown, skipped, per_node = [], [], {}
        for path in sorted(self.folder(course, page_id).glob("*.json")):
            try:
                ov = json.loads(path.read_text(encoding="utf8"))
                reasons = self._problems(ov, course, page_id, path.stem)
            except Exception as e:                       # 手改坏的、读不出来的
                reasons = [f"文件读不出来：{type(e).__name__}"]
            if reasons:
                skipped.append({"id": path.stem, "reasons": reasons})
            else:
                shown.append(ov)
        shown.sort(key=lambda o: (o["generated_at"], o["id"]))
        for ov in shown:
            per_node.setdefault(ov["node_id"], []).append(ov)
        extra = [ov for group in per_node.values() for ov in group[LIMIT:]]
        skipped += [{"id": ov["id"], "reasons": [f"同一节点最多 {LIMIT} 份"]} for ov in extra]
        return [ov for ov in shown if ov not in extra], skipped

    def _problems(self, ov, course, page_id, stem):
        # 不认识的组件类型：忽略并计数，不抛错（契约 README 冻结规则）
        blocks = ov["blocks"]
        ov["blocks"] = [b for b in blocks if b["type"] in BLOCKS]
        found = co.check(ov, course)
        if not found and (ov["page_id"], ov["id"]) != (page_id, stem):
            found = ["文件位置与内容不一致"]
        if not found and ov["status"] != "active":
            found = [f"状态是 {ov['status']}"]
        if not found and "page_hash" in ov:              # 放映模式：老师改了这一页的字，旧补充不再展示
            d = dk.find(course)
            if d is None or d.page_hash(page_id) != ov["page_hash"]:
                found = [f"{gen.CHANGED}，要重新生成"]
        ov["ignored_blocks"] = len(blocks) - len(ov["blocks"])
        return found

    def save(self, ov):
        """写入一份补充；返回问题列表，非空表示没写入、应降级为提示。"""
        course = self.course()
        problems = co.check(ov, course)
        if not problems and ov["status"] != "active":
            problems = ["status: 新写入的补充必须是 active"]
        if not problems:
            others = [o for o in self.load(course, ov["page_id"])[0]
                      if o["node_id"] == ov["node_id"] and o["id"] != ov["id"]]
            if len(others) >= LIMIT:
                problems = ["insert: 这个节点的补充已经到上限"]
        if problems:
            self.tally.add(course, str(ov.get("page_id")), "degraded_to_hint")
            return problems
        folder = self.folder(course, ov["page_id"])
        folder.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")       # 先写临时文件再改名，断电不会留半份
        with os.fdopen(fd, "w", encoding="utf8", newline="\n") as f:
            json.dump(ov, f, ensure_ascii=False, indent=1)
        os.replace(tmp, folder / f"{ov['id']}.json")
        self.tally.add(course, ov["page_id"], "generated")
        self._replace_reviewed(folder, ov)
        return []

    @staticmethod
    def _replace_reviewed(folder, ov):
        """复核做完：同一节点、同一种类待复核的旧补充，由这份按新内容写的接替，旧的停用（overlay-rules.yaml rebind_notes）。"""
        for path in folder.glob("*.json"):
            try:
                old = json.loads(path.read_text(encoding="utf8"))
                stale = old["status"] == "needs_review" and (old["node_id"], old["kind"]) == (ov["node_id"], ov["kind"])
            except Exception:                            # 坏文件不管，展示时照样被检查挡住
                continue
            if stale and path.stem != ov["id"]:
                rb._write(path, {**old, "status": "disabled"})

    def remove(self, page_id, overlay_id):
        course = self.course()
        if page_id not in course.pages or not re.fullmatch(co.SCHEMA["properties"]["id"]["pattern"], overlay_id):
            return False
        path = self.folder(course, page_id) / f"{overlay_id}.json"
        existed = path.exists()
        path.unlink(missing_ok=True)
        return existed


def kp_for_event(page: dict, body: dict) -> str:
    """一页多知识点时按活动归因；单知识点页/页面级事件仍归主知识点。"""
    if body.get("op") == "answer" and body.get("activity_id"):
        activity = next((a for a in page.get("activities") or []
                         if a["id"] == body["activity_id"]), None)
        if activity:
            return activity["kp"]
        if page.get("activities"):
            raise LocalError("LOCAL-422-01", "活动不属于这一页")
    return page["kp"]


class Events:
    """把页面上的操作记进 <data>/learner.db。第一次记的时候才打开；打不开只影响记录，课件和补充照常。"""

    def __init__(self, store, data_dir):
        self.store, self.path = store, pathlib.Path(data_dir) / "learner.db"
        self.learner, self._lock = None, threading.Lock()
        self.hints = None            # 课件作答前用到的提示级别：(课程, 页面, 活动, 对错) → 级别，由学伴问答给

    def open(self):
        with self._lock:
            if self.learner is None:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.learner = Learner(self.path, load_knowledge(self.store.course_dir))
            return self.learner

    def record(self, body):
        """页面只给页面 ID、操作、活动 ID、对错、误区编码、停留秒数；知识点、课节、课程版本按课程清单补上，页面说了不算。
        补充里的练习只给补充 ID、题目指纹和选项序号，对错、误区、题型按磁盘上的补充判。判错的记进错题本。"""
        course = self.store.course()
        page = course.pages.get(body.get("page_id"))
        if page is None:
            raise LookupError("没有这一页")
        if body.get("op") not in PAGE_OPS or set(body) - PAGE_FIELDS:
            raise LocalError("LOCAL-422-01", f"页面只能记 {sorted(PAGE_OPS)}，字段只能有 {sorted(PAGE_FIELDS)}")
        kp_id = kp_for_event(page, body)
        event = {**body, "course_id": course.id, "version": course.version, "kp_id": kp_id, "session_id": page["id"][3:6]}
        mistake = None
        if event["op"] == "answer" and OVERLAY_FIELDS & set(body):
            mistake = self._overlay_answer(course, page, event)
        elif event["op"] in INSERT_OPS and OVERLAY_FIELDS & set(body) == {"overlay_id"}:
            event["kp_id"] = self._insert_kp(course, page, body["overlay_id"])
        elif OVERLAY_FIELDS & set(body):
            raise LocalError("LOCAL-422-01", "补充练习的字段只能用在作答上")
        elif event["op"] == "answer":
            if not re.fullmatch(r"ACT-S\d{2}-\d{3}", str(event.get("activity_id"))):
                raise LocalError("LOCAL-422-01", "课件作答要带活动 ID")
            event["item_kind"] = "check"                                  # 课件里的即学即测是检测题
            event["done"] = event.get("result") == "correct"              # 答对了这道题才算做完，答错还能再答
            level = self.hints(course, page["id"], event["activity_id"], event.get("result")) if self.hints else 0
            if level:
                event["hint_level"] = level
            code = event.pop("misconception", None)
            if event.get("result") in ("incorrect", "partial"):          # 编码只能取知识库登记的，取不到记 other
                known = {m["code"] for kp in course.kps.values() for m in kp.get("misconceptions", [])}
                event["misconception"] = code if code in known else "other"
                mistake = {"item": {"activity_id": event["activity_id"]}, "answer_ref": event["activity_id"],
                           "stem_snapshot": self._activity_text(page, event["activity_id"])}
        learner = self.open()
        revisit = event["op"] == "page_enter" and "overlay_id" not in event and learner.is_revisit(course.id, page["id"])
        recorded = [learner.record_event(event)]
        if revisit:                                                       # 跳回看过的页：另记一条纠结信号
            recorded.append(learner.record_event({**event, "op": "revisit"}))
        if mistake and not recorded[0]["duplicate"]:
            code = {"misconception": event["misconception"]} if "misconception" in event else {}
            recorded[0]["mistake"] = learner.add_mistake(kp_id=event["kp_id"], judged_by="auto", source_event_id=recorded[0]["event_id"],
                                                         **mistake, **code)
        return recorded

    def _insert_kp(self, course, page, ov_id):
        """插在这一页后面的学伴插页讲的是哪个知识点（可能是先修）；不是正在展示的插页就不记。"""
        ov = next((o for o in self.store.load(course, page["id"])[0] if o["id"] == ov_id and o["kind"] == "insert_slide"), None)
        if ov is None:
            raise LocalError("LOCAL-422-01", "这一页后面现在没有这张学伴插页")
        return ov["kp_id"]

    def _overlay_answer(self, course, page, event):
        """补充里的选择题：按当前展示的那份补充判对错，改写成作答事件；判错时返回要记进错题本的内容。"""
        if set(event) & {"activity_id", "result", "misconception"}:
            raise LocalError("LOCAL-422-01", "补充练习的对错由工作台判，页面不能给 activity_id、result、misconception")
        ov_id, item, picked = event.get("overlay_id"), event.pop("item_hash", None), event.pop("option", None)
        ov = next((o for o in self.store.load(course, page["id"])[0] if o["id"] == ov_id), {})
        block = next((b for b in ov.get("blocks", []) if b["type"] == "choice" and b["item_hash"] == item), None)
        if block is None:
            raise LocalError("LOCAL-422-01", "这一页现在没有展示这道补充练习")
        if type(picked) is not int or not 0 <= picked < len(block["options"]):
            raise LocalError("LOCAL-422-01", "选项序号不对")
        option, right = block["options"][picked], next(o for o in block["options"] if o["correct"])
        event.update(kp_id=ov["kp_id"], item_hash=item, item_kind=block["item_kind"], is_transfer=block["is_transfer"],
                     result="correct" if option["correct"] else "incorrect")
        if option["correct"]:
            return None
        event["misconception"] = option.get("misconception", "other")
        return {"item": {"item_hash": item}, "stem_snapshot": rv.snapshot(block), "student_answer": option["text"], "answer_ref": right["text"]}

    def _activity_text(self, page, activity_id):
        """课件里写着这个活动编号的那个节点的文字（题目与答案要点），做错题本的题干快照。"""
        nodes = co._Nodes((self.store.course_dir / page["file"]).read_text(encoding="utf8")).nodes
        texts = (" ".join("".join(n["text"]).split()) for n in nodes.values())
        return next((t[:2000] for t in texts if activity_id in t), f"{page['id']} 的即学即测 {activity_id}")


async def json_body(request):
    try:
        body = json.loads(await request.body())
    except ValueError:
        raise HTTPException(400, "不是 JSON")
    if not isinstance(body, dict):
        raise HTTPException(400, "应为 JSON 对象")
    return body


def deck_chapters(deck, pages):
    """放映课件的目录：按放映顺序，连着讲同一个知识点的页并成一章。"""
    by_slide = sorted((p for p in pages if p["id"] in deck.slides), key=lambda p: deck.slides[p["id"]])
    return [list(g) for _, g in itertools.groupby(by_slide, key=lambda p: p["kp"])]


def index_html(store, demo):
    course = store.course()
    syllabus = co._yaml(store.course_dir / "course/syllabus.yaml")
    esc, rows, deck = html.escape, [], dk.find(course)
    for session in syllabus["sessions"]:
        rows.append(f"<h2>{esc(session['id'])} · {esc(session['title'])}"
                    f"<a class=warm href='/warmup?session={esc(session['id'])}'>课前 warm-up →</a>"
                    f"<a class=warm href='/report?session={esc(session['id'])}'>学完上报 →</a></h2><ul class=pages>")
        pages = [p for p in course.pages.values() if p["id"].split("-")[1] == session["id"]]
        for group in deck_chapters(deck, pages) if deck else [[p] for p in pages]:
            first, kp = group[0], course.kps[group[0]["kp"]]
            n = sum(len(store.load(course, p["id"])[0]) for p in group)
            href, where = f"/{first['file']}", first["id"]
            if deck:                                      # 放映课件：连着讲同一个知识点的页是一章，点开从这一章的第一页放
                a, b = deck.slides[first["id"]], deck.slides[group[-1]["id"]]
                href, where = f"/deck#{first['id']}", f"第 {a}—{b} 页" if b > a else f"第 {a} 页"
            rows.append(f"<li><a href='{esc(href)}'>{esc(kp['title'])}</a>"
                        f"<span class=meta>{esc(where)} · {'必修' if kp.get('core') else '选修'}</span>"
                        + (f"<span class=badge>{n} 份补充</span>" if n else "") + "</li>")
        rows.append("</ul>")
    if deck:                                              # 放映课件：整门课在一个放映页里看
        rows.insert(0, "<p class=deck-entry><a href='/deck'>▶ 进入放映模式</a>"
                       "<span class=meta>像看 PPT 一样翻页；哪页不懂点一下，学伴备好了题和解析</span></p>")
    text = (HERE / "static/index.html").read_text(encoding="utf8")
    for key, value in (("title", esc(syllabus["course"]["title"])), ("version", esc(f"{course.id} v{course.version}")),
                       ("demo_hidden", "" if demo else "hidden"), ("rows", "".join(rows))):
        text = text.replace("{{%s}}" % key, value)
    return text


def rebind_at_start(store, events):
    """课程可能换了版本：对照迁移清单处理本机的补充和画像（rebind.py）。出什么错都不挡住开工作台，下次启动再试。"""
    try:
        return rb.run(store, events.open)
    except Exception as e:
        log.warning("再绑定没做成（%s），下次启动再试", e)
        return {"failed": type(e).__name__}


def rebind_note(out):
    """再绑定结果的一句话，开工作台时打印；什么都没动返回 None。"""
    if not out:
        return None
    if "version" not in out:
        return f"课程改版后的再绑定没做成（{out['failed']}），下次启动再试"
    n = collections.Counter(o["result"] for o in out["overlays"])
    parts = [f"课程 {out['course_id']} 现在是 {out['version']}：补充挂回 {n['keep']}、待复核 {n['review']}、停用 {n['disable']}",
             f"画像里 {len(out['kps_changed'])} 个知识点待复核"]
    parts += [f"{len(out['bad_lists'])} 份迁移清单不合格，当作没有"] if out["bad_lists"] else []
    parts += [f"补充没改成（{out['failed']}）"] if out.get("failed") else []
    parts += [f"画像没对照完（{out['profile_failed']}）"] if out.get("profile_failed") else []
    return "；".join(parts)


def sync_note(out):
    """开工作台时自动换了版本的一句话；没换返回 None。"""
    if not out:
        return None
    if "to" not in out:
        return f"换版本没做成（{out.get('detail')}），下次启动再试"
    parts = [f"课程从 {out['from']} 换到了 {out['to']}"] + ([out["warning"]] if out.get("warning") else [])
    n = out.get("rebind") or {}
    if "keep" in n:
        parts.append(f"补充挂回 {n['keep']}、待复核 {n['review']}、停用 {n['disable']}，画像里 {n['kps_changed']} 个知识点待复核")
    return "；".join(parts)


def create_app(course_dir=REPO, data_dir=HERE / "data", demo=False, tutor=None, hub=None, chat=None):
    """tutor：学伴写东西的函数，收 brief（task 为 overlay：返回 {title, blocks, sources}；task 为 variant / diagnostic：
    返回一道复习 / 诊断选择题）；None = 学伴还没接入。hub：课程服务的客户端（hub.Hub）；None = 没配置，不能登录和上报。
    chat：学伴回答提问的函数（见 ask.py）；None = 学伴还没接入。"""
    store = Store(course_dir, data_dir)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store
    app.state.events = events = Events(store, data_dir)
    app.state.reviews = reviews = rv.Reviews(data_dir)
    warmups = wu.Warmups(data_dir)
    records = rc.Records(data_dir)
    asks = ak.Asks(data_dir, store)
    events.hints = asks.on_answer
    app.state.account = account = acct.Account(data_dir, hub) if hub else None
    app.state.outbox = outbox = ob.Outbox(data_dir, store, account, events.open)
    app.state.sync = sync = sy.Sync(store, events, data_dir, account)
    app.state.synced = sync.at_start()             # 下载好的新版本，没有学到一半的课节就换上
    app.state.rebind = rebind_at_start(store, events)
    # 只认本机地址，防止别的网站把域名指到 127.0.0.1 来读学生数据
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def same_origin_writes(request: Request, call_next):
        # 写操作必须带自定义请求头：别的网站发不出来（浏览器会先拦预检）
        if request.method not in ("GET", "HEAD") and request.headers.get("x-workbench") != "1":
            return JSONResponse({"detail": "只接受工作台页面发起的写操作"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/", response_class=HTMLResponse)
    def index():
        return index_html(store, demo)

    @app.get("/deck", response_class=HTMLResponse)
    def deck_page():
        if dk.find(store.course()) is None:
            raise HTTPException(404, "这门课不是放映课件")
        return FileResponse(HERE / "static/deck.html")

    @app.get("/deck/frame", response_class=HTMLResponse)
    def deck_frame():
        course = store.course()
        d = dk.find(course)
        if d is None:
            raise HTTPException(404)
        inserts = [(pid, ov) for pid in d.order for ov in store.load(course, pid)[0] if ov["kind"] == "insert_slide"]
        return HTMLResponse(dk.frame(d, inserts))

    @app.get("/api/deck")
    async def deck_state():
        """放映页要的：每一页是第几张、标题、知识点和档位，哪些页已经备好题包，插了哪些页。"""
        def build():
            course = store.course()
            d = dk.find(course)
            if d is None:
                return 404, {"detail": "这门课不是放映课件"}
            learner = events.open()
            tiers = {kp: gen.deck_tier(learner, kp)[0] for kp in {course.pages[p]["kp"] for p in d.order}}
            pages, inserts = [], []
            for pid in d.order:
                page, shown = course.pages[pid], store.load(course, pid)[0]
                pack = next((ov for ov in shown if ov["kind"] == "explain_pack"), None)
                inserts += [{"page_id": pid, "id": ov["id"], "kp_id": ov["kp_id"], "title": ov["title"]}
                            for ov in shown if ov["kind"] == "insert_slide"]
                pages.append({"page_id": pid, "slide": d.slides[pid], "kp_id": page["kp"], "title": html.unescape(page.get("title", "")),
                              "tier": tiers[page["kp"]], "pack": pack})
            syllabus = co._yaml(store.course_dir / "course/syllabus.yaml")
            return 200, {"course": {"id": course.id, "version": course.version, "title": syllabus["course"]["title"]},
                         "first_pages": d.first_pages(), "pages": pages, "inserts": inserts,
                         "kps": {k: course.kps[k]["title"] for k in tiers}, "html_tags": co.RULES["html"]["tags"],
                         "tutor": tutor is not None, "standin": bool(getattr(tutor, "standin", False))}
        try:
            status, out = await run_in_threadpool(build)
        except LocalError as e:
            return JSONResponse({"code": e.code, "message": e.message}, status_code=503)
        return JSONResponse(out, status_code=status)

    @app.post("/api/deck/prepare")
    async def deck_prepare(request: Request):
        """预生成一页的插页或题包（按画像，规则见 state-gate.yaml deck_pregen）。"""
        body = await json_body(request)
        if set(body) != {"page_id", "kind"} or body["kind"] not in gen.DECK_KINDS:
            raise HTTPException(422, "给 page_id 和 kind（insert_slide / explain_pack）")
        try:
            status, out = await run_in_threadpool(gen.run, events.open(), store, tutor, body["page_id"], None, "pregen", body["kind"])
        except LocalError as e:
            return JSONResponse({"code": e.code, "message": e.message}, status_code=503 if e.code == "LOCAL-412-01" else 422)
        return JSONResponse(out, status_code=status)

    @app.get("/review", response_class=HTMLResponse)
    def review_page():
        return FileResponse(HERE / "static/review.html")

    @app.get("/warmup", response_class=HTMLResponse)
    def warmup_page():
        return FileResponse(HERE / "static/warmup.html")

    @app.get("/me", response_class=HTMLResponse)
    def me_page():
        return FileResponse(HERE / "static/me.html")

    @app.get("/report", response_class=HTMLResponse)
    def report_page():
        return FileResponse(HERE / "static/report.html")

    @app.get("/materials/{name:path}")
    def material(name: str):
        base = store.course_dir / "materials"
        if not re.fullmatch(r"[A-Za-z0-9_./-]+", name):      # 挡掉盘符、反斜杠、Windows 的 ::$DATA 等写法
            raise HTTPException(404)
        path = (base / name).resolve()
        if not path.is_relative_to(base) or not path.is_file():
            raise HTTPException(404)
        rel = path.relative_to(store.course_dir).as_posix()
        page_id = next((p["id"] for p in store.course().pages.values() if p["file"] == rel), None)
        if not page_id:
            return FileResponse(path)
        body = path.read_bytes()
        at = body.lower().rfind(b"</body>")
        at = len(body) if at < 0 else at
        inject = INJECT_READING if getattr(store.course(), "mode", "normal") == "reading" else INJECT
        return Response(body[:at] + inject.format(page=page_id).encode() + body[at:], media_type="text/html; charset=utf-8")

    @app.get("/wb/{name}")
    def static(name: str):
        if name not in STATIC:
            raise HTTPException(404)
        return FileResponse(HERE / "static" / name)

    @app.get("/api/pages/{page_id}/overlays")
    def overlays(page_id: str):
        course = store.course()
        if page_id not in course.pages:
            raise HTTPException(404, "没有这一页")
        shown, skipped = store.load(course, page_id)
        return {"overlays": shown, "skipped": skipped, "html_tags": co.RULES["html"]["tags"]}

    @app.post("/api/overlays")
    async def add_overlay(request: Request):
        ov = await json_body(request)
        problems = store.save(ov)
        if problems:
            return JSONResponse({"saved": False, "degrade_to_hint": True, "problems": problems}, status_code=422)
        return {"saved": True, "id": ov["id"], "page_id": ov["page_id"]}

    @app.post("/api/overlays/generate")
    async def generate_overlay(request: Request):
        body = await json_body(request)
        if set(body) - {"page_id", "node_id", "reason", "kind"}:
            raise HTTPException(422, "只能给 page_id、node_id、reason、kind")
        try:
            status, out = await run_in_threadpool(gen.run, events.open(), store, tutor, body.get("page_id"),
                                                  body.get("node_id"), body.get("reason"), body.get("kind"))
        except LocalError as e:
            return JSONResponse({"code": e.code, "message": e.message}, status_code=503 if e.code == "LOCAL-412-01" else 422)
        return JSONResponse(out, status_code=status)

    async def with_learner(fn, *args):
        """在线程里跑要用 learner.db 的函数；库打不开时返回 503，其余本地错误 422。"""
        try:
            out = await run_in_threadpool(lambda: fn(events.open(), store.course(), *args))
        except LocalError as e:
            return JSONResponse({"code": e.code, "message": e.message}, status_code=503 if e.code == "LOCAL-412-01" else 422)
        status, body = out if isinstance(out, tuple) else (200, out)
        return JSONResponse(body, status_code=status)

    @app.get("/api/course")
    async def course_state():
        return await run_in_threadpool(sync.state)

    @app.post("/api/course/check")
    async def course_check():
        status, out = await run_in_threadpool(sync.check)
        return JSONResponse(out, status_code=status)

    @app.post("/api/course/switch")
    async def course_switch(request: Request):
        body = await json_body(request)
        if set(body) - {"confirm"} or not isinstance(body.get("confirm", False), bool):
            raise HTTPException(422, "只能给 confirm（true / false）")
        status, out = await run_in_threadpool(sync.switch, body.get("confirm", False))
        return JSONResponse(out, status_code=status)

    @app.get("/api/reviews")
    async def list_reviews():
        return await with_learner(reviews.due)

    @app.post("/api/reviews/{mistake_id}/variant")
    async def review_variant(mistake_id: int):
        return await with_learner(reviews.prepare, tutor, mistake_id)

    @app.post("/api/reviews/{mistake_id}/answer")
    async def review_answer(mistake_id: int, request: Request):
        body = await json_body(request)
        if set(body) != {"item_hash", "option"}:
            raise HTTPException(422, "只能给 item_hash 和 option")
        return await with_learner(reviews.answer, mistake_id, body["item_hash"], body["option"])

    @app.get("/api/warmup/{session_id}")
    async def warmup_state(session_id: str):
        return await with_learner(warmups.state, session_id)

    @app.post("/api/warmup/{session_id}/start")
    async def warmup_start(session_id: str):
        return await with_learner(warmups.start, tutor, session_id)

    @app.post("/api/warmup/{session_id}/answer")
    async def warmup_answer(session_id: str, request: Request):
        body = await json_body(request)
        if set(body) != {"item_hash", "option"}:
            raise HTTPException(422, "只能给 item_hash 和 option")
        return await with_learner(warmups.answer, tutor, session_id, body["item_hash"], body["option"])

    @app.post("/api/warmup/{session_id}/skip")
    async def warmup_skip(session_id: str):
        return await with_learner(warmups.skip, session_id)

    @app.get("/api/me")
    async def my_records():
        return await with_learner(records.view)

    @app.post("/api/me/profile")
    async def my_profile(request: Request):
        body = await json_body(request)
        if not body or set(body) - set(rc.BASIC):
            raise HTTPException(422, f"只能改 {'、'.join(rc.BASIC)}")
        return await with_learner(records.set_profile, body)

    @app.post("/api/me/forget")
    async def my_forget(request: Request):
        body = await json_body(request)
        if set(body) - {"kind", "key", "raw_only"} or "kind" not in body or not isinstance(body.get("raw_only", False), bool):
            raise HTTPException(422, "给 kind，可选 key（哪一条，不给 = 这一类全部）和 raw_only（只删原问题）")
        return await with_learner(records.forget, body["kind"], body.get("key"), body.get("raw_only", False))

    @app.get("/api/me/export")
    async def my_export():
        try:
            out = await run_in_threadpool(lambda: events.open().export_all())
        except LocalError as e:
            return JSONResponse({"code": e.code, "message": e.message}, status_code=503)
        name = f"learning-data-{out['exported_at'][:10]}.json"
        return JSONResponse(out, headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/api/me/corrections")
    async def my_correction(request: Request):
        body = await json_body(request)
        if set(body) - {"kp_id", "direction", "reason"} or not {"kp_id", "direction"} <= set(body):
            raise HTTPException(422, "给 kp_id 和 direction（higher / lower），可选 reason")
        return await with_learner(records.correct, tutor, body["kp_id"], body["direction"], body.get("reason"))

    @app.post("/api/me/corrections/{kp_id}/probe")
    async def my_correction_probe(kp_id: str):
        return await with_learner(records.probe, tutor, kp_id)

    @app.post("/api/me/corrections/{kp_id}/answer")
    async def my_correction_answer(kp_id: str, request: Request):
        body = await json_body(request)
        if set(body) != {"item_hash", "option"}:
            raise HTTPException(422, "只能给 item_hash 和 option")
        return await with_learner(records.answer, kp_id, body["item_hash"], body["option"])

    @app.get("/api/ask/{page_id}")
    async def ask_state(page_id: str):
        status, out = asks.state(store.course(), page_id)
        return JSONResponse({**out, "tutor": chat is not None, "standin": bool(getattr(chat, "standin", False))}, status_code=status)

    @app.post("/api/ask")
    async def ask_tutor(request: Request):
        body = await json_body(request)
        if set(body) - {"page_id", "message", "hint"} or "page_id" not in body or not isinstance(body.get("hint", False), bool):
            raise HTTPException(422, "给 page_id，再给 message（问题）或 hint: true（要提示）")
        if chat is None:
            return JSONResponse({"detail": "学伴还没接入"}, status_code=503)
        course = store.course()
        try:
            learner = await run_in_threadpool(events.open)
            status, ready = await run_in_threadpool(asks.start, learner, course, body["page_id"], body.get("message"), body.get("hint", False))
        except LocalError as e:
            return JSONResponse({"code": e.code, "message": e.message}, status_code=503 if e.code == "LOCAL-412-01" else 422)
        if status != 200:
            return JSONResponse(ready, status_code=status)
        return StreamingResponse(asks.stream(learner, course, chat, ready), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.post("/api/ask/rate")
    async def ask_rate(request: Request):
        body = await json_body(request)
        if set(body) != {"kp_id", "kind", "rating"}:
            raise HTTPException(422, "只能给 kp_id、kind 和 rating")
        return await with_learner(asks.rate, body["kp_id"], body["kind"], body["rating"])

    async def on_hub(name, *args):
        """调账号的 name 方法（会连课程服务）：没配置 503，连不上 503，服务回的 4xx 原样转给页面（带错误码），本地检查没过 422。"""
        if account is None:
            return JSONResponse({"code": "LOCAL-412-02", "message": "还没配置课程服务地址（启动时加 --hub）"}, status_code=503)
        try:
            return await run_in_threadpool(getattr(account, name), *args)
        except hb.HubError as e:
            status = e.status if e.status and 400 <= e.status < 500 else 503
            return JSONResponse({"code": e.code, "message": e.message}, status_code=status)
        except LocalError as e:
            return JSONResponse({"code": e.code, "message": e.message}, status_code=int(e.code[6:9]) if e.code[6:9] in ("401", "403") else 422)

    async def fields(request, *names):
        body = await json_body(request)
        if set(body) != set(names):
            raise HTTPException(422, f"只能给 {'、'.join(names)}")
        return [body[n] for n in names]

    @app.get("/api/account")
    async def account_view():
        tier = await run_in_threadpool(lambda: events.open().get_report_tier())
        return {"hub": account is not None, **(account.view() if account else {"logged_in": False}), "report": tier}

    @app.post("/api/account/login")
    async def login(request: Request):
        return await on_hub("login", *await fields(request, "student_id", "password"))

    @app.post("/api/account/password")
    async def change_password(request: Request):
        return await on_hub("change_password", *await fields(request, "old_password", "new_password"))

    @app.post("/api/account/logout")
    async def logout():
        return await on_hub("logout")

    @app.get("/api/account/export")
    async def export_my_data():
        return await on_hub("export")

    @app.post("/api/account/delete-data")
    async def delete_my_data(request: Request):
        return await on_hub("delete_data", *await fields(request, "confirm"))

    @app.post("/api/account/tier")
    async def report_tier(request: Request):
        tier, = await fields(request, "tier")
        return await with_learner(lambda learner, course: learner.set_report_tier(tier))

    @app.post("/api/report/{session_id}/preview")
    async def report_preview(session_id: str):
        return await with_learner(outbox.draft, session_id)

    @app.post("/api/report/{session_id}/confirm")
    async def report_confirm(session_id: str, request: Request):
        return await with_learner(outbox.confirm, session_id, *await fields(request, "report_id"))

    @app.get("/api/report")
    def report_state():
        return outbox.state()

    @app.post("/api/report/flush")
    async def report_flush():
        return await run_in_threadpool(outbox.flush)

    @app.delete("/api/report/outbox/{report_id}")
    def report_withdraw(report_id: str):
        if not outbox.withdraw(report_id):
            raise HTTPException(404, "发件箱里没有这份")
        return {"withdrawn": report_id}

    @app.delete("/api/overlays/{page_id}/{overlay_id}")
    def delete_overlay(page_id: str, overlay_id: str):
        if not store.remove(page_id, overlay_id):
            raise HTTPException(404, "没有这份补充")
        return {"removed": overlay_id}

    @app.post("/api/events")
    async def add_event(request: Request):
        body = await json_body(request)
        try:
            return {"recorded": await run_in_threadpool(events.record, body)}     # 另一个进程在写时要排队，别卡住别的请求
        except LookupError as e:
            raise HTTPException(404, str(e))
        except LocalError as e:
            return JSONResponse({"code": e.code, "message": e.message}, status_code=503 if e.code == "LOCAL-412-01" else 422)

    @app.get("/api/demo/samples")
    def demo_samples():
        """学伴接入前用样例代替学伴生成的补充。"""
        if not demo:
            raise HTTPException(404)
        return [json.loads(p.read_text(encoding="utf8")) for p in sorted((REPO / "overlay/samples").glob("*.json"))]

    return app


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser(description="学生工作台")
    parser.add_argument("--course", default=REPO, help="课程包目录")
    parser.add_argument("--data", default=HERE / "data", help="学生数据目录")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--demo", action="store_true", help="显示演示按钮")
    parser.add_argument("--hub", help="课程服务地址，如 http://127.0.0.1:8000；不给就不能登录和上报")
    parser.add_argument("--standin", action="store_true", help="用替身学伴（不连模型，只照模板出题、回答），在本机把学伴相关的页面走一遍")
    parser.add_argument("--hermes", metavar="PYTHON", help="用 Hermes 学伴：给 Hermes 环境的 python，工作台起学伴服务（要先设环境变量 DEEPSEEK_API_KEY）")
    parser.add_argument("--tutor", metavar="URL", help="连已经起好的学伴服务，如 http://127.0.0.1:18100")
    args = parser.parse_args()
    tutor = chat = tutor_proc = None
    if args.standin:
        import standin as si
        tutor, chat = si.write, si.chat
        print("用的是替身学伴：不连模型，只照模板出题、回答", flush=True)
    elif args.hermes or args.tutor:
        import hermes as hm
        try:
            tutor_proc, url = hm.start(args.hermes, args.data) if args.hermes else (None, args.tutor)
        except hm.TutorError as e:
            sys.exit(str(e))
        h = hm.Hermes(url, args.course)
        tutor, chat = h.write, h.chat
        print(f"用的是 Hermes 学伴：{url}", flush=True)
    print(f"http://127.0.0.1:{args.port}", flush=True)
    app = create_app(args.course, args.data, args.demo, hub=hb.Hub(args.hub) if args.hub else None, tutor=tutor, chat=chat)
    for note in (sync_note(app.state.synced), rebind_note(app.state.rebind)):
        if note:
            print(note, flush=True)
    threading.Thread(target=app.state.sync.check, daemon=True).start()          # 查一次新版本：只下载，不换
    threading.Thread(target=ob.keep_sending, args=(app.state.outbox, threading.Event()), daemon=True).start()   # 补报
    try:
        uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    finally:
        if tutor_proc:                                 # 关工作台时一起关学伴服务
            tutor_proc.terminate()
