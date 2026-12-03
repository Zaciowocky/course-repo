#!/usr/bin/env python3
"""来源监测（手动触发版）：检查 sources.yaml 中动态来源是否有新版本，输出候选更新清单。

红线：本脚本只提建议，绝不修改课程文件（sources.yaml / knowledge_points.yaml / materials/）。
唯一会写的文件是监测基线 course/knowledge/source-watch-state.json（可用 --dry-run 禁止）。

用法：
  python tools/watch_sources.py             # 联网检查并更新基线
  python tools/watch_sources.py --dry-run   # 只看不写基线
  python tools/watch_sources.py --offline   # 不联网，只列出监测范围（CI/演示用）
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCES_YAML = REPO_ROOT / "course" / "knowledge" / "sources.yaml"
KP_YAML = REPO_ROOT / "course" / "knowledge" / "knowledge_points.yaml"
STATE_FILE = REPO_ROOT / "course" / "knowledge" / "source-watch-state.json"

TIMEOUT = 20
USER_AGENT = "course-source-watch/0.1 (teaching-agent courseware)"

ARXIV_ABS_RE = re.compile(r"^https?://arxiv\.org/abs/[\w.\-/]+$", re.I)
ARXIV_THIS_VERSION_RE = re.compile(r"\(this version, v(\d+)\)", re.I)
ARXIV_REVISED_RE = re.compile(r"last revised\s+([^()]+)\(this version", re.I)
ARXIV_VTAG_RE = re.compile(r"\[v(\d+)\]")


def http_get(url: str) -> tuple[bytes, dict]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read(), dict(resp.headers)


def fingerprint_arxiv(html: str) -> dict:
    """从 arXiv 摘要页提取版本指纹：最新版本号与最后修订日期。"""
    m = ARXIV_THIS_VERSION_RE.search(html)
    if m:
        version = int(m.group(1))
    else:
        versions = [int(v) for v in ARXIV_VTAG_RE.findall(html)]
        version = max(versions) if versions else 1
    d = ARXIV_REVISED_RE.search(html)
    revised = d.group(1).strip().rstrip(",").strip() if d else None
    return {"kind": "arxiv", "version": version, "revised": revised}


def fingerprint_generic(url: str) -> dict:
    """通用页面：优先 ETag / Last-Modified，都没有则对正文取哈希。"""
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            headers = dict(resp.headers)
    except urllib.error.HTTPError as exc:
        if exc.code != 405:
            raise
        headers = {}
    etag = headers.get("ETag") or headers.get("etag")
    lastmod = headers.get("Last-Modified") or headers.get("last-modified")
    if etag or lastmod:
        return {"kind": "http-headers", "etag": etag, "last_modified": lastmod}
    body, _ = http_get(url)
    return {"kind": "sha256", "sha256": hashlib.sha256(body).hexdigest()}


def fetch_fingerprint(url: str) -> dict:
    if ARXIV_ABS_RE.match(url):
        body, _ = http_get(url)
        return fingerprint_arxiv(body.decode("utf-8", errors="replace"))
    return fingerprint_generic(url)


def compare(old: dict | None, new: dict) -> str:
    """返回 new / unchanged / updated。"""
    if old is None:
        return "new"
    if old == new:
        return "unchanged"
    # arXiv 版本号变大才算更新；其他字段差异一律视为更新候选
    return "updated"


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def kp_pages(kp_yaml: dict) -> dict[str, list[str]]:
    return {
        kp["id"]: list(kp.get("pages", []))
        for kp in kp_yaml.get("knowledge_points", [])
    }


def watch(offline: bool = False, fetcher=fetch_fingerprint) -> dict:
    """执行一轮监测，返回报告数据结构（不打印、不写文件）。"""
    sources = yaml.safe_load(SOURCES_YAML.read_text(encoding="utf-8"))["sources"]
    pages_of = kp_pages(yaml.safe_load(KP_YAML.read_text(encoding="utf-8")))
    state = load_state()

    results = []
    for src in sources:
        url = src.get("url", "")
        entry = {
            "id": src["id"],
            "title": src["title"],
            "tier": src.get("tier", ""),
            "url": url,
            "applies_to": list(src.get("applies_to", [])),
        }
        if not url.startswith("http"):
            entry["status"] = "skipped-local"
            results.append(entry)
            continue
        if offline:
            entry["status"] = "offline"
            results.append(entry)
            continue
        try:
            fp = fetcher(url)
        except Exception as exc:  # noqa: BLE001 —— 单条失败不拖垮整轮监测
            entry["status"] = "unreachable"
            entry["error"] = f"{type(exc).__name__}: {exc}"
            results.append(entry)
            continue
        entry["status"] = compare(state.get(src["id"], {}).get("fingerprint"), fp)
        entry["fingerprint"] = fp
        if entry["status"] == "updated":
            entry["previous"] = state[src["id"]]["fingerprint"]
        results.append(entry)

    new_state = dict(state)
    for entry in results:
        if entry.get("fingerprint"):
            new_state[entry["id"]] = {
                "fingerprint": entry["fingerprint"],
                "checked": str(date.today()),
            }
    return {"results": results, "new_state": new_state, "pages_of": pages_of}


def render_markdown(report: dict) -> str:
    lines = [
        "# 来源监测候选清单",
        "",
        f"监测日期：{date.today()}　（本清单只是候选项，任何课程改动都需教师审核后另行提交）",
        "",
    ]
    order = [
        ("updated", "疑似有更新（建议教师复核）"),
        ("new", "首次记录基线"),
        ("unchanged", "无变化"),
        ("unreachable", "抓取失败"),
        ("offline", "离线模式，未检查"),
        ("skipped-local", "本地来源，不监测"),
    ]
    pages_of = report["pages_of"]
    for status, heading in order:
        group = [r for r in report["results"] if r["status"] == status]
        if not group:
            continue
        lines.append(f"## {heading}（{len(group)}）")
        lines.append("")
        for r in group:
            lines.append(f"- **{r['id']}** {r['title']}（{r['tier']}）")
            if status == "updated":
                lines.append(f"  - 旧指纹：`{json.dumps(r['previous'], ensure_ascii=False)}`")
                lines.append(f"  - 新指纹：`{json.dumps(r['fingerprint'], ensure_ascii=False)}`")
                lines.append(f"  - 受影响知识点：{', '.join(r['applies_to']) or '（未标注）'}")
                pages = sorted({p for kp in r["applies_to"] for p in pages_of.get(kp, [])})
                lines.append(f"  - 受影响页面：{', '.join(pages) or '（未标注）'}")
                lines.append("  - 建议动作：教师阅读新版变化 → 决定是否需要修订课件 → 走课件修改 PR 流程")
            elif status == "unreachable":
                lines.append(f"  - 错误：`{r['error']}`")
            elif status == "new":
                lines.append(f"  - 基线指纹：`{json.dumps(r['fingerprint'], ensure_ascii=False)}`")
            lines.append(f"  - 链接：{r['url']}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="来源监测：输出候选更新清单，不修改课程文件")
    parser.add_argument("--dry-run", action="store_true", help="不写入监测基线文件")
    parser.add_argument("--offline", action="store_true", help="不联网，只列出监测范围")
    parser.add_argument("--out", type=Path, default=None, help="把报告另存为 Markdown 文件")
    args = parser.parse_args(argv)

    report = watch(offline=args.offline)
    md = render_markdown(report)
    print(md)
    if args.out:
        args.out.write_text(md, encoding="utf-8")

    if not args.offline and not args.dry_run:
        save_state(report["new_state"])
        print(f"（基线已更新：{STATE_FILE.relative_to(REPO_ROOT)}）", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
