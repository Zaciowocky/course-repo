"""revise_page 的单元测试：备份、回滚、节点保留三条红线。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import revise_page  # noqa: E402

VALID_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<!-- pg: PG-S01-001 kp: KP-DEMO-001 -->
<head><meta charset="utf-8"><title>PG-S01-001 测试页</title></head>
<body data-kp="KP-DEMO-001">
<main>
<section data-node-id="NODE-S01-001"><h2>一、概念讲解</h2><p>原始内容</p></section>
<section data-node-id="NODE-S01-002"><h2>二、交互实验</h2></section>
<section data-node-id="NODE-S01-003"><h2>三、即学即测（ACT-S01-001）</h2>
<details>解析：误区 MIS-DEMO-001-01</details></section>
</main>
<script>document.dispatchEvent(new CustomEvent('course:answer'));</script>
</body></html>
"""

INFO = {"model": "test-model", "usage": {}}


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    (tmp_path / "materials" / "S01").mkdir(parents=True)
    (tmp_path / "materials" / "S01" / "pg-001.html").write_text(VALID_HTML, encoding="utf-8")
    (tmp_path / "materials" / "manifest.yaml").write_text(yaml.safe_dump({
        "version": "0.1.0",
        "pages": [{"id": "PG-S01-001", "file": "materials/S01/pg-001.html",
                   "kp": "KP-DEMO-001",
                   "slots": ["NODE-S01-001", "NODE-S01-002", "NODE-S01-003"]}],
    }), encoding="utf-8")
    return tmp_path


def caller_with(html: str):
    return lambda brief, system=None: (html, INFO)


def test_revise_happy_path(root: Path, monkeypatch):
    monkeypatch.setattr(revise_page, "run_verify", lambda out, root: [])
    rc = revise_page.revise(root, "PG-S01-001", "概念部分加个例子",
                            caller=caller_with(VALID_HTML.replace("原始内容", "修订后的内容")))
    assert rc == 0
    text = (root / "materials" / "S01" / "pg-001.html").read_text(encoding="utf-8")
    assert "修订后的内容" in text
    backups = list((root / "materials" / "_history").glob("PG-S01-001-*.html"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == VALID_HTML  # 备份的是原版


def test_history_backup_is_not_scanned_as_course_page(root: Path):
    from build_manifest import scan_pages

    history = root / "materials" / "_history"
    history.mkdir()
    (history / "PG-S01-001-20261204-180000.html").write_text(VALID_HTML, encoding="utf-8")
    pages = scan_pages(root)
    assert [p["id"] for p in pages] == ["PG-S01-001"]
    assert all("_history" not in p["file"] for p in pages)


def test_revise_rejects_lost_node(root: Path):
    bad = VALID_HTML.replace('data-node-id="NODE-S01-002"', 'data-node-id="NODE-S01-009"')
    rc = revise_page.revise(root, "PG-S01-001", "改", caller=caller_with(bad))
    assert rc == 1
    assert (root / "materials" / "S01" / "pg-001.html").read_text(encoding="utf-8") == VALID_HTML
    assert not (root / "materials" / "_history").exists()  # 自检不过连备份都不做


def test_revise_rejects_changed_act_id(root: Path):
    bad = VALID_HTML.replace("ACT-S01-001", "ACT-S01-009")
    rc = revise_page.revise(root, "PG-S01-001", "改", caller=caller_with(bad))
    assert rc == 1
    assert (root / "materials" / "S01" / "pg-001.html").read_text(encoding="utf-8") == VALID_HTML
    assert not (root / "materials" / "_history").exists()


def test_revise_rollback_on_verify_failure(root: Path, monkeypatch):
    monkeypatch.setattr(revise_page, "run_verify", lambda out, root: ["模拟质检失败"])
    rc = revise_page.revise(root, "PG-S01-001", "改",
                            caller=caller_with(VALID_HTML.replace("原始内容", "坏版本")))
    assert rc == 1
    assert (root / "materials" / "S01" / "pg-001.html").read_text(encoding="utf-8") == VALID_HTML
    assert list((root / "materials" / "_history").glob("*.html"))  # 备份留痕


def test_revise_unknown_page(root: Path):
    assert revise_page.revise(root, "PG-S01-099", "改", caller=caller_with(VALID_HTML)) == 1


def test_revise_empty_note(root: Path):
    assert revise_page.revise(root, "PG-S01-001", "  ", caller=caller_with(VALID_HTML)) == 1


def test_brief_contains_invariants(root: Path):
    page = revise_page.find_page(root, "PG-S01-001")
    brief = revise_page.build_brief(page, VALID_HTML, "再幽默一点")
    assert "PG-S01-001" in brief and "KP-DEMO-001" in brief
    assert "NODE-S01-002" in brief  # 节点保留清单写进了简报
    assert "再幽默一点" in brief and VALID_HTML in brief
