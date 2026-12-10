"""大纲候选生成与结构校验：不调用真实模型、不修改正式课程。"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import generate_outline as outline  # noqa: E402


def kps():
    return [
        {"id": "KP-DEMO-001", "title": "基础概念", "prerequisites": [], "difficulty": "入门",
         "objectives": ["能解释基础概念"], "assessment": "能准确解释"},
        {"id": "KP-DEMO-002", "title": "进阶应用", "prerequisites": ["KP-DEMO-001"], "difficulty": "进阶",
         "objectives": ["能应用方法"], "assessment": "能解决应用题"},
        {"id": "KP-DEMO-003", "title": "拓展内容", "prerequisites": [], "difficulty": "挑战",
         "objectives": ["能比较方案"], "assessment": "能完成比较"},
    ]


def valid_doc():
    return {
        "version": "0.1.0",
        "course": {"id": "DEMO", "title": "演示课", "version": "0.1.0"},
        "sessions": [
            {"id": "S01", "title": "基础", "duration_minutes": 45,
             "objectives": ["能解释基础概念"], "knowledge_points": ["KP-DEMO-001"]},
            {"id": "S02", "title": "应用", "duration_minutes": 45,
             "objectives": ["能应用方法"], "knowledge_points": ["KP-DEMO-002"]},
        ],
        "unassigned_knowledge_points": ["KP-DEMO-003"],
    }


def make_root(tmp_path: Path) -> Path:
    root = tmp_path / "course-root"
    (root / "course" / "knowledge").mkdir(parents=True)
    (root / "course" / "knowledge" / "knowledge_points.yaml").write_text(
        yaml.safe_dump({"knowledge_points": kps()}, allow_unicode=True), encoding="utf-8")
    (root / "course" / "syllabus.yaml").write_text(yaml.safe_dump({
        "course": {"id": "DEMO", "title": "演示课"}, "sessions": [],
    }, allow_unicode=True), encoding="utf-8")
    return root


def test_valid_outline_passes():
    errors, warnings = outline.validate_outline(valid_doc(), kps(), 2)
    assert errors == []
    assert warnings == []


def test_unknown_missing_duplicate_and_overlap_rejected():
    doc = valid_doc()
    doc["sessions"][0]["knowledge_points"] = ["KP-DEMO-404", "KP-DEMO-003"]
    doc["sessions"][1]["knowledge_points"] = ["KP-DEMO-003", "KP-DEMO-002"]
    doc["unassigned_knowledge_points"] = ["KP-DEMO-003", "KP-DEMO-999"]
    errors, _ = outline.validate_outline(doc, kps(), 2)
    text = "\n".join(errors)
    assert "不存在的 KP-DEMO-404" in text
    assert "未在大纲中登记去向：KP-DEMO-001" in text
    assert "重复：KP-DEMO-003" in text
    assert "重叠：KP-DEMO-003" in text
    assert "未知 ID：KP-DEMO-999" in text


def test_prerequisites_must_be_selected_and_earlier():
    doc = valid_doc()
    doc["sessions"][0]["knowledge_points"] = ["KP-DEMO-002"]
    doc["sessions"][1]["knowledge_points"] = ["KP-DEMO-001"]
    errors, _ = outline.validate_outline(doc, kps(), 2)
    assert any("排布早于先修" in error for error in errors)

    doc = valid_doc()
    doc["sessions"][0]["knowledge_points"] = ["KP-DEMO-002"]
    doc["sessions"][1]["knowledge_points"] = ["KP-DEMO-003"]
    doc["unassigned_knowledge_points"] = ["KP-DEMO-001"]
    errors, _ = outline.validate_outline(doc, kps(), 2)
    assert any("先修 KP-DEMO-001 未选入" in error for error in errors)


def test_session_ids_and_count_are_checked():
    doc = valid_doc()
    doc["sessions"][1]["id"] = "S03"
    errors, _ = outline.validate_outline(doc, kps(), 3)
    text = "\n".join(errors)
    assert "课节数应为 3" in text
    assert "课节 ID 必须连续" in text


def test_generate_dry_run_never_calls_model(tmp_path: Path):
    root = make_root(tmp_path)
    out = tmp_path / "task"

    def boom(*args, **kwargs):
        raise AssertionError("dry-run 不应调用模型")

    assert outline.generate(root, out, "大一零基础学生", 2, 45, 30, "能迁移应用",
                            dry_run=True, caller=boom) == 0
    assert (out / "outline-prompt.md").exists()
    assert not (out / "outline-draft.yaml").exists()
    assert "大一零基础学生" in (out / "outline-prompt.md").read_text(encoding="utf-8")


def test_generate_writes_candidate_without_touching_official_syllabus(tmp_path: Path):
    root = make_root(tmp_path)
    out = tmp_path / "task"
    before = (root / "course" / "syllabus.yaml").read_bytes()
    response = copy.deepcopy(valid_doc())

    def caller(prompt, system):
        assert "KP-DEMO-003" in prompt
        return yaml.safe_dump(response, allow_unicode=True), {"usage": {"total_tokens": 321}}

    assert outline.generate(root, out, "大一零基础学生", 2, 45, 30, "能迁移应用", caller=caller) == 0
    assert (root / "course" / "syllabus.yaml").read_bytes() == before
    assert yaml.safe_load((out / "outline-draft.yaml").read_text(encoding="utf-8")) == response
    assert "321 tokens" in (out / "outline-review.md").read_text(encoding="utf-8")
