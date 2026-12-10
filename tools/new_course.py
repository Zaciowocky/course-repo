#!/usr/bin/env python3
"""new_course：开新课总控——把 提取 → 审核 → 批准 → 生成 串成一条流水线。

用法（三个阶段，严格按序）：

  # 阶段 1：教材 → 候选知识点 + 审阅卡（调一次模型，随后停下等教师审核）
  python tools/new_course.py prepare --mindmap 导图.html --course-name 成功定律 --kp-prefix SUC

  # 阶段 2：教师签发后 → 合并入库 + 校验，打印逐页生成计划与 token 估算（不调模型）
  python tools/new_course.py approve --root courses/success-law \
      --task-dir candidates/TASK-2026-102 --course-id SUC \
      --course-name 成功的科学 --src-title 巴拉巴西成功定律

  # 阶段 3：逐页生成课件（每页都调模型；默认只展示计划，--yes 才真跑）
  python tools/new_course.py generate --root courses/success-law --session S01 --yes

红线设计：
- prepare 只写 candidates/，绝不碰正式知识库；教师在审阅卡上签发后流水线才能继续；
- approve 只入库与校验，不做任何模型调用；
- generate 是花钱的动作：先展示计划与 token 估算，必须 --yes 才执行；一页失败立即停，
  已生成的页面保留，修复后重跑会自动顺延页号（幂等续跑）。

模型配置走环境变量（同 generate_page.py）：COURSE_GEN_BASE_URL / API_KEY / MODEL / PROXY。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_prompt import TaskError, build_brief  # noqa: E402
from generate_page import generate as generate_page  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent

# 经验值：单页课件约 9K—11K token（含输入简报与输出 HTML）
TOKENS_PER_PAGE = 10_000


class PipelineHalt(Exception):
    """流水线某一步失败，立即停工（不继续烧 token）。"""


def run_tool(script: str, argv: list[str], what: str) -> None:
    """以子进程跑仓库工具，失败即停工。"""
    cmd = [sys.executable, str(REPO_ROOT / "tools" / script), *argv]
    result = subprocess.run(cmd)
    if result.returncode != 0:
        raise PipelineHalt(f"{what} 失败（退出码 {result.returncode}），流水线已停工")


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def next_task_id(candidates: Path) -> str:
    """按年份顺延任务号：TASK-2026-001、TASK-2026-002……"""
    year_prefix = f"TASK-{_this_year()}-"
    used = []
    if candidates.exists():
        for d in candidates.iterdir():
            m = re.match(rf"TASK-{_this_year()}-(\d{{3}})", d.name)
            if m:
                used.append(int(m.group(1)))
    return f"{year_prefix}{(max(used) + 1) if used else 1:03d}"


def _this_year() -> int:
    from datetime import date
    return date.today().year


def page_plan(root: Path, session: str | None = None) -> list[tuple[str, list[str]]]:
    """从大纲读出生成计划：[(课节, [KP...]), ...]，可按课节过滤。"""
    syllabus = load_yaml(root / "course" / "syllabus.yaml")
    plan = []
    for s in syllabus.get("sessions", []):
        if session and s["id"] != session:
            continue
        plan.append((s["id"], list(s.get("knowledge_points", []))))
    return plan


def done_kps(root: Path) -> set[str]:
    """材料清单里已经有页面的知识点（续跑时跳过，不重复生成）。"""
    manifest = load_yaml(root / "materials" / "manifest.yaml") or {}
    return {p["kp"] for p in manifest.get("pages", []) if p.get("kp")}


def print_plan(root: Path, session: str | None = None) -> int:
    """打印逐页生成计划与 token 估算，返回待生成页数。"""
    plan = page_plan(root, session)
    done = done_kps(root)
    total = 0
    print("逐页生成计划：")
    for sid, kps in plan:
        todo = [k for k in kps if k not in done]
        total += len(todo)
        marks = [f"{k}（已有页，跳过）" if k in done else k for k in kps]
        print(f"  {sid}：待生成 {len(todo)} 页（{', '.join(marks) or '无知识点'}）")
    print(f"共 {total} 页待生成，估算消耗 ~{total * TOKENS_PER_PAGE:,} tokens"
          f"（按每页 ~{TOKENS_PER_PAGE // 1000}K 计，以实际返回为准）")
    return total


# ---------------------------------------------------------------- 阶段 1

def cmd_prepare(args: argparse.Namespace) -> int:
    candidates = REPO_ROOT / "candidates"
    task_id = args.task or next_task_id(candidates)
    out = candidates / task_id
    print(f"== 阶段 1/3：提取候选知识点（任务号 {task_id}）")

    source_flag = "--pdf" if args.pdf else "--mindmap"
    source_path = args.pdf or args.mindmap
    argv = [
        source_flag, str(source_path),
        "--course-name", args.course_name,
        "--kp-prefix", args.kp_prefix,
        "--out", str(out),
    ]
    if args.kp_min is not None:
        argv += ["--kp-min", str(args.kp_min)]
    if args.kp_max is not None:
        argv += ["--kp-max", str(args.kp_max)]
    if args.dry_run:
        argv.append("--dry-run")
    run_tool("extract_knowledge.py", argv, "知识点提取")

    card = out / "review-card.md"
    print()
    print("⏸ 流水线在人工审核红线处停下。接下来：")
    print(f"  1. 教师打开审阅卡 {card}，逐条 批准 / 修改 / 驳回")
    print(f"  2. 签发后执行阶段 2（示例）：")
    print(f"     python tools/new_course.py approve --root courses/<课程目录> \\")
    print(f"         --task-dir {out} --course-id {args.kp_prefix} \\")
    print(f"         --course-name <正式课程名> --src-title <教材名>")
    return 0


# ---------------------------------------------------------------- 阶段 2

def cmd_approve(args: argparse.Namespace) -> int:
    root = args.root
    draft = args.task_dir / "kp-draft.yaml"
    if not draft.exists():
        print(f"找不到审过的草稿：{draft}（教师还没审完？）", file=sys.stderr)
        return 1
    print(f"== 阶段 2/3：教师已签发，合并知识库（{args.task_dir.name} → {root}）")

    run_tool("approve_knowledge.py", [
        "--draft", str(draft),
        "--root", str(root),
        "--course-id", args.course_id,
        "--course-name", args.course_name,
        "--src-title", args.src_title,
    ], "知识库合并")
    run_tool("build_manifest.py", ["--root", str(root)], "材料清单重建")
    run_tool("check_course.py", ["--root", str(root)], "课程校验")

    print()
    print("✅ 知识库已入库并通过校验。阶段 3 的生成计划：")
    print_plan(root)
    print()
    print("调模型生成课件是花钱的动作，流水线在此停下。确认计划后执行（示例）：")
    first = page_plan(root)[0][0] if page_plan(root) else "S01"
    print(f"  python tools/new_course.py generate --root {root} --session {first} --yes")
    return 0


# ---------------------------------------------------------------- 阶段 3

def cmd_generate(args: argparse.Namespace) -> int:
    root = args.root
    plan = page_plan(root, args.session)
    if not plan:
        print(f"大纲里找不到课节 {args.session}", file=sys.stderr)
        return 1
    sid, kp_ids = plan[0]
    if args.kp:
        if args.kp not in kp_ids:
            print(f"{args.kp} 不属于课节 {sid}（该节：{', '.join(kp_ids)}）", file=sys.stderr)
            return 1
        kp_ids = [args.kp]
    if not kp_ids:
        print(f"课节 {sid} 没有知识点", file=sys.stderr)
        return 1

    # 续跑保护：已有页面的知识点自动跳过，不重复生成（--kp 点名除外，视为有意重做）
    if not args.kp:
        done = done_kps(root)
        skipped = [k for k in kp_ids if k in done]
        kp_ids = [k for k in kp_ids if k not in done]
        if skipped:
            print(f"跳过已有页面的知识点：{', '.join(skipped)}")
        if not kp_ids:
            print(f"课节 {sid} 全部知识点都已有页面，无事可做。")
            return 0

    print(f"== 阶段 3/3：生成课件（课节 {sid}，{len(kp_ids)} 页）")
    total = print_plan(root, args.session)
    if not args.yes:
        print()
        print("（未加 --yes，仅展示计划，未调用模型）")
        return 0
    _ = total  # 计划已打印

    done, failed_at = 0, None
    for kp_id in kp_ids:
        task = {
            "task_id": args.task or f"TASK-{_this_year()}-AUTO",
            "base_version": "none",
            "scope": {"sessions": [sid], "knowledge_points": [kp_id]},
            "brief": args.note or "按知识点教学目标生成标准三段式课件页。",
        }
        try:
            brief, front = build_brief(task, repo=root)
        except TaskError as exc:
            print(f"任务单不满足生成条件：{exc}", file=sys.stderr)
            failed_at = kp_id
            break

        brief_path = Path(tempfile.mkdtemp(prefix="new-course-")) / "brief.md"
        brief_path.write_text(brief, encoding="utf-8")
        print(f"\n--- 生成 {front['page_id']}（{kp_id}）")
        rc = generate_page(brief_path, root=root)
        if rc != 0:
            failed_at = kp_id
            break
        run_tool("build_manifest.py", ["--root", str(root)], "材料清单更新")
        done += 1

    print()
    if failed_at:
        print(f"❌ 在 {failed_at} 处失败，流水线已停：已生成 {done}/{len(kp_ids)} 页。"
              f"修复后重跑同一命令即可续跑（页号自动顺延）。", file=sys.stderr)
        return 1
    run_tool("check_course.py", ["--root", str(root)], "课程校验")
    print(f"✅ 课节 {sid} 全部 {done} 页生成完毕，校验通过。可以用浏览器打开 "
          f"{root / 'materials' / sid} 下的 HTML 验收效果。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="开新课总控：提取 → 审核 → 批准 → 生成")
    sub = parser.add_subparsers(dest="stage", required=True)

    p1 = sub.add_parser("prepare", help="阶段 1：教材 → 候选知识点 + 审阅卡")
    source = p1.add_mutually_exclusive_group(required=True)
    source.add_argument("--mindmap", type=Path, help="带页码的思维导图 HTML")
    source.add_argument("--pdf", type=Path, help="PDF 教材（优先使用书签目录）")
    p1.add_argument("--course-name", required=True)
    p1.add_argument("--kp-prefix", required=True, help="知识点 ID 前缀，如 SUC")
    p1.add_argument("--task", default=None, help="任务号（默认按年份自动顺延）")
    p1.add_argument("--kp-min", type=int, default=None)
    p1.add_argument("--kp-max", type=int, default=None)
    p1.add_argument("--dry-run", action="store_true", help="只生成提示词，不调模型")
    p1.set_defaults(func=cmd_prepare)

    p2 = sub.add_parser("approve", help="阶段 2：教师签发后合并入库 + 校验")
    p2.add_argument("--root", type=Path, required=True, help="课程根目录")
    p2.add_argument("--task-dir", type=Path, required=True, help="阶段 1 的候选目录")
    p2.add_argument("--course-id", required=True)
    p2.add_argument("--course-name", required=True)
    p2.add_argument("--src-title", required=True, help="教材名（登记为来源）")
    p2.set_defaults(func=cmd_approve)

    p3 = sub.add_parser("generate", help="阶段 3：逐页生成课件（--yes 才真调模型）")
    p3.add_argument("--root", type=Path, required=True, help="课程根目录")
    p3.add_argument("--session", required=True, help="课节号，如 S01")
    p3.add_argument("--kp", default=None, help="只生成单个知识点（默认整节）")
    p3.add_argument("--task", default=None, help="任务号（默认 TASK-<年>-AUTO）")
    p3.add_argument("--note", default="", help="教师补充要求，写进简报")
    p3.add_argument("--yes", action="store_true", help="确认执行（否则只展示计划与估算）")
    p3.set_defaults(func=cmd_generate)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except PipelineHalt as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
