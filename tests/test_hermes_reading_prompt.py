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


def test_code_in_answers_must_be_fenced():
    """页面靠 ``` 认出代码；这条只给提问和提示，不进全局人设（出题、写补充也用它，会混进 JSON）。"""
    assert "用 ``` 包起来" in asked_by() and "不必为了排版多写代码" in asked_by()
    assert "```" not in hermes_tutor.SOUL


def asked_by(**student):
    return hermes_tutor.background({"message": "没看懂", "student": student, "context": {
        "course_id": "LLM", "version": "v1", "kp_id": "KP-LLM-003", "hint_level": 0, "trigger": "ask"}})


def test_answer_follows_the_profile():
    text = asked_by(state="gap", goal="build", depth="deep", prior_self={"Python 编程": 3}, explain_pref=["example", "code"], not_helped=["example"],
                    misconceptions=["以为「记忆」发生在模型内部"], weak_prerequisites=["聊天模板与角色"], asked=[{"question": "记忆存在哪", "answer": None}])
    for part in ("有缺口", "能动手实现", "Python 编程 3", "优先用：代码。", "别用：例子", "以为「记忆」发生在模型内部", "「聊天模板与角色」", "记忆存在哪", "300 字以内"):
        assert part in text
    assert "优先举例子" not in text                                   # 学生说例子没用，就不再默认举例
    assert "已经掌握" in asked_by(state="transfer") and "优先举例子" in asked_by(state="transfer")


def test_no_profile_still_works():
    text = asked_by()
    assert "关于这个学生" not in text and "200 字以内回答，优先举例子" in text


def test_guessing_a_misconception_needs_its_meaning():
    """只给编码，学伴只能瞎猜：每个登记的误区要连意思一起给。"""
    text = hermes_tutor.meta_prompt({"message": "窗口做大不就行了？", "kp": {"misconceptions": {"MIS-LLM-003-02": "以为把窗口做大就能解决所有记忆问题"}}}, "不行")
    assert '"MIS-LLM-003-02": "以为把窗口做大就能解决所有记忆问题"' in text
    assert "null" in hermes_tutor.meta_prompt({"message": "这是什么"}, "图")       # 没登记误区也能拼
