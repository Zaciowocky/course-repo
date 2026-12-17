"""工作台首页：接着上次那一页、今天先做什么、整门课学到哪（任务书 2.2 学生工作台）。

- 只读：课程清单 + 本机 learner.db（看过哪些页、每个知识点的档位、到期的错题）；学习记录打不开时只少这些，课件照常能进
- 放映课件（deck.py）按“章”列：连着讲同一个知识点的页是一章；网页课件一页一行
- 页面上的文字全部转义；图里的缩略图是课件本身，不记进学习记录
"""
import html
import itertools
import logging
import pathlib
import re
import sqlite3
from datetime import datetime

import check_overlay as co
import deck as dk
import generate as gen
from learner.store import LocalError

TEMPLATE = pathlib.Path(__file__).resolve().parent / "static/index.html"
TIERS = {"transfer": "可迁移", "partial": "初步掌握", "gap": "有缺口", "unseen": "还没定档", "new": "未学"}
MEANING = {"transfer": "换个情境也会用", "partial": "基本会了，还不稳", "gap": "做错过，还没补上", "unseen": "看过或做过题，题量还不够判断", "new": "还没翻开过"}
MAX_GAPS = 3                                              # “今天先做这些”里最多列几章要补的
log = logging.getLogger("workbench.home")
esc = html.escape


def deck_chapters(deck, pages):
    """放映课件的目录按章合并：按放映顺序，连着讲同一个知识点的页是一章。"""
    by_slide = sorted(pages, key=lambda p: deck.slides[p["id"]])
    return [list(g) for _, g in itertools.groupby(by_slide, key=lambda p: p["kp"])]


def page_title(page, course_title):
    """页面标题去掉页号前缀和课程名后缀；封面、分节页的标题只有“第 N 页”，当作没有。"""
    text = re.sub(r"^PG-S\d{2}-\d{3}\s*", "", html.unescape(page.get("title") or "")).strip()
    text = text.removesuffix(f" · {course_title}").strip()
    return "" if re.fullmatch(r"第 \d+ 页", text) else text


def when(ts):
    """learner.db 里的 UTC 时间写成本机的“今天 21:34”“12 月 5 日”。"""
    at = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone()
    days = (datetime.now().astimezone().date() - at.date()).days
    return f"今天 {at:%H:%M}" if days == 0 else f"昨天 {at:%H:%M}" if days == 1 else f"{at.month} 月 {at.day} 日"


def progress(learner, course, reviews):
    """学习记录里首页要的几样：看过的页、各知识点的档位和误区、今天到期的错题数、填没填过问卷。"""
    kps = list(dict.fromkeys(p["kp"] for p in course.pages.values()))
    states = {s["kp_id"]: s for s in learner.get_kp_state(kp_ids=kps)["items"]} if kps else {}
    return {"read": {p: ts for p, ts in learner.pages_read(course.id).items() if p in course.pages},
            "tiers": {k: gen.deck_tier(learner, k)[0] for k in kps}, "states": states,
            "due": len(reviews.due(learner, course)["items"]), "asked": learner.get_profile()["updated_at"] is not None}


def view(store, learner, reviews):
    """首页要的数据。learner 为 None（打不开）时没有进度，只列目录。"""
    course, deck = store.course(), dk.find(store.course())
    syllabus = co._yaml(store.course_dir / "course/syllabus.yaml")
    title = syllabus["course"]["title"]
    me = progress(learner, course, reviews) if learner else {"read": {}, "tiers": {}, "states": {}, "due": 0, "asked": True}
    sessions, chapters = [], []
    for session in syllabus["sessions"]:
        pages = [p for p in course.pages.values() if p["id"].split("-")[1] == session["id"]]
        rows = []
        for group in deck_chapters(deck, pages) if deck else [[p] for p in pages]:
            first, kp = group[0], course.kps[group[0]["kp"]]
            state, names = me["states"].get(first["kp"], {}), {m["code"]: m["name"] for m in kp.get("misconceptions", [])}
            wrong = sorted((m for m in state.get("misconceptions_active", []) if m["code"] in names), key=lambda m: -m["count"])
            read = [p["id"] in me["read"] for p in group]
            tier = me["tiers"].get(first["kp"], "unseen")
            if tier == "unseen" and not any(read) and not state.get("evidence_count"):
                tier = "new"
            span = [deck.slides[p["id"]] for p in (first, group[-1])] if deck else None
            rows.append({"no": len(chapters) + 1, "title": kp["title"], "core": bool(kp.get("core")), "tier": tier, "pages": [p["id"] for p in group],
                         "read": read, "href": f"/deck#{first['id']}" if deck else f"/{first['file']}",
                         "where": "" if not deck else f"第 {span[0]}—{span[1]} 页" if span[1] > span[0] else f"第 {span[0]} 页",
                         "overlays": sum(len(store.load(course, p["id"])[0]) for p in group),
                         "wrong": names[wrong[0]["code"]] if wrong else None})
            chapters.append(rows[-1])
        sessions.append({"id": session["id"], "title": session["title"], "rows": rows})
    return {"course": course, "title": title, "sessions": sessions, "chapters": chapters, "deck": deck, "me": me,
            "resume": resume(store, course, deck, chapters, me["read"], title)}


def resume(store, course, deck, chapters, read, title):
    """接着上次：最近打开的那一页；一页都没看过就是第一页。放映每次都从封面开始，所以看过别的页时封面不算。"""
    if not chapters:
        return None
    cover = chapters[0]["pages"][0]
    seen = {p: ts for p, ts in read.items() if p != cover} or read
    pid = max(seen, key=seen.get) if seen else cover
    row = next(c for c in chapters if pid in c["pages"])
    out = {"page": pid, "title": page_title(course.pages[pid], title), "row": row, "ts": read.get(pid)}
    if deck:                                              # 插了学伴插页以后，这一张在放映里的序号要往后数
        slide = deck.slides[pid]
        before = sum(1 for p, n in deck.slides.items() if n < slide for ov in store.load(course, p)[0] if ov["kind"] == "insert_slide")
        return {**out, "slide": slide, "at": slide - 1 + before, "href": f"/deck#{pid}"}
    return {**out, "href": f"/{course.pages[pid]['file']}"}


def todo(v):
    """今天先做什么：到期的错题 → 有缺口的章 → 没填过问卷的先填。[(链接, 做什么, 为什么, 样式)]"""
    out = []
    if v["me"]["due"]:
        out.append(("/review", f"复习 {v['me']['due']} 道错题", "做错过的题今天到期，每道换一个新问法", "review"))
    for c in [c for c in v["chapters"] if c["tier"] == "gap"][:MAX_GAPS]:
        out.append((c["href"], f"补「{c['title']}」", f"容易错在：{c['wrong']}" if c["wrong"] else "这一章做错的题比较多，回去再看一遍", "gap"))
    if not v["me"]["asked"]:
        out.append(("/me", "填一下初问卷", "几个选择题，学伴按它决定讲多深、怎么讲", "ask"))
    return out


# ---------- 拼成页面 ----------
def resume_html(v):
    r = v["resume"]
    if r is None:
        return "<section class='resume'><div class='say'><h2>这门课还没有课件</h2></div></section>"
    total = len(v["deck"].slides) if v["deck"] else len(v["course"].pages)
    peek = (f"<iframe src='/deck/frame' data-at='{r['at']}' title='上次看到的幻灯片' tabindex='-1' inert></iframe>" if v["deck"] else
            # 网页课件：sandbox 没给 allow-scripts，脚本一律不跑，只当图看，不会记成“打开过这一页”
            f"<iframe src='{esc(r['href'])}' class='still' sandbox='allow-same-origin' title='上次看到的课件页' tabindex='-1' inert></iframe>")
    where = f"第 {r['slide']} / {total} 页" if v["deck"] else f"第 {r['row']['no']} / {total} 页"
    if v["deck"]:                                         # 封面、分节页没有标题，用这一章的名字
        chapter = f"第 {r['row']['no']} 章" + (f" · {r['row']['title']}" if r["title"] else "")
    else:
        chapter = next(s["title"] for s in v["sessions"] if r["row"] in s["rows"])
    again = "<a class='btn ghost' href='/deck'>从头放映</a>" if v["deck"] and r["ts"] else ""
    return (f"<section class='resume'><a class='peek' href='{esc(r['href'])}' tabindex='-1' aria-hidden='true'>{peek}</a>"
            f"<div class='say'><p class='eyebrow'>{'上次看到这里 · ' + when(r['ts']) if r['ts'] else '从这里开始'}</p><h2>{esc(r['title'] or r['row']['title'])}</h2>"
            f"<p class='meta'>{esc(chapter)}</p><p class='meta'>{where}</p>"
            f"<div class='go'><a class='btn' href='{esc(r['href'])}'>{'继续学习' if r['ts'] else '开始学习'}</a>{again}</div></div></section>")


def todo_html(v, broken):
    items = todo(v)
    body = "".join(f"<li class='{cls}'><a href='{esc(href)}'><b>{esc(what)}</b><span>{esc(why)}</span></a></li>" for href, what, why, cls in items)
    none = f"学习记录打不开，进度先不显示，课件照常能看。（{esc(broken)}）" if broken else "没有到期的错题，也没有要补的章，接着往下学就行。"
    return f"<section class='todo'><h2>今天先做这些</h2>{f'<ul>{body}</ul>' if items else f'<p class=meta>{none}</p>'}</section>"


def strip_html(v):
    """整门课一条：一格一页，看过的页按这一章的档位上色；点哪一章就进哪一章。"""
    here = v["resume"] and v["resume"]["ts"] and v["resume"]["page"]
    segs = []
    for s in v["sessions"]:
        for c in s["rows"]:
            ticks = "".join(f"<i class='{'on' if r else ''}{' here' if p == here else ''}'></i>" for p, r in zip(c["pages"], c["read"]))
            tip = f"{c['no']}. {c['title']}：{TIERS[c['tier']]}，看过 {sum(c['read'])} / {len(c['read'])} 页"
            segs.append(f"<a class='seg {c['tier']}' data-no='{c['no']}' style='flex-grow:{len(c['pages'])}' href='{esc(c['href'])}' title='{esc(tip)}' aria-label='{esc(tip)}'>{ticks}</a>")
    count = {t: sum(c["tier"] == t for c in v["chapters"]) for t in TIERS}
    unit = "章" if v["deck"] else "页"
    legend = "".join(f"<li class='{t}' title='{MEANING[t]}'>{TIERS[t]} <b>{n}</b> {unit}</li>" for t, n in count.items() if n)
    return f"<div class='strip'>{''.join(segs)}</div><ul class='legend'>{legend}</ul>"


def row_html(c):
    read, total = sum(c["read"]), len(c["read"])
    facts = [c["where"], "" if c["core"] else "选修"]
    facts += [f"{c['overlays']} 份补充"] if c["overlays"] else []
    seen = "" if not read else "看过了" if read == total else f"看过 {read} / {total} 页"
    meta = " · ".join(x for x in [*facts, seen] if x)
    wrong = f"<span class='wrong'>容易错在：{esc(c['wrong'])}</span>" if c["wrong"] and c["tier"] == "gap" else ""
    return (f"<li class='ch {c['tier']}' data-no='{c['no']}'><a href='{esc(c['href'])}'><span class='no'>{c['no']}</span>"
            f"<span class='name'><b>{esc(c['title'])}</b><span class='meta'>{esc(meta)}</span>{wrong}</span>"
            f"<span class='tier' title='{MEANING[c['tier']]}'>{TIERS[c['tier']]}</span></a></li>")


def pages_html(v):
    total, read = sum(len(c["pages"]) for c in v["chapters"]), sum(sum(c["read"]) for c in v["chapters"])
    out = [f"<section id='pages'><div class='sum'><h2>整门课</h2><p>看过 <b>{read}</b> / {total} 页</p></div>", strip_html(v)]
    for s in v["sessions"]:
        sid = esc(s["id"])
        out.append(f"<div class='lesson'><h3>{sid} · {esc(s['title'])}</h3><p><a href='/warmup?session={sid}'>课前 warm-up</a><a href='/report?session={sid}'>学完上报</a></p></div>"
                   + (f"<ol class='chapters{' two' if len(s['rows']) > 5 else ''}'>{''.join(row_html(c) for c in s['rows'])}</ol>" if s["rows"]
                      else "<p class='meta'>这一课节还没有课件</p>"))
    return "".join(out) + "</section>"


def page(store, events, reviews, demo):
    learner, broken = None, None
    try:
        learner = events.open()
        v = view(store, learner, reviews)
    except (LocalError, sqlite3.Error) as e:             # 学习记录打不开、坏了：不挡着学生看课件
        log.warning("首页读不到学习记录：%s", e)
        broken = getattr(e, "code", type(e).__name__)
        v = view(store, None, reviews)
    due = v["me"]["due"]
    values = {"title": esc(v["title"]), "version": esc(f"{v['course'].id} v{v['course'].version}"), "demo_hidden": "" if demo else "hidden",
              "due": f"<b>{due}</b>" if due else "", "home": resume_html(v) + todo_html(v, broken) + pages_html(v)}
    return re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], TEMPLATE.read_text(encoding="utf8"))
