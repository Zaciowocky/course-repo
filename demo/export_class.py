#!/usr/bin/env python3
"""从运行中的中枢导出班级视图与求助，交给教师。

用法：
  python demo/export_class.py --hub http://127.0.0.1:8010 \
    --course-id SUC --out tmp/suc-export
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.request
from pathlib import Path


def call(base: str, path: str, token: str | None = None, body: dict | None = None):
    data = json.dumps(body).encode() if body else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(base.rstrip("/") + path, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", default="http://127.0.0.1:8010")
    ap.add_argument("--course-id", default="SUC")
    ap.add_argument("--teacher", default="teacher")
    ap.add_argument("--password", default=os.environ.get("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345"))
    ap.add_argument("--out", default="tmp/suc-export")
    args = ap.parse_args()

    token = call(args.hub, "/auth/login",
                 body={"username": args.teacher, "password": args.password})["token"]
    view = call(args.hub, f"/tools/get_class_view?course_id={args.course_id}", token)
    pending = call(args.hub, f"/tools/list_issues?course_id={args.course_id}&status=pending", token)
    resolved = call(args.hub, f"/tools/list_issues?course_id={args.course_id}&status=resolved", token)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "class-view.json").write_text(json.dumps(view, ensure_ascii=False, indent=2), "utf-8")
    (out / "issues.json").write_text(
        json.dumps({"pending": pending.get("issues", []),
                    "resolved": resolved.get("issues", [])}, ensure_ascii=False, indent=2), "utf-8")

    weak = [r for r in view.get("kp_stats", []) if not r.get("suppressed") and r.get("markers")]
    lines = [f"课程 {args.course_id}",
             f"知识点 {len(view.get('kp_stats', []))} 个；有标记 {len(weak)} 个",
             f"待处理求助 {len(pending.get('issues', []))} 条；已解决 {len(resolved.get('issues', []))} 条", ""]
    for r in weak:
        lines.append(f"- {r['kp_id']} 未掌握 {r.get('unmastered_ratio')} 标记 {r.get('markers')}")
    (out / "summary.txt").write_text("\n".join(lines), "utf-8")
    print("\n".join(lines))
    print(f"已导出：{out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
