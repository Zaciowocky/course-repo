"""courseware-style：风格规范存在、被生成器注入、被材料生成 Skill 引用。"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import generate_page  # noqa: E402


def test_style_spec_has_tokens_and_rules():
    spec = (REPO / "skills" / "courseware-style" / "style-spec.md").read_text(encoding="utf-8")
    assert "--purple:#5a4fce" in spec
    assert "--paper:#f6f5f0" in spec
    assert "course:answer" in spec
    assert "data-node-id" in spec
    assert "720px" in spec


def test_generator_injects_style_spec():
    assert "课件页视觉规范" in generate_page.SYSTEM_PROMPT
    assert "#5a4fce" in generate_page.SYSTEM_PROMPT
    # 基础职责仍在，不能被风格挤掉
    assert "三段式结构" in generate_page.SYSTEM_PROMPT


def test_material_generator_references_style_skill():
    text = (REPO / "skills" / "course-material-generator" / "SKILL.md").read_text(encoding="utf-8")
    assert "courseware-style" in text
    assert "version: 0.2.0" in text
    readme = (REPO / "skills" / "README.md").read_text(encoding="utf-8")
    assert "courseware-style/" in readme
