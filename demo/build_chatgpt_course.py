#!/usr/bin/env python3
"""把完整 HTML 课件接成一个纯阅读课程包。

原始 HTML 不重写；每页是一个阅读包装页，iframe 指向完整课件里的第 N 页
（课件已支持 #pN）。知识点/页面映射来自教学智能体产出的 YAML。

.. deprecated::
   这是为《从大模型到 ChatGPT》一次写成的一次性脚本，仅留作历史复现。
   通用入口已移到 ``tools/deck_import.py``（prepare/extract/review/build/publish）。

用法：
  python demo/build_chatgpt_course.py \
    --mapping ../teacher-output/chatgpt-llm-mapping.yaml \
    --deck "03_从大模型到ChatGPT.html" \
    --outline ../teacher-output/chatgpt-llm-outline.txt \
    --out courses/llm-chatgpt
"""
from __future__ import annotations

import argparse
import html
import pathlib
import re
import shutil
import subprocess
import sys

import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
DIFFICULTY = {"综合": "挑战"}  # 兼容智能体偶尔写出的旧词


def clean_kp(kp: dict) -> dict:
    """只保留 knowledge.schema 允许的字段，并补齐本演示需要的来源。"""
    allowed = ("id", "title", "session", "prerequisites", "difficulty", "objectives",
               "assessment", "core", "sources", "misconceptions")
    out = {k: kp[k] for k in allowed if k in kp and k != "source_pages"}
    out["session"] = out.get("session", "S01")
    out["prerequisites"] = out.get("prerequisites") or []
    out["difficulty"] = DIFFICULTY.get(out.get("difficulty", "入门"), out.get("difficulty", "入门"))
    out["sources"] = out.get("sources") or ["SRC-001"]
    out["core"] = bool(out.get("core", True))
    out["misconceptions"] = out.get("misconceptions") or []
    out["sources"] = [s for s in out["sources"] if s == "SRC-001"] or ["SRC-001"]
    return out


def outline_titles(path: pathlib.Path | None) -> dict[int, str]:
    titles: dict[int, str] = {}
    if not path or not path.exists():
        return titles
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^===== 第 (\d+) 页 \| 分区：.*? \| 标题：(.*?) =====$", line)
        if m:
            titles[int(m.group(1))] = m.group(2).strip()
    return titles


WRAPPER = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} · 从大模型到 ChatGPT</title>
<style>
html, body {{ margin: 0; padding: 0; background: #AFBAC9; }}
body {{ min-height: 100vh; overflow-y: auto; padding-bottom: 76px; }}
.reading-stage {{ display: block; width: 100vw; height: 100vh; min-height: 720px; }}
.reading-stage iframe {{ display: block; width: 100%; height: 100%; border: 0; }}
</style>
</head>
<body data-kp="{kp}">
<!-- pg: {page_id} kp: {kp} -->
<section class="reading-stage" data-node-id="{node_id}" data-kp="{kp}">
<iframe src="../chatgpt/deck.html#p{n}" title="第 {n} 页：{title}"></iframe>
</section>
</body>
</html>
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="完整 HTML 课件 → 纯阅读课程包")
    ap.add_argument("--mapping", required=True, type=pathlib.Path, help="教学智能体产出的知识点/页面映射 YAML")
    ap.add_argument("--deck", required=True, type=pathlib.Path, help="完整 HTML 课件")
    ap.add_argument("--outline", type=pathlib.Path, help="机械提取的页面大纲（用于页面标题）")
    ap.add_argument("--out", required=True, type=pathlib.Path, help="课程目录（如 courses/llm-chatgpt）")
    args = ap.parse_args(argv)

    data = yaml.safe_load(args.mapping.read_text(encoding="utf-8"))
    course = data.get("course") or {}
    kps = [clean_kp(k) for k in data.get("knowledge_points") or []]
    page_map = {int(k): v for k, v in (data.get("page_map") or {}).items()}
    kp_ids = {k["id"] for k in kps}
    if not kps:
        raise SystemExit("mapping 里没有 knowledge_points")
    missing = [n for n in range(1, 133) if n not in page_map]
    unknown = sorted({kp for kp in page_map.values() if kp not in kp_ids})
    if missing or unknown:
        raise SystemExit(f"页面映射不完整：缺 {missing[:10]}…；未知 KP {unknown}")

    out = args.out.resolve()
    if out.exists():
        shutil.rmtree(out)
    knowledge = out / "course" / "knowledge"
    pages_dir = out / "materials" / "S01"
    chatgpt = out / "materials" / "chatgpt"
    knowledge.mkdir(parents=True)
    pages_dir.mkdir(parents=True)
    chatgpt.mkdir(parents=True)

    shutil.copy2(args.deck, chatgpt / "deck.html")
    titles = outline_titles(args.outline)

    (knowledge / "knowledge_points.yaml").write_text(
        yaml.safe_dump({"version": "0.1.0", "knowledge_points": kps}, allow_unicode=True, sort_keys=False),
        encoding="utf-8")
    (knowledge / "sources.yaml").write_text(
        yaml.safe_dump({"version": "0.1.0", "sources": [{
            "id": "SRC-001", "title": "从大模型到 ChatGPT 课件", "kind": "course",
            "tier": "指定", "publisher": "课程组", "url": "local", "fetched": "2026-12-16",
            "applies_to": [k["id"] for k in kps], "usage": "演示用的完整 HTML 课件"
        }]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (out / "course" / "syllabus.yaml").write_text(
        yaml.safe_dump({
            "version": "0.1.0",
            "course": {"id": course.get("id", "LLM"), "title": course.get("title", "从大模型到 ChatGPT"),
                       "version": "0.1.0", "mode": "reading", "semester": "2026-autumn"},
            "sessions": [{"id": "S01", "title": "完整课件（132 页）",
                          "knowledge_points": [k["id"] for k in kps]}],
        }, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (out / "materials" / "manifest.yaml").write_text("version: 0.1.0\npages: []\n", encoding="utf-8")

    for n in range(1, 133):
        kp = page_map[n]
        page_id = f"PG-S01-{n:03d}"
        node_id = f"NODE-S01-{n:03d}"
        title = html.escape(titles.get(n) or f"第 {n} 页", quote=True)
        (pages_dir / f"pg-{n:03d}.html").write_text(WRAPPER.format(
            title=title, page_id=page_id, kp=kp, node_id=node_id, n=n), encoding="utf-8")

    for script in ("tools/build_manifest.py", "tools/check_course.py", "tools/check_pages.py"):
        proc = subprocess.run([sys.executable, str(REPO / script), "--root", str(out)],
                              cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            print(proc.stdout)
            print(proc.stderr, file=sys.stderr)
            return 1
        print(f"{script}: ok")
    print(f"课程已生成：{out}（{len(kps)} 个知识点，132 个阅读页）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
