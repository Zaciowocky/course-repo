#!/usr/bin/env python3
"""开新课五阶段总控：完整提取、两次教师审核、按课节子集生成。

  prepare         教材 → 分批候选知识点 + 覆盖表（停：教师审核知识点）
  approve         知识点入库，不划分课节
  outline         按授课对象与课时生成大纲候选（停：教师审核大纲）
  approve-outline 大纲签发，正式分配 session/core
  generate        按正式课节知识点子集生成课件（--yes 才调模型）
  generate-deck   已审核大纲 → 按知识点生成放映 deck 幻灯片并自动包装（--yes 才调模型）

模型配置只走环境变量 COURSE_GEN_*；密钥不得写入命令、文件或聊天记录。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_prompt import TaskError, build_brief  # noqa: E402
from generate_page import generate as generate_page  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
TOKENS_PER_PAGE = 10_000


class PipelineHalt(Exception):
    """任一步失败立即停工，不继续产生模型费用。"""


def run_tool(script: str, argv: list[str], what: str) -> None:
    result = subprocess.run([sys.executable, str(REPO_ROOT / "tools" / script), *argv])
    if result.returncode != 0:
        raise PipelineHalt(f"{what} 失败（退出码 {result.returncode}），流水线已停工")


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _this_year() -> int:
    return date.today().year


def next_task_id(candidates: Path) -> str:
    year_prefix = f"TASK-{_this_year()}-"
    used = []
    if candidates.exists():
        for directory in candidates.iterdir():
            match = re.match(rf"TASK-{_this_year()}-(\d{{3}})", directory.name)
            if match:
                used.append(int(match.group(1)))
    return f"{year_prefix}{(max(used) + 1) if used else 1:03d}"


def page_plan(root: Path, session: str | None = None) -> list[tuple[str, list[str]]]:
    syllabus = load_yaml(root / "course" / "syllabus.yaml")
    return [(item["id"], list(item.get("knowledge_points") or []))
            for item in syllabus.get("sessions", []) if not session or item["id"] == session]


def page_groups(root: Path, session: str | None = None, per_page: int = 1) -> list[tuple[str, list[str]]]:
    """按课节把知识点按“一页几个”分组；默认一页一个（兼容旧课件）。"""
    per_page = max(1, per_page)
    groups = []
    for sid, kps in page_plan(root, session):
        for i in range(0, len(kps), per_page):
            groups.append((sid, kps[i:i + per_page]))
    return groups


def done_kps(root: Path) -> set[str]:
    manifest = load_yaml(root / "materials" / "manifest.yaml")
    done = set()
    for page in manifest.get("pages", []):
        done.update(page.get("kps") or ([page["kp"]] if page.get("kp") else []))
    return done


def print_plan(root: Path, session: str | None = None, per_page: int = 1) -> int:
    groups = page_groups(root, session, per_page)
    done = done_kps(root)
    total = 0
    print("逐页生成计划：")
    for sid, kps in groups:
        todo = [kid for kid in kps if kid not in done]
        if not todo:
            continue
        total += 1
        print(f"  {sid}：1 页 / {len(kps)} 个知识点（{'，'.join(kps)}）")
        if len(todo) < len(kps):
            print(f"    其中已有页面的：{', '.join(k for k in kps if k in done)}")
    print(f"共 {total} 页待生成，估算消耗 ~{total * TOKENS_PER_PAGE:,} tokens"
          f"（按每页 ~{TOKENS_PER_PAGE // 1000}K 计，以实际返回为准）")
    return total


# ------------------------------------------------------------ 1. 完整提取
def cmd_prepare(args: argparse.Namespace) -> int:
    candidates = REPO_ROOT / "candidates"
    task_id = args.task or next_task_id(candidates)
    out = candidates / task_id
    print(f"== 阶段 1/5：分章细粒度提取完整知识点（任务号 {task_id}）")
    argv = [str(args.source), "--course-name", args.course_name,
            "--kp-prefix", args.kp_prefix, "--out", str(out),
            "--max-chars", str(args.max_chars)]
    if args.dry_run:
        argv.append("--dry-run")
    if args.resume:
        argv.append("--resume")
    run_tool("extract_knowledge_full.py", argv, "知识点提取")
    print("\n⏸ 红线 1：请教师核对覆盖表并审阅完整知识点，当前未入库。")
    print(f"  覆盖表：{out / 'coverage.md'}")
    print(f"  审阅卡：{out / 'review-card.md'}")
    print("  签发后执行 approve；不要因为知识点多而跳过覆盖检查。")
    return 0


# ------------------------------------------------------------ 2. 知识点入库
def cmd_approve(args: argparse.Namespace) -> int:
    root, draft = args.root, args.task_dir / "kp-draft.yaml"
    if not draft.exists():
        print(f"找不到审过的草稿：{draft}（教师还没审完？）", file=sys.stderr)
        return 1
    print(f"== 阶段 2/5：教师已签发知识点，入库但暂不排课（→ {root}）")
    run_tool("approve_knowledge.py", [
        "--draft", str(draft), "--root", str(root), "--course-id", args.course_id,
        "--course-name", args.course_name, "--src-title", args.src_title,
        "--src-publisher", args.src_publisher,
    ], "知识库合并")
    run_tool("build_manifest.py", ["--root", str(root)], "材料清单重建")
    run_tool("check_course.py", ["--root", str(root)], "课程校验")
    print("\n✅ 完整知识点库已入库并通过校验；尚未生成课件。")
    print("下一步按授课对象生成大纲候选：")
    print(f"  python tools/new_course.py outline --root {root} --task-dir {args.task_dir} "
          "--audience <授课对象> --sessions <课节数> --target-kps 30")
    return 0


# ------------------------------------------------------------ 3. 大纲候选
def cmd_outline(args: argparse.Namespace) -> int:
    print("== 阶段 3/5：从完整知识点库选择子集并排课 ==")
    argv = ["--root", str(args.root), "--out", str(args.task_dir),
            "--audience", args.audience, "--sessions", str(args.sessions),
            "--minutes", str(args.minutes), "--target-kps", str(args.target_kps),
            "--objectives", args.objectives]
    if args.dry_run:
        argv.append("--dry-run")
    run_tool("generate_outline.py", argv, "大纲生成")
    if not args.dry_run:
        print("\n⏸ 红线 2：请教师审核大纲候选；未选知识点仍保留在总库。")
        print(f"  大纲审阅卡：{args.task_dir / 'outline-review.md'}")
        print(f"  签发后执行：python tools/new_course.py approve-outline --root {args.root} "
              f"--task-dir {args.task_dir}")
    return 0


# ------------------------------------------------------------ 4. 大纲签发
def cmd_approve_outline(args: argparse.Namespace) -> int:
    print("== 阶段 4/5：教师已签发大纲，正式分配课节与必修范围 ==")
    run_tool("approve_outline.py", ["--root", str(args.root), "--task-dir", str(args.task_dir)], "大纲签发")
    print()
    print_plan(args.root)
    print("调模型生成课件是付费动作，流水线在此停下；确认计划后再执行 generate --yes。")
    return 0


# ------------------------------------------------------------ 5. 课节材料
def cmd_generate(args: argparse.Namespace) -> int:
    root = args.root
    groups = page_groups(root, args.session, args.kps_per_page)
    if not groups:
        print(f"大纲里找不到课节 {args.session}", file=sys.stderr)
        return 1
    sid = groups[0][0]
    if args.kp:
        member = next((g for g in groups if args.kp in g[1]), None)
        if not member:
            all_kps = [k for _, kps in groups for k in kps]
            print(f"{args.kp} 不属于课节 {sid}（该节：{', '.join(all_kps)}）", file=sys.stderr)
            return 1
        groups = [(sid, [args.kp])]
    else:
        done = done_kps(root)
        groups = [g for g in groups if any(k not in done for k in g[1])]
        if not groups:
            print(f"课节 {sid} 全部知识点都已有页面，无事可做。")
            return 0

    total_kps = sum(len(kps) for _, kps in groups)
    print(f"== 阶段 5/5：按课节子集生成课件（{sid}，{len(groups)} 页 / {total_kps} 个知识点）")
    print_plan(root, args.session, args.kps_per_page)
    if not args.yes:
        print("\n（未加 --yes，仅展示计划，未调用模型）")
        return 0

    done, failed_at = 0, None
    for group_sid, kp_ids in groups:
        task = {
            "task_id": args.task or f"TASK-{_this_year()}-AUTO", "base_version": "none",
            "scope": {"sessions": [group_sid], "knowledge_points": kp_ids},
            "kps_per_page": len(kp_ids),
            "brief": args.note or "按知识点教学目标生成课件页；一页多知识点时每个知识点一个带 ACT 的小节。",
        }
        try:
            brief, front = build_brief(task, repo=root)
        except TaskError as exc:
            print(f"任务单不满足生成条件：{exc}", file=sys.stderr)
            failed_at = ",".join(kp_ids)
            break
        brief_path = Path(tempfile.mkdtemp(prefix="new-course-")) / "brief.md"
        brief_path.write_text(brief, encoding="utf-8")
        print(f"\n--- 生成 {front['page_id']}（{len(kp_ids)} 个知识点：{', '.join(kp_ids)}）")
        if generate_page(brief_path, root=root) != 0:
            failed_at = ",".join(kp_ids)
            break
        run_tool("build_manifest.py", ["--root", str(root)], "材料清单更新")
        done += 1

    print()
    if failed_at:
        print(f"❌ 在 {failed_at} 处失败，流水线已停：已生成 {done}/{len(groups)} 页；修复后重跑可续跑。", file=sys.stderr)
        return 1
    run_tool("check_course.py", ["--root", str(root)], "课程校验")
    print(f"✅ 课节 {sid} 全部 {done} 页生成完毕，校验通过。页面位于 {root / 'materials' / sid}。")
    return 0


def cmd_generate_deck(args: argparse.Namespace) -> int:
    from generate_deck import generate as generate_deck
    return generate_deck(args.root, slides_per_kp=args.slides_per_kp, yes=args.yes,
                         replace=args.replace, attempts=args.attempts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="开新课：完整提取 → 双审核大纲 → 课节材料")
    sub = parser.add_subparsers(dest="stage", required=True)

    p1 = sub.add_parser("prepare", help="阶段 1：PDF/思维导图 → 完整候选知识点")
    p1.add_argument("--source", "--pdf", "--mindmap", dest="source", type=Path, required=True,
                    help="PDF 或带页码思维导图 HTML；--pdf/--mindmap 为兼容别名")
    p1.add_argument("--course-name", required=True)
    p1.add_argument("--kp-prefix", required=True)
    p1.add_argument("--task", default=None)
    p1.add_argument("--max-chars", type=int, default=18_000)
    p1.add_argument("--dry-run", action="store_true")
    p1.add_argument("--resume", action="store_true")
    p1.set_defaults(func=cmd_prepare)

    p2 = sub.add_parser("approve", help="阶段 2：教师签发知识点后入库，不排课")
    p2.add_argument("--root", type=Path, required=True)
    p2.add_argument("--task-dir", type=Path, required=True)
    p2.add_argument("--course-id", required=True)
    p2.add_argument("--course-name", required=True)
    p2.add_argument("--src-title", required=True)
    p2.add_argument("--src-publisher", default="教材")
    p2.set_defaults(func=cmd_approve)

    p3 = sub.add_parser("outline", help="阶段 3：按对象与课时生成大纲候选")
    p3.add_argument("--root", type=Path, required=True)
    p3.add_argument("--task-dir", type=Path, required=True)
    p3.add_argument("--audience", required=True)
    p3.add_argument("--sessions", type=int, required=True)
    p3.add_argument("--minutes", type=int, default=45)
    p3.add_argument("--target-kps", type=int, default=30)
    p3.add_argument("--objectives", default="完成本课程核心知识的理解、应用与迁移")
    p3.add_argument("--dry-run", action="store_true")
    p3.set_defaults(func=cmd_outline)

    p4 = sub.add_parser("approve-outline", help="阶段 4：教师签发大纲并分配 session/core")
    p4.add_argument("--root", type=Path, required=True)
    p4.add_argument("--task-dir", type=Path, required=True)
    p4.set_defaults(func=cmd_approve_outline)

    p5 = sub.add_parser("generate", help="阶段 5：按课节知识点子集生成课件")
    p5.add_argument("--root", type=Path, required=True)
    p5.add_argument("--session", required=True)
    p5.add_argument("--kp", default=None)
    p5.add_argument("--kps-per-page", type=int, default=1,
                    help="一页放几个知识点（默认 1；多知识点页每个 KP 一个小节 + 自己的 ACT）")
    p5.add_argument("--task", default=None)
    p5.add_argument("--note", default="")
    p5.add_argument("--yes", action="store_true")
    p5.set_defaults(func=cmd_generate)

    p6 = sub.add_parser("generate-deck", help="阶段 5（放映）：按已审核大纲逐知识点生成 deck 幻灯片")
    p6.add_argument("--root", type=Path, required=True, help="已通过审核大纲的课程目录")
    p6.add_argument("--slides-per-kp", type=int, default=2,
                    help="每个知识点生成几张幻灯片（默认 2）")
    p6.add_argument("--attempts", type=int, default=2, help="输出自检失败时最多请求几次")
    p6.add_argument("--replace", action="store_true", help="替换旧课件页/deck（旧文件备份）")
    p6.add_argument("--yes", action="store_true", help="确认调用模型；不加只打印计划")
    p6.set_defaults(func=cmd_generate_deck)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except PipelineHalt as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
