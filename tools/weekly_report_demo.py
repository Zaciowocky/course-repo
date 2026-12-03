#!/usr/bin/env python3
"""班级周报样例生成器（第 15 周交付物）。

流程：临时库启动 course-mcp 服务 → 导入 8 名模拟学生 → 提交构造的 report.v0.2 报文
→ 以教师身份调 get_class_view → 把班级视图渲染成周报 Markdown（映射到课件页面）。

产出：docs/weekly-report-sample.md（默认，可用 --out 改）。
只写文档，不改课程文件；模拟数据全部在临时数据库里，不落盘到仓库。
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys
import tempfile
from collections import defaultdict

import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SERVICE_ROOT = REPO_ROOT / "services" / "course-mcp"

# 必须在 import app 之前设好：app 在导入时建库并 bootstrap 教师账号
os.environ["COURSE_MCP_DB"] = str(
    pathlib.Path(tempfile.mkdtemp(prefix="weekly-report-demo-")) / "demo.db"
)
os.environ.setdefault("COURSE_MCP_ADMIN_USER", "teacher")
os.environ.setdefault("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345")

sys.path.insert(0, str(SERVICE_ROOT))

import app as svc  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TEACHER_PASSWORD = os.environ["COURSE_MCP_ADMIN_PASSWORD"]
STUDENT_PASSWORD = "Student@12345"
STUDENT_COUNT = 8
COURSE_ID = "RAG"
COURSE_VERSION = "v0.1.0"

# 每个知识点的"剧情设定"：(state, attempts, correct_alone, correct_with_hint, wrong, 误区code)
# KP-RAG-003 是本周主角：6/8 未掌握、提示依赖明显、同一误区过半 —— 三个标记全触发
SCRIPT = {
    "KP-RAG-001": [("transfer", 3, 3, 0, 0, None)] * 5
    + [("partial", 3, 2, 1, 0, None)] * 2
    + [("gap", 3, 1, 1, 1, "MIS-RAG-001-01")],
    "KP-RAG-002": [("partial", 3, 2, 1, 0, None)] * 4
    + [("transfer", 3, 3, 0, 0, None)] * 2
    + [("gap", 3, 0, 1, 2, "MIS-RAG-002-01")] * 2,
    "KP-RAG-003": [("gap", 4, 0, 3, 1, "MIS-RAG-003-01")] * 5
    + [("gap", 4, 1, 2, 1, None)]
    + [("partial", 4, 1, 2, 1, "MIS-RAG-003-01")]
    + [("transfer", 4, 3, 1, 0, None)],
    "KP-RAG-004": [("partial", 3, 2, 1, 0, None)] * 5 + [("transfer", 3, 3, 0, 0, None)] * 3,
    "KP-RAG-005": [("partial", 3, 1, 2, 0, None)] * 4 + [("transfer", 3, 3, 0, 0, None)] * 4,
    "KP-RAG-006": [("gap", 3, 1, 1, 1, "MIS-RAG-006-01")] * 3
    + [("partial", 3, 2, 1, 0, None)] * 3
    + [("transfer", 3, 3, 0, 0, None)] * 2,
    "KP-RAG-007": [("partial", 3, 2, 1, 0, None)] * 6 + [("transfer", 3, 3, 0, 0, None)] * 2,
    # KP-RAG-008 只有 3 人提交（小于 min_sample=5），用来演示小样本抑制
    "KP-RAG-008": [("partial", 3, 2, 1, 0, None)] * 3,
}

# 内容缺口：3 名学生都在 PG-S02-002（KP-RAG-006 页面）提了课件里找不到答案的问题（达到阈值 3）
CONTENT_GAP = {"page_id": "PG-S02-002", "kp_id": "KP-RAG-006", "count": 2}

STATE_LABEL = {"unseen": "未见", "gap": "未掌握", "partial": "部分掌握", "transfer": "已迁移"}


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def make_report(idx: int, kp_id: str, spec: tuple) -> dict:
    state, attempts, alone, with_hint, wrong, mis_code = spec
    kp_stat = {
        "kp_id": kp_id,
        "state": state,
        "mastery_band": {"gap": "low", "unseen": "low"}.get(state, "mid"),
        "attempts": attempts,
        "correct_alone": alone,
        "correct_with_hint": with_hint,
        "wrong": wrong,
        "hint_level_max": 2 if with_hint else 0,
        "misconceptions": [{"code": mis_code, "count": 2}] if mis_code else [],
        "duration_s": 600,
    }
    report = {
        "schema_version": "report.v0.2",
        "report_id": f"01936b2e-6c4a-7d3e-9f10-{idx:04x}{abs(hash((idx, kp_id))) % 10**8:08x}",
        "course_id": COURSE_ID,
        "course_version": COURSE_VERSION,
        "session_id": "S01" if kp_id <= "KP-RAG-004" else "S02",
        "tier": "standard",
        "period": {"from": "2026-11-27", "to": "2026-12-03"},
        "progress": {"pages_total": 8, "pages_done": 8},
        "kp_stats": [kp_stat],
    }
    # 前 3 名学生在 PG-S02-004 报内容缺口
    if idx <= 3 and kp_id == "KP-RAG-006":
        report["content_gaps"] = [dict(CONTENT_GAP)]
    return report


def seed() -> TestClient:
    client = TestClient(svc.app)
    login = client.post("/auth/login", json={"username": "teacher", "password": TEACHER_PASSWORD})
    assert login.status_code == 200, login.text
    teacher = login.json()["token"]

    rows = [
        {"student_id": f"202610{i:02d}", "name": f"同学{i:02d}", "class_name": "01班"}
        for i in range(1, STUDENT_COUNT + 1)
    ]
    r = client.post("/admin/roster", json={"students": rows}, headers=auth(teacher))
    assert r.status_code == 200, r.text

    for i, acc in enumerate(r.json()["created"], start=1):
        login = client.post(
            "/auth/login", json={"username": acc["username"], "password": acc["initial_password"]}
        )
        assert login.status_code == 200, login.text
        token = login.json()["token"]
        change = client.post(
            "/auth/password",
            json={"old_password": acc["initial_password"], "new_password": STUDENT_PASSWORD},
            headers=auth(token),
        )
        assert change.status_code == 200, change.text
        login = client.post(
            "/auth/login", json={"username": acc["username"], "password": STUDENT_PASSWORD}
        )
        token = login.json()["token"]
        for kp_id, specs in SCRIPT.items():
            if i > len(specs):
                continue  # 该生此知识点本周未学 / 未提交
            resp = client.post(
                "/tools/report_progress", json=make_report(i, kp_id, specs[i - 1]), headers=auth(token)
            )
            assert resp.status_code == 200 and resp.json()["accepted"] == 1, resp.text
    return client


def teacher_view(client: TestClient) -> dict:
    login = client.post("/auth/login", json={"username": "teacher", "password": TEACHER_PASSWORD})
    token = login.json()["token"]
    view = client.get("/tools/get_class_view", headers=auth(token))
    assert view.status_code == 200, view.text
    return view.json()


def load_course_meta() -> tuple[dict, dict, dict]:
    kps = yaml.safe_load(
        (REPO_ROOT / "course" / "knowledge" / "knowledge_points.yaml").read_text(encoding="utf-8")
    )["knowledge_points"]
    manifest = yaml.safe_load((REPO_ROOT / "materials" / "manifest.yaml").read_text(encoding="utf-8"))
    kp_meta = {k["id"]: k for k in kps}
    page_file = {p["id"]: p["file"] for p in manifest["pages"]}
    page_kp = {p["id"]: p.get("kp", "") for p in manifest["pages"]}
    return kp_meta, page_file, page_kp


def suggest_actions(row: dict) -> list[str]:
    actions = []
    markers = set(row.get("markers", []))
    if "unmastered_high" in markers:
        actions.append("未掌握比例过半 → 建议下周安排 10 分钟重讲，并在页面前置一个衔接性复习卡")
    if "hint_dependent" in markers:
        actions.append("提示依赖明显 → 建议补一个循序渐进的去提示练习（variant_practice 类 overlay）")
    if "misconception_common" in markers:
        top = row["misconceptions"][0]
        actions.append(
            f"误区 {top['code']} 覆盖 {top['share']:.0%} 学生 → 建议在对应页面加针对性辨析互动"
        )
    return actions


def render(view: dict, kp_meta: dict, page_file: dict, page_kp: dict) -> str:
    lines = [
        "# 班级周报样例（2026-11-27 ~ 2026-12-03）",
        "",
        "> 本文件由 `tools/weekly_report_demo.py` 生成：模拟数据灌入 course-mcp（临时库）后，",
        "> 以教师身份调用 `get_class_view` 聚合，再映射到课件页面。数据为演示用模拟数据。",
        "",
        f"- 课程：{view['course_id']}（{COURSE_VERSION}）",
        f"- 学生数：{STUDENT_COUNT}（小样本抑制阈值 {view['min_sample']} 人）",
        "",
        "## 一、知识点掌握概览",
        "",
        "| 知识点 | 名称 | 人数 | 未见/未掌握/部分/迁移 | 未掌握率 | 独立正确率 | 提示后正确率 | 标记 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    weak, suppressed = [], []
    for row in view["kp_stats"]:
        meta = kp_meta.get(row["kp_id"], {})
        title = meta.get("title", "")
        if row.get("suppressed"):
            suppressed.append(row)
            lines.append(f"| {row['kp_id']} | {title} | {row['students']} | （样本不足，已抑制） | — | — | — | — |")
            continue
        d = row["distribution"]
        dist = "/".join(str(d.get(s, 0)) for s in ("unseen", "gap", "partial", "transfer"))
        alone = f"{row['correct_alone_rate']:.0%}" if row["correct_alone_rate"] is not None else "—"
        hint = f"{row['correct_with_hint_rate']:.0%}" if row["correct_with_hint_rate"] is not None else "—"
        markers = ", ".join(row["markers"]) or "—"
        lines.append(
            f"| {row['kp_id']} | {title} | {row['students']} | {dist} "
            f"| {row['unmastered_ratio']:.0%} | {alone} | {hint} | {markers} |"
        )
        if row["markers"]:
            weak.append(row)

    lines += ["", "## 二、重点薄弱知识点与修改建议", ""]
    if not weak:
        lines.append("本周无触发标记的知识点。")
    for row in weak:
        meta = kp_meta.get(row["kp_id"], {})
        pages = meta.get("pages", [])
        files = [f"`{page_file.get(p, '?')}`（{p}）" for p in pages]
        lines.append(f"### {row['kp_id']} {meta.get('title', '')}")
        lines.append("")
        lines.append(f"- 触发标记：{', '.join(row['markers'])}")
        lines.append(f"- 涉及页面：{'、'.join(files) if files else '（未标注）'}")
        if row.get("misconceptions"):
            mis = "；".join(f"{m['code']}（{m['students']} 人）" for m in row["misconceptions"])
            lines.append(f"- 高频误区：{mis}")
        for action in suggest_actions(row):
            lines.append(f"- 建议：{action}")
        lines.append("")

    lines += ["## 三、内容缺口（课件里找不到答案的提问）", ""]
    if view["content_gaps"]:
        for gap in view["content_gaps"]:
            page = gap["page_id"]
            kp = page_kp.get(page, "")
            lines.append(
                f"- {page}（`{page_file.get(page, '?')}`，{kp}）："
                f"{gap['students']} 名学生、共 {gap['mentions']} 次提问 → "
                "建议在该页补充对应讲解或挂 extend_reading 类 overlay"
            )
    else:
        lines.append("本周无达到阈值的内容缺口。")

    lines += ["", "## 四、数据不足（小样本抑制）", ""]
    if suppressed:
        for row in suppressed:
            lines.append(
                f"- {row['kp_id']}：仅 {row['students']} 人提交（<{view['min_sample']} 人），"
                "本周不展示分布，避免从过小样本下结论"
            )
    else:
        lines.append("无。")

    lines += [
        "",
        "## 五、下一步",
        "",
        "1. 教师审阅本周报，确认要采纳的修改建议；",
        "2. 对采纳项走课件修改 PR 流程（改页面 + CHANGELOG + 迁移清单），样例见分支 `demo/weekly-fix-pg-s01-003`；",
        "3. 未采纳项在下周周报中继续跟踪。",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="生成班级周报样例（模拟数据，不写课程文件）")
    parser.add_argument("--out", type=pathlib.Path, default=REPO_ROOT / "docs" / "weekly-report-sample.md")
    args = parser.parse_args()

    client = seed()
    view = teacher_view(client)
    kp_meta, page_file, page_kp = load_course_meta()
    md = render(view, kp_meta, page_file, page_kp)
    args.out.write_text(md, encoding="utf-8")
    try:
        shown = args.out.relative_to(REPO_ROOT)
    except ValueError:
        shown = args.out
    print(f"已生成：{shown}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
