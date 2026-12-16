"""补充生成前后的把关：看画像定补什么、先查复用、学伴写完再核档位和检查器。任务书 2.2 overlay 机制。

规则见 contracts/state-gate.yaml（哪一档能生成哪种补充）与 overlay-rules.yaml（复用键、写入前检查）。
学伴只写内容（title、blocks、sources）；挂在哪个节点、补哪个知识点的哪几条目标、为什么补，都由这里按画像定好，学伴改不了。
"""
import logging
import re

import check_overlay as co

GATE = co._yaml(co.ROOT / "contracts/state-gate.yaml")
WRITES = ("title", "blocks", "sources")              # 学伴写的字段，其余外壳字段这里定
REASONS = ("ask", "hint", "review")                  # 调用方能给的触发原因；gap / misconception 按画像判
LIMIT = co.RULES["insert"]["max_active_per_node"]
log = logging.getLogger("workbench.generate")


def _field(ov, dotted):
    for key in dotted.split("."):
        ov = ov.get(key) if isinstance(ov, dict) else None
    return ov


def _misconception(learner, kp_id):
    """仍在出现的误区里犯得最多的，一样多取最近的。"""
    active = learner.get_kp_state(kp_ids=[kp_id])["items"][0]["misconceptions_active"]
    active.sort(key=lambda m: (m["count"], m["last_seen_at"]), reverse=True)
    return active[0]["code"] if active else None


def plan(learner, store, course, page_id, node_id=None, reason=None, kind=None):
    """定这一页现在该不该生成、生成什么。返回 action 为下面四种之一的字典：

    diagnose  待确认或还没作答：只做诊断，不生成（state-gate rules）
    hint      越界、先修没缺口、节点已满等：降级为提示
    reuse     已有条件相同的补充（overlay-rules.yaml reuse.key），直接用
    write     交给学伴写，brief 里是定好的外壳和写作要求
    """
    page = course.pages[page_id]
    if getattr(course, "mode", "normal") == "reading":
        return _plan_reading(learner, store, course, page, node_id, kind)
    state = learner.get_kp_state(kp_ids=[page["kp"]])["items"][0]
    if state["pending"]:
        return {"action": "diagnose", "why": f"{page['kp']} 待确认（{state['pending_reason']}），只做诊断"}
    gate = GATE["states"][state["state"]]
    if not gate["may_generate_overlay"]:
        return {"action": "diagnose", "why": f"{page['kp']} 还没有作答证据，只做诊断"}
    gaps = [k for k in state["prereq_gaps"] if k in course.kps]
    if kind is None:            # 各档取排在第一的种类；有缺口但先修没缺口时讲本知识点的例题
        kind = gate["overlay_kinds"][0]
        kind = "worked_example" if kind == "prerequisite_patch" and not gaps else kind
    elif kind not in gate["overlay_kinds"]:
        log.warning("越界：%s 在 %s 档不能生成 %s，降级为提示", page["kp"], state["state"], kind)
        return {"action": "hint", "why": f"{state['state']} 档不能生成 {kind}"}
    if kind == "prerequisite_patch" and not gaps:
        return {"action": "hint", "why": f"{page['kp']} 的先修没有缺口"}
    kp_id = gaps[0] if kind == "prerequisite_patch" else page["kp"]
    kp = course.kps[kp_id]
    slots = page["slots"]
    node_id = node_id or (slots[0] if kind == "prerequisite_patch" else slots[-1])
    code = _misconception(learner, kp_id) if state["state"] == "gap" else None
    trigger = {"reason": reason or ("misconception" if code else "gap" if state["state"] == "gap" else "review"),
               "state": state["state"], "event_ids": learner.recent_evidence(kp_id, code)}
    if code:
        trigger["misconception"] = code
    if not trigger["event_ids"]:
        return {"action": "hint", "why": f"{kp_id} 没有作答证据可作触发依据"}
    shell = {"version": "overlay.v0.1", "course_id": course.id, "course_version": course.version,
             "kp_id": kp_id, "kp_rev": co.kp_rev(kp), "page_id": page_id, "node_id": node_id,
             "node_rev": course.node(page_id, node_id)["rev"], "kind": kind, "trigger": trigger,
             "targets": list(range(1, len(kp["objectives"]) + 1))}
    shown = store.load(course, page_id)[0]
    same = next((ov for ov in shown if all(_field(ov, k) == _field(shell, k) for k in co.RULES["reuse"]["key"])), None)
    if same:
        return {"action": "reuse", "overlay": same}
    if sum(ov["node_id"] == node_id for ov in shown) >= LIMIT:
        return {"action": "hint", "why": f"{node_id} 的补充已经到上限 {LIMIT} 份"}
    prefix = f"OV-{kp_id.split('-')[2]}-"
    used = [int(p.stem[-2:]) for p in store.folder(course, page_id).glob(f"{prefix}[0-9][0-9].json")]
    if max(used, default=0) >= 99:
        return {"action": "hint", "why": f"{page_id} 上 {prefix}xx 的编号用完了"}
    shell = {"id": f"{prefix}{max(used, default=0) + 1:02d}", **shell}
    names = {m["code"]: m["name"] for m in kp.get("misconceptions", [])}
    return {"action": "write", "brief": {"task": "overlay", "overlay": shell, "write": {
        "fields": list(WRITES),
        "kp_title": kp["title"],
        "objectives": {i: text for i, text in enumerate(kp["objectives"], 1)},
        "must_cover": shell["targets"] if kp.get("core") else [],
        "misconception": {"code": code, "name": names.get(code, "知识库里没登记的误区")} if code else None,
        "misconceptions": names,                  # 练习题的错误选项只能对着这些
        "sources": [s for s in kp.get("sources", []) if s in course.sources],
        "block_types": ["html", "steps", "reveal", "choice"],
        "max_blocks": co.SCHEMA["properties"]["blocks"]["maxItems"],
        "html_tags": co.RULES["html"]["tags"],
    }}}


def _plan_reading(learner, store, course, page, node_id, kind):
    """纯阅读课程：不要求作答证据，按学生画像为这一页生成一份“展开才看”的补充。"""
    kp_id = page["kp"]
    kp = course.kps[kp_id]
    slots = page.get("slots") or []
    if not slots:
        return {"action": "hint", "why": f"{page['id']} 没有可用于挂载补充的节点"}
    node_id = node_id or slots[-1]
    if node_id not in slots:
        return {"action": "hint", "why": f"{node_id} 不是这一页的挂点"}
    kind = kind or "extend_reading"
    if kind != "extend_reading":
        return {"action": "hint", "why": "纯阅读页只生成 extend_reading 类型补充"}
    profile = learner.get_profile()
    trigger = {"reason": "reading", "state": "reading", "event_ids": [], "profile": profile}
    shell = {"version": "overlay.v0.1", "course_id": course.id, "course_version": course.version,
             "kp_id": kp_id, "kp_rev": co.kp_rev(kp), "page_id": page["id"], "node_id": node_id,
             "node_rev": course.node(page["id"], node_id)["rev"], "kind": kind, "trigger": trigger,
             "targets": list(range(1, len(kp["objectives"]) + 1))}
    shown = store.load(course, page["id"])[0]
    same = next((ov for ov in shown if all(_field(ov, k) == _field(shell, k) for k in co.RULES["reuse"]["key"])), None)
    if same:
        return {"action": "reuse", "overlay": same}
    if sum(ov["node_id"] == node_id for ov in shown) >= LIMIT:
        return {"action": "hint", "why": f"{node_id} 的补充已经到上限 {LIMIT} 份"}
    prefix = f"OV-{kp_id.split('-')[2]}-"
    used = [int(p.stem[-2:]) for p in store.folder(course, page["id"]).glob(f"{prefix}[0-9][0-9].json")]
    if max(used, default=0) >= 99:
        return {"action": "hint", "why": f"{page['id']} 上 {prefix}xx 的编号用完了"}
    shell = {"id": f"{prefix}{max(used, default=0) + 1:02d}", **shell}
    text = " ".join("".join(node["text"]) for node in co._Nodes((course.root / page["file"]).read_text(encoding="utf8")).nodes.values())
    text = re.sub(r"\s+", " ", text).strip()[:6000]
    return {"action": "write", "brief": {"task": "overlay", "overlay": shell, "profile": profile,
        "purpose": "根据学生画像给这一页写纯阅读补充；不要出题、不要选项、不要追问；只帮助理解这一页。",
        "write": {
        "fields": list(WRITES),
        "kp_title": kp["title"],
        "page": {"id": page["id"], "title": page.get("title", ""), "text": text},
        "objectives": {i: text for i, text in enumerate(kp["objectives"], 1)},
        "must_cover": shell["targets"] if kp.get("core") else [],
        "misconception": None,
        "sources": [s for s in kp.get("sources", []) if s in course.sources],
        "block_types": ["html", "steps", "reveal"],
        "no_choice": True,
        "max_blocks": co.SCHEMA["properties"]["blocks"]["maxItems"],
        "html_tags": co.RULES["html"]["tags"],
        "profile": profile,
    }}}


def _gate(learner, store, course, ov):
    """学伴写的这段时间画像可能变了：写入前按当前档位再核一次。"""
    page = course.pages[ov["page_id"]]
    if getattr(course, "mode", "normal") == "reading":
        if ov["trigger"].get("state") != "reading" or ov["kind"] != "extend_reading":
            return [f"gate: 纯阅读页不能生成 {ov['trigger'].get('state')} / {ov['kind']}"]
        if (store.folder(course, ov["page_id"]) / f"{ov['id']}.json").exists():
            return [f"id: {ov['id']} 已被占用"]
        return []
    state = learner.get_kp_state(kp_ids=[page["kp"]])["items"][0]
    if state["pending"] or state["state"] != ov["trigger"]["state"]:
        return [f"gate: {page['kp']} 现在是 {state['state']}{'（待确认）' if state['pending'] else ''}，与生成时不同"]
    if ov["kind"] not in GATE["states"][state["state"]]["overlay_kinds"]:
        return [f"gate: {state['state']} 档不能生成 {ov['kind']}"]
    if (store.folder(course, ov["page_id"]) / f"{ov['id']}.json").exists():
        return [f"id: {ov['id']} 已被占用"]
    return []


def accept(learner, store, course, brief, content):
    """把学伴写的内容装进外壳再写入。返回 (补充, 问题列表)；问题非空表示没写入、降级为提示。"""
    if not isinstance(content, dict) or set(content) != set(WRITES):
        store.count(brief["overlay"]["page_id"], "degraded_to_hint")
        return None, [f"content: 学伴只能写 {', '.join(WRITES)} 三个字段"]
    if getattr(course, "mode", "normal") == "reading":
        # 纯阅读补充公开承诺不出题：学伴即使多给了选择题，也不展示、不写入。
        content = {**content, "blocks": [b for b in content.get("blocks", []) if b.get("type") != "choice"]}
    ov = {**brief["overlay"], **content, "generated_at": learner.now(), "status": "active"}
    problems = _gate(learner, store, course, ov)
    if problems:
        store.count(ov["page_id"], "degraded_to_hint")
        return ov, problems
    return ov, store.save(ov)


def run(learner, store, tutor, page_id, node_id=None, reason=None, kind=None):
    """一次生成请求：定计划 → 复用或请学伴写 → 核验写入。返回 (HTTP 状态码, 响应体)。"""
    course = store.course()
    page = course.pages.get(page_id)
    if page is None:
        return 404, {"detail": "没有这一页"}
    if node_id is not None and node_id not in page["slots"]:
        return 422, {"detail": f"{node_id} 不是这一页的挂点"}
    if reason is not None and reason not in REASONS:
        return 422, {"detail": f"reason 只能是 {', '.join(REASONS)}"}
    p = plan(learner, store, course, page_id, node_id, reason, kind)
    if p["action"] == "diagnose":
        return 200, {"outcome": "diagnose", "why": p["why"]}
    if p["action"] == "reuse":
        return 200, {"outcome": "reused", "overlay": p["overlay"]}
    if p["action"] == "hint":
        store.count(page_id, "degraded_to_hint")
        return 422, {"outcome": "degraded", "degrade_to_hint": True, "problems": [p["why"]]}
    if tutor is None:
        return 503, {"detail": "学伴还没接入"}
    try:
        content = tutor(p["brief"])
    except Exception as e:                       # 学伴超时、模型出错：这次不生成
        log.warning("学伴没写出补充：%s", e)
        store.count(page_id, "degraded_to_hint")
        return 422, {"outcome": "degraded", "degrade_to_hint": True, "problems": [f"tutor: 学伴没写出来（{type(e).__name__}）"]}
    ov, problems = accept(learner, store, course, p["brief"], content)
    if problems:
        return 422, {"outcome": "degraded", "degrade_to_hint": True, "problems": problems}
    return 200, {"outcome": "saved", "overlay": ov}
