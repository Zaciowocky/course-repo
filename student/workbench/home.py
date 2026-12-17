"""工作台首页：接着上次那一页、今天先做什么、整门课学到哪（任务书 2.2 学生工作台）。

- 只读：课程清单 + 本机 learner.db（看过哪些页、每个知识点的档位、到期的错题）；学习记录打不开时只少这些，课件照常能进
- 放映课件（deck.py）按“章”列：连着讲同一个知识点的页是一章；网页课件一页一行
"""
import html
import itertools
import re

import check_overlay as co
import deck as dk
import generate as gen

TIERS = {"transfer": "可迁移", "partial": "初步掌握", "gap": "有缺口", "unseen": "还没定档", "new": "未学"}
MAX_GAPS = 3                                              # “今天先做这些”里最多列几章要补的


def deck_chapters(deck, pages):
    """放映课件的目录按章合并：按放映顺序，连着讲同一个知识点的页是一章。"""
    by_slide = sorted(pages, key=lambda p: deck.slides[p["id"]])
    return [list(g) for _, g in itertools.groupby(by_slide, key=lambda p: p["kp"])]


def page_title(page, course_title):
    """页面标题去掉页号前缀和课程名后缀；封面、分节页的标题只有“第 N 页”，当作没有。"""
    text = re.sub(r"^PG-S\d{2}-\d{3}\s*", "", html.unescape(page.get("title") or "")).strip()
    text = text.removesuffix(f" · {course_title}").strip()
    return "" if re.fullmatch(r"第 \d+ 页", text) else text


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
