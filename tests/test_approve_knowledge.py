"""完整知识点入库不机械排课，未选课节字段保持缺省。"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import jsonschema
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import approve_knowledge  # noqa: E402


def test_approve_knowledge_preserves_content_without_sessions(tmp_path: Path):
    draft = tmp_path / "kp-draft.yaml"
    draft.write_text(yaml.safe_dump({"knowledge_points": [{
        "id": "KP-DEMO-001", "title": "完整概念", "session": "S09", "core": True,
        "prerequisites": [], "difficulty": "入门", "objectives": ["能解释概念"],
        "assessment": "能独立完成解释", "source_pages": "P001-003",
        "misconceptions": [{"code": "MIS-DEMO-001-01", "name": "混淆概念"}],
    }]}, allow_unicode=True), encoding="utf-8")
    root = tmp_path / "course-root"
    assert approve_knowledge.approve(draft, root, "DEMO", "演示课", "测试教材") == 0
    knowledge_path = root / "course" / "knowledge" / "knowledge_points.yaml"
    doc = yaml.safe_load(knowledge_path.read_text(encoding="utf-8"))
    kp = doc["knowledge_points"][0]
    assert "session" not in kp and "core" not in kp
    assert kp["sources"] == ["SRC-001"]
    syllabus = yaml.safe_load((root / "course" / "syllabus.yaml").read_text(encoding="utf-8"))
    assert syllabus["sessions"] == []
    sources = yaml.safe_load((root / "course" / "knowledge" / "sources.yaml").read_text(encoding="utf-8"))
    assert str(sources["sources"][0]["fetched"]) == date.today().isoformat()
    schema = json.loads((Path(__file__).resolve().parent.parent / "contracts" / "knowledge.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(doc, schema)
