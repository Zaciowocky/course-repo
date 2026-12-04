#!/usr/bin/env python3
"""approve_knowledge：把教师审阅通过的候选知识点合并进课程目录（人审核的落点）。

用法：
  python tools/approve_knowledge.py --draft candidates/TASK-2026-102/kp-draft.yaml \
      --root courses/success-law --course-id SUC --course-name "成功定律" \
      --src-title "巴拉巴西成功定律" --src-publisher "教材"

教师审阅方式：直接编辑 kp-draft.yaml（删/改条目、调整 session 分组），然后运行本脚本。
本脚本做的只是"把审过的稿子落成正式文件"：写 knowledge_points.yaml / sources.yaml /
syllabus.yaml（按 session 分组）与空 manifest，不擅自改动内容。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="把审过的候选知识点合并进课程目录")
    parser.add_argument("--draft", type=Path, required=True, help="审过的 kp-draft.yaml")
    parser.add_argument("--root", type=Path, required=True, help="课程根目录（含 course/ 与 materials/）")
    parser.add_argument("--course-id", required=True, help="课程 ID，如 SUC")
    parser.add_argument("--course-name", required=True)
    parser.add_argument("--src-title", required=True, help="教材名（登记为 SRC-001）")
    parser.add_argument("--src-publisher", default="教材")
    args = parser.parse_args(argv)

    draft = yaml.safe_load(args.draft.read_text(encoding="utf-8"))
    kps = draft.get("knowledge_points") or []
    if not kps:
        print("候选文件里没有知识点", file=sys.stderr)
        return 1

    kp_dir = args.root / "course" / "knowledge"
    kp_dir.mkdir(parents=True, exist_ok=True)
    (args.root / "materials").mkdir(parents=True, exist_ok=True)

    # knowledge_points.yaml：草稿字段 source_pages 转入 notes，正式表只留契约字段
    official = []
    notes = []
    for kp in kps:
        pages_ref = kp.pop("source_pages", "")
        kp.setdefault("pages", [])
        official.append(kp)
        notes.append(f"- {kp['id']} {kp['title']}：依据 {args.src_title} {pages_ref}")
    (kp_dir / "knowledge_points.yaml").write_text(
        "version: 0.1.0\n" + yaml.safe_dump(
            {"knowledge_points": official}, allow_unicode=True, sort_keys=False
        ),
        encoding="utf-8",
    )

    # sources.yaml：教材登记为 SRC-001
    sources = {
        "version": "0.1.0",
        "sources": [{
            "id": "SRC-001",
            "title": args.src_title,
            "kind": "textbook",
            "tier": "指定",
            "publisher": args.src_publisher,
            "url": "local",
            "fetched": "2026-12-04",
            "applies_to": [k["id"] for k in official],
            "usage": f"《{args.course_name}》课程教材，全部知识点的来源依据（页码见 notes/来源页码.md）",
        }],
    }
    (kp_dir / "sources.yaml").write_text(
        yaml.safe_dump(sources, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    (kp_dir / "notes").mkdir(exist_ok=True)
    (kp_dir / "notes" / "来源页码.md").write_text(
        "# 知识点来源页码（提取自教材提纲的 [Pxx] 标注）\n\n" + "\n".join(notes) + "\n",
        encoding="utf-8",
    )

    # 每个 KP 的 sources 字段补上 SRC-001
    for kp in official:
        kp["sources"] = ["SRC-001"]
    (kp_dir / "knowledge_points.yaml").write_text(
        "version: 0.1.0\n" + yaml.safe_dump(
            {"knowledge_points": official}, allow_unicode=True, sort_keys=False
        ),
        encoding="utf-8",
    )

    # syllabus.yaml：按 session 分组保持顺序（格式对齐主课程：course + sessions）
    sessions: dict[str, list[str]] = {}
    for kp in official:
        sessions.setdefault(kp.get("session", "S01"), []).append(kp["id"])
    syllabus = {
        "version": "0.1.0",
        "course": {"id": args.course_id, "title": args.course_name, "version": "0.1.0"},
        "sessions": [
            {"id": sid, "title": f"第 {i} 讲", "knowledge_points": kplist}
            for i, (sid, kplist) in enumerate(sorted(sessions.items()), 1)
        ],
    }
    (args.root / "course" / "syllabus.yaml").write_text(
        yaml.safe_dump(syllabus, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )

    # 空 manifest
    (args.root / "materials" / "manifest.yaml").write_text(
        "# 由 tools/build_manifest.py 扫描生成，请勿手写\nversion: 0.1.0\npages: []\n",
        encoding="utf-8",
    )

    print(f"已合并 {len(official)} 个知识点 → {args.root}/course/")
    print(f"课节分组：{', '.join(f'{s}({len(k)}个KP)' for s, k in sorted(sessions.items()))}")
    print(f"下一步：python tools/check_course.py --root {args.root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
