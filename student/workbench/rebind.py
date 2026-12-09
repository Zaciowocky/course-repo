"""课程改版后对照迁移清单，给本机已有的补充定去留（挂回 / 复核 / 停用）。任务书 2.2、4.1、4.5。

规则见 contracts/overlay-rules.yaml 的 rebind 一节；清单格式见 migrations.schema.json。
- 清单在课程包 materials/migrations/<to>.yaml；不合格的当作没有，原因记进结果
- 版本号带不带 v 都当同一个（补充、学习事件里两种写法都有）
"""
import json
import pathlib

import jsonschema

import check_overlay as co

SCHEMA = json.loads((co.ROOT / "contracts/migrations.schema.json").read_text(encoding="utf8"))
STRICT = ("disable", "review", "keep")                 # 一份补充被几条变更命中时取最严的
STATUS = co.RULES["rebind_status"]
BLOCKS = {d["properties"]["type"]["const"] for name, d in co.SCHEMA["definitions"].items() if name.endswith("_block")}


def plain(version):
    return version[1:] if isinstance(version, str) and version.startswith("v") else version


def load_lists(course_dir, course_id):
    """课程包里的迁移清单。返回 ({from: 清单}, {文件名: 不合格的原因})。"""
    lists, bad = {}, {}
    for path in sorted((pathlib.Path(course_dir) / "materials/migrations").glob("*.yaml")):
        try:
            doc = co._yaml(path)
            problems = [e.message for e in jsonschema.Draft7Validator(SCHEMA).iter_errors(doc)][:3]
        except Exception as e:                          # YAML 写坏了
            doc, problems = None, [f"读不出来：{type(e).__name__}"]
        if not problems:
            problems = [msg for ok, msg in ((doc["course_id"] == course_id, "course_id 不是这门课"),
                                           (path.stem == doc["to"], "文件名与 to 不一致"),
                                           (doc["from"] not in lists, f"从 {doc['from']} 出发的清单不止一份")) if not ok]
        if problems:
            bad[path.name] = problems
        else:
            lists[doc["from"]] = doc
    return lists, bad


def chain(lists, start, end):
    """从 start 一份份接到 end。返回 (接上的清单, 是否一份不缺)；缺一份就停在那里，已接上的照样用。"""
    hops, version = [], plain(start)
    while version != plain(end):
        doc = lists.get(version)
        if doc is None or doc in hops:
            return hops, False
        hops.append(doc)
        version = doc["to"]
    return hops, True


def hits(hops, item):
    """清单里命中 item 的变更（item 是补充，或画像的一行：只有 kp_id）。返回 (最严的处理, 命中的变更类型, 挪完节点后的 page_id)。"""
    page, node, actions, types = item.get("page_id"), item.get("node_id"), [], []
    for doc in hops:
        for ch in doc["changes"]:
            to = next((m["to_page"] for m in ch.get("moves", []) if m["node"] == node), None)
            if to or page in ch.get("pages", []) or node in ch.get("nodes", []) or item["kp_id"] in ch.get("kps", []):
                actions.append(ch["overlay_action"])
                types.append(ch["type"])
            page = to or page
    return next((a for a in STRICT if a in actions), None), list(dict.fromkeys(types)), page


def decide(ov, course, lists):
    """一份补充的去留。返回 (结论 keep / review / disable, 改好的补充, 说明)。"""
    hops, complete = chain(lists, ov["course_version"], course.version)
    action, types, page = hits(hops, ov)
    moved = {**ov, "page_id": page}
    result = co.rebind(moved, course, action, complete)
    if result == "disable" and action != "disable":
        why = "页面、节点或知识点不在了，或知识点已停用"
    elif action in ("disable", "review") or (action == "keep" and complete):
        why = f"清单（{'、'.join(types)}）：{action}"
    else:
        why = ("清单没写到" if complete else "清单缺了，接不到当前版本") + ("，内容没变" if result == "keep" else "，内容变了")
    if result == "disable":
        moved = dict(ov)                                # 停用的留在原处
    elif result == "keep":
        moved.update(course_version=course.version, kp_rev=co.kp_rev(course.kps[ov["kp_id"]]),
                     node_rev=course.node(page, ov["node_id"])["rev"])
        problems = co.check({**moved, "blocks": [b for b in moved["blocks"] if b.get("type") in BLOCKS]}, course)
        if problems:
            result, why, moved = "review", f"挂回后检查不过（{problems[0]}）", {**ov, "page_id": page}
    if ov["status"] == "needs_review" and result == "keep":
        result, why = "review", "已在待复核，等学伴按新内容重写"
    moved["status"] = STATUS[result]
    return result, moved, why
