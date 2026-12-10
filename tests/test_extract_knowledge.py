"""PDF 教材入口测试：书签、无书签采样与空扫描件保护（不调模型）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pypdf import PdfWriter

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import extract_knowledge  # noqa: E402


def _blank_pdf(path: Path, pages: int = 3) -> Path:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=612, height=792)
    with path.open("wb") as f:
        writer.write(f)
    return path


def test_pdf_uses_nested_bookmarks_and_physical_pages(tmp_path: Path):
    path = tmp_path / "book.pdf"
    writer = PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=612, height=792)
    chapter = writer.add_outline_item(title="第一章", page_number=0)
    writer.add_outline_item(title="第一节", page_number=1, parent=chapter)
    writer.add_outline_item(title="第二章", page_number=2)
    with path.open("wb") as f:
        writer.write(f)

    outline = extract_knowledge.parse_pdf(path)
    assert outline == "第一章 [P001]\n  第一节 [P002]\n第二章 [P003]"


def test_pdf_without_bookmarks_samples_pages(monkeypatch, capsys):
    class Page:
        def __init__(self, text):
            self.text = text

        def extract_text(self):
            return self.text

    class Reader:
        is_encrypted = False
        outline = []
        pages = [Page("第一页\n正文"), Page("第二页 正文")]

    monkeypatch.setattr("pypdf.PdfReader", lambda _: Reader())
    outline = extract_knowledge.parse_pdf(Path("fake.pdf"))
    assert "[P001] 第一页 正文" in outline
    assert "[P002] 第二页 正文" in outline
    assert "没有书签" in capsys.readouterr().out


def test_scanned_pdf_without_text_is_rejected(tmp_path: Path):
    path = _blank_pdf(tmp_path / "scan.pdf", pages=1)
    with pytest.raises(ValueError, match="扫描件请先 OCR"):
        extract_knowledge.parse_pdf(path)


def test_pdf_dry_run_writes_prompt_without_calling_model(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(extract_knowledge, "parse_pdf", lambda _: "第一章 [P001]")
    monkeypatch.setattr(extract_knowledge, "call_model",
                        lambda *a, **kw: (_ for _ in ()).throw(AssertionError("不该调模型")))
    rc = extract_knowledge.main([
        "--pdf", "book.pdf", "--course-name", "测试课", "--kp-prefix", "TST",
        "--out", str(tmp_path), "--dry-run",
    ])
    assert rc == 0
    assert "第一章 [P001]" in (tmp_path / "prompt.md").read_text(encoding="utf-8")
    assert not (tmp_path / "kp-draft.yaml").exists()
