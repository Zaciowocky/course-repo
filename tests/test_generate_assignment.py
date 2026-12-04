"""generate_assignment 的单元测试：全部用假 caller，不触网、不花钱。"""

import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import generate_assignment as ga  # noqa: E402


def make_course(tmp_path: Path) -> Path:
    """搭一个最小课程目录：2 个 KP（S01）、1 个 KP（S02）、1 个来源。"""
    root = tmp_path / "course-x"
    (root / "course/knowledge").mkdir(parents=True)
    (root / "materials").mkdir(parents=True)
    (root / "course/knowledge/knowledge_points.yaml").write_text(yaml.safe_dump({
        "knowledge_points": [
            {"id": "KP-X-001", "title": "甲概念", "objectives": ["目标一"],
             "misconceptions": [{"code": "MIS-X-001", "name": "误区一"}],
             "sources": ["SRC-001"]},
            {"id": "KP-X-002", "title": "乙概念", "objectives": ["目标二"],
             "misconceptions": [{"code": "MIS-X-002", "name": "误区二"}],
             "sources": ["SRC-001"]},
            {"id": "KP-X-003", "title": "丙概念", "objectives": ["目标三"],
             "misconceptions": [{"code": "MIS-X-003", "name": "误区三"}],
             "sources": ["SRC-001"]},
            {"id": "KP-X-004", "title": "丁概念", "objectives": ["目标四"],
             "misconceptions": [{"code": "MIS-X-004", "name": "误区四"}],
             "sources": ["SRC-999"]},  # 来源未登记
        ],
    }, allow_unicode=True), encoding="utf-8")
    (root / "course/knowledge/sources.yaml").write_text(yaml.safe_dump({
        "sources": [{"id": "SRC-001", "title": "测试教材"}],
    }, allow_unicode=True), encoding="utf-8")
    (root / "course/syllabus.yaml").write_text(yaml.safe_dump({
        "sessions": [
            {"id": "S01", "title": "第一节", "knowledge_points": ["KP-X-001", "KP-X-002"]},
            {"id": "S02", "title": "第二节", "knowledge_points": ["KP-X-003", "KP-X-004"]},
        ],
    }, allow_unicode=True), encoding="utf-8")
    (root / "materials/manifest.yaml").write_text("pages: []\n", encoding="utf-8")
    return root


def valid_html(assign_id: str, kp_ids: list[str], kind: str = "homework") -> str:
    tag = "hw" if kind == "homework" else "ex"
    kps = ",".join(kp_ids)
    body = "".join(f"<p>考查 {k} 的题 MIS-X-001</p>" for k in kp_ids)
    return (
        f"<!DOCTYPE html><html><!-- {tag}: {assign_id} kps: {kps} -->"
        f"<body data-assign=\"{assign_id}\">{body}"
        f"<details><summary>答案</summary>解析 MIS-X-001</details>"
        f"</body></html>"
    )


def fake_caller(html: str):
    return lambda brief, system=None: (html, {"model": "fake", "base_url": "fake", "usage": {}})


def test_pick_by_section(tmp_path):
    root = make_course(tmp_path)
    kps, section = ga.pick_kps(root, None, "S01")
    assert [k["id"] for k in kps] == ["KP-X-001", "KP-X-002"]
    assert section == "S01"


def test_pick_by_explicit_kps_single_section(tmp_path):
    root = make_course(tmp_path)
    kps, section = ga.pick_kps(root, "KP-X-001", None)
    assert [k["id"] for k in kps] == ["KP-X-001"]
    assert section == "S01"


def test_pick_cross_section_requires_explicit_section(tmp_path):
    root = make_course(tmp_path)
    with pytest.raises(ga.AssignmentError, match="不唯一属于"):
        ga.pick_kps(root, "KP-X-001,KP-X-003", None)


def test_pick_rejects_unknown_kp(tmp_path):
    root = make_course(tmp_path)
    with pytest.raises(ga.AssignmentError, match="未登记"):
        ga.pick_kps(root, "KP-X-999", None)


def test_pick_rejects_unregistered_source(tmp_path):
    root = make_course(tmp_path)
    with pytest.raises(ga.AssignmentError, match="来源未登记"):
        ga.pick_kps(root, "KP-X-004", "S02")


def test_next_id_increments(tmp_path):
    root = make_course(tmp_path)
    assert ga.next_assignment_id(root, "S01", "homework") == "HW-S01-001"
    (root / "materials/S01").mkdir()
    (root / "materials/S01/hw-001.html").write_text("x", encoding="utf-8")
    assert ga.next_assignment_id(root, "S01", "homework") == "HW-S01-002"
    assert ga.next_assignment_id(root, "S01", "exam") == "EX-S01-001"


def test_brief_mentions_kps_and_misconceptions(tmp_path):
    root = make_course(tmp_path)
    kps, section = ga.pick_kps(root, None, "S01")
    brief = ga.build_brief(root, kps, section, "homework", "HW-S01-001", "别出太难的题")
    assert "KP-X-001" in brief and "KP-X-002" in brief
    assert "MIS-X-001" in brief and "MIS-X-002" in brief
    assert "别出太难的题" in brief
    assert "file: materials/S01/hw-001.html" in brief


def test_check_assignment_ok(tmp_path):
    html = valid_html("HW-S01-001", ["KP-X-001", "KP-X-002"])
    assert ga.check_assignment(html, "HW-S01-001", ["KP-X-001", "KP-X-002"], "homework") == []


def test_check_assignment_catches_missing_kp(tmp_path):
    html = valid_html("HW-S01-001", ["KP-X-001"])  # 注释撒谎，正文也少 KP-X-002
    errors = ga.check_assignment(html, "HW-S01-001", ["KP-X-001", "KP-X-002"], "homework")
    assert any("知识点集合" in e for e in errors)
    assert any("KP-X-002" in e for e in errors)


def test_check_assignment_catches_forbidden(tmp_path):
    html = valid_html("EX-S01-001", ["KP-X-001"], "exam").replace("</body>", "<script>fetch('http://x')</script></body>")
    errors = ga.check_assignment(html, "EX-S01-001", ["KP-X-001"], "exam")
    assert any("fetch" in e for e in errors)


def test_generate_dry_run_writes_temp_only(tmp_path):
    root = make_course(tmp_path)
    html = valid_html("HW-S01-001", ["KP-X-001", "KP-X-002"])
    rc = ga.generate(root, None, "S01", "homework",
                     dry_run=True, caller=fake_caller(html))
    assert rc == 0
    assert not (root / "materials/S01/hw-001.html").exists()  # dry-run 不入库


def test_generate_real_run_lands_and_verifies(tmp_path):
    root = make_course(tmp_path)
    html = valid_html("HW-S01-001", ["KP-X-001", "KP-X-002"])
    rc = ga.generate(root, None, "S01", "homework",
                     caller=fake_caller(html), verify=False)
    assert rc == 0
    assert (root / "materials/S01/hw-001.html").exists()
