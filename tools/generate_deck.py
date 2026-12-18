#!/usr/bin/env python3
"""把已审核的课程知识点/大纲生成为放映课件（deck）。

流程：
  已审核课程（course/knowledge + course/syllabus）
    → 逐知识点调用 COURSE_GEN_* 模型
    → 得到 JSON 中的若干张幻灯片 HTML
    → 套进 tools/templates/deck.html，按 S.push 登记，P 用课节标题
    → 生成每个 slide 的阅读外壳页（data-kp 自动对应知识点）
    → build_manifest / check_course / check_pages

默认写回 --root 课程本身；不改变知识点和大纲内容，只把 syllabus.course.mode
改为 reading，并把 materials 里的放映材料替换为生成的 deck + 包装页。

模型配置沿用 generate_page.py：COURSE_GEN_BASE_URL / COURSE_GEN_API_KEY /
COURSE_GEN_MODEL / COURSE_GEN_PROXY / COURSE_GEN_TIMEOUT。没有 key 时不会偷偷
调用任何替身，直接报错。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

from generate_page import call_model

REPO = Path(__file__).resolve().parents[1]
TEMPLATE = REPO / "tools" / "templates" / "deck.html"
SKELETON = REPO / "tools" / "deck_slide_skeleton.md"
TAG = re.compile(r"<[^>]+>")
HEADING = re.compile(r"<(h1|h2)\b[^>]*>(.*?)</\1>", re.I | re.S)
DANGEROUS = [
    (re.compile(r"<script\b", re.I), "不允许 script"),
    (re.compile(r"</script", re.I), "不允许 </script>"),
    (re.compile(r"<style\b", re.I), "不允许 style 标签"),
    (re.compile(r"<link\b", re.I), "不允许 link 标签"),
    (re.compile(r"<iframe\b", re.I), "不允许 iframe"),
    (re.compile(r"<img\b", re.I), "不允许图片"),
    (re.compile(r"<object\b|<embed\b", re.I), "不允许嵌入对象"),
    (re.compile(r"\son[a-z]+\s*=", re.I), "不允许事件处理属性"),
    (re.compile(r"javascript:", re.I), "不允许 javascript: URL"),
    (re.compile(r"<!doctype\b|<html\b|<head\b|<body\b|</html>", re.I), "只输出单张幻灯片的片段"),
]
SYSTEM_PROMPT = (
    "你是教学幻灯片生成器。严格按用户给出的《放映幻灯片骨架规范》输出 JSON 数组，"
    "每个元素只含 title 和 html；只输出 JSON，不要解释、不要 Markdown 代码围栏。"
    "不写交互脚本，不依赖任何外部资源。"
)
try:
    SYSTEM_PROMPT += "\n\n" + SKELETON.read_text(encoding="utf-8")
except OSError:
    pass


class DeckGenError(RuntimeError):
    """生成前置条件或模型输出不合格。"""


def _load_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise DeckGenError(f"读不到 {path}") from exc
    except yaml.YAMLError as exc:
        raise DeckGenError(f"{path} 不是合法 YAML：{exc}") from exc
    return data or {}


def load_plan(root: Path) -> tuple[dict, list[dict]]:
    syllabus = _load_yaml(root / "course" / "syllabus.yaml")
    kp_doc = _load_yaml(root / "course" / "knowledge" / "knowledge_points.yaml")
    by_id = {kp["id"]: kp for kp in kp_doc.get("knowledge_points") or []}
    sessions = []
    for session in syllabus.get("sessions") or []:
        kps = []
        for kid in session.get("knowledge_points") or []:
            if kid not in by_id:
                raise DeckGenError(f"大纲里的知识点 {kid} 不在 knowledge_points.yaml 中")
            kps.append(by_id[kid])
        sessions.append({"id": session["id"], "title": session.get("title") or session["id"],
                         "kps": kps})
    if not sessions or not any(s["kps"] for s in sessions):
        raise DeckGenError("大纲里没有可生成的知识点；先完成审核大纲")
    return syllabus, sessions


def _slide_role(count: int) -> str:
    if count == 1:
        return "用一张把核心概念、一个具体例子和一个常见误区讲清楚。"
    if count == 2:
        return ("第 1 张负责抛出问题/给出核心概念与直觉；第 2 张负责展开机制、一个例子和"
                "一个误区对比。两张不要只是换一种说法，信息要互补。")
    return (f"用 {count} 张层层推进：前几张建立概念与例子，后几张做机制拆解、误区对比或迁移应用；"
            "每张只讲一个重点，最后一张收束。")


def _source_line(kp: dict, sources: dict[str, dict]) -> str:
    refs = [s for s in kp.get("sources") or [] if s]
    bits = []
    for sid in refs:
        title = (sources.get(sid) or {}).get("title") or ""
        bits.append(f"{sid}（{title}）" if title else sid)
    return "；".join(bits) or "（未标注）"


def build_brief(meta: dict, session: dict, kp: dict, sources: dict[str, dict], count: int) -> str:
    objectives = "\n".join(f"- {o}" for o in kp.get("objectives") or [])
    misconceptions = "\n".join(
        f"- {m.get('code')}：{m.get('name')}" for m in kp.get("misconceptions") or []) or "（无）"
    prereq = "、".join(kp.get("prerequisites") or []) or "无"
    return f"""# 单次生成：为知识点写 {count} 张放映幻灯片

课程：{meta.get('course_title', '')}（{meta.get('course_id', '')}）
课节：{session['id']} {session['title']}
知识点：{kp['id']} {kp['title']}
难度：{kp.get('difficulty', '未标注')}；核心：{'是' if kp.get('core', True) else '否'}
先修：{prereq}
来源：{_source_line(kp, sources)}

## 教学目标
{objectives or '- （未标注）'}

## 验收标准
{kp.get('assessment') or '（未标注）'}

## 要防的误区
{misconceptions}

## 本次要求
- 输出 {count} 张幻灯片。{_slide_role(count)}
- 必须覆盖上面的教学目标；有误区时至少在一张里点出并纠正其中一个。
- 使用《放映幻灯片骨架规范》里的组件与 class；不要用 canvas、图片、脚本或网络。
- 只输出长度为 {count} 的 JSON 数组；每项形如 {{"title": "本张标题", "html": "HTML 片段"}}。
- 不要输出代码围栏、解释、S.push 或整份 HTML。幻灯片里的代码示例用 <pre class="code"> 或 <code>，不要用反引号。
"""


def _extract_json(raw: str):
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json|JSON)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    dec = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch not in "[{":
            continue
        try:
            value, _ = dec.raw_decode(text[i:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and isinstance(value.get("slides"), list):
            return value["slides"]
        if isinstance(value, list):
            return value
    raise DeckGenError("模型没有返回可解析的 JSON 数组")


def _visible_text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", re.sub(
        r"<(script|style)\b.*?</\1>", " ", fragment, flags=re.I | re.S)))).strip()


def _slide_problems(fragment: str) -> list[str]:
    problems = []
    if not isinstance(fragment, str) or not fragment.strip():
        return ["幻灯片 HTML 为空"]
    if "`" in fragment:
        problems.append("出现了反引号，会破坏 deck 模板字符串")
    if "${" in fragment:
        problems.append("出现了 ${...}，会破坏 deck 模板字符串")
    if re.search(r'<div\s+class=["\']slide\b', fragment, re.I):
        problems.append("不要把外层 slide div 写进片段")
    for pattern, message in DANGEROUS:
        if pattern.search(fragment):
            problems.append(message)
    if len(_visible_text(fragment)) < 20:
        problems.append("文字太少，无法构成一张有效幻灯片")
    return problems


def parse_slides(raw: str, expected: int) -> list[dict]:
    data = _extract_json(raw)
    if len(data) != expected:
        raise DeckGenError(f"要求 {expected} 张，模型返回 {len(data)} 张")
    slides = []
    for item in data:
        if not isinstance(item, dict):
            raise DeckGenError("JSON 数组里有一项不是对象")
        fragment = item.get("html")
        if not isinstance(fragment, str):
            raise DeckGenError("JSON 项缺少 html 字符串")
        fragment = fragment.strip()
        problems = _slide_problems(fragment)
        if problems:
            raise DeckGenError("幻灯片自检未通过：" + "；".join(problems))
        title = str(item.get("title") or "").strip()
        if not title:
            m = HEADING.search(fragment)
            title = _visible_text(m.group(2)) if m else ""
        title = _visible_text(title) or "未命名幻灯片"
        slides.append({"title": title, "html": fragment})
    return slides


def _escaped_template_literal(fragment: str) -> str:
    # h 是 JS 模板字符串；反引号和 ${ 已在校验里禁掉。转义反斜杠以保留代码/正则原貌。
    return fragment.replace("\\", "\\\\")


def render_deck(course_title: str, sessions: list[dict], slides: list[dict]) -> str:
    template = TEMPLATE.read_text(encoding="utf-8")
    if "__TITLE__" not in template or "__SECTIONS__" not in template or "__SLIDES__" not in template:
        raise DeckGenError("deck 模板缺少占位符")
    sections = json.dumps([s["title"] for s in sessions], ensure_ascii=False).replace("</", "<\\/")
    pushes = "\n".join(
        "S.push({{p:{},h:`{}`}});".format(s["session_index"], _escaped_template_literal(s["html"]))
        for s in slides
    )
    return (template.replace("__TITLE__", html.escape(course_title))
            .replace("__SECTIONS__", sections)
            .replace("<!-- __SLIDES__ -->", f"<script>\n{pushes}\n</script>"))


WRAPPER = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} · {course_title}</title>
<style>
html, body {{ margin: 0; padding: 0; background: #AFBAC9; }}
body {{ min-height: 100vh; overflow-y: auto; padding-bottom: 76px; }}
.reading-stage {{ display: block; width: 100vw; height: 100vh; min-height: 720px; }}
.reading-stage iframe {{ display: block; width: 100%; height: 100%; border: 0; }}
</style>
</head>
<body data-kp="{kp}">
<!-- pg: {page_id} kp: {kp} kps: {kp} -->
<section class="reading-stage" data-node-id="{node_id}" data-kp="{kp}">
<iframe src="../deck/deck.html#p{n}" title="第 {n} 页：{title}"></iframe>
</section>
</body>
</html>
"""


def _wrapper(title: str, course_title: str, page_id: str, kp: str, node_id: str, n: int) -> str:
    return WRAPPER.format(title=html.escape(title, quote=True),
                          course_title=html.escape(course_title, quote=True), page_id=page_id,
                          kp=kp, node_id=node_id, n=n)


def _run_checks(root: Path) -> list[str]:
    errors = []
    for script in ("build_manifest.py", "check_course.py", "check_pages.py"):
        proc = subprocess.run([sys.executable, str(REPO / "tools" / script), "--root", str(root)],
                              cwd=REPO, capture_output=True, text=True, encoding="utf-8",
                              errors="replace")
        if proc.returncode != 0:
            errors.append(f"{script} 未通过：\n{proc.stdout}\n{proc.stderr}")
    return errors


def _old_materials(root: Path) -> list[Path]:
    materials = root / "materials"
    files = list(materials.glob("S*/pg-*.html")) if materials.exists() else []
    deck = materials / "deck" / "deck.html"
    if deck.exists():
        files.append(deck)
    return sorted(set(files))


def _backup_files(root: Path, files: list[Path], stamp: str) -> list[tuple[Path, Path]]:
    history = root / "materials" / "_history" / f"deck-gen-{stamp}"
    moved = []
    for path in files:
        rel = path.relative_to(root / "materials")
        dest = history / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(dest))
        moved.append((path, dest))
    return moved


def _restore_files(moved: list[tuple[Path, Path]]) -> None:
    for original, backup in reversed(moved):
        original.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(backup), str(original))


def generate(root: Path, slides_per_kp: int = 2, yes: bool = False, replace: bool = False,
             attempts: int = 2, caller=call_model) -> int:
    root = Path(root).resolve()
    if slides_per_kp < 1:
        print("错误：--slides-per-kp 至少为 1", file=sys.stderr)
        return 1
    try:
        syllabus, sessions = load_plan(root)
    except DeckGenError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    meta = syllabus.get("course") or {}
    old = _old_materials(root)
    plan = [(si, s, kp) for si, s in enumerate(sessions) for kp in s["kps"]]
    total = len(plan) * slides_per_kp
    print(f"== 生成放映课件（{meta.get('title', '')} / {meta.get('id', '')}）==")
    print(f"{len(sessions)} 个课节、{len(plan)} 个知识点、每点 {slides_per_kp} 张，预计 {total} 张")
    for si, session, kp in plan:
        print(f"  {session['id']}  {kp['id']}  {kp['title']}")
    if old and not replace:
        print("错误：materials 里已有页面或 deck；确认要重生成时加 --replace（旧文件会备份到 "
              "materials/_history/deck-gen-*）", file=sys.stderr)
        return 1
    if not yes:
        print("\n（未加 --yes，只展示计划，未调用模型）")
        return 0

    sources = {}
    if (root / "course" / "knowledge" / "sources.yaml").exists():
        sources = {s["id"]: s for s in
                   _load_yaml(root / "course" / "knowledge" / "sources.yaml").get("sources") or []}

    all_slides = []
    for idx, (si, session, kp) in enumerate(plan, 1):
        brief = build_brief(meta, session, kp, sources, slides_per_kp)
        slides = None
        last_error = ""
        for attempt in range(1, attempts + 1):
            try:
                raw, info = caller(brief, system=SYSTEM_PROMPT)
            except Exception as exc:
                print(f"模型调用失败（{kp['id']} 第 {attempt}/{attempts} 次）：{exc}", file=sys.stderr)
                last_error = f"{type(exc).__name__}: {exc}"
                if isinstance(exc, RuntimeError) and "COURSE_GEN_API_KEY" in str(exc):
                    break
                continue
            try:
                slides = parse_slides(raw, slides_per_kp)
                break
            except DeckGenError as exc:
                last_error = str(exc)
                print(f"输出自检未通过（{kp['id']} 第 {attempt}/{attempts} 次）：{exc}", file=sys.stderr)
        if slides is None:
            print(f"错误：{kp['id']} 生成失败；课程未修改。{last_error}", file=sys.stderr)
            return 1
        for slide in slides:
            all_slides.append({**slide, "session": session["id"], "session_index": si,
                               "kp": kp["id"], "n": len(all_slides) + 1})
        print(f"[{idx}/{len(plan)}] {kp['id']} -> {len(slides)} 张")

    if len(all_slides) != total:
        print(f"错误：实际生成 {len(all_slides)} 张，与计划 {total} 张不一致；课程未修改", file=sys.stderr)
        return 1

    # 让每课节内的页号从 1 开始；同时建立 slide→page 的自动映射。
    seq, pages = {}, []
    for slide in all_slides:
        session = slide["session"]
        seq[session] = seq.get(session, 0) + 1
        slide["page_seq"] = seq[session]
        slide["page_id"] = f"PG-{session}-{seq[session]:03d}"
        slide["node_id"] = f"NODE-{session}-{seq[session]:03d}"
        pages.append(slide)

    stamp = time.strftime("%Y%m%d-%H%M%S")
    moved = []
    new_files = []
    old_manifest = root / "materials" / "manifest.yaml"
    old_manifest_text = old_manifest.read_text(encoding="utf-8") if old_manifest.exists() else None
    syllabus_path = root / "course" / "syllabus.yaml"
    old_syllabus_text = syllabus_path.read_text(encoding="utf-8")
    try:
        if old:
            moved = _backup_files(root, old, stamp)
        deck_path = root / "materials" / "deck" / "deck.html"
        deck_path.parent.mkdir(parents=True, exist_ok=True)
        deck_text = render_deck(meta.get("title", ""), sessions, pages)
        deck_path.write_text(deck_text, encoding="utf-8")
        new_files.append(deck_path)
        # 更新 syllabus 的模式：放映课是 reading（不要求 ACT）。
        syllabus.setdefault("course", {})["mode"] = "reading"
        syllabus_path.write_text(yaml.safe_dump(syllabus, allow_unicode=True, sort_keys=False),
                                 encoding="utf-8")
        for slide in pages:
            path = root / "materials" / slide["session"] / f"pg-{slide['page_seq']:03d}.html"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_wrapper(slide["title"], meta.get("title", ""), slide["page_id"],
                                     slide["kp"], slide["node_id"], slide["n"]), encoding="utf-8")
            new_files.append(path)
        # 自动映射留痕（build_manifest 只扫描 HTML，不会把它当页面）。
        map_path = root / "materials" / "deck" / "_gen" / "mapping.yaml"
        map_path.parent.mkdir(parents=True, exist_ok=True)
        map_path.write_text(yaml.safe_dump({
            "course": {"id": meta.get("id", ""), "title": meta.get("title", "")},
            "sessions": [{"id": s["id"], "title": s["title"],
                          "knowledge_points": [k["id"] for k in s["kps"]]} for s in sessions],
            "pages": [{"page_id": s["page_id"], "slide": s["n"], "session": s["session"],
                       "kp": s["kp"], "title": s["title"]} for s in pages],
        }, allow_unicode=True, sort_keys=False), encoding="utf-8")
        new_files.append(map_path)
        check_errors = _run_checks(root)
        if check_errors:
            raise DeckGenError("\n".join(check_errors))
        from deck_course import detect as detect_deck
        ref = detect_deck(root)
        if ref is None or len(ref.slides) != len(all_slides):
            raise DeckGenError("生成后未识别出完整放映课件（deck 与包装页对不上）")
    except Exception as exc:
        # 回滚：删除新产物；恢复旧页面/旧 deck 和原清单/大纲。
        for path in reversed(new_files):
            try:
                path.unlink()
            except OSError:
                pass
        _restore_files(moved)
        if old_manifest_text is not None:
            old_manifest.parent.mkdir(parents=True, exist_ok=True)
            old_manifest.write_text(old_manifest_text, encoding="utf-8")
        elif old_manifest.exists():
            old_manifest.unlink()
        syllabus_path.write_text(old_syllabus_text, encoding="utf-8")
        if isinstance(exc, DeckGenError):
            print(f"错误：{exc}", file=sys.stderr)
        else:
            print(f"错误：生成后处理失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(f"[OK] 放映课件已生成：{total} 张，{len(pages)} 个包装页；"
          f"页面映射：{root / 'materials' / 'deck' / '_gen' / 'mapping.yaml'}")
    if moved:
        print(f"旧页面已备份到：{root / 'materials' / '_history' / f'deck-gen-{stamp}'}")
    print(f"下一步：运行现有教师端发布，或 tools/publish_course.py --root {root} --yes")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="已审核课程 → 放映课件（按知识点生成 deck）")
    ap.add_argument("--root", required=True, type=Path, help="已通过第 1–4 阶段、含知识点与大纲的课程目录")
    ap.add_argument("--slides-per-kp", type=int, default=2, help="每个知识点生成几张幻灯片（默认 2）")
    ap.add_argument("--attempts", type=int, default=2, help="输出自检失败时对同一知识点最多请求几次")
    ap.add_argument("--replace", action="store_true", help="替换旧页面/deck；旧文件备份到 materials/_history")
    ap.add_argument("--yes", action="store_true", help="确认调用模型（没有该参数只打印计划）")
    args = ap.parse_args(argv)
    return generate(args.root, slides_per_kp=args.slides_per_kp, yes=args.yes,
                    replace=args.replace, attempts=args.attempts)


if __name__ == "__main__":
    sys.exit(main())
