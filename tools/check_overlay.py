#!/usr/bin/env python3
"""overlay 快速校验（coursecheck 学生端模式）。

学伴生成个性化补充、写入 _overlay/ 之前跑一遍；全部通过才允许写入，
否则降级为提示（任务书 §2.2）。检查项：

  1. JSON 外壳符合 overlay/schema/overlay.schema.json（含 ID 格式）
  2. ID 回查：kp_id 已登记；page_id 在 manifest 中；node_id 属于该页面的 slots
  3. 挂载合理性：overlay 的 kp 必须等于页面主知识点，或其先修（补先修情形）
  4. kind 必须在 contracts/state-gate.yaml 的 overlay_kinds 词表内
  5. body_html 白名单过滤：只允许安全标签；禁止 script/iframe/表单等交互标签、
     一切 on* 事件属性、外部资源（src/href 指向 http(s)）；
     互动只能通过 <div data-component="..."> 预置组件声明
  6. 覆盖要求：body_html 中出现的 KP-* 引用必须全部已登记（不引入未登记知识点）

用法：python tools/check_overlay.py [overlay 文件或目录，默认 overlay/samples/]
"""
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

import jsonschema
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]

ALLOWED_TAGS = {
    "p", "strong", "em", "b", "i", "code", "pre", "ul", "ol", "li",
    "table", "thead", "tbody", "tr", "th", "td", "h3", "h4", "h5",
    "blockquote", "details", "summary", "br", "hr", "div", "span",
    "mark", "sub", "sup",
}
ALLOWED_ATTRS = {"class"}                      # 所有标签通用
COMPONENT_ATTRS = {"data-component"}           # div 专用：预置组件声明


class WhitelistChecker(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            self.errors.append(f"禁止的标签 <{tag}>")
            return
        for name, value in attrs:
            name = name.lower()
            if name.startswith("on"):
                self.errors.append(f"禁止事件属性 {name}")
            elif name in ("src", "href"):
                self.errors.append(f"禁止外部资源属性 {name}（补充必须自包含）")
            elif name.startswith("data-param"):
                if tag != "div":
                    self.errors.append(f"data-param-* 只允许出现在 <div> 上")
            elif name in COMPONENT_ATTRS:
                if tag != "div":
                    self.errors.append(f"data-component 只允许出现在 <div> 上")
            elif name not in ALLOWED_ATTRS:
                self.errors.append(f"禁止的属性 {name}（白名单：class / data-component / data-param-*）")


def load(rel):
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf8"))


def prereq_closure(kps, kp_id):
    """某知识点的全部先修（含间接先修）。"""
    seen, stack = set(), [kp_id]
    while stack:
        cur = stack.pop()
        for pre in (kps.get(cur) or {}).get("prerequisites") or []:
            if pre not in seen:
                seen.add(pre)
                stack.append(pre)
    return seen


def validate_overlay(path):
    errors = []
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf8"))
    except Exception as exc:
        return [f"{path}：JSON 解析失败（{exc}）"]

    schema = json.loads((ROOT / "overlay/schema/overlay.schema.json").read_text(encoding="utf8"))
    try:
        jsonschema.validate(data, schema)
    except jsonschema.ValidationError as exc:
        errors.append(f"外壳不符合契约：{exc.message}（{'.'.join(map(str, exc.absolute_path))}）")
        return errors  # 外壳不合规，后续检查无意义

    kps = {k["id"]: k for k in load("course/knowledge/knowledge_points.yaml")["knowledge_points"]}
    pages = {p["id"]: p for p in load("materials/manifest.yaml")["pages"]}
    gate = load("contracts/state-gate.yaml")
    gate_kinds = {k for s in gate["states"].values() for k in (s.get("overlay_kinds") or [])}

    kp, pid, nid = data["kp_id"], data["page_id"], data["node_id"]
    if kp not in kps:
        errors.append(f"知识点 {kp} 未登记")
    if pid not in pages:
        errors.append(f"页面 {pid} 不在 manifest 中")
    elif nid not in (pages[pid].get("slots") or []):
        errors.append(f"节点 {nid} 不属于页面 {pid} 的 slots")
    elif kp in kps:
        page_kp = pages[pid]["kp"]
        if kp != page_kp and kp not in prereq_closure(kps, page_kp):
            errors.append(f"补充的知识点 {kp} 既不是页面主知识点 {page_kp}，也不是其先修")

    if data["kind"] not in gate_kinds:
        errors.append(f"kind {data['kind']} 不在 state-gate 词表内")

    checker = WhitelistChecker()
    checker.feed(data["body_html"])
    errors += [f"body_html：{e}" for e in checker.errors]

    for ref in set(re.findall(r"KP-[A-Z]{3,4}-\d{3}", data["body_html"])):
        if ref not in kps:
            errors.append(f"body_html 引用了未登记的知识点 {ref}")
    return errors


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    target = pathlib.Path(args[0]) if args else ROOT / "overlay" / "samples"
    files = sorted(target.rglob("*.json")) if target.is_dir() else [target]
    if not files:
        print("未找到 overlay 文件")
        return 1
    all_errors = 0
    for f in files:
        errs = validate_overlay(f)
        all_errors += len(errs)
        for e in errs:
            print("ERROR", f.name, "：", e)
        if not errs:
            print("OK  ", f.name)
    if all_errors:
        print(f"\noverlay 校验失败：{all_errors} 个错误——补充不得写入，降级为提示")
        return 1
    print(f"\noverlay 校验通过：{len(files)} 份补充")
    return 0


if __name__ == "__main__":
    sys.exit(main())
