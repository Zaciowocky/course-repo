"""从已审核课程生成放映 deck：逐知识点出片、自动对应知识点、包装页和课程质检。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import generate_deck  # noqa: E402
from deck_course import SLIDE, detect as detect_deck  # noqa: E402

COURSE = {
    "version": "0.1.0",
    "course": {"id": "LLM", "title": "测试放映课", "version": "0.1.0", "mode": "normal"},
    "sessions": [
        {"id": "S01", "title": "第一节 模型", "knowledge_points": ["KP-LLM-001", "KP-LLM-002"]},
        {"id": "S02", "title": "第二节 系统", "knowledge_points": ["KP-LLM-003"]},
    ],
}

KPS = [
    {"id": "KP-LLM-001", "title": "模型只是零件", "session": "S01", "prerequisites": [],
     "difficulty": "入门", "objectives": ["解释模型与系统的区别"],
     "assessment": "能用自己的话说明模型与系统的区别", "core": True,
     "sources": ["SRC-001"], "misconceptions": [{"code": "MIS-LLM-001-01", "name": "把模型当系统"}]},
    {"id": "KP-LLM-002", "title": "对话是拼出来的", "session": "S01", "prerequisites": [],
     "difficulty": "入门", "objectives": ["说明聊天模板的作用"],
     "assessment": "能解释角色和模板的关系", "core": True,
     "sources": ["SRC-001"], "misconceptions": []},
    {"id": "KP-LLM-003", "title": "检索与工具", "session": "S02", "prerequisites": [],
     "difficulty": "进阶", "objectives": ["区分检索和工具调用"],
     "assessment": "能区分检索和工具调用", "core": True,
     "sources": ["SRC-001"], "misconceptions": []},
]

SLIDE_TEXT = (
    '<div class="tag"><span class="num">01</span><span class="txt">引入</span>'
    '<div class="rule"></div></div><div class="body-wrap"><h1>一张幻灯片</h1>'
    '<p class="body">这是用于测试的幻灯片内容，文字足够长，能够通过最少字数检查。</p></div>'
)


def make_course(root: Path) -> None:
    (root / "course" / "knowledge").mkdir(parents=True)
    (root / "materials").mkdir()
    (root / "course" / "syllabus.yaml").write_text(
        yaml.safe_dump(COURSE, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (root / "course" / "knowledge" / "knowledge_points.yaml").write_text(
        yaml.safe_dump({"version": "0.1.0", "knowledge_points": KPS}, allow_unicode=True,
                       sort_keys=False), encoding="utf-8")
    (root / "course" / "knowledge" / "sources.yaml").write_text(yaml.safe_dump({
        "version": "0.1.0", "sources": [{
            "id": "SRC-001", "title": "测试来源", "kind": "course", "tier": "指定",
            "publisher": "课程组", "url": "local", "fetched": "2026-12-18",
            "applies_to": [k["id"] for k in KPS], "usage": "测试",
        }],
    }, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (root / "materials" / "manifest.yaml").write_text("version: 0.1.0\npages: []\n", encoding="utf-8")


def fake_caller(brief: str, system=None):
    return json.dumps([
        {"title": "概念", "html": SLIDE_TEXT},
        {"title": "展开", "html": SLIDE_TEXT.replace("一张幻灯片", "展开一张")},
    ], ensure_ascii=False), {"model": "fake", "usage": {}}


def test_generate_deck_writes_deck_pages_and_mapping(tmp_path):
    make_course(tmp_path)
    rc = generate_deck.generate(tmp_path, slides_per_kp=2, yes=True, replace=False,
                                caller=fake_caller)
    assert rc == 0
    deck = (tmp_path / "materials" / "deck" / "deck.html").read_text(encoding="utf-8")
    assert len(SLIDE.findall(deck)) == 6
    assert "const P=[\"第一节 模型\", \"第二节 系统\"]" in deck
    assert "S.push({p:0,h:" in deck and "S.push({p:1,h:" in deck

    pages = sorted((tmp_path / "materials").glob("S*/pg-*.html"))
    assert [p.name for p in pages] == ["pg-001.html", "pg-002.html", "pg-003.html",
                                       "pg-004.html", "pg-001.html", "pg-002.html"]
    # 每课节页号从 1 重新开始；每个包装页指向各自 slide。
    s01 = sorted((tmp_path / "materials" / "S01").glob("pg-*.html"))
    s02 = sorted((tmp_path / "materials" / "S02").glob("pg-*.html"))
    assert len(s01) == 4 and len(s02) == 2
    assert 'src="../deck/deck.html#p1"' in s01[0].read_text(encoding="utf-8")
    assert 'src="../deck/deck.html#p5"' in s02[0].read_text(encoding="utf-8")
    assert "data-node-id=\"NODE-S02-001\"" in s02[0].read_text(encoding="utf-8")

    manifest = yaml.safe_load((tmp_path / "materials" / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["mode"] == "reading"
    assert len(manifest["pages"]) == 6
    assert [p["id"] for p in manifest["pages"]] == [
        "PG-S01-001", "PG-S01-002", "PG-S01-003", "PG-S01-004",
        "PG-S02-001", "PG-S02-002",
    ]
    ref = detect_deck(tmp_path)
    assert ref is not None and len(ref.slides) == 6
    mapping = yaml.safe_load(
        (tmp_path / "materials" / "deck" / "_gen" / "mapping.yaml").read_text(encoding="utf-8"))
    assert [p["slide"] for p in mapping["pages"]] == list(range(1, 7))
    assert mapping["pages"][-1]["page_id"] == "PG-S02-002"
    assert yaml.safe_load((tmp_path / "course" / "syllabus.yaml").read_text(encoding="utf-8"))[
               "course"]["mode"] == "reading"


def test_preview_does_not_call_model(tmp_path):
    make_course(tmp_path)

    def boom(*args, **kwargs):
        raise AssertionError("预览不应调用模型")

    assert generate_deck.generate(tmp_path, yes=False, caller=boom) == 0
    assert not (tmp_path / "materials" / "deck" / "deck.html").exists()


def test_invalid_model_output_leaves_course_untouched(tmp_path):
    make_course(tmp_path)

    def bad(brief: str, system=None):
        return json.dumps([{"title": "坏", "html": "<script>alert(1)</script>"}]), {"model": "bad"}

    assert generate_deck.generate(tmp_path, yes=True, caller=bad, attempts=1) == 1
    assert not (tmp_path / "materials" / "deck" / "deck.html").exists()


def test_parse_slides_accepts_fenced_json_and_rejects_wrong_count():
    raw = "```json\n" + json.dumps([{"title": "a", "html": SLIDE_TEXT}], ensure_ascii=False) + "\n```"
    slides = generate_deck.parse_slides(raw, 1)
    assert slides[0]["title"] == "a"
    try:
        generate_deck.parse_slides(raw, 2)
    except generate_deck.DeckGenError:
        pass
    else:
        raise AssertionError("wrong slide count should fail")


def test_parse_slides_rejects_script_in_slide():
    raw = json.dumps([{"title": "x", "html": "<script>alert(1)</script>"},
                      {"title": "y", "html": SLIDE_TEXT}], ensure_ascii=False)
    with pytest.raises(generate_deck.DeckGenError):
        generate_deck.parse_slides(raw, 2)


def test_static_flow_component_is_in_deck_prompt_and_template():
    skeleton = (Path(__file__).resolve().parent.parent / "tools" / "deck_slide_skeleton.md").read_text(
        encoding="utf-8")
    template = (Path(__file__).resolve().parent.parent / "tools" / "templates" / "deck.html").read_text(
        encoding="utf-8")
    assert "flow-node" in skeleton
    assert ".flow{" in template
