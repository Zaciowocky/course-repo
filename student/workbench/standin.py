"""替身学伴：不连模型，只照模板写，用来在本机把学伴相关的页面走一遍（启动工作台时加 --standin）。

真正的学伴（Hermes）要模型服务的 API 密钥，接上以后换掉这里，工作台的接口不变：
- write(brief)：补充（overlay）、复习变式题（variant）、诊断 / 验证题（diagnostic），格式同 generate.py、review.py、warmup.py 的 brief
- chat(message, context, tools, course)：回答提问、按级给提示，一段段吐字；提问答完写问答记忆和讲法记忆（见 ask.py）
替身出的题：对的选项是一条教学目标，错的选项是一个登记过的误区和一句无关的话；题干标着“替身出题”。
"""
import html as _html
import time

import check_overlay as co

DELAY = 0.03          # 每段之间停一下，页面上看得出是一段段来的；测试里设 0
STEP = 6              # 每段几个字
KIND_NAMES = {"prerequisite_patch": "先修补丁", "worked_example": "例题讲解", "variant_practice": "变式练习",
              "transfer_task": "进阶任务", "extend_reading": "拓展阅读"}


def _choice(title, goals, names, item_kind, code, n, transfer=False):
    code = code if code in names else next(iter(names), None)
    options = [{"text": goals[(n - 1) % len(goals)], "correct": True, "feedback": "对，这是这一节要做到的。"}]
    if code:
        options.append({"text": names[code], "correct": False, "misconception": code, "feedback": "这是常见的误区。"})
    options.append({"text": "这一节记住几个名词就够了，不用会用", "correct": False, "feedback": "光记名词不够。"})
    block = {"type": "choice", "item_kind": item_kind, "is_transfer": transfer,
             "stem": f"（替身出题 {n}）关于「{title}」，哪一项是要掌握的，而不是误区？",
             "options": options, "explanation": f"<p>这一节要做到：{'；'.join(goals)}。</p>"}
    block["item_hash"] = co.item_hash(block)
    return block


def _deck(brief):
    """放映模式：插页写几条要点；题包按 brief 要的题数和题型出，带解析和一段折叠要点。"""
    w, ov = brief["write"], brief["overlay"]
    goals, page = list(w["objectives"].values()), w["page"]
    covers = list(w["must_cover"] or w["objectives"])
    gist = _html.escape(page["text"][:80] + ("……" if len(page["text"]) > 80 else ""), quote=False)
    if w["deck"]["kind"] == "insert_slide":
        items = "".join(f"<li>{g}</li>" for g in goals[:5])
        html = (f"<p>（替身写的插页）看下一页之前，先把「{w['kp_title']}」这几件事想清楚：</p><ul>{items}</ul>"
                f"<p>想不清的地方，翻回来再看一遍，或者直接问学伴。</p>")
        return {"title": f"先补一页：{w['kp_title']}"[:40], "sources": w["sources"][:1],
                "blocks": [{"type": "html", "html": html, "covers": covers}]}
    names, blocks = w["misconceptions"], []
    code = (w["misconception"] or {}).get("code")
    for n in range(1, w["questions"] + 1):
        block = _choice(w["kp_title"], goals[n - 1:] + goals[:n - 1], names, w["item_kind"],
                        code if n == 1 else list(names)[(n - 1) % len(names)] if names else None, n, transfer=w["is_transfer"])
        block["stem"] = f"（替身出题 {n}）这一页讲「{page['title'][:30]}」，关于「{w['kp_title']}」哪一项说得对？"
        block["explanation"] = f"<p>解析：这一页的意思是——{gist}</p><p>要做到的是：{goals[(n - 1) % len(goals)]}。</p>"
        block["item_hash"] = co.item_hash(block)
        blocks.append(block)
    blocks.append({"type": "reveal", "summary": "这页要点", "covers": covers,
                   "html": "<ul>" + "".join(f"<li>{g}</li>" for g in goals[:5]) + "</ul>"})
    return {"title": f"这页不懂？先做 {w['questions']} 道题"[:40], "sources": w["sources"][:1], "blocks": blocks}


def write(brief):
    w = brief["write"]
    if brief["task"] == "overlay" and w.get("deck"):
        return _deck(brief)
    if brief["task"] == "overlay":
        ov, goals = brief["overlay"], list(w["objectives"].values())
        mis = w["misconception"] or {}
        names = {mis["code"]: mis["name"]} if mis.get("code") not in (None, "other") else {}
        items = "".join(f"<li>{g}</li>" for g in goals)
        html = (f"<p>（替身写的{KIND_NAMES.get(ov['kind'], '补充')}）「{w['kp_title']}」要做到这几条：</p><ul>{items}</ul>"
                + (f"<p>小心一个常见的错：<strong>{mis['name']}</strong>。</p>" if names else ""))
        practice = _choice(w["kp_title"], goals, names, "followup", mis.get("code"), 1, transfer=ov["kind"] == "variant_practice")
        blocks = [{"type": "html", "html": html, "covers": list(w["must_cover"] or w["objectives"])}]
        if not w.get("no_choice"):
            blocks.append(practice)
        return {"title": f"{KIND_NAMES.get(ov['kind'], '补充')}：{w['kp_title']}"[:40], "sources": w["sources"][:1],
                "blocks": blocks}
    n = len(w["avoid_item_hashes"]) + 1
    if brief["task"] == "diagnostic":
        kp = brief["kp"]
        return _choice(kp["kp_title"], list(kp["objectives"].values()), kp["misconceptions"], w["item_kind"],
                       w["misconception_option"], n, transfer=bool(w.get("prefer_transfer")))
    m = brief["mistake"]
    mis = m["misconception"] or {}
    names = {mis["code"]: mis["name"] or mis["code"]} if mis.get("code") not in (None, "other") else {}
    return _choice(m["kp_title"], list(m["objectives"].values()), names, w["item_kind"], w["misconception_option"], n)


def _grams(text):
    return {text[i:i + 2] for i in range(len(text) - 1)}


def guess(message, context, names):
    """误区假设：最近作答里犯过的登记误区优先；否则看问题和哪个误区的说法字面最像（至少两处两字相同）。"""
    for a in context.get("recent_answers", []):
        if a.get("misconception") in names:
            return a["misconception"]
    scored = sorted(names, key=lambda c: -len(_grams(names[c]) & _grams(message)))
    return scored[0] if scored and message and len(_grams(names[scored[0]]) & _grams(message)) >= 2 else None


def reply(message, context, kp):
    """按触发方式和提示层级写一段回答；返回 (文字, 误区假设)。"""
    title, goals = kp["title"], kp["objectives"]
    names = {m["code"]: m["name"] for m in kp.get("misconceptions", [])}
    code = guess(message, context, names)
    warn = f"常见的错是“{names[code]}”，" if code else ""
    level = context["hint_level"]
    if context["trigger"] == "ask":
        text = (f"你问的是「{title}」这一节的内容。" + (f"我猜你可能卡在“{names[code]}”。" if code else "")
                + f"先抓住要点：{goals[0]}。举个例子：把它放进本页的情境里，一步步对照着看。"
                + "（这是替身学伴，只会照模板答；接上真正的学伴后，这里是针对你问题的回答。）")
    elif level == 1:
        text = f"第 1 级提示（定位）：这道题考的是「{title}」，回到本页讲“{goals[0]}”的那一段再读一遍。"
    elif level == 2:
        text = f"第 2 级提示（概念）：要用到的是——{'；'.join(goals)}。"
    elif level == 3:
        second = goals[1] if len(goals) > 1 else "对照题目里给的条件"
        text = f"第 3 级提示（步骤）：1. 先说清{goals[0]}；2. 再{second}；3. 一个个排除和这些说法矛盾的选项。"
    else:
        text = f"第 4 级提示（答案讲解）：要点是{'；'.join(goals)}。{warn}本页题目下方的“答案要点与解析”有完整讲解，对照着看。"
    return text, code


def chat(message, context, tools, course):
    kp = course.kps[context["kp_id"]]
    text, code = reply(message, context, kp)
    for i in range(0, len(text), STEP):
        yield {"type": "delta", "text": text[i:i + STEP]}
        time.sleep(DELAY)
    if context["trigger"] != "ask":              # 提示不是一次问答，不写问答记忆
        yield {"type": "done", "qa_id": None, "misconception": code, "strategy": None}
        return
    qa = tools.add_qa(kp_id=kp["id"], page_id=context["page_id"], question_summary=f"问「{kp['title']}」的问题"[:200],
                      answer_summary=f"用例子讲了：{kp['objectives'][0]}"[:500], resolved=False)["qa_id"]
    tools.update_strategy(kp_id=kp["id"], kind="example", event="used")
    yield {"type": "done", "qa_id": qa, "misconception": code, "strategy": "example"}


write.standin = chat.standin = True
