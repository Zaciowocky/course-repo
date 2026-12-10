"""大纲正式签发：分配课节、保留未选知识点、失败完整回滚。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import approve_outline  # noqa: E402
from test_generate_outline import kps, valid_doc  # noqa: E402


def prepare(tmp_path: Path):
    root = tmp_path / "course-root"
    task = tmp_path / "task"
    (root / "course" / "knowledge").mkdir(parents=True)
    (root / "materials").mkdir()
    task.mkdir()
    (root / "course" / "knowledge" / "knowledge_points.yaml").write_text(
        yaml.safe_dump({"knowledge_points": kps()}, allow_unicode=True), encoding="utf-8")
    (root / "course" / "knowledge" / "sources.yaml").write_text(
        yaml.safe_dump({"sources": []}), encoding="utf-8")
    (root / "course" / "syllabus.yaml").write_text(yaml.safe_dump({
        "course": {"id": "DEMO", "title": "原课程", "version": "0.1.0"}, "sessions": [],
    }, allow_unicode=True), encoding="utf-8")
    (root / "materials" / "manifest.yaml").write_text("version: 0.1.0\npages: []\n", encoding="utf-8")
    (task / "outline-request.json").write_text(json.dumps({
        "audience": "大一零基础学生", "session_count": 2, "minutes": 45,
        "target_kps": 30, "objectives": "能解释；能应用",
    }, ensure_ascii=False), encoding="utf-8")
    (task / "outline-draft.yaml").write_text(
        yaml.safe_dump(valid_doc(), allow_unicode=True, sort_keys=False), encoding="utf-8")
    return root, task


def test_approve_assigns_selected_and_preserves_unassigned(tmp_path: Path):
    root, task = prepare(tmp_path)
    calls = []

    def runner(script, passed_root):
        calls.append((script, passed_root))
        return 0

    assert approve_outline.approve(root, task, runner=runner) == 0
    assert [script for script, _ in calls] == ["build_manifest.py", "check_course.py"]
    knowledge = yaml.safe_load((root / "course" / "knowledge" / "knowledge_points.yaml").read_text(encoding="utf-8"))
    first, second, third = knowledge["knowledge_points"]
    assert (first["session"], first["core"]) == ("S01", True)
    assert (second["session"], second["core"]) == ("S02", True)
    assert "session" not in third and third["core"] is False
    syllabus = yaml.safe_load((root / "course" / "syllabus.yaml").read_text(encoding="utf-8"))
    assert syllabus["unassigned_knowledge_points"] == ["KP-DEMO-003"]
    assert syllabus["course"]["audience"] == "大一零基础学生"
    assert syllabus["course"]["objectives"] == ["能解释", "能应用"]


def test_invalid_outline_is_refused_without_writes(tmp_path: Path):
    root, task = prepare(tmp_path)
    draft = valid_doc()
    draft["sessions"][1]["knowledge_points"] = ["KP-DEMO-404"]
    (task / "outline-draft.yaml").write_text(yaml.safe_dump(draft, allow_unicode=True), encoding="utf-8")
    before = (root / "course" / "syllabus.yaml").read_bytes()

    def boom(*args):
        raise AssertionError("无效大纲不应进入构建或校验")

    assert approve_outline.approve(root, task, runner=boom) == 1
    assert (root / "course" / "syllabus.yaml").read_bytes() == before


def test_failed_validation_rolls_back_every_tracked_file(tmp_path: Path):
    root, task = prepare(tmp_path)
    paths = [root / "course" / "knowledge" / "knowledge_points.yaml",
             root / "course" / "syllabus.yaml",
             root / "materials" / "manifest.yaml"]
    before = {path: path.read_bytes() for path in paths}

    def runner(script, passed_root):
        if script == "build_manifest.py":
            (root / "materials" / "manifest.yaml").write_text("changed: true\n", encoding="utf-8")
            return 0
        return 1

    assert approve_outline.approve(root, task, runner=runner) == 1
    assert all(path.read_bytes() == content for path, content in before.items())


def test_dry_run_checks_without_writing(tmp_path: Path):
    root, task = prepare(tmp_path)
    paths = [root / "course" / "knowledge" / "knowledge_points.yaml",
             root / "course" / "syllabus.yaml",
             root / "materials" / "manifest.yaml"]
    before = {path: path.read_bytes() for path in paths}

    def boom(*args):
        raise AssertionError("dry-run 不应进入构建或校验")

    assert approve_outline.approve(root, task, runner=boom, dry_run=True) == 0
    assert all(path.read_bytes() == content for path, content in before.items())
