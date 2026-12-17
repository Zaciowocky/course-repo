"""个性化补充的写入前检查与再绑定，规则见 contracts/overlay-rules.yaml。

用法：python overlay/check_overlay.py 补充.json [...]，全部通过返回 0。
"""
import hashlib
import json
import pathlib
import sys
from html.parser import HTMLParser

import jsonschema
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf8"))


SCHEMA = json.loads((ROOT / "contracts/overlay.schema.json").read_text(encoding="utf8"))
RULES = _yaml(ROOT / "contracts/overlay-rules.yaml")
DECK_PREGEN = _yaml(ROOT / "contracts/state-gate.yaml")["deck_pregen"]      # 放映模式：各档位的题包要几道、什么题型
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def _hash(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()[:16]


def _canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def kp_rev(kp):
    ignore = RULES["fingerprints"]["kp_rev"]["ignore"]
    return _hash(_canonical({k: v for k, v in kp.items() if k not in ignore}))


def item_hash(block):
    return _hash(_canonical({"stem": block["stem"], "options": [o["text"] for o in block["options"]]}))


class _Nodes(HTMLParser):
    """取出页面里每个 data-node-id 节点的标签名、文字，以及嵌套、重复、没闭合的问题。"""

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.nodes, self.errors, self.stack, self.cur = {}, [], [], None
        self.feed(text)
        self.close()
        if self.cur:
            self.errors.append(f"{self.cur} 没有闭合")

    def handle_starttag(self, tag, attrs):
        node = dict(attrs).get("data-node-id")
        if node and (self.cur or node in self.nodes):
            self.errors.append(f"{node} 嵌套或重复")
        elif node:
            self.cur, self.stack, self.nodes[node] = node, [], {"tag": tag, "text": []}
        if self.cur and tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.cur or tag not in self.stack:      # 多余的结束标签不影响节点边界，浏览器也会忽略
            return
        if self.stack[-1] != tag:
            self.errors.append(f"{self.cur} 内 </{tag}> 不成对")
        while self.stack and self.stack.pop() != tag:
            pass
        if not self.stack:
            self.cur = None

    def handle_data(self, data):
        if self.cur and not {"script", "style"} & set(self.stack):
            self.nodes[self.cur]["text"].append(data)


def page_nodes(html):
    """返回 ({节点 ID: {tag, rev}}, 问题列表)。"""
    parsed = _Nodes(html)
    return ({k: {"tag": v["tag"], "rev": _hash(" ".join("".join(v["text"]).split()))}
             for k, v in parsed.nodes.items()}, parsed.errors)


class _Restricted(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.errors, self.stack = [], []
        self.feed(text)
        tail = self.rawdata      # 没写完的标签会留在这里
        self.close()
        if tail.strip().startswith("<") or self.stack:
            self.errors.append(f"标签没有闭合：{self.stack or tail[:20]}")

    def handle_starttag(self, tag, attrs):
        if tag not in RULES["html"]["tags"]:
            self.errors.append(f"不允许的标签 <{tag}>")
        if attrs:
            self.errors.append(f"<{tag}> 不允许带属性")
        if tag not in RULES["html"]["void_tags"]:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in RULES["html"]["void_tags"] or not self.stack or self.stack.pop() != tag:
            self.errors.append(f"</{tag}> 不成对")

    def _forbid(self, _data):
        self.errors.append("不允许注释、DOCTYPE 或处理指令")

    handle_comment = handle_decl = handle_pi = unknown_decl = _forbid


def html_errors(text):
    return _Restricted(text).errors


class Course:
    """当前这一版课程的只读视图。"""

    def __init__(self, root=ROOT):
        root = pathlib.Path(root)
        self.root = root
        course = _yaml(root / "course/syllabus.yaml")["course"]
        self.id, self.version = course["id"], course["version"]
        manifest = _yaml(root / "materials/manifest.yaml")
        self.mode = manifest.get("mode", "normal")
        self.kps = {k["id"]: k for k in _yaml(root / "course/knowledge/knowledge_points.yaml")["knowledge_points"]}
        self.sources = {s["id"] for s in _yaml(root / "course/knowledge/sources.yaml")["sources"]}
        self.pages = {}
        for page in manifest["pages"]:
            nodes, errors = page_nodes((root / page["file"]).read_text(encoding="utf8"))
            self.pages[page["id"]] = {**page, "nodes": nodes, "errors": errors}

    def node(self, page_id, node_id):
        page = self.pages.get(page_id, {})
        return page.get("nodes", {}).get(node_id) if node_id in page.get("slots", []) else None

    def prerequisites(self, kp_id):
        seen, todo = set(), list(self.kps.get(kp_id, {}).get("prerequisites", []))
        while todo:
            kp = todo.pop()
            if kp not in seen:
                seen.add(kp)
                todo += self.kps.get(kp, {}).get("prerequisites", [])
        return seen


def _block_html(block):
    yield from (block[k] for k in ("html", "explanation") if k in block)
    yield from (s["html"] for s in block.get("steps", []))


def deck_errors(kind, state, blocks):
    """放映模式的两种补充长得对不对。写入前检查用它，学伴写完先自查一遍也用它（hermes.shape_problems）。"""
    types = [b["type"] for b in blocks]
    if kind == "insert_slide":                    # 一页幻灯片：只有一段 HTML
        return [] if types == ["html"] else ["插页只能有一个 html 块"]
    want, choices, found = DECK_PREGEN[state]["pack"], [b for b in blocks if b["type"] == "choice"], []
    if len(choices) != want["questions"] or not set(types) <= {"choice", "reveal"} or types.count("reveal") > 1:
        found.append(f"{state} 档的题包要有 {want['questions']} 道选择题，最多再带一段折叠要点")
    if any((b["item_kind"], b["is_transfer"]) != (want["item_kind"], want["is_transfer"]) for b in choices):
        found.append(f"题目的 item_kind 要是 {want['item_kind']}、is_transfer 要是 {str(want['is_transfer']).lower()}")
    if len({b["item_hash"] for b in choices}) != len(choices):
        found.append("题包里有重复的题")
    return found


def check(ov, course):
    """返回问题列表，空列表才可写入；非空就降级为提示。"""
    found = [f"schema: {e.message}" for e in jsonschema.Draft7Validator(SCHEMA).iter_errors(ov)]
    if found:
        return found
    say = lambda rule, ok, msg: ok or found.append(f"{rule}: {msg}")   # noqa: E731
    kp, page = course.kps.get(ov["kp_id"]), course.pages.get(ov["page_id"])
    node = course.node(ov["page_id"], ov["node_id"])
    say("id", ov["id"][:-2] == f"OV-{ov['kp_id'].split('-')[2]}-", "id 与 kp_id 的序号不一致")
    say("mount", ov["course_id"] == course.id and node, "课程不对，或页面/节点不存在")
    say("kp", kp and not kp.get("retired"), "知识点不存在或已停用")
    if found:
        return found
    page_kps = set(page.get("kps") or [page["kp"]])
    if ov["kind"] == "prerequisite_patch":
        allowed = set().union(*(course.prerequisites(kp) for kp in page_kps))
    elif ov["kind"] == "insert_slide":            # 插页可以讲本页知识点，也可以补先修
        allowed = page_kps.union(*(course.prerequisites(kp) for kp in page_kps))
    else:
        allowed = page_kps
    say("kp", ov["kp_id"] in allowed, "补先修要讲页面知识点的先修，其余种类要讲页面知识点")
    say("rev", (ov["kp_rev"], ov["node_rev"]) == (kp_rev(kp), node["rev"]), "kp_rev 或 node_rev 不是当前内容")
    say("sources", set(ov["sources"]) <= course.sources, "来源未登记")
    choices = [b for b in ov["blocks"] if b["type"] == "choice"]
    if ov["kind"] in ("insert_slide", "explain_pack"):
        for text in deck_errors(ov["kind"], ov["trigger"]["state"], ov["blocks"]):
            say("deck", False, text)
    codes = {ov["trigger"].get("misconception")} | {o.get("misconception") for b in choices for o in b["options"]}
    known = {m["code"] for m in kp.get("misconceptions", [])} | {None, "other"}
    say("misconception", codes <= known, f"误区编码不属于 {ov['kp_id']}")
    targets, covers = set(ov["targets"]), {c for b in ov["blocks"] for c in b.get("covers", [])}
    say("coverage", max(targets | covers) <= len(kp["objectives"]), "目标序号超出 objectives")
    say("coverage", not kp.get("core") or ov["kind"] == "explain_pack" or targets <= covers, "必修知识点的目标没有全部覆盖")
    for b in choices:
        right = [o for o in b["options"] if o["correct"]]
        say("choice", len(right) == 1 and "misconception" not in right[0], "正确选项须恰好一个，且不带误区编码")
        say("choice", b["item_hash"] == item_hash(b), "item_hash 与题目内容不一致")
    for text in (t for b in ov["blocks"] for t in _block_html(b)):
        found.extend(f"html: {e}" for e in html_errors(text))
    return found


def rebind(ov, course, migration_action=None, chain_complete=True):
    """课程改版后给已有补充定去留：keep / review / disable（overlay-rules.yaml rebind，自上而下取第一条）。

    migration_action：迁移清单里命中它的变更中最严的处理，没命中为 None；
    chain_complete：清单从补充的版本一份不缺地接到当前版本。
    """
    kp, node = course.kps.get(ov["kp_id"]), course.node(ov["page_id"], ov["node_id"])
    if not node or not kp or kp.get("retired"):
        return "disable"
    if migration_action in ("disable", "review"):
        return migration_action
    if migration_action == "keep" and chain_complete:
        return "keep"
    return "keep" if (ov["kp_rev"], ov["node_rev"]) == (kp_rev(kp), node["rev"]) else "review"


if __name__ == "__main__":
    current, failed = Course(), False
    for name in sys.argv[1:]:
        problems = check(json.loads(pathlib.Path(name).read_text(encoding="utf8")), current)
        failed |= bool(problems)
        print(name, "通过" if not problems else "\n  " + "\n  ".join(problems))
    sys.exit(failed)
