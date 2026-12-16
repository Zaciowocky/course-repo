from pathlib import Path
import sys

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "student" / "tutor"))
import hermes_tutor  # noqa: E402


def test_reading_overlay_prompt_omits_choice():
    brief = {"task": "overlay", "purpose": "读一页", "write": {"no_choice": True, "html_tags": ["p"]}}
    text = hermes_tutor.write_prompt(brief)
    assert "最后放一道单选练习" not in text
    assert "不要出选择题" in text
    assert "单选练习 {" not in text
