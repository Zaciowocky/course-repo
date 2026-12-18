"""通用 deck 导入：映射规范化、审核门与打包检查（不调 OpenClaw/不启浏览器）。"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import deck_import  # noqa: E402
from deck_course import SLIDE, detect as detect_deck  # noqa: E402

DECK = """<!DOCTYPE html><html><head><title>测试放映课</title></head><body>
<div id="stage"></div>
<script>
S.push({p:-1,h:`<div><h1>第一张</h1><p>模型只是零件。</p></div>`});
S.push({p:0,d:1,h:`<div><h2>第二张</h2><p>模型外面还有系统。</p></div>`});
</script></body></html>"""

MAPPING = {
    "course": {"id": "LLM", "title": "测试放映课"},
    "knowledge_points": [{
        "id": "KP-LLM-001",
        "title": "测试知识点",
        "prerequisites": [],
        "difficulty": "入门",
        "objectives": ["能解释测试内容"],
        "assessment": "能用自己的话说明测试内容",
        "core": True,
        "sources": ["SRC-001"],
        "misconceptions": [],
        "source_pages": "P1-P2",
    }],
    "page_map": {"1": "KP-LLM-001", "2": "KP-LLM-001"},
}


def _write_task_inputs(tmp_path: Path) -> tuple[Path, Path, Path]:
    deck = tmp_path / "deck.html"
    deck.write_text(DECK, encoding="utf-8")
    task = tmp_path / "task"
    mapping = tmp_path / "mapping.yaml"
    mapping.write_text(yaml.safe_dump(MAPPING, allow_unicode=True), encoding="utf-8")
    return deck, task, mapping


def test_import_pipeline_writes_review_and_builds(tmp_path):
    deck, task, mapping = _write_task_inputs(tmp_path)
    assert deck_import.main(["prepare", "--deck", str(deck), "--task", str(task),
                             "--course-id", "LLM", "--course-title", "测试放映课",
                             "--static-text"]) == 0
    assert (task / "outline.json").exists()
    assert deck_import.main(["extract", "--task", str(task), "--mapping", str(mapping)]) == 0
    assert (task / "review.md").exists()
    normalized = yaml.safe_load((task / "mapping.yaml").read_text(encoding="utf-8"))
    assert "source_pages" not in normalized["knowledge_points"][0]  # schema 外字段已剔除
    out = tmp_path / "course"
    assert deck_import.main(["build", "--task", str(task), "--out", str(out),
                             "--confirm-reviewed"]) == 0
    assert (out / "materials/deck/deck.html").exists()
    assert len(SLIDE.findall((out / "materials/deck/deck.html").read_text(encoding="utf-8"))) == 2
    ref = detect_deck(out)
    assert ref is not None and len(ref.slides) == 2


def test_build_refuses_without_teacher_confirmation(tmp_path):
    deck, task, mapping = _write_task_inputs(tmp_path)
    assert deck_import.main(["prepare", "--deck", str(deck), "--task", str(task),
                             "--course-id", "LLM", "--course-title", "测试放映课",
                             "--static-text"]) == 0
    assert deck_import.main(["extract", "--task", str(task), "--mapping", str(mapping)]) == 0
    assert deck_import.main(["build", "--task", str(task), "--out", str(tmp_path / "course")]) == 1
    assert not (tmp_path / "course").exists()


def test_mapping_rejects_missing_page(tmp_path):
    deck, task, mapping = _write_task_inputs(tmp_path)
    assert deck_import.main(["prepare", "--deck", str(deck), "--task", str(task),
                             "--course-id", "LLM", "--course-title", "测试放映课",
                             "--static-text"]) == 0
    broken = dict(MAPPING)
    broken["page_map"] = {"1": "KP-LLM-001"}
    broken_path = tmp_path / "broken.yaml"
    broken_path.write_text(yaml.safe_dump(broken, allow_unicode=True), encoding="utf-8")
    assert deck_import.main(["extract", "--task", str(task), "--mapping", str(broken_path)]) == 1


def test_agent_prompt_contains_paths_and_page_count():
    meta = {"course_id": "LLM", "course_title": "测试课", "session": "S01",
            "page_count": 132, "agent_task": "task-1"}
    prompt = deck_import._agent_prompt(meta)
    assert "任务：从一份已有 HTML deck" in prompt
    assert "/deck-import/task-1/outline.txt" in prompt
    assert "/deck-import/task-1/mapping.yaml" in prompt
    assert "1..132" in prompt
    assert "12 到 24" in prompt
