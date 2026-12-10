#!/usr/bin/env python3
"""把教师审阅通过的完整候选知识点入库，但不替教师划分课节。

正式知识点只携带内容、来源与评价字段；session/core 由后续大纲候选和教师签发决定。
本脚本不调用模型，也不生成任何“第 N 讲”占位大纲。
"""

from __future__ import annotations

import argparse
import copy
import sys
from datetime import date
from pathlib import Path

import yaml


def approve(draft_path: Path, root: Path, course_id: str, course_name: str,
            src_title: str, src_publisher: str = "教材") -> int:
    draft = yaml.safe_load(draft_path.read_text(encoding="utf-8")) or {}
    kps = draft.get("knowledge_points") or []
    if not kps:
        print("候选文件里没有知识点", file=sys.stderr)
        return 1

    kp_dir = root / "course" / "knowledge"
    kp_dir.mkdir(parents=True, exist_ok=True)
    (root / "materials").mkdir(parents=True, exist_ok=True)
    official, notes = [], []
    for original in kps:
        kp = copy.deepcopy(original)
        pages_ref = kp.pop("source_pages", "")
        kp.pop("session", None)
        kp.pop("core", None)
        kp.setdefault("pages", [])
        kp["sources"] = ["SRC-001"]
        official.append(kp)
        notes.append(f"- {kp['id']} {kp['title']}：依据 {src_title} {pages_ref}")

    (kp_dir / "knowledge_points.yaml").write_text(
        "version: 0.1.0\n" + yaml.safe_dump(
            {"knowledge_points": official}, allow_unicode=True, sort_keys=False),
        encoding="utf-8")
    sources = {
        "version": "0.1.0",
        "sources": [{
            "id": "SRC-001", "title": src_title, "kind": "textbook", "tier": "指定",
            "publisher": src_publisher, "url": "local", "fetched": date.today().isoformat(),
            "applies_to": [kp["id"] for kp in official],
            "usage": f"《{course_name}》课程教材，全部知识点的来源依据（页码见 notes/来源页码.md）",
        }],
    }
    (kp_dir / "sources.yaml").write_text(
        yaml.safe_dump(sources, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (kp_dir / "notes").mkdir(exist_ok=True)
    (kp_dir / "notes" / "来源页码.md").write_text(
        "# 知识点来源页码（提取自教材的页码标注）\n\n" + "\n".join(notes) + "\n", encoding="utf-8")

    syllabus = {
        "version": "0.1.0",
        "course": {"id": course_id, "title": course_name, "version": "0.1.0"},
        "sessions": [],
    }
    (root / "course" / "syllabus.yaml").write_text(
        yaml.safe_dump(syllabus, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (root / "materials" / "manifest.yaml").write_text(
        "# 由 tools/build_manifest.py 扫描生成，请勿手写\nversion: 0.1.0\npages: []\n", encoding="utf-8")
    print(f"已入库 {len(official)} 个完整知识点 → {root}/course/")
    print("尚未分配课节；下一步运行 new_course.py outline，生成大纲候选并再次交教师审核。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="把审过的完整候选知识点入库，不划分课节")
    parser.add_argument("--draft", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--course-id", required=True)
    parser.add_argument("--course-name", required=True)
    parser.add_argument("--src-title", required=True)
    parser.add_argument("--src-publisher", default="教材")
    args = parser.parse_args(argv)
    return approve(args.draft, args.root, args.course_id, args.course_name,
                   args.src_title, args.src_publisher)


if __name__ == "__main__":
    raise SystemExit(main())
