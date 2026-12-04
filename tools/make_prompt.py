#!/usr/bin/env python3
"""make_prompt：把任务单 + 知识库 + 页面骨架规范组装成课件生成简报。

用法：
  python tools/make_prompt.py --task task.yaml                 # 打印简报
  python tools/make_prompt.py --task task.yaml --out brief.md  # 写入文件

简报供 tools/generate_page.py 消费；也可以直接贴给任何模型使用。
只读不写课程文件。任务单格式见 skills/course-material-generator/task-card.md。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
KP_YAML = REPO_ROOT / "course" / "knowledge" / "knowledge_points.yaml"
SRC_YAML = REPO_ROOT / "course" / "knowledge" / "sources.yaml"
MANIFEST = REPO_ROOT / "materials" / "manifest.yaml"
SKELETON = REPO_ROOT / "tools" / "page_skeleton.md"

PAGE_RE = re.compile(r"^PG-S(\d{2})-(\d{3})$")


class TaskError(Exception):
    """任务单不满足生成条件（缺来源、KP 未登记等）。"""


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def next_page_id(session: str, manifest: dict) -> str:
    """按课节顺延出下一个空页面号。"""
    used = []
    for page in manifest.get("pages", []):
        m = PAGE_RE.match(page["id"])
        if m and m.group(1) == session:
            used.append(int(m.group(2)))
    return f"PG-S{session}-{(max(used) + 1) if used else 1:03d}"


def validate_task(task: dict, kp_yaml: dict, src_yaml: dict) -> list[dict]:
    """返回本次任务涉及的知识点条目；缺来源或未登记直接报错。"""
    kp_ids = task.get("scope", {}).get("knowledge_points", [])
    if not kp_ids:
        raise TaskError("任务单 scope.knowledge_points 为空")
    known = {k["id"]: k for k in kp_yaml.get("knowledge_points", [])}
    src_known = {s["id"] for s in src_yaml.get("sources", [])}
    picked = []
    for kp_id in kp_ids:
        if kp_id not in known:
            raise TaskError(f"知识点未登记：{kp_id}（不允许新造 ID，先补知识库）")
        kp = known[kp_id]
        missing = [s for s in kp.get("sources", []) if s not in src_known]
        if missing:
            raise TaskError(f"{kp_id} 引用的来源未登记：{missing}")
        if not kp.get("sources"):
            raise TaskError(f"{kp_id} 没有任何来源，按规则停工（缺来源的 KP 直接报错）")
        picked.append(kp)
    return picked


def build_brief(task: dict, repo: Path = REPO_ROOT) -> tuple[str, dict]:
    """组装简报，返回 (markdown, front_matter)。"""
    kp_yaml = load_yaml(repo / "course/knowledge/knowledge_points.yaml")
    src_yaml = load_yaml(repo / "course/knowledge/sources.yaml")
    manifest = load_yaml(repo / "materials/manifest.yaml")
    skeleton = SKELETON.read_text(encoding="utf-8")  # 骨架规范始终取脚本所在仓库的

    kps = validate_task(task, kp_yaml, src_yaml)
    sessions = task.get("scope", {}).get("sessions", [])
    if not sessions:
        raise TaskError("任务单 scope.sessions 为空")
    session = sessions[0].lstrip("S")

    src_all = {s["id"]: s for s in src_yaml.get("sources", [])}
    pages = []
    for kp in kps:
        page_id = next_page_id(session, manifest)
        pages.append((page_id, kp))
        manifest["pages"].append({"id": page_id})  # 占位，保证多个 KP 顺延不重号

    used_nodes = sorted({
        slot for page in load_yaml(repo / "materials/manifest.yaml").get("pages", [])
        for slot in page.get("slots", [])
        if slot.startswith(f"NODE-S{session}-")
    })

    first_page = pages[0][0]
    front = {
        "task_id": task.get("task_id", "TASK-unknown"),
        "page_id": first_page,
        "kp": pages[0][1]["id"],
        "file": f"materials/S{session}/pg-{first_page.rsplit('-', 1)[1]}.html",
    }

    lines = [
        "---",
        *[f"{k}: {v}" for k, v in front.items()],
        "---",
        "",
        "# 课件生成简报",
        "",
        "请严格按照下方《页面骨架规范》生成课件页面。只输出 HTML 文件本身，不要任何解释。",
        "",
        f"- 任务单：{front['task_id']}（base_version: {task.get('base_version', 'none')}）",
        f"- 教师意图：{task.get('brief', '').strip() or '（未填写，按知识点目标生成）'}",
        f"- 本次生成：{len(pages)} 个页面，从 {first_page} 起顺延",
        f"- 本课节已占用的节点编号（禁止使用）：{', '.join(used_nodes) or '无'}",
        "",
    ]
    for page_id, kp in pages:
        lines += [
            f"## 页面 {page_id}：{kp['title']}（{kp['id']}）",
            "",
            f"- 难度：{kp.get('difficulty', '未标注')}；必修：{'是' if kp.get('core') else '否（增强）'}",
            f"- 先修：{', '.join(kp.get('prerequisites', [])) or '无'}",
            "- 教学目标：",
            *[f"  - {o}" for o in kp.get("objectives", [])],
            f"- 验收标准：{kp.get('assessment', '未标注')}",
            "- 需要防范的误区（即学即测的易错点必须对齐这些编码）：",
            *[
                f"  - {m['code']}：{m['name']}"
                for m in kp.get("misconceptions", [])
            ],
            "- 可引用来源（禁止引用除此之外的任何来源）：",
            *[
                f"  - {s}：《{src_all[s]['title']}》（{src_all[s].get('publisher', '')}）"
                for s in kp.get("sources", [])
                if s in src_all
            ],
            "",
        ]
    lines += [
        "## 页面骨架规范",
        "",
        skeleton,
        "",
        "## 输出要求",
        "",
        f"1. 依次输出 {len(pages)} 个完整 HTML 页面，页面 ID 分别为：{', '.join(p for p, _ in pages)}。",
        "2. 每页三段式（概念 / 交互 / 即学即测）齐全，交互可重置，零外部依赖。",
        "3. 语言口语化、幽默友好；每条结论标注来源编号。",
    ]
    return "\n".join(lines), front


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="由任务单组装课件生成简报")
    parser.add_argument("--task", type=Path, required=True, help="任务单 YAML 文件")
    parser.add_argument("--out", type=Path, default=None, help="简报输出路径（默认打印）")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="课程根目录（默认本仓库）")
    args = parser.parse_args(argv)

    task = load_yaml(args.task)
    try:
        brief, front = build_brief(task, repo=args.root)
    except TaskError as exc:
        print(f"任务单不满足生成条件：{exc}", file=sys.stderr)
        return 1

    if args.out:
        args.out.write_text(brief, encoding="utf-8")
        print(f"简报已生成：{args.out}（页面 {front['page_id']}，知识点 {front['kp']}）")
    else:
        print(brief)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
