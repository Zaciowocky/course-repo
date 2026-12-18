"""从 s-push-v1 的 deck.html 抽出每张幻灯片的标题与文字。

有 Playwright 时可以在真实浏览器里逐页 show()，同时读取画布上 fillText 画出的
文字（有些页的知识点主要靠 canvas 呈现）；没有 Playwright 或浏览器启动失败时，
退化为直接解析 S.push 里的 HTML 文字。
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys

from deck_course import SLIDE

TAG = re.compile(r"<[^>]+>")
TITLE = re.compile(r"<(h1|h2)\b[^>]*>(.*?)</\1>", re.I | re.S)


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def _title_from_fragment(fragment: str) -> str:
    m = TITLE.search(fragment)
    return clean_text(TAG.sub(" ", m.group(2))) if m else ""


def deck_title(path: pathlib.Path) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", pathlib.Path(path).read_text(encoding="utf-8"),
                  re.I | re.S)
    return clean_text(TAG.sub(" ", m.group(1))) if m else ""


def static_outline(path: pathlib.Path) -> list[dict]:
    source = pathlib.Path(path).read_text(encoding="utf-8")
    slides = []
    for n, m in enumerate(SLIDE.finditer(source), 1):
        fragment = m.group(2)
        text = clean_text(TAG.sub(" ", re.sub(r"<(script|style)\b.*?</\1>", " ",
                                              fragment, flags=re.I | re.S)))
        title = _title_from_fragment(fragment)
        slides.append({"n": n, "title": title or f"第 {n} 页", "text": text, "source": "static"})
    if not slides:
        raise ValueError("deck 里没有找到 S.push({p:...,h:...}) 幻灯片")
    return slides


def browser_outline(path: pathlib.Path) -> list[dict]:
    """真实翻页 + 画布文字；缺少 Playwright/浏览器时抛出异常，由调用方兜底。"""
    from playwright.sync_api import sync_playwright

    result = []
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception:
            browser = pw.chromium.launch(channel="msedge")
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.goto(pathlib.Path(path).resolve().as_uri(), wait_until="load")
            page.wait_for_timeout(300)
            count = page.evaluate("() => (typeof S !== 'undefined' && S.length) || 0")
            if not count:
                raise ValueError("deck 里没有发现可翻页的 S 数组")
            if not page.evaluate("() => typeof show === 'function'"):
                raise ValueError("deck 里没有可调用的 show(i) 翻页函数")
            for i in range(count):
                row = page.evaluate(
                    """async (i) => {
                      const old = CanvasRenderingContext2D.prototype.fillText;
                      const drawn = [];
                      CanvasRenderingContext2D.prototype.fillText = function(t, ...rest) {
                        if (t !== undefined && t !== null) drawn.push(String(t));
                        return old.apply(this, [t, ...rest]);
                      };
                      try {
                        if (typeof show === 'function') show(i);
                      } finally {
                        await new Promise(r => setTimeout(r, 150));
                        CanvasRenderingContext2D.prototype.fillText = old;
                      }
                      const stage = document.querySelector('#stage') || document.body;
                      const h = stage.querySelector('h1, h2');
                      const slide = (typeof S !== 'undefined' && S[i]) || {};
                      const sec = (typeof P !== 'undefined' && slide.p >= 0 && P[slide.p]) || '';
                      return {
                        title: h ? (h.innerText || h.textContent || '') : '',
                        text: stage.innerText || stage.textContent || '',
                        drawn: [...new Set(drawn)],
                        section: sec,
                        p: slide.p,
                      };
                    }""", i)
                title = clean_text(row.get("title") or "") or f"第 {i + 1} 页"
                text = clean_text(row.get("text") or "")
                drawn = row.get("drawn") or []
                if drawn:
                    text += "\n画布文字（JS 绘制）：" + " | ".join(drawn)
                result.append({"n": i + 1, "title": title, "text": text,
                               "source": "browser", "section": row.get("section") or ""})
        finally:
            browser.close()
    return result


def extract(path: pathlib.Path, browser: bool = True) -> tuple[list[dict], str]:
    """返回 (slides, 实际模式)。browser 模式失败时打印原因并静态兜底。"""
    if browser:
        try:
            return browser_outline(path), "browser"
        except Exception as exc:
            print(f"浏览器抽文字失败，改用静态解析：{type(exc).__name__}: {exc}", file=sys.stderr)
    return static_outline(path), "static"


def render_outline(slides: list[dict], course_title: str = "") -> str:
    lines = []
    if course_title:
        lines += [f"# 课程：{course_title}", ""]
    for row in slides:
        section = f" | 分区：{row['section']}" if row.get("section") else ""
        lines += [f"===== 第 {row['n']} 页{section} | 标题：{row['title']} =====",
                  row.get("text") or "", ""]
    return "\n".join(lines)


def write_outline(deck: pathlib.Path, out_dir: pathlib.Path,
                  browser: bool = True, course_title: str = "") -> tuple[list[dict], str]:
    slides, mode = extract(deck, browser=browser)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "outline.json").write_text(json.dumps({
        "deck": deck.name, "course_title": course_title or deck_title(deck),
        "extraction": mode, "slides": slides,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "outline.txt").write_text(
        render_outline(slides, course_title or deck_title(deck)), encoding="utf-8")
    return slides, mode


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="从 HTML deck 抽每页文字")
    ap.add_argument("--deck", required=True, type=pathlib.Path)
    ap.add_argument("--out-dir", required=True, type=pathlib.Path)
    ap.add_argument("--static-text", action="store_true", help="不启浏览器，只解析 HTML 文字")
    args = ap.parse_args(argv)
    slides, mode = extract(args.deck, browser=not args.static_text)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "outline.json").write_text(json.dumps({"slides": slides}, ensure_ascii=False, indent=2),
                                              encoding="utf-8")
    print(f"{len(slides)} 页（{mode}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
