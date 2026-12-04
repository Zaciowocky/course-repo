"""tools/watch_sources.py 的单元测试：不联网，全部用本地夹具与注入的抓取器。"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import watch_sources  # noqa: E402

ARXIV_HTML = """
<html><body>
<div class="dateline">Submitted on 22 May 2020 (v1), last revised 12 Apr 2021 (this version, v4)]</div>
<div class="submission-history">
[v1] Fri, 22 May 2020 17:58:50 UTC
[v2] Sat, 26 Sep 2020 17:57:22 UTC
[v3] Tue, 22 Dec 2020 17:57:41 UTC
[v4] Mon, 12 Apr 2021 17:01:17 UTC
</div>
</body></html>
"""


def test_fingerprint_arxiv_parses_latest_version():
    fp = watch_sources.fingerprint_arxiv(ARXIV_HTML)
    assert fp["kind"] == "arxiv"
    assert fp["version"] == 4
    assert "12 Apr 2021" in fp["revised"]


def test_fingerprint_arxiv_fallback_to_vtags():
    fp = watch_sources.fingerprint_arxiv("<div>[v1] [v2]</div>")
    assert fp["version"] == 2
    assert fp["revised"] is None


def test_compare_states():
    fp = {"kind": "arxiv", "version": 4, "revised": "12 Apr 2021"}
    assert watch_sources.compare(None, fp) == "new"
    assert watch_sources.compare(fp, dict(fp)) == "unchanged"
    assert watch_sources.compare(fp, {**fp, "version": 5}) == "updated"


def test_offline_watch_covers_repo_sources():
    report = watch_sources.watch(offline=True)
    by_status = {}
    for r in report["results"]:
        by_status.setdefault(r["status"], []).append(r["id"])
    # 仓库现有 4 条 arXiv 动态来源、2 条 local 课程来源
    assert sorted(by_status["offline"]) == ["SRC-001", "SRC-003", "SRC-004", "SRC-005"]
    assert sorted(by_status["skipped-local"]) == ["SRC-002", "SRC-006"]


def test_updated_source_maps_to_pages():
    fp_v4 = {"kind": "arxiv", "version": 4, "revised": "12 Apr 2021"}
    fp_v5 = {"kind": "arxiv", "version": 5, "revised": "1 Dec 2026"}

    def fake_fetch(url):
        # 只让 SRC-001（RAG 原论文）“出了新版本”，其余保持无基线 => new
        if url.endswith("2005.11401"):
            return fp_v5
        return {"kind": "arxiv", "version": 1, "revised": None}

    # 预置基线：SRC-001 停留在 v4
    original_load_state = watch_sources.load_state
    watch_sources.load_state = lambda: {"SRC-001": {"fingerprint": fp_v4, "checked": "2026-11-13"}}
    try:
        report = watch_sources.watch(fetcher=fake_fetch)
    finally:
        watch_sources.load_state = original_load_state

    updated = [r for r in report["results"] if r["status"] == "updated"]
    assert [r["id"] for r in updated] == ["SRC-001"]
    md = watch_sources.render_markdown(report)
    assert "疑似有更新" in md
    assert "KP-RAG-001" in md
    assert "PG-S01-001" in md  # 受影响页面来自 knowledge_points.yaml 的 pages 字段
    assert "旧指纹" in md and '"version": 4' in md and '"version": 5' in md


def test_report_states_red_line():
    report = watch_sources.watch(offline=True)
    md = watch_sources.render_markdown(report)
    assert "任何课程改动都需教师审核" in md


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
