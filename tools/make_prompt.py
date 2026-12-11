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
    """组装简报，返回 (markdown, front_matter)。

    一页一个或多个知识点由 task 的 `kps_per_page` 决定（默认 1，保持旧行为）；
    一页多知识点时，front matter 用 `kps` 列出全部，`kp` 仍是主知识点。
    """
    kp_yaml = load_yaml(repo / "course/knowledge/knowledge_points.yaml")
    src_yaml = load_yaml(repo / "course/knowledge/sources.yaml")
    manifest = load_yaml(repo / "materials/manifest.yaml")
    skeleton = SKELETON.read_text(encoding="utf-8")  # 骨架规范始终取脚本所在仓库的

    kps = validate_task(task, kp_yaml, src_yaml)
    sessions = task.get("scope", {}).get("sessions", [])
    if not sessions:
        raise TaskError("任务单 scope.sessions 为空")
    session = sessions[0].lstrip("S")
    per_page = max(1, int(task.get("kps_per_page", 1) or 1))
    groups = [kps[i:i + per_page] for i in range(0, len(kps), per_page)]

    src_all = {s["id"]: s for s in src_yaml.get("sources", [])}
    used_acts = []
    for page in manifest.get("pages", []):
        for act in page.get("activities") or []:
            used_acts.append(act["id"])
    numbers = [int(a.rsplit("-", 1)[1]) for a in used_acts
               if re.fullmatch(rf"ACT-S{session}-\d{{3}}", a)]
    next_act = (max(numbers) + 1) if numbers else 1

    pages = []
    for group in groups:
        page_id = next_page_id(session, manifest)
        acts = [f"ACT-S{session}-{next_act + i:03d}" for i in range(len(group))]
        next_act += len(group)
        pages.append((page_id, group, acts))
        manifest["pages"].append({"id": page_id})  # 占位，保证后续页面顺延不重号

    used_nodes = sorted({
        slot for page in load_yaml(repo / "materials/manifest.yaml").get("pages", [])
        for slot in page.get("slots", [])
        if slot.startswith(f"NODE-S{session}-")
    })

    first_page, first_group, first_acts = pages[0]
    front = {
        "task_id": task.get("task_id", "TASK-unknown"),
        "page_id": first_page,
        "kp": first_group[0]["id"],
        "kps": ", ".join(kp["id"] for kp in first_group),
        "acts": ", ".join(first_acts),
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
    for page_id, group, acts in pages:
        title = " / ".join(kp["title"] for kp in group)
        lines += [f"## 页面 {page_id}：{title}", ""]
        if len(group) > 1:
            lines += [
                f"本页覆盖 {len(group)} 个知识点。**每个知识点一个大节**，"
                "大节必须带 `data-kp`，且**即学即测必须写在该大节内部**：",
                "",
                "```html",
                f'<section class="lesson-section" data-node-id="NODE-S{session}-XXX" data-kp="KP-...">',
                "  <h2>一、<知识点标题></h2>",
                "  <div class='definition'>概念讲解……</div>",
                "  <h3>即学即测（ACT-Sxx-xxx）</h3>",
                "  <div class='quiz'>……选项按钮……</div>",
                "  <details><summary>答案要点与解析</summary>……误区 MIS-...</details>",
                "</section>",
                "```",
                "",
                "不要把多个知识点的测验合并到最后一个公共小节；也不要让某个知识点小节只有概念、没有 ACT。",
                "",
            ]
        for kp, act in zip(group, acts):
            lines += [
                f"### {kp['id']} {kp['title']}",
                "",
                f"- 本知识点的 ACT：`{act}`（必须写在这个知识点小节内，不得复用其他编号）",
                f"- 难度：{kp.get('difficulty', '未标注')}；必修：{'是' if kp.get('core') else '否（增强）'}",
                f"- 先修：{', '.join(kp.get('prerequisites', [])) or '无'}",
                "- 教学目标：",
                *[f"  - {o}" for o in kp.get("objectives", [])],
                f"- 验收标准：{kp.get('assessment', '未标注')}",
                "- 需要防范的误区（即学即测的易错点必须对齐这些编码）：",
                *[f"  - {m['code']}：{m['name']}" for m in kp.get("misconceptions", [])],
                "- 可引用来源（禁止引用除此之外的任何来源）：",
                *[f"  - {s}：《{src_all[s]['title']}》（{src_all[s].get('publisher', '')}）"
                  for s in kp.get("sources", []) if s in src_all],
                "",
            ]
    lines += [
        "## 页面骨架规范",
        "",
        skeleton,
        "",
        "## 输出要求",
        "",
        f"1. 依次输出 {len(pages)} 个完整 HTML 页面，页面 ID 分别为：{', '.join(p for p, _, _ in pages)}。",
        "2. 页面头注释写 `<!-- pg: <页面ID> kp: <主知识点> kps: <全部知识点, 逗号分隔> -->`；正文 `<body data-kp>` 用主知识点。",
        "3. 每个知识点一个 `<section ... data-kp=\"KP-...\">` 小节；小节内必须使用上面为它分配的 ACT 编号，并派发 `course:answer`。",
        "4. 交互可重置、零外部依赖；语言口语化、幽默友好；每条结论标注来源编号。",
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
