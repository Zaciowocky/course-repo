#!/usr/bin/env python3
"""从运行中的课程中枢生成班级周报（真实数据，不灌模拟数据）。

与 weekly_report_demo.py 的区别：那个用临时库造 8 名模拟学生，只用于样例；
这个连真实中枢，读 get_class_view / list_issues，输出教师可直接审阅的周报。

用法：
  python tools/weekly_report.py --hub http://127.0.0.1:8000
  python tools/weekly_report.py --hub ... --out docs/weekly-report-2026-12-11.md
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hub_client import Hub, HubError  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
STATE_LABEL = {"unseen": "未见", "gap": "未掌握", "partial": "部分掌握", "transfer": "已迁移"}
MARK_LABEL = {"unmastered_high": "未掌握偏多", "hint_dependent": "依赖提示",
              "misconception_common": "共性误区"}


def load_course_meta(root: Path) -> tuple[dict, dict, dict, dict]:
    kps = yaml.safe_load((root / "course/knowledge/knowledge_points.yaml").read_text("utf8"))["knowledge_points"]
    syllabus = yaml.safe_load((root / "course/syllabus.yaml").read_text("utf8")) or {}
    manifest = yaml.safe_load((root / "materials/manifest.yaml").read_text("utf8")) or {}
    pages = manifest.get("pages") or []
    page_kps: dict[str, list[str]] = {}
    for page in pages:
        ids = page.get("kps") or ([page["kp"]] if page.get("kp") else [])
        for kp_id in ids:
            page_kps.setdefault(kp_id, []).append(page["id"])
    for kp in kps:
        if not kp.get("pages"):
            kp["pages"] = page_kps.get(kp["id"], [])
    return ({k["id"]: k for k in kps},
            {p["id"]: p["file"] for p in pages},
            {p["id"]: p.get("kp", "") for p in pages},
            syllabus.get("course") or {})


def suggest(row: dict) -> list[str]:
    actions = []
    markers = set(row.get("markers") or [])
    if "unmastered_high" in markers:
        actions.append("未掌握比例过半 → 下周安排 10 分钟重讲，并在页面前置衔接性复习卡")
    if "hint_dependent" in markers:
        actions.append("提示依赖明显 → 补一个循序渐进的去提示练习（variant_practice 类 overlay）")
    if "misconception_common" in markers and row.get("misconceptions"):
        top = row["misconceptions"][0]
        actions.append(f"误区 {top['code']} 覆盖 {top['share']:.0%} 学生 → 在对应页面加针对性辨析互动")
    return actions


def render(view: dict, issues: dict, meta: tuple, period: str, hub_url: str,
           students_total: int | None = None) -> str:
    kp_meta, page_file, page_kp, course = meta
    lines = [
        f"# 班级周报（{period}）", "",
        "> 由 `tools/weekly_report.py` 从课程中枢真实数据生成：",
        f"> 数据源 `{hub_url}`，统计口径 `get_class_view`，求助来自 `list_issues`。",
        "> 周报只写建议，不改课程文件；改课要走教师审阅 + PR。", "",
        f"- 课程：{course.get('title', '')}（{course.get('id', '')} v{course.get('version', '?')}）",
        f"- 学生数：{students_total if students_total is not None else '—'}（小样本抑制阈值 {view['min_sample']} 人）",
        "",
        "## 一、知识点掌握概览", "",
        "| 知识点 | 名称 | 人数 | 未见/未掌握/部分/迁移 | 未掌握率 | 独立正确率 | 提示后正确率 | 标记 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    weak, suppressed = [], []
    for row in view["kp_stats"]:
        title = kp_meta.get(row["kp_id"], {}).get("title", "")
        if row.get("suppressed"):
            suppressed.append(row)
            lines.append(f"| {row['kp_id']} | {title} | {row['students']} | （样本不足，已抑制） | — | — | — | — |")
            continue
        d = row["distribution"]
        dist = "/".join(str(d.get(s, 0)) for s in ("unseen", "gap", "partial", "transfer"))
        alone = f"{row['correct_alone_rate']:.0%}" if row["correct_alone_rate"] is not None else "—"
        hint = f"{row['correct_with_hint_rate']:.0%}" if row["correct_with_hint_rate"] is not None else "—"
        marks = "、".join(MARK_LABEL.get(m, m) for m in row["markers"]) or "—"
        lines.append(f"| {row['kp_id']} | {title} | {row['students']} | {dist} "
                     f"| {row['unmastered_ratio']:.0%} | {alone} | {hint} | {marks} |")
        if row["markers"]:
            weak.append(row)

    lines += ["", "## 二、重点薄弱知识点与修改建议", ""]
    if not weak:
        lines.append("本周没有触发标记的知识点。")
    for row in weak:
        title = kp_meta.get(row["kp_id"], {}).get("title", "")
        pages = kp_meta.get(row["kp_id"], {}).get("pages") or []
        files = [f"`{page_file.get(p, '?')}`（{p}）" for p in pages]
        lines += [f"### {row['kp_id']} {title}", "",
                  f"- 触发标记：{'、'.join(MARK_LABEL.get(m, m) for m in row['markers'])}",
                  f"- 涉及页面：{'、'.join(files) if files else '（未标注）'}"]
        if row.get("misconceptions"):
            lines.append("- 高频误区：" + "；".join(
                f"{m['code']}（{m['students']} 人）" for m in row["misconceptions"]))
        lines += [f"- 建议：{a}" for a in suggest(row)]
        lines.append("")

    items = issues.get("issues") or []
    lines += ["## 三、学生求助", ""]
    if not items:
        lines.append("本周没有学生求助。")
    for issue in items:
        state = "已解决" if issue.get("status") == "resolved" else "待处理"
        lines.append(f"- [{state}] {issue.get('student_id', '')} · {issue.get('kp_id', '')}："
                     f"{issue.get('question', '')}")
        if issue.get("reply"):
            lines.append(f"  - 教师回复：{issue['reply']}")
    lines.append("")

    lines += ["## 四、内容缺口（课件里找不到答案的提问）", ""]
    if view["content_gaps"]:
        for gap in view["content_gaps"]:
            page = gap.get("page_id", "")
            lines.append(f"- {page}（`{page_file.get(page, '?')}`，{page_kp.get(page, '')}）："
                         f"{gap['students']} 名学生、共 {gap['mentions']} 次提问 → "
                         "建议在该页补充讲解或挂 extend_reading 类 overlay")
    else:
        lines.append("本周没有达到阈值的内容缺口。")
    lines.append("")

    lines += ["## 五、数据不足（小样本抑制）", ""]
    lines += [f"- {row['kp_id']}：仅 {row['students']} 人提交（<{view['min_sample']} 人），本周不展示分布"
              for row in suppressed] or ["无。"]
    lines += ["", "## 六、下一步", "",
              "1. 教师审阅周报，勾选要采纳的修改建议；",
              "2. 对采纳项建任务分支改课件，跑检查后开 PR（教师合并）；",
              "3. 合并后发布新版本，学生工作台收到更新提示；",
              "4. 未采纳项下周继续跟踪。", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="从运行中的课程中枢生成真实班级周报")
    parser.add_argument("--hub", default=os.environ.get("COURSE_MCP_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--course-id", default=os.environ.get("COURSE_MCP_COURSE_ID", "RAG"))
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="课程包目录（读知识点/页面映射）")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--period", default=None, help="周报周期文字，默认取今天所在周")
    args = parser.parse_args(argv)
    try:
        hub = Hub(args.hub)
        view = hub.class_view(args.course_id)
        issues = hub.issues("pending")
        issues["issues"] += hub.issues("resolved").get("issues") or []
        students_total = hub.roster().get("total")
    except HubError as exc:
        print(f"❌ 读不到中枢：{exc}", file=sys.stderr)
        return 1
    out = args.out or (REPO_ROOT / "docs" / f"weekly-report-{date.today().isoformat()}.md")
    period = args.period or f"{date.today().isoformat()} 当周"
    md = render(view, issues, load_course_meta(args.root), period, hub.base_url,
                students_total=students_total)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"已生成周报：{out}")
    print(f"知识点 {len(view['kp_stats'])} 个，求助 {len(issues['issues'])} 条，"
          f"内容缺口 {len(view['content_gaps'])} 项")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
