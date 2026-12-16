"""纯阅读课程：没有 ACT 的页面、按画像生成补充、展开信号进报告。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "overlay"), str(REPO / "student/workbench"), str(REPO / "student"), str(REPO / "tools")]

import check_overlay as co  # noqa: E402
import generate  # noqa: E402
import generate_page  # noqa: E402
import report  # noqa: E402
import revise_page  # noqa: E402
import standin  # noqa: E402
from learner.knowledge import load_knowledge  # noqa: E402
from learner.store import Learner  # noqa: E402

PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Reading page</title></head>
<body data-kp="KP-RDG-001">
<!-- pg: PG-S01-001 kp: KP-RDG-001 -->
<main><section data-node-id="NODE-S01-001" data-kp="KP-RDG-001">
<h1>Reading page</h1><p>This page has no activity.</p>
</section></main>
</body></html>
"""


def make_course(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    (root / "course" / "knowledge").mkdir(parents=True)
    (root / "materials" / "S01").mkdir(parents=True)
    kps = [{
        "id": "KP-RDG-001", "title": "Reading KP", "session": "S01", "prerequisites": [],
        "difficulty": "入门", "objectives": ["Read the page"], "assessment": "Read it",
        "core": True, "source_pages": "P1", "sources": ["SRC-001"],
        "misconceptions": [{"code": "MIS-RDG-001-01", "name": "Misread"}],
    }]
    (root / "course" / "knowledge" / "knowledge_points.yaml").write_text(
        yaml.safe_dump({"knowledge_points": kps}, allow_unicode=True), encoding="utf-8")
    (root / "course" / "knowledge" / "sources.yaml").write_text(
        yaml.safe_dump({"sources": [{"id": "SRC-001", "title": "Source"}]}, allow_unicode=True),
        encoding="utf-8")
    (root / "course" / "syllabus.yaml").write_text(yaml.safe_dump({
        "course": {"id": "RDG", "title": "Reading", "version": "0.1.0", "mode": "reading"},
        "sessions": [{"id": "S01", "knowledge_points": ["KP-RDG-001"]}],
    }, allow_unicode=True), encoding="utf-8")
    (root / "materials" / "manifest.yaml").write_text("version: 0.1.0\npages: []\n", encoding="utf-8")
    (root / "materials" / "S01" / "pg-001.html").write_text(PAGE, encoding="utf-8")
    return root


def run(script: str, root: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, str(REPO / "tools" / script), "--root", str(root)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)


class MemoryStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self, course, page):
        return [], []

    def folder(self, course, page):
        return self.path / "_overlay" / course.id / page


def test_reading_page_has_no_act_but_checks(tmp_path):
    root = make_course(tmp_path)
    assert run("build_manifest.py", root).returncode == 0
    manifest = yaml.safe_load((root / "materials" / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["mode"] == "reading"
    assert "activities" not in manifest["pages"][0]
    assert run("check_course.py", root).returncode == 0
    assert run("check_pages.py", root).returncode == 0


def test_reading_mode_generates_hidden_overlay_without_answer_evidence(tmp_path):
    root = make_course(tmp_path)
    assert run("build_manifest.py", root).returncode == 0
    course = co.Course(root)
    assert course.mode == "reading"
    learner = Learner(tmp_path / "learner.db", load_knowledge(root))
    plan = generate.plan(learner, MemoryStore(tmp_path), course, "PG-S01-001")
    assert plan["action"] == "write"
    overlay = plan["brief"]["overlay"]
    assert overlay["kind"] == "extend_reading"
    assert overlay["trigger"] == {"reason": "reading", "state": "reading", "event_ids": [],
                                  "profile": learner.get_profile()}
    assert plan["brief"]["profile"] == learner.get_profile()


def test_reading_standin_has_no_choice(tmp_path):
    root = make_course(tmp_path)
    assert run("build_manifest.py", root).returncode == 0
    course = co.Course(root)
    learner = Learner(tmp_path / "learner.db", load_knowledge(root))
    plan = generate.plan(learner, MemoryStore(tmp_path), course, "PG-S01-001")
    content = standin.write(plan["brief"])
    assert content["blocks"] and all(b["type"] != "choice" for b in content["blocks"])


def test_reading_revision_skips_act_requirements(tmp_path):
    assert generate_page.check_html(PAGE, "PG-S01-001", "KP-RDG-001", reading=True) == []
    brief = revise_page.build_brief(
        {"id": "PG-S01-001", "kp": "KP-RDG-001", "kps": ["KP-RDG-001"], "slots": ["NODE-S01-001"]},
        PAGE, "把这句话讲得更清楚", reading=True)
    assert "纯阅读页" in brief and "不要新增 ACT" in brief


def test_reading_revision_rewrites_without_act(tmp_path):
    root = make_course(tmp_path)
    assert run("build_manifest.py", root).returncode == 0
    changed = PAGE.replace("This page has no activity.", "This page was revised by the teacher.")
    code = revise_page.revise(root, "PG-S01-001", "补一句话", caller=lambda brief, system=None: (
        changed, {"model": "fake", "usage": {}}))
    assert code == 0
    assert "revised by the teacher" in (root / "materials/S01/pg-001.html").read_text(encoding="utf-8")


def test_reading_reveal_goes_into_report(tmp_path):
    root = make_course(tmp_path)
    assert run("build_manifest.py", root).returncode == 0
    course = co.Course(root)
    learner = Learner(tmp_path / "learner.db", load_knowledge(root))
    base = {"course_id": "RDG", "version": "0.1.0", "kp_id": "KP-RDG-001",
            "page_id": "PG-S01-001", "session_id": "S01"}
    learner.record_event({**base, "op": "page_enter"})
    learner.record_event({**base, "op": "overlay_reveal"})
    rep = report.build(learner, course, root, "S01", "standard", {"generated": 0, "degraded_to_hint": 0})
    assert rep["kp_stats"] == []
    assert rep["reading"]["pages"] == [{"page_id": "PG-S01-001", "kp_id": "KP-RDG-001",
                                        "visits": 1, "reveals": 1}]
