#!/usr/bin/env python3
"""outline-designer 可执行工具：从完整知识点库生成课程大纲候选。

只写任务候选目录，不修改正式 syllabus.yaml 或 knowledge_points.yaml。
教师审核大纲后，由 tools/approve_outline.py 正式入库并分配 session/core。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from generate_page import call_model
from extract_knowledge import extract_yaml

SYSTEM_PROMPT = (
    "你是课程教学设计专家。根据完整知识点库、授课对象和课时约束设计可执行课程大纲。"
    "只输出 YAML，不要解释或 Markdown 围栏。不得发明知识点，不得修改知识点内容。"
)

PROMPT_TEMPLATE = """为课程《{course_name}》设计大纲。

## 教师约束
- 授课对象：{audience}
- 课节数：{session_count}（必须恰好输出 S01—S{session_count:02d}）
- 每课时长：{minutes} 分钟
- 本课程计划选择约 {target_kps} 个知识点；这是规划目标而非硬凑数量，可在合理范围内浮动。
- 课程目标：{objectives}

## 设计要求
1. 只从下方知识点 ID 中选择，不发明新 ID；按先修关系和难度排序。
2. 每节课应有明确主题、可完成目标和适量的知识点；零基础对象先铺概念与示例，进阶对象可减少铺垫。
3. 被选知识点必须同时选入其尚未被假定为已有基础的先修知识点；第一节不堆叠挑战级内容。
4. 未选入本课程的知识点不删除，全部列入 unassigned_knowledge_points，供其他课程或拓展使用。
5. 每个知识点只能在全课程出现一次；每个已登记知识点必须出现在 sessions 或 unassigned 中，不能凭空遗漏。
6. 提取阶段没有课节/必修属性；你在本草案中提出选择，最终由教师审核决定。

## 输出格式
version: 0.1.0
course:
  id: {course_id}
  title: {course_name}
  version: 0.1.0
  audience: {audience}
  objectives: [课程目标...]
sessions:
  - id: S01
    title: ...
    duration_minutes: {minutes}
    objectives: [本课可衡量目标...]
    knowledge_points: [KP-...]
unassigned_knowledge_points: [KP-...]

## 完整知识点库

{knowledge}
"""


def compact_knowledge(kps: list[dict]) -> str:
    """保留大纲决策需要的字段，不把来源全文等无关内容灌进模型。"""
    docs = []
    for kp in kps:
        docs.append({k: kp.get(k) for k in (
            "id", "title", "difficulty", "prerequisites", "objectives", "assessment")})
    return yaml.safe_dump(docs, allow_unicode=True, sort_keys=False)


def build_prompt(kps: list[dict], course: dict, audience: str, session_count: int,
                 minutes: int, target_kps: int, objectives: str) -> str:
    return PROMPT_TEMPLATE.format(
        course_name=course.get("title", course.get("id", "未命名课程")),
        course_id=course.get("id", "COURSE"), audience=audience,
        session_count=session_count, minutes=minutes, target_kps=target_kps,
        objectives=objectives, knowledge=compact_knowledge(kps),
    )


def validate_outline(doc: dict, kps: list[dict], expected_sessions: int | None = None) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    known = {kp["id"]: kp for kp in kps}
    sessions = doc.get("sessions") or []
    if not sessions:
        return ["没有 sessions"], warnings
    if expected_sessions is not None and len(sessions) != expected_sessions:
        errors.append(f"课节数应为 {expected_sessions}，实际 {len(sessions)}")
    expected_ids = [f"S{i:02d}" for i in range(1, len(sessions) + 1)]
    if [s.get("id") for s in sessions] != expected_ids:
        errors.append(f"课节 ID 必须连续：{expected_ids}")

    selected, positions = [], {}
    for s_index, session in enumerate(sessions):
        sid = session.get("id", "?")
        if not session.get("title"):
            errors.append(f"{sid}：缺标题")
        members = session.get("knowledge_points") or []
        if not members:
            errors.append(f"{sid}：知识点为空")
        if not session.get("objectives"):
            errors.append(f"{sid}：缺本课教学目标")
        for kp_index, kid in enumerate(members):
            if kid not in known:
                errors.append(f"{sid}：引用了不存在的 {kid}")
            positions[kid] = (s_index, kp_index)
            selected.append(kid)
        if s_index == 0 and any(known.get(k, {}).get("difficulty") == "挑战" for k in members):
            warnings.append("S01 含挑战级知识点，请确认授课对象是否适合")
    duplicates = sorted({kid for kid in selected if selected.count(kid) > 1})
    if duplicates:
        errors.append(f"知识点跨课节重复：{', '.join(duplicates)}")

    unassigned = doc.get("unassigned_knowledge_points") or []
    duplicate_unassigned = sorted({kid for kid in unassigned if unassigned.count(kid) > 1})
    if duplicate_unassigned:
        errors.append(f"unassigned 内重复：{', '.join(duplicate_unassigned)}")
    unknown_unassigned = [kid for kid in unassigned if kid not in known]
    if unknown_unassigned:
        errors.append(f"unassigned 含未知 ID：{', '.join(unknown_unassigned)}")
    overlap = sorted(set(selected) & set(unassigned))
    if overlap:
        errors.append(f"已选与未选集合重叠：{', '.join(overlap)}")
    missing = sorted(set(known) - set(selected) - set(unassigned))
    if missing:
        errors.append(f"以下知识点未在大纲中登记去向：{', '.join(missing)}")

    for kid, position in positions.items():
        for pre in known.get(kid, {}).get("prerequisites") or []:
            if pre not in positions:
                errors.append(f"{kid} 已选，但先修 {pre} 未选入本课程")
            elif positions[pre] > position:
                errors.append(f"{kid} 的排布早于先修 {pre}")
    return errors, warnings


def review_markdown(doc: dict, total_kps: int, target: int, usage: dict,
                    errors: list[str], warnings: list[str]) -> str:
    sessions = doc.get("sessions") or []
    selected = sum(len(s.get("knowledge_points") or []) for s in sessions)
    lines = ["# 课程大纲审阅卡", "",
             f"总库 {total_kps} 条；本课程选择 {selected} 条（规划目标约 {target} 条）；"
             f"保留未选 {len(doc.get('unassigned_knowledge_points') or [])} 条。", "",
             "| 课节 | 标题 | 分钟 | 知识点 | 本课目标 |", "|---|---|---:|---|---|"]
    for session in sessions:
        lines.append(f"| {session.get('id')} | {session.get('title')} | "
                     f"{session.get('duration_minutes', '?')} | "
                     f"{', '.join(session.get('knowledge_points') or [])} | "
                     f"{'；'.join(session.get('objectives') or [])} |")
    lines += ["", "## 机器自检", ""]
    lines += [f"- ⚠️ {p}" for p in errors + warnings] or ["- ✅ 引用、去向、先修顺序均通过"]
    lines += ["", f"模型用量：{usage.get('total_tokens', '?')} tokens", "",
              "红线：这是大纲候选，尚未修改正式课程。教师签发后才能 approve-outline。"]
    return "\n".join(lines) + "\n"


def generate(root: Path, out: Path, audience: str, session_count: int, minutes: int,
             target_kps: int, objectives: str, dry_run: bool = False, caller=call_model) -> int:
    knowledge_path = root / "course" / "knowledge" / "knowledge_points.yaml"
    syllabus_path = root / "course" / "syllabus.yaml"
    kps = (yaml.safe_load(knowledge_path.read_text(encoding="utf-8")) or {}).get("knowledge_points") or []
    if not kps:
        print("正式知识点库为空；先完成知识点审核入库。", file=sys.stderr)
        return 1
    course = (yaml.safe_load(syllabus_path.read_text(encoding="utf-8")) or {}).get("course") or {}
    prompt = build_prompt(kps, course, audience, session_count, minutes, target_kps, objectives)
    out.mkdir(parents=True, exist_ok=True)
    (out / "outline-prompt.md").write_text(prompt, encoding="utf-8")
    (out / "outline-request.json").write_text(json.dumps({
        "audience": audience, "session_count": session_count, "minutes": minutes,
        "target_kps": target_kps, "objectives": objectives,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    estimate = len(prompt) + target_kps * 150 + session_count * 200
    print(f"大纲输入 {len(kps)} 个知识点，1 次模型调用，估算 ~{estimate:,} tokens")
    if dry_run:
        print("dry-run：只写大纲提示词，未调用模型、未修改正式课程。")
        return 0
    raw, info = caller(prompt, system=SYSTEM_PROMPT)
    doc = extract_yaml(raw)
    errors, warnings = validate_outline(doc, kps, session_count)
    (out / "outline-draft.yaml").write_text(
        yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (out / "outline-review.md").write_text(
        review_markdown(doc, len(kps), target_kps, info.get("usage", {}), errors, warnings), encoding="utf-8")
    print(f"大纲候选 → {out / 'outline-draft.yaml'}；审阅卡 → {out / 'outline-review.md'}")
    if errors:
        print(f"⚠️ 自检发现 {len(errors)} 个错误；approve-outline 将拒绝签发。", file=sys.stderr)
    print("⏸ 已停在大纲人工审核红线，正式 syllabus 未修改。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="依据完整知识点库与授课对象生成大纲候选")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audience", required=True, help="如：大一零基础学生")
    parser.add_argument("--sessions", type=int, required=True)
    parser.add_argument("--minutes", type=int, default=45)
    parser.add_argument("--target-kps", type=int, default=30)
    parser.add_argument("--objectives", default="完成本课程核心知识的理解、应用与迁移")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.sessions < 1 or args.minutes < 10 or args.target_kps < 1:
        print("sessions/target-kps 必须为正数，每课至少 10 分钟", file=sys.stderr)
        return 1
    return generate(args.root, args.out, args.audience, args.sessions, args.minutes,
                    args.target_kps, args.objectives, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
