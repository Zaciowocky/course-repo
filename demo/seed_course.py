#!/usr/bin/env python3
"""给任意课程的中枢灌一份可演示的班级数据（学生端模拟用）。

用法（中枢已按目标课程启动）：
  python demo/seed_course.py --hub http://127.0.0.1:8010 \
    --course courses/success-law-full --course-id SUC --session S02

只写中枢的演示数据，不改课件文件。
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def call(base: str, method: str, path: str, token: str | None = None, body: dict | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(base.rstrip("/") + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{path} -> {exc.code}: {exc.read().decode('utf-8', 'replace')}")


def student_report(course_id: str, version: str, session: str, kp: dict, state: str,
                   pages_total: int, pages_done: int) -> dict:
    correct = {"gap": 0, "partial": 2, "transfer": 4}[state]
    hint = 2 if state == "gap" else 1
    stat = {
        "kp_id": kp["id"], "state": state,
        "mastery_band": {"gap": "low", "partial": "mid", "transfer": "high"}[state],
        "attempts": 4, "correct_alone": correct, "correct_with_hint": hint,
        "wrong": max(0, 4 - correct - hint), "hint_level_max": 2, "duration_s": 540,
    }
    if state == "transfer":
        stat.update({"transfer_attempts": 1, "transfer_correct": 1,
                     "correct_with_hint": 0, "wrong": 0})
    mis = (kp.get("misconceptions") or [{}])[0].get("code")
    if mis and state != "transfer":
        stat["misconceptions"] = [{"code": mis, "count": 2}]
    return {
        "schema_version": "report.v0.2", "report_id": str(uuid.uuid4()),
        "course_id": course_id, "course_version": version, "session_id": session,
        "tier": "standard",
        "period": {"from": time.strftime("%Y-%m-%d"), "to": time.strftime("%Y-%m-%d")},
        "progress": {"pages_total": pages_total, "pages_done": pages_done,
                     "study_seconds": 1800},
        "kp_stats": [stat],
        "content_gaps": [],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", default="http://127.0.0.1:8010")
    ap.add_argument("--course", default=str(ROOT / "courses" / "success-law-full"))
    ap.add_argument("--course-id", default="SUC")
    ap.add_argument("--session", default="S02")
    ap.add_argument("--students", type=int, default=6)
    ap.add_argument("--teacher", default="teacher")
    ap.add_argument("--teacher-password", default="Teacher@12345")
    ap.add_argument("--password", default="Student@2026")
    args = ap.parse_args()

    course = Path(args.course).resolve()
    kps_all = yaml.safe_load((course / "course/knowledge/knowledge_points.yaml").read_text("utf-8"))["knowledge_points"]
    syllabus = yaml.safe_load((course / "course/syllabus.yaml").read_text("utf-8"))
    version = "v" + str((syllabus.get("course") or {}).get("version", "0.1.0"))
    session = next(s for s in syllabus["sessions"] if s["id"] == args.session)
    kp_ids = session.get("knowledge_points") or []
    kp_map = {k["id"]: k for k in kps_all}
    kps = [kp_map[k] for k in kp_ids if k in kp_map]
    if not kps:
        print(f"{args.session} 没有知识点")
        return 1
    manifest = yaml.safe_load((course / "materials/manifest.yaml").read_text("utf-8")) or {}
    pages = [p for p in manifest.get("pages") or [] if p["id"].startswith(f"PG-{args.session}-")]

    teacher = call(args.hub, "POST", "/auth/login",
                   body={"username": args.teacher, "password": args.teacher_password})["token"]
    roster = [{"student_id": f"2026{n:03d}", "name": f"模拟学生{n}",
               "class_name": f"{args.course_id} 演示班"} for n in range(1, args.students + 1)]
    created = {c["student_id"]: c for c in
               call(args.hub, "POST", "/admin/roster", teacher, {"students": roster})["created"]}

    states = ["gap", "gap", "gap", "partial", "transfer", "partial"]
    for n, sid in enumerate(created, start=1):
        row = created[sid]
        tok = call(args.hub, "POST", "/auth/login",
                   body={"username": sid, "password": row["initial_password"]})["token"]
        call(args.hub, "POST", "/auth/password", tok,
             {"old_password": row["initial_password"], "new_password": args.password})
        # 前 5 人集中在第一个知识点，让班级视图能过小样本阈值
        kp = kps[0] if n <= max(5, len(kps)) else kps[-1]
        state = states[(n - 1) % len(states)]
        report = student_report(args.course_id, version, args.session, kp, state,
                                max(1, len(pages)), min(len(pages), 2))
        out = call(args.hub, "POST", "/tools/report_progress", tok, report)
        if not out.get("accepted"):
            print(f"{sid} 上报被拒：{out.get('errors')}")
        if n <= 3:
            issue = {"course_id": args.course_id, "kp_id": kp["id"],
                     "question": f"{kp.get('title', kp['id'])} 这里没太看懂，能再解释一下吗？",
                     "context": {"page_id": pages[0]["id"] if pages else ""}}
            call(args.hub, "POST", "/tools/report_issue", tok, issue)

    view = call(args.hub, "GET", f"/tools/get_class_view?course_id={args.course_id}", teacher)
    weak = [r for r in view.get("kp_stats", []) if not r.get("suppressed") and r.get("markers")]
    print(f"已导入 {len(created)} 名学生；课程 {args.course_id} {version}；{args.session}")
    print(f"班级视图：{len(view.get('kp_stats', []))} 个知识点，{len(weak)} 个有标记")
    for r in weak:
        print(f"  {r['kp_id']} 未掌握 {r.get('unmastered_ratio')} 标记 {r.get('markers')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
