"""overlay 样例校验：samples/ 里的每份补充必须过自己的检查脚本。

CI 的 pytest 任务自动执行本文件，相当于把 overlay 快速校验接入了 CI；
教师端新增样例时无需改动任何配置。
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from check_overlay import validate_overlay  # noqa: E402

SAMPLES = sorted((ROOT / "overlay" / "samples").rglob("*.json"))


def test_samples_exist():
    assert SAMPLES, "overlay/samples/ 应至少保留一份样例"


def test_all_samples_pass():
    for f in SAMPLES:
        errs = validate_overlay(f)
        assert not errs, f"{f.name}：{errs}"


def test_whitelist_blocks_script():
    """烟test：script 标签必须被拒绝。"""
    bad = ROOT / "overlay" / "samples" / "__tmp_bad.json"
    bad.write_text(
        '{"overlay_id":"OV-001-99","course_version":"v0.1.0","kp_id":"KP-RAG-001",'
        '"kp_rev":1,"page_id":"PG-S01-001","node_id":"NODE-S01-001",'
        '"kind":"worked_example","evidence":{"type":"question"},'
        '"generated_at":"2026-12-03T10:00:00+08:00",'
        '"body_html":"<p>你好</p><script>alert(1)</script>"}',
        encoding="utf8",
    )
    try:
        errs = validate_overlay(bad)
        assert any("script" in e for e in errs), "script 标签未被拦截"
    finally:
        bad.unlink()
