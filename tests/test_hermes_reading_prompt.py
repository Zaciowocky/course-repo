from pathlib import Path
import sys

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "student" / "tutor"))
import hermes_tutor  # noqa: E402


def test_reading_overlay_prompt_omits_choice():
    brief = {"task": "overlay", "purpose": "读一页", "write": {"no_choice": True, "html_tags": ["p"]}}
    text = hermes_tutor.write_prompt(brief)
    assert "最后放一道单选练习" not in text
    assert "不要出选择题" in text
    assert "单选练习 {" not in text


def deck_brief(kind, **write):
    return {"task": "overlay", "purpose": "p", "write": {"deck": {"kind": kind, "tier": "gap"}, "html_tags": ["p", "ul"], **write}}


def test_deck_prompts_ask_for_their_own_format():
    text = hermes_tutor.write_prompt(deck_brief("insert_slide", no_choice=True, must_cover=[1, 2], objectives={1: "a", 2: "b"}))
    assert '"covers": [1, 2]' in text and "不出题" in text and "单选题" not in text
    pack = hermes_tutor.write_prompt(deck_brief("explain_pack", must_cover=[], questions=3, item_kind="diagnostic", is_transfer=False))
    assert "正好 3 道单选题" in pack and "item_kind 填 diagnostic" in pack and "is_transfer 填 false" in pack
    assert "要出迁移题" in hermes_tutor.write_prompt(deck_brief("explain_pack", questions=1, item_kind="followup", is_transfer=True))
    assert not any("{" + name + "}" in t for t in (text, pack) for name in ("tags", "covers", "questions", "item_kind", "transfer"))


def test_broken_json_is_asked_again_once():
    asked, answers = [], ['{"title": "a" "blocks": []}', '```json\n{"title": "a"}\n```']
    assert hermes_tutor.ask_json(lambda p: asked.append(p) or answers[len(asked) - 1], "出题") == {"title": "a"}
    assert len(asked) == 2 and "解析不了" in asked[1] and '"title": "a" "blocks"' in asked[1]
    with pytest.raises(ValueError):
        hermes_tutor.ask_json(lambda p: "不想写", "出题")


def test_chat_background_carries_the_slide():
    body = {"context": {"course_id": "LLM", "version": "v1", "kp_id": "KP-LLM-002", "hint_level": 0, "trigger": "ask"},
            "page": {"title": "它怎么闭嘴", "activity": None, "text": "撞上上限：max_tokens 到了就砍断"}}
    assert "max_tokens 到了就砍断" in hermes_tutor.background(body)
