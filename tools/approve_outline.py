#!/usr/bin/env python3
"""教师签发大纲后，正式分配 session/core，并原子化更新课程文件。

先重新校验大纲候选，再写 syllabus 与知识点归属，最后重建 manifest、跑全量课程校验。
任一步失败都会恢复修改前的文件，避免留下半套课程。
"""

from __future__ import annotations

import argparse
import copy
import subprocess
import sys
from pathlib import Path

import yaml

from generate_outline import validate_outline

TOOLS = Path(__file__).resolve().parent


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _default_runner(script: str, root: Path) -> int:
    result = subprocess.run([sys.executable, str(TOOLS / script), "--root", str(root)])
    return result.returncode


def approve(root: Path, task_dir: Path, runner=None, dry_run: bool = False) -> int:
    root = root.resolve()
    knowledge_path = root / "course" / "knowledge" / "knowledge_points.yaml"
    syllabus_path = root / "course" / "syllabus.yaml"
    manifest_path = root / "materials" / "manifest.yaml"
    request_path = task_dir / "outline-request.json"
    draft_path = task_dir / "outline-draft.yaml"
    for path in (knowledge_path, syllabus_path, request_path, draft_path):
        if not path.exists():
            print(f"缺少必需文件：{path}", file=sys.stderr)
            return 1

    import json
    request = json.loads(request_path.read_text(encoding="utf-8"))
    draft = _load(draft_path)
    knowledge = _load(knowledge_path)
    old_syllabus = _load(syllabus_path)
    kps = knowledge.get("knowledge_points") or []
    errors, warnings = validate_outline(draft, kps, request.get("session_count"))
    if errors:
        print("大纲自检未通过，拒绝签发：", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    if dry_run:
        selected_count = sum(len(s.get("knowledge_points") or []) for s in draft.get("sessions") or [])
        print(f"自检通过：{len(draft['sessions'])} 个课节，{selected_count} 个已选知识点，"
              f"{len(draft.get('unassigned_knowledge_points') or [])} 个保留未分配。")
        for warning in warnings:
            print(f"WARN {warning}")
        print("dry-run：只做签发前自检，未修改 knowledge_points.yaml / syllabus.yaml / manifest。")
        return 0

    selected = {}
    for session in draft["sessions"]:
        for kid in session["knowledge_points"]:
            selected[kid] = session["id"]
    unassigned = set(draft.get("unassigned_knowledge_points") or [])
    official = copy.deepcopy(kps)
    for kp in official:
        if kp["id"] in selected:
            kp["session"] = selected[kp["id"]]
            kp["core"] = True
        elif kp["id"] in unassigned:
            kp.pop("session", None)
            kp["core"] = False

    course = copy.deepcopy(old_syllabus.get("course") or {})
    course.update(draft.get("course") or {})
    course.setdefault("id", "COURSE")
    course.setdefault("title", course["id"])
    course.setdefault("version", "0.1.0")
    course["audience"] = request["audience"]
    course["objectives"] = [item.strip() for item in request["objectives"].split("；") if item.strip()]
    syllabus = {
        "version": draft.get("version", "0.1.0"),
        "course": course,
        "sessions": copy.deepcopy(draft["sessions"]),
        "unassigned_knowledge_points": sorted(unassigned),
    }

    tracked = (knowledge_path, syllabus_path, manifest_path)
    backups = {path: path.read_bytes() if path.exists() else None for path in tracked}
    run = runner or _default_runner
    try:
        knowledge_path.write_text(
            "version: 0.1.0\n" + yaml.safe_dump({"knowledge_points": official}, allow_unicode=True, sort_keys=False),
            encoding="utf-8")
        syllabus_path.write_text(yaml.safe_dump(syllabus, allow_unicode=True, sort_keys=False), encoding="utf-8")
        for script, label in (("build_manifest.py", "材料清单重建"), ("check_course.py", "课程校验")):
            if run(script, root) != 0:
                raise RuntimeError(f"{label}失败")
    except Exception as exc:
        for path, content in backups.items():
            if content is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(content)
        print(f"签发失败，已恢复原课程文件：{exc}", file=sys.stderr)
        return 1

    print(f"✅ 大纲已签发：{len(selected)} 个课程知识点，{len(unassigned)} 个保留未分配。")
    for warning in warnings:
        print(f"WARN {warning}")
    print("下一步：new_course.py generate 先查看逐页计划与成本，再加 --yes 生成。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="教师签发后，把大纲候选正式写入课程")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--task-dir", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true", help="只做签发前自检，不修改课程文件")
    args = parser.parse_args(argv)
    return approve(args.root, args.task_dir, dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
