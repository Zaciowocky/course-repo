#!/usr/bin/env python3
"""generate_assignment：按知识点子集生成作业 / 考卷，质检通过才落盘。

教师圈定知识点（--kps 点名或 --section 整节），工具从知识库取知识点与误区，
构造简报并调模型产出单个 HTML 作业页（题目 + 折叠答案解析，零外部依赖）。

模型配置走环境变量（同 generate_page.py，永不进 git）：
  COURSE_GEN_BASE_URL / COURSE_GEN_API_KEY / COURSE_GEN_MODEL / COURSE_GEN_PROXY

用法：
  python tools/generate_assignment.py --root courses/success-law --section S01 --kind homework
  python tools/generate_assignment.py --kps KP-SUC-001,KP-SUC-003 --kind exam --dry-run

安全线：静态自检或 check_course 不过 → 删除产出、退出码 1。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

import yaml

# 复用课件流水线的模型调用与安全检查（同目录脚本，直接 import）
from generate_page import FORBIDDEN, call_model, extract_html, run_verify

REPO_ROOT = Path(__file__).resolve().parent.parent

KIND = {
    "homework": {"prefix": "HW", "name": "课后作业"},
    "exam": {"prefix": "EX", "name": "测验考卷"},
}

ID_COMMENT_RE = {
    "homework": re.compile(r"<!--\s*hw:\s*(HW-S\d{2}-\d{3})\s+kps:\s*([\w,\-]+)\s*-->"),
    "exam": re.compile(r"<!--\s*ex:\s*(EX-S\d{2}-\d{3})\s+kps:\s*([\w,\-]+)\s*-->"),
}


class AssignmentError(Exception):
    """选题范围不满足生成条件（KP 未登记、缺来源等）。"""


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def pick_kps(root: Path, kps_arg: str | None, section: str | None) -> tuple[list[dict], str]:
    """按 --kps 或 --section 选出知识点条目，返回 (条目列表, 课节号)。"""
    kp_yaml = load_yaml(root / "course/knowledge/knowledge_points.yaml")
    src_yaml = load_yaml(root / "course/knowledge/sources.yaml")
    known = {k["id"]: k for k in kp_yaml.get("knowledge_points", [])}
    src_known = {s["id"] for s in src_yaml.get("sources", [])}

    if kps_arg:
        ids = [x.strip() for x in kps_arg.split(",") if x.strip()]
    elif section:
        syllabus = load_yaml(root / "course/syllabus.yaml")
        session = None
        for s in syllabus.get("sessions", []):
            if s.get("id") == section or s.get("id") == f"S{section.lstrip('S')}":
                session = s
                break
        if not session:
            raise AssignmentError(f"大纲里找不到课节 {section}")
        ids = session.get("knowledge_points", [])
        section = session["id"]
    else:
        raise AssignmentError("必须用 --kps 或 --section 指定知识点范围")
    if not ids:
        raise AssignmentError("知识点范围为空")

    picked = []
    for kp_id in ids:
        if kp_id not in known:
            raise AssignmentError(f"知识点未登记：{kp_id}")
        kp = known[kp_id]
        missing = [s for s in kp.get("sources", []) if s not in src_known]
        if missing:
            raise AssignmentError(f"{kp_id} 引用的来源未登记：{missing}")
        picked.append(kp)

    if not section:
        # 从课节大纲反查这些 KP 属于哪一节；跨节点名需显式 --section
        syllabus = load_yaml(root / "course/syllabus.yaml")
        homes = {
            s["id"] for s in syllabus.get("sessions", [])
            if set(ids) <= set(s.get("knowledge_points", []))
        }
        if len(homes) != 1:
            raise AssignmentError(f"这些知识点不唯一属于某一课节（{sorted(homes) or '无'}），请显式加 --section")
        section = homes.pop()
    return picked, section if section.startswith("S") else f"S{section}"


def next_assignment_id(root: Path, section: str, kind: str) -> str:
    """按课节顺延作业编号：HW-S01-001 / EX-S01-002……"""
    prefix = KIND[kind]["prefix"]
    used = []
    mat = root / "materials" / section
    if mat.exists():
        for f in mat.glob(f"{prefix.lower()}-*.html"):
            m = re.match(rf"{prefix.lower()}-(\d{{3}})\.html", f.name)
            if m:
                used.append(int(m.group(1)))
    n = (max(used) + 1) if used else 1
    return f"{prefix}-{section}-{n:03d}"


def build_brief(root: Path, kps: list[dict], section: str, kind: str,
                assign_id: str, teacher_note: str = "") -> str:
    src_yaml = load_yaml(root / "course/knowledge/sources.yaml")
    src_all = {s["id"]: s for s in src_yaml.get("sources", [])}
    kind_name = KIND[kind]["name"]
    kp_ids = ",".join(k["id"] for k in kps)

    lines = [
        "---",
        f"assign_id: {assign_id}",
        f"kind: {kind}",
        f"kps: {kp_ids}",
        f"file: materials/{section}/{assign_id.split('-')[0].lower()}-{assign_id.rsplit('-', 1)[1]}.html",
        "---",
        "",
        f"# {kind_name}生成简报",
        "",
        f"请为课程课节 {section} 生成一份{kind_name}，只输出一个完整 HTML 文件本身，不要任何解释。",
        "",
    ]
    if teacher_note:
        lines += [f"- 教师补充要求：{teacher_note}", ""]
    if kind == "exam":
        lines += [
            "- 考卷要求：题量 8–12 题，题型混合（单选 / 多选 / 简答），"
            "标注每题分值与建议时长，开头给出总分与考试说明。",
            "",
        ]
    else:
        lines += [
            "- 作业要求：题量 4–6 题，由浅入深，最后一题为综合应用题，"
            "鼓励学生把概念用到自己身边的例子里。",
            "",
        ]

    for kp in kps:
        lines += [
            f"## 覆盖知识点：{kp['title']}（{kp['id']}）",
            "",
            "- 教学目标：",
            *[f"  - {o}" for o in kp.get("objectives", [])],
            "- 易错点（每道相关题的解析必须标注对应误区编码）：",
            *[f"  - {m['code']}：{m['name']}" for m in kp.get("misconceptions", [])],
            "- 可引用来源（禁止使用除此之外的任何来源）：",
            *[f"  - {s}：《{src_all[s]['title']}》" for s in kp.get("sources", []) if s in src_all],
            "",
        ]

    lines += [
        "## 输出要求",
        "",
        f"1. 注释 `<!-- {'hw' if kind == 'homework' else 'ex'}: {assign_id} kps: {kp_ids} -->` 必须放在 `<html>` 标签之后的第一行（不要在 `<!DOCTYPE html>` 之前）。",
        f"2. `<body>` 标签带 `data-assign=\"{assign_id}\"` 属性。",
        f"3. 每个知识点至少被 1 道题覆盖；每题题面旁标注它考查的知识点编号（如 `{kps[0]['id']}`）。",
        "4. 每道题给出答案与解析，默认折叠（<details>），解析中标注对应的误区编码（MIS-...）。",
        "5. 语言口语化、幽默友好；结论性内容标注来源编号。",
        "6. 零外部依赖：禁止外部脚本 / 样式 / 图片 / iframe / fetch 联网。",
        "7. 可以有简单的内联交互（如点击显示答案、自评勾选），但必须纯内联、可重置。",
    ]
    return "\n".join(lines)


def check_assignment(html: str, assign_id: str, kp_ids: list[str], kind: str) -> list[str]:
    """静态自检，返回问题列表（空 = 通过）。"""
    errors = []
    m = ID_COMMENT_RE[kind].search(html)
    if not m:
        errors.append(f"缺少 <!-- {'hw' if kind == 'homework' else 'ex'}: ... kps: ... --> 注释")
    else:
        if m.group(1) != assign_id:
            errors.append(f"编号不符：期望 {assign_id}，实际 {m.group(1)}")
        claimed = set(m.group(2).split(","))
        if claimed != set(kp_ids):
            errors.append(f"注释中的知识点集合与要求不符：{sorted(claimed)} ≠ {sorted(kp_ids)}")
    if f'data-assign="{assign_id}"' not in html:
        errors.append(f"body 缺少 data-assign=\"{assign_id}\"")
    for kp_id in kp_ids:
        if kp_id not in html:
            errors.append(f"页面中没有出现知识点编号 {kp_id}（每个 KP 至少被 1 题覆盖）")
    if "MIS-" not in html:
        errors.append("解析未标注误区编码（MIS-...）")
    if "<details" not in html:
        errors.append("答案解析未折叠（缺少 <details>）")
    for pattern, msg in FORBIDDEN:
        if pattern.search(html):
            errors.append(msg)
    return errors


SYSTEM_PROMPT = (
    "你是作业与考卷生成器。严格按用户给出的生成简报输出：单个完整 HTML 文件，"
    "零外部依赖，题目覆盖指定知识点，答案解析默认折叠并标注误区编码。"
    "只输出 HTML 本身，不要任何解释、不要 Markdown 代码围栏。"
)


def generate(root: Path, kps_arg: str | None, section: str | None, kind: str,
             teacher_note: str = "", dry_run: bool = False, out: Path | None = None,
             caller=call_model, verify: bool = True) -> int:
    try:
        kps, section = pick_kps(root, kps_arg, section)
    except AssignmentError as exc:
        print(f"选题范围不满足生成条件：{exc}", file=sys.stderr)
        return 1

    assign_id = next_assignment_id(root, section, kind)
    brief = build_brief(root, kps, section, kind, assign_id, teacher_note)
    kp_ids = [k["id"] for k in kps]
    kind_name = KIND[kind]["name"]
    print(f"准备生成 {kind_name} {assign_id}（覆盖 {len(kps)} 个知识点：{', '.join(kp_ids)}）")

    raw, info = caller(brief, system=SYSTEM_PROMPT)
    try:
        html = extract_html(raw)
    except ValueError as exc:
        print(f"生成失败：{exc}", file=sys.stderr)
        return 1

    problems = check_assignment(html, assign_id, kp_ids, kind)
    if problems:
        dump = Path(tempfile.mkdtemp(prefix="gen-assign-reject-")) / "raw.html"
        dump.write_text(html, encoding="utf-8")
        print(f"静态自检未通过，产出已丢弃（原件留存 {dump} 供排查）：", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1

    if out is None:
        out = root / "materials" / section / f"{assign_id.split('-')[0].lower()}-{assign_id.rsplit('-', 1)[1]}.html"
    if dry_run:
        out = Path(tempfile.mkdtemp(prefix="gen-assign-")) / out.name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"{kind_name}已写入：{out}")

    if verify and not dry_run:
        problems = run_verify(out, root)
        if problems:
            out.unlink()
            print("仓库级质检未通过，产出已删除：", file=sys.stderr)
            for p in problems:
                print(p, file=sys.stderr)
            return 1
        print("仓库级质检通过（build_manifest + check_course）")

    print("生成记录（贴进 PR 描述即完成留痕）：")
    print(json.dumps({
        "assign_id": assign_id, "kind": kind, "kps": kp_ids,
        "model": info["model"], "usage": info["usage"], "dry_run": dry_run,
    }, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="按知识点子集生成作业 / 考卷，质检通过才落盘")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="课程根目录（默认本仓库）")
    parser.add_argument("--kps", type=str, default=None, help="知识点 ID 列表，逗号分隔")
    parser.add_argument("--section", type=str, default=None, help="课节号（如 S01），覆盖该节全部知识点")
    parser.add_argument("--kind", choices=list(KIND), default="homework", help="homework 作业 / exam 考卷")
    parser.add_argument("--note", type=str, default="", help="教师补充要求（可选，写进简报）")
    parser.add_argument("--out", type=Path, default=None, help="覆盖输出路径")
    parser.add_argument("--dry-run", action="store_true", help="只生成到临时目录自检，不入库不验仓库")
    args = parser.parse_args(argv)
    return generate(args.root, args.kps, args.section, args.kind,
                    teacher_note=args.note, dry_run=args.dry_run, out=args.out)


if __name__ == "__main__":
    raise SystemExit(main())
