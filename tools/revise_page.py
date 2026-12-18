#!/usr/bin/env python3
"""revise_page：按教师意见修订一页课件，原版自动备份、质检不过自动回滚。

与 generate_page（生成新页）的区别：
- 页面 ID / 知识点 / ACT 编号 / 现有 data-node-id 全部保持不变——
  学生端 overlay 按节点挂载，节点不能因修订而消失（可追加新节点）；
- 原页面在覆盖前备份到 materials/_history/，仓库级质检不过立即回滚。
- deck 课程（s-push-v1）：只改 deck.html 里对应的一张 slide，不改外壳页；
  备份、模板字面量自检、其它 slide 不变、失败回滚同样生效。

用法：
  python tools/revise_page.py --root courses/success-law --page PG-S01-001 --note "概念部分再加一个商业例子"

模型配置走环境变量（同 generate_page.py）：COURSE_GEN_BASE_URL / API_KEY / MODEL / PROXY。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from pathlib import Path

import yaml

from generate_page import (ACT_RE, SYSTEM_PROMPT, call_model, check_html, extract_html,
                           load_used_nodes, run_verify)
from deck_course import DeckError, detect as detect_deck, replace_slide

REPO_ROOT = Path(__file__).resolve().parent.parent
SKELETON = REPO_ROOT / "tools" / "page_skeleton.md"
SLIDE_SYSTEM_PROMPT = ("你是课程课件修订器。只输出一张幻灯片的新 HTML 片段，"
                       "不要解释、不要代码围栏、不要 S.push 包装。")


class ReviseError(Exception):
    """修订前置条件不满足（页面未登记等）。"""


def find_page(root: Path, page_id: str) -> dict:
    manifest = yaml.safe_load((root / "materials" / "manifest.yaml").read_text(encoding="utf-8"))
    for p in manifest.get("pages", []):
        if p["id"] == page_id:
            return p
    raise ReviseError(f"manifest 里找不到页面 {page_id}")


def build_brief(page: dict, original: str, note: str, reading: bool = False) -> str:
    slots = ", ".join(page.get("slots", [])) or "无"
    kps = page.get("kps") or [page["kp"]]
    if reading:
        return f"""# 课件修订任务（纯阅读页）

请按教师意见修改下面这个纯阅读页面，只输出修订后的完整 HTML 文件本身，不要任何解释。

## 不可变项（学生端挂载依赖，违反即废弃）
- 页面 ID 保持 {page['id']}；body 的 data-kp 保持 {page['kp']}。
- 头注释写 `<!-- pg: {page['id']} kp: {page['kp']} kps: {', '.join(kps)} -->`。
- 现有节点 {slots} 必须全部保留为 data-node-id 不变；可在其后追加新节点（课节号须一致）。
- 本页是纯阅读页：**不要新增 ACT、即学即测、course:answer、MIS- 或交互练习题**；保留原页面原有内容和交互（如有）。

## 教师修改意见（本次修订的唯一目的）
{note}

## 原页面全文
{original}
"""
    acts = page.get("activities") or []
    act_lines = "\n".join(f"- {a['kp']}：{a['id']}" for a in acts) or "（无活动，保持原样）"
    return f"""# 课件修订任务

请按教师意见修订下面这份课件页面，只输出修订后的完整 HTML 文件本身，不要任何解释。

## 不可变项（学生端挂载依赖，违反即作废）

- 页面 ID 保持 {page['id']}；body 的 data-kp 保持 {page['kp']}。
- 头注释写 `<!-- pg: {page['id']} kp: {page['kp']} kps: {', '.join(kps)} -->`。
- 本页覆盖 {len(kps)} 个知识点：{', '.join(kps)}。每个知识点必须保留自己的
  `<section data-kp="KP-...">` 小节，不要把多个知识点合并到一个 section。
- 每个知识点小节内的 ACT 编号必须保持：
{act_lines}
- 现有节点 {slots} 必须全部保留且 data-node-id 不变；可在其后追加新节点（课节号须一致）。
- 判分后仍须按骨架规范派发 course:answer 事件。

## 教师修改意见（本次修订的唯一目的）

{note}

## 页面骨架规范（修订后仍须逐条满足）

{SKELETON.read_text(encoding='utf-8')}

## 原页面全文

{original}
"""


def build_slide_brief(page: dict, slide_no: int, slide_html: str, note: str) -> str:
    return f"""# 放映课件单页修订任务

请按教师意见修改下面这一张幻灯片。只输出这张幻灯片的**新 HTML 片段**（即 deck.html 中
`S.push({{p: ..., h: ...}})` 的 `h` 内容），不要输出解释、代码围栏、`S.push(...)` 或整份 deck。

## 不可变项（违反即废弃）
- 这是第 {slide_no} 张幻灯片，对应页面 {page['id']}；只改这一张的 HTML 片段。
- 不改变其他幻灯片，不改变幻灯片数量、顺序、`p`/`d` 字段。
- 不要使用反引号（`）或 `${{...}}`，它们会破坏 deck 的 JS 模板字符串。
- 不要添加 `<script>`/`</script>` 标签；不要输出 `<!DOCTYPE>`、`<html>` 或 `</html>`。
- 保留页面原有结构与教学语气，只按教师意见修改内容。

## 教师修改意见（本次修订的唯一目的）
{note}

## 当前幻灯片 HTML
{slide_html}
"""


def _extract_slide_html(raw: str) -> str:
    """从模型输出里取出幻灯片 HTML；兼容误包了 S.push 或代码围栏的情况。"""
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:html|HTML)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    m = re.search(r"S\.push\(\{p:-?\d+(?:,d:1)?,h:`(.*?)`\}\);", text, re.S)
    if m:
        text = m.group(1).strip()
    return text


def _slide_html_problems(fragment: str, old_html: str) -> list[str]:
    problems = []
    if not fragment.strip():
        return ["幻灯片 HTML 为空"]
    if "`" in fragment:
        problems.append("幻灯片 HTML 里出现了反引号，会破坏 deck 的模板字符串")
    if "${" in fragment:
        problems.append("幻灯片 HTML 里出现了 ${...}，会破坏 deck 的模板字符串")
    if re.search(r"</?script\b", fragment, re.I):
        problems.append("幻灯片 HTML 里不允许出现 script 标签")
    if re.search(r"<!doctype\b|<html\b|</html>", fragment, re.I):
        problems.append("只允许输出单张幻灯片的 HTML 片段，不能输出整份 HTML")
    if fragment.strip() == old_html.strip():
        problems.append("修订后内容没有变化")
    return problems


def _revise_deck(root: Path, page: dict, out: Path, note: str, caller,
                 deck) -> int:
    slide_no = deck.slide_no(page["id"])
    if slide_no is None:
        print(f"{page['id']} 没有对应 deck slide，不能按放映课件修订", file=sys.stderr)
        return 1
    source = deck.source()
    old_html = deck.slide_html(page["id"])
    print(f"准备修订 deck 第 {slide_no} 张（{page['id']}，{deck.file}），教师意见："
          f"{note[:50]}{'…' if len(note) > 50 else ''}", file=sys.stderr)
    try:
        raw, info = caller(build_slide_brief(page, slide_no, old_html, note), system=SLIDE_SYSTEM_PROMPT)
    except Exception as exc:
        print(f"修订失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    fragment = _extract_slide_html(raw)
    problems = _slide_html_problems(fragment, old_html)
    if problems:
        print("幻灯片自检未通过，修订版已丢弃，原页面未动：", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1
    try:
        new_source, _ = replace_slide(source, slide_no, fragment)
    except DeckError as exc:
        print(f"幻灯片自检未通过：{exc}", file=sys.stderr)
        return 1

    history = root / "materials" / "_history"
    history.mkdir(parents=True, exist_ok=True)
    backup = history / f"deck-{page['id']}-{time.strftime('%Y%m%d-%H%M%S')}.html"
    shutil.copy2(deck.path, backup)
    deck.path.write_text(new_source, encoding="utf-8")
    verify_problems = run_verify(out, root)
    if verify_problems:
        shutil.copy2(backup, deck.path)
        print("仓库级质检未通过，已回滚到原版（修订版丢弃）：", file=sys.stderr)
        for p in verify_problems:
            print(p, file=sys.stderr)
        return 1

    print(f"✅ 已修订 {deck.file} 第 {slide_no} 张（原版备份于 {backup}）")
    print("修订记录（贴进 PR 描述即完成留痕）：")
    print(json.dumps({"page": page["id"], "kp": page["kp"], "slide": slide_no,
                      "deck": deck.file, "note": note, "model": info["model"],
                      "usage": info["usage"], "backup": str(backup)},
                     ensure_ascii=False, indent=2))
    return 0


def revise(root: Path, page_id: str, note: str, caller=call_model) -> int:
    try:
        page = find_page(root, page_id)
    except ReviseError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    out = root / page["file"]
    if not out.exists():
        print(f"页面文件不存在：{out}", file=sys.stderr)
        return 1
    if not note.strip():
        print("教师修改意见为空，不知道要改什么", file=sys.stderr)
        return 1

    original = out.read_text(encoding="utf-8")
    manifest = yaml.safe_load((root / "materials" / "manifest.yaml").read_text(encoding="utf-8")) or {}
    reading = manifest.get("mode") == "reading"
    try:
        deck = detect_deck(root)
    except Exception as exc:
        deck = None
        print(f"探测放映课件失败，按普通页面处理：{exc}", file=sys.stderr)
    if deck is not None and page_id in deck.slides:
        return _revise_deck(root, page, out, note, caller, deck)
    own_slots = set(page.get("slots", []))
    page_kps = page.get("kps") or [page["kp"]]
    act_by_kp = {a["kp"]: a["id"] for a in page.get("activities") or []}
    print(f"准备修订 {page_id}（{' / '.join(page_kps)}），教师意见：{note[:50]}{'…' if len(note) > 50 else ''}")

    raw, info = caller(build_brief(page, original, note, reading=reading), system=SYSTEM_PROMPT)
    try:
        html = extract_html(raw)
    except ValueError as exc:
        print(f"修订失败：{exc}", file=sys.stderr)
        return 1

    # 静态自检：撞号检查排除本页自己的节点；原节点与 ACT 编号一个都不能少
    problems = check_html(html, page_id, page["kp"], page_kps,
                          load_used_nodes(root) - own_slots, act_by_kp, reading=reading)
    for slot in own_slots:
        if f'data-node-id="{slot}"' not in html:
            problems.append(f"原有节点 {slot} 在修订版中丢失（学生端挂载依赖，不允许）")
    if not reading:
        for act in set(ACT_RE.findall(original)):
            if act not in set(ACT_RE.findall(html)):
                problems.append(f"原有即学即测编号 {act} 在修订版中丢失或改变")
    if problems:
        print("静态自检未通过，修订版已丢弃，原页面未动：", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1

    # 备份 → 覆盖 → 仓库级质检 → 不过则回滚
    history = root / "materials" / "_history"
    history.mkdir(parents=True, exist_ok=True)
    backup = history / f"{page_id}-{time.strftime('%Y%m%d-%H%M%S')}.html"
    shutil.copy2(out, backup)
    out.write_text(html, encoding="utf-8")
    verify_problems = run_verify(out, root)
    if verify_problems:
        shutil.copy2(backup, out)
        print("仓库级质检未通过，已回滚到原版（修订版丢弃）：", file=sys.stderr)
        for p in verify_problems:
            print(p, file=sys.stderr)
        return 1

    print(f"✅ 修订完成：{out}（原版备份于 {backup}）")
    print("修订记录（贴进 PR 描述即完成留痕）：")
    print(json.dumps({"page": page_id, "kp": page["kp"], "note": note,
                      "model": info["model"], "usage": info["usage"],
                      "backup": str(backup)}, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="按教师意见修订课件页，原版备份、质检回滚")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="课程根目录（默认本仓库）")
    parser.add_argument("--page", required=True, help="页面 ID，如 PG-S01-001")
    parser.add_argument("--note", required=True, help="教师修改意见原文")
    args = parser.parse_args(argv)
    return revise(args.root, args.page, args.note)


if __name__ == "__main__":
    raise SystemExit(main())
