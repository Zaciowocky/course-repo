"""deck 课程的单页修订：只改 deck.html 对应 slide，失败时 deck 不动。"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import revise_page  # noqa: E402
from deck_course import SLIDE  # noqa: E402

DECK = """<!DOCTYPE html><html><head><title>Deck</title></head><body>
<script>
S.push({p:-1,h:`<div>one</div>`});
S.push({p:0,d:1,h:`<div>two</div>`});
</script>
</body></html>"""

WRAPPER = """<!DOCTYPE html><html><body>
<iframe src="../chatgpt/deck.html#p{n}"></iframe>
</body></html>"""

INFO = {"model": "test-model", "usage": {}}


def make_course(root: Path) -> None:
    (root / "materials" / "S01").mkdir(parents=True)
    (root / "materials" / "chatgpt").mkdir()
    (root / "materials" / "chatgpt" / "deck.html").write_text(DECK, encoding="utf-8")
    for n in (1, 2):
        (root / "materials" / "S01" / f"pg-{n:03d}.html").write_text(WRAPPER.format(n=n), encoding="utf-8")
    (root / "materials" / "manifest.yaml").write_text(yaml.safe_dump({
        "version": "0.1.0",
        "pages": [
            {"id": f"PG-S01-00{n}", "file": f"materials/S01/pg-{n:03d}.html",
             "kp": "KP-DECK-001", "slots": [f"NODE-S01-00{n}"]} for n in (1, 2)],
    }), encoding="utf-8")


def caller_with(html: str):
    return lambda brief, system=None: (html, INFO)


def test_deck_slide_revision_edits_only_target_slide(tmp_path, monkeypatch):
    make_course(tmp_path)
    monkeypatch.setattr(revise_page, "run_verify", lambda out, root: [])
    wrapper = (tmp_path / "materials/S01/pg-001.html").read_text(encoding="utf-8")
    rc = revise_page.revise(tmp_path, "PG-S01-001", "把第一张讲清楚",
                            caller=caller_with('<div class="body">NEW</div>'))
    assert rc == 0
    deck = (tmp_path / "materials/chatgpt/deck.html").read_text(encoding="utf-8")
    slides = [m.group(2) for m in SLIDE.finditer(deck)]
    assert slides == ['<div class="body">NEW</div>', '<div>two</div>']
    assert (tmp_path / "materials/S01/pg-001.html").read_text(encoding="utf-8") == wrapper
    backup = next((tmp_path / "materials/_history").glob("deck-PG-S01-001-*.html"))
    assert backup.read_text(encoding="utf-8") == DECK


def test_deck_slide_revision_rejects_template_breaking_html(tmp_path, monkeypatch):
    make_course(tmp_path)
    monkeypatch.setattr(revise_page, "run_verify", lambda out, root: [])
    rc = revise_page.revise(tmp_path, "PG-S01-001", "改",
                            caller=caller_with('<div>bad ` backtick</div>'))
    assert rc == 1
    assert (tmp_path / "materials/chatgpt/deck.html").read_text(encoding="utf-8") == DECK
    assert not (tmp_path / "materials/_history").exists()


def test_deck_slide_revision_rolls_back_on_verify_failure(tmp_path, monkeypatch):
    make_course(tmp_path)
    monkeypatch.setattr(revise_page, "run_verify", lambda out, root: ["模拟质检失败"])
    rc = revise_page.revise(tmp_path, "PG-S01-002", "改第二张",
                            caller=caller_with('<div>NEW</div>'))
    assert rc == 1
    assert (tmp_path / "materials/chatgpt/deck.html").read_text(encoding="utf-8") == DECK
    assert list((tmp_path / "materials/_history").glob("deck-PG-S01-002-*.html"))
