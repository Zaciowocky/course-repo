#!/usr/bin/env python3
"""revise_page：按教师意见修订一页课件，原版自动备份、质检不过自动回滚。

与 generate_page（生成新页）的区别：
- 页面 ID / 知识点 / ACT 编号 / 现有 data-node-id 全部保持不变——
  学生端 overlay 按节点挂载，节点不能因修订而消失（可追加新节点）；
- 原页面在覆盖前备份到 materials/_history/，仓库级质检不过立即回滚。

用法：
  python tools/revise_page.py --root courses/success-law --page PG-S01-001 --note "概念部分再加一个商业例子"

模型配置走环境变量（同 generate_page.py）：COURSE_GEN_BASE_URL / API_KEY / MODEL / PROXY。
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import yaml

from generate_page import (ACT_RE, SYSTEM_PROMPT, call_model, check_html, extract_html,
                           load_used_nodes, run_verify)

REPO_ROOT = Path(__file__).resolve().parent.parent
SKELETON = REPO_ROOT / "tools" / "page_skeleton.md"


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
