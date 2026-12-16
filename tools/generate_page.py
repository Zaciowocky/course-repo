#!/usr/bin/env python3
"""generate_page：调用模型 API 按生成简报产出课件页面，质检通过才落盘。

模型配置全部走环境变量（永不进 git）：
  COURSE_GEN_BASE_URL   OpenAI 兼容地址，如 https://api.deepseek.com 或中转站
  COURSE_GEN_API_KEY    API Key（必填）
  COURSE_GEN_MODEL      模型名，如 deepseek-chat / gpt-6-astra
  COURSE_GEN_TIMEOUT    单次调用读超时秒数，默认 300；长教材可调到 900
  COURSE_GEN_PROXY      可选，如 http://127.0.0.1:7897

用法：
  python tools/generate_page.py --brief brief.md              # 生成并质检落盘
  python tools/generate_page.py --brief brief.md --dry-run    # 只生成到临时文件并自检，不入库

安全线：key 只从环境变量读；静态自检或 check_course 不过 → 删除产出、退出码 1。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

FRONT_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)
PG_COMMENT_RE = re.compile(
    r"<!--\s*pg:\s*(PG-S\d{2}-\d{3})\s+kp:\s*(KP-[\w-]+)(.*?)-->", re.S)
KPS_DECL = re.compile(
    r"kps:\s*((?:KP-[A-Z]{3,4}-\d{3})(?:\s*,\s*KP-[A-Z]{3,4}-\d{3})*)", re.I)
SECTION_RE = re.compile(r"<section\b([^>]*)>(.*?)</section>", re.S | re.I)
KP_ATTR = re.compile(r'data-kp="(KP-[A-Z]{3,4}-\d{3})"')
NODE_RE = re.compile(r'data-node-id="(NODE-S(\d{2})-\d{3})"')
ACT_RE = re.compile(r"ACT-S\d{2}-\d{3}")
FORBIDDEN = [
    (re.compile(r"<script[^>]*\bsrc=", re.I), "禁止外部脚本 <script src>"),
    (re.compile(r"<link[^>]*\bhref=", re.I), "禁止外部样式 <link href>"),
    (re.compile(r"<iframe", re.I), "禁止 <iframe>"),
    (re.compile(r"<img[^>]*\bsrc=[\"']https?://", re.I), "禁止外链图片"),
    (re.compile(r"@import", re.I), "禁止 @import"),
    (re.compile(r"\bfetch\(", re.I), "禁止 fetch() 联网"),
    (re.compile(r"XMLHttpRequest", re.I), "禁止 XMLHttpRequest"),
]

SYSTEM_PROMPT = (
    "你是教学课件生成器。严格按用户给出的《页面骨架规范》输出课件页面："
    "单个完整 HTML 文件，零外部依赖，三段式结构（概念/交互/即学即测），"
    "只输出 HTML 本身，不要任何解释、不要 Markdown 代码围栏。"
)

STYLE_SPEC_PATH = REPO_ROOT / "skills" / "courseware-style" / "style-spec.md"


def _system_prompt() -> str:
    """把 courseware-style 的机器可读规范拼进系统提示词；缺文件时退回基础提示。"""
    try:
        style = STYLE_SPEC_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return SYSTEM_PROMPT
    return SYSTEM_PROMPT + "\n\n以下是必须遵守的视觉规范：\n\n" + style


SYSTEM_PROMPT = _system_prompt()


def load_used_nodes(repo: Path = REPO_ROOT) -> set[str]:
    """从 manifest 收集已占用的节点编号，防止新页面撞号。"""
    manifest_path = repo / "materials" / "manifest.yaml"
    if not manifest_path.exists():
        return set()
    try:
        import yaml
        manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 —— manifest 读不了就不做撞号检查，check_course 会把关
        return set()
    return {slot for page in manifest.get("pages", []) for slot in page.get("slots", [])}


def parse_front_matter(brief: str) -> dict:
    m = FRONT_RE.match(brief)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    return meta


def extract_html(text: str) -> str:
    """从模型输出中取出 HTML：去掉可能的代码围栏与首尾废话。"""
    start = text.find("<!DOCTYPE html>")
    if start == -1:
        start = text.find("<html")
    end = text.rfind("</html>")
    if start == -1 or end == -1:
        raise ValueError("模型输出里没有完整 HTML（缺少 <!DOCTYPE html> 或 </html>）")
    return text[start : end + len("</html>")].strip() + "\n"


def check_html(html: str, expect_pg: str, expect_kp: str,
               expect_kps: list[str] | None = None,
               used_nodes: set[str] | None = None,
               expect_acts: dict[str, str] | None = None,
               reading: bool = False) -> list[str]:
    """静态自检，返回问题列表（空 = 通过）。规则与 tools/page_skeleton.md 一致。"""
    expect_kps = expect_kps or [expect_kp]
    errors = []
    m = PG_COMMENT_RE.search(html)
    if not m:
        errors.append("缺少 <!-- pg: ... kp: ... --> 注释")
    else:
        if m.group(1) != expect_pg:
            errors.append(f"页面 ID 不符：期望 {expect_pg}，实际 {m.group(1)}")
        if m.group(2) != expect_kp:
            errors.append(f"知识点不符：期望 {expect_kp}，实际 {m.group(2)}")
        declared = KPS_DECL.search(m.group(3) or "")
        declared_kps = [k.strip() for k in declared.group(1).split(",")] if declared else [expect_kp]
        if declared_kps != expect_kps:
            errors.append(f"头注释 kps 不符：期望 {expect_kps}，实际 {declared_kps}")
    if f'data-kp="{expect_kp}"' not in html:
        errors.append(f"body 缺少 data-kp=\"{expect_kp}\"")
    for kp in expect_kps:
        if f'data-kp="{kp}"' not in html:
            errors.append(f"缺少知识点小节 data-kp=\"{kp}\"")
    for attrs, chunk in SECTION_RE.findall(html):
        kp_match = KP_ATTR.search(attrs)
        if not kp_match:
            continue
        kp = kp_match.group(1)
        if kp not in expect_kps:
            errors.append(f"小节 data-kp={kp} 不在本次范围里")
        if not reading and not ACT_RE.search(chunk):
            errors.append(f"知识点小节 {kp} 没有自己的即学即测（ACT）")
        elif not reading and expect_acts and kp in expect_acts and expect_acts[kp] not in chunk:
            errors.append(f"知识点小节 {kp} 没有使用分配的活动 {expect_acts[kp]}")
    nodes = NODE_RE.findall(html)
    if not nodes:
        errors.append("没有任何 data-node-id 扩展节点")
    session = expect_pg.split("-")[1].lstrip("S")
    for node, node_session in nodes:
        if node_session != session:
            errors.append(f"节点 {node} 的课节号与页面 {expect_pg} 不一致")
        if used_nodes and node in used_nodes:
            errors.append(f"节点 {node} 已被现有页面占用（manifest 冲突）")
    if not reading:
        for section_name in ("概念", "即学即测"):
            if section_name not in html:
                errors.append(f"缺少必备环节：{section_name}")
        if not ACT_RE.search(html):
            errors.append("缺少即学即测编号（ACT-Sxx-xxx）")
        if "MIS-" not in html:
            errors.append("即学即测解析未标注误区编码（MIS-...）")
        if "<script" not in html:
            errors.append("没有内联交互脚本（交互实验为必备环节）")
    for pattern, msg in FORBIDDEN:
        if pattern.search(html):
            errors.append(msg)
    return errors


def call_model(brief: str, system: str = SYSTEM_PROMPT) -> tuple[str, dict]:
    """调 OpenAI 兼容 chat/completions，返回 (文本, 调用信息)。"""
    base_url = os.environ.get("COURSE_GEN_BASE_URL", "https://api.deepseek.com").rstrip("/")
    api_key = os.environ.get("COURSE_GEN_API_KEY")
    model = os.environ.get("COURSE_GEN_MODEL", "deepseek-chat")
    proxy = os.environ.get("COURSE_GEN_PROXY")
    timeout = float(os.environ.get("COURSE_GEN_TIMEOUT", "300"))
    if not api_key:
        raise RuntimeError("缺少环境变量 COURSE_GEN_API_KEY（key 只从环境变量读，不写进任何文件）")

    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": brief},
        ],
        "temperature": 0.4,
        "max_tokens": 16000,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy, "https": proxy}) if proxy else urllib.request.ProxyHandler({})
    )
    with opener.open(req, timeout=timeout) as resp:
        data = json.loads(resp.read())
    info = {"model": model, "base_url": base_url, "usage": data.get("usage", {})}
    return data["choices"][0]["message"]["content"], info


def run_verify(out: Path, root: Path = REPO_ROOT) -> list[str]:
    """落盘后的仓库级质检：build_manifest + check_course。"""
    errors = []
    for cmd in (["tools/build_manifest.py", "--root", str(root)],
                ["tools/check_course.py", "--root", str(root)]):
        proc = subprocess.run(
            [sys.executable, *cmd], cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8"
        )
        if proc.returncode != 0:
            errors.append(f"{' '.join(cmd)} 未通过：\n{proc.stdout}\n{proc.stderr}")
    return errors


def generate(brief_path: Path, out: Path | None = None, dry_run: bool = False,
             caller=call_model, verify: bool = True, root: Path = REPO_ROOT) -> int:
    brief = brief_path.read_text(encoding="utf-8")
    front = parse_front_matter(brief)
    expect_pg = front.get("page_id")
    expect_kp = front.get("kp")
    expect_kps = [k.strip() for k in (front.get("kps") or "").split(",") if k.strip()] or (
        [expect_kp] if expect_kp else [])
    expect_acts = [a.strip() for a in (front.get("acts") or "").split(",") if a.strip()]
    act_by_kp = dict(zip(expect_kps, expect_acts))
    if not expect_pg or not expect_kp:
        print("简报缺少 front matter（page_id / kp），请先跑 tools/make_prompt.py", file=sys.stderr)
        return 1
    out = out or (root / front["file"])
    if dry_run:
        out = Path(tempfile.mkdtemp(prefix="gen-page-")) / out.name

    raw, info = caller(brief)
    try:
        html = extract_html(raw)
    except ValueError as exc:
        print(f"生成失败：{exc}", file=sys.stderr)
        return 1

    used_nodes = load_used_nodes(root)
    problems = check_html(html, expect_pg, expect_kp, expect_kps, used_nodes, act_by_kp)
    if problems:
        debug = Path(tempfile.mkdtemp(prefix="gen-fail-")) / f"{expect_pg}.html"
        debug.write_text(html, encoding="utf-8")
        print(f"静态自检未通过，产出已丢弃；原始输出：{debug}", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    print(f"页面已写入：{out}")

    if verify and not dry_run:
        problems = run_verify(out, root)
        if problems:
            out.unlink()
            # 产物已删除，manifest 必须同步回滚，否则下一页会被误判为“已有页面”
            subprocess.run([sys.executable, str(REPO_ROOT / "tools" / "build_manifest.py"),
                            "--root", str(root)],
                           capture_output=True, text=True, encoding="utf-8")
            print("仓库级质检未通过，产出已删除：", file=sys.stderr)
            for p in problems:
                print(p, file=sys.stderr)
            return 1
        print("仓库级质检通过（build_manifest + check_course）")

    record = {
        "time_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": info["model"],
        "base_url": info["base_url"],
        "usage": info["usage"],
        "brief_sha256": hashlib.sha256(brief.encode("utf-8")).hexdigest()[:16],
        "page": expect_pg,
        "kp": expect_kp,
        "kps": expect_kps,
        "acts": expect_acts,
        "dry_run": dry_run,
    }
    print("生成记录（贴进 PR 描述即完成留痕）：")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    meta_dir = out.parent / "_gen"
    meta_dir.mkdir(parents=True, exist_ok=True)
    meta_path = meta_dir / f"{out.stem}.json"
    meta_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"生成记录已存档：{meta_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="调模型生成课件页面，质检通过才落盘")
    parser.add_argument("--brief", type=Path, required=True, help="make_prompt.py 产出的生成简报")
    parser.add_argument("--out", type=Path, default=None, help="覆盖输出路径（默认取简报 front matter 的 file）")
    parser.add_argument("--dry-run", action="store_true", help="只生成到临时目录自检，不入库不验仓库")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="课程根目录（默认本仓库）")
    args = parser.parse_args(argv)
    return generate(args.brief, args.out, dry_run=args.dry_run, root=args.root)


if __name__ == "__main__":
    raise SystemExit(main())
