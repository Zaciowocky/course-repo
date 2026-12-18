"""通用 deck 文字抽取：静态兜底与 outline 渲染。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import deck_outline  # noqa: E402

DECK = """<!DOCTYPE html><html><head><title>测试放映课</title></head><body>
<div id="stage"></div>
<script>
S.push({p:-1,h:`<div><h1>第一张</h1><p>内容是模型。</p></div>`});
S.push({p:0,d:1,h:`<div><h2>第二张</h2><p>内容是系统。</p></div>`});
</script></body></html>"""


def test_static_outline_reads_titles_and_text(tmp_path):
    path = tmp_path / "deck.html"
    path.write_text(DECK, encoding="utf-8")
    slides = deck_outline.static_outline(path)
    assert [s["n"] for s in slides] == [1, 2]
    assert slides[0]["title"] == "第一张"
    assert "内容是模型" in slides[0]["text"]
    assert slides[1]["title"] == "第二张"
    assert slides[1]["source"] == "static"


def test_extract_falls_back_when_browser_fails(tmp_path, monkeypatch):
    path = tmp_path / "deck.html"
    path.write_text(DECK, encoding="utf-8")

    def boom(p):
        raise RuntimeError("no browser")

    monkeypatch.setattr(deck_outline, "browser_outline", boom)
    slides, mode = deck_outline.extract(path, browser=True)
    assert mode == "static" and len(slides) == 2


def test_render_outline_has_slide_headers():
    text = deck_outline.render_outline(
        [{"n": 1, "title": "第一张", "text": "正文"}], "测试课")
    assert "# 课程：测试课" in text
    assert "===== 第 1 页 | 标题：第一张 =====" in text
    assert "正文" in text
