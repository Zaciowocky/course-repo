"""s-push-v1 deck 课程的最小读取/替换工具（教师端复用）。

当前课程的文件形态：每个 PG 页是一个外壳 HTML，里面用
`<iframe src="...deck.html#pN">` 指向同一份 deck。新格式也允许
manifest 明确写 `deck: {file, api: s-push-v1}` 和每页 `slide`。

这里只做机械的“找到 deck / 找到对应幻灯片 / 换掉 h 的 HTML”，不改页面。
"""
from __future__ import annotations

import html
import pathlib
import re

import yaml

IFRAME = re.compile(r"<iframe[^>]*\ssrc=\"([^\"#]+\.html)#p(\d+)\"", re.I)
SLIDE = re.compile(r"S\.push\(\{p:(-?\d+)(?:,d:1)?,h:`(.*?)`\}\);", re.S)


class DeckError(ValueError):
    """这不是一个可识别的 deck 课程，或 deck 文件结构异常。"""


class DeckRef:
    def __init__(self, root: pathlib.Path, file: str, slides: dict[str, int]):
        self.root = root
        self.file = file
        self.slides = slides                 # page_id -> 从 1 开始的 slide 序号
        self.order = sorted(slides, key=slides.get)
        self.pages = {n: pid for pid, n in slides.items()}

    @property
    def path(self) -> pathlib.Path:
        return self.root / self.file

    def source(self) -> str:
        return self.path.read_text(encoding="utf8")

    def slide_no(self, page_id: str) -> int | None:
        return self.slides.get(page_id)

    def slide_html(self, page_id: str) -> str:
        n = self.slide_no(page_id)
        if not n:
            raise DeckError(f"页面 {page_id} 没有对应的 deck slide")
        source = self.source()
        matches = list(SLIDE.finditer(source))
        if n > len(matches):
            raise DeckError(f"deck 只有 {len(matches)} 张，找不到第 {n} 张")
        return matches[n - 1].group(2)

    def slide_texts(self) -> list[str]:
        texts = []
        for _, h in SLIDE.findall(self.source()):
            text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b.*?</\1>", " ", h, flags=re.S)))
            texts.append(re.sub(r"\s+", " ", text).strip())
        return texts


def detect(root: pathlib.Path) -> DeckRef | None:
    """识别课程里的 deck；不是 deck 课程返回 None。"""
    root = pathlib.Path(root).resolve()
    manifest_path = root / "materials" / "manifest.yaml"
    if not manifest_path.exists():
        return None
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8")) or {}
    pages = manifest.get("pages") or []
    deck_meta = manifest.get("deck")
    if isinstance(deck_meta, dict) and deck_meta.get("file") and all("slide" in p for p in pages):
        path = root / deck_meta["file"]
        if not path.is_relative_to(root) or not path.is_file():
            return None
        return DeckRef(root, deck_meta["file"], {p["id"]: int(p["slide"]) for p in pages})

    files, slides = set(), {}
    for page in pages:
        path = root / page["file"]
        if not path.is_file():
            return None
        m = IFRAME.search(path.read_text(encoding="utf8"))
        if not m:
            return None
        target = (path.parent / m.group(1)).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            return None
        files.add(target.relative_to(root).as_posix())
        slides[page["id"]] = int(m.group(2))
    if len(files) != 1 or len(set(slides.values())) != len(slides):
        return None
    return DeckRef(root, files.pop(), slides)


def replace_slide(source: str, slide_no: int, new_html: str) -> tuple[str, str]:
    """返回 (新 deck 源码, 旧 slide HTML)。其它 slide 必须完全不变。"""
    matches = list(SLIDE.finditer(source))
    if slide_no < 1 or slide_no > len(matches):
        raise DeckError(f"deck 有 {len(matches)} 张，找不到第 {slide_no} 张")
    old = matches[slide_no - 1].group(2)
    target = matches[slide_no - 1]
    out = source[:target.start(2)] + new_html + source[target.end(2):]
    after = list(SLIDE.finditer(out))
    if len(after) != len(matches):
        raise DeckError("替换后 deck 的幻灯片数量变了")
    for i, m in enumerate(after, 1):
        if i != slide_no and m.group(2) != matches[i - 1].group(2):
            raise DeckError(f"替换后第 {i} 张被意外改动")
    if len(out) <= 0:
        raise DeckError("deck 为空")
    return out, old
