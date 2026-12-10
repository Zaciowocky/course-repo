#!/usr/bin/env python3
"""细粒度教材知识提取：分章分批、不限数量、覆盖可审、失败可续跑。

只写 candidates/<TASK>/，绝不直接写正式 course/。知识点在此阶段不分配
session、不决定 core；这些课程选择由 outline-designer 和教师审核决定。

支持：
- 带页码思维导图 HTML：按顶层章节拆分；
- PDF：优先按一级书签拆分并读取页段全文；无书签则按全文页段拆分；
- --dry-run：只写每批提示词与计划，不调模型；
- --resume：复用本任务目录中已通过自检的批次，失败后续跑。
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_knowledge import extract_yaml, flatten, parse_mindmap, validate_candidates  # noqa: E402
from generate_page import call_model  # noqa: E402

SYSTEM_PROMPT = (
    "你是教材知识工程师。逐字阅读给定教材片段，完整提取可独立讲授、独立检测的原子知识点。"
    "不替教师选择课程范围，不概括成少数核心主题。只输出 YAML，不要解释或代码围栏。"
)

PROMPT_TEMPLATE = """课程暂名：《{course_name}》。这是教材的第 {batch_id} 批，章节：{section}，页码：{pages}。

请从本批教材中提取**全部适合教学的原子知识点**，数量不设上下限。

## 粒度与完整性
1. 一个知识点只讲一个可独立解释、举例和检测的概念、原理、方法或技能；不要把一整章压成一条。
2. 同一原理的定义、机制、适用条件、常见误用若可独立教学，应拆开；例子本身只有在承载独立教学价值时才单列。
3. 不挑选“核心”，不因数量多而省略；跳过纯版权、目录、参考文献列表和没有教学内容的行政信息。
4. 不分配课节，不填写 session/core；不补教材外知识，不根据模型记忆发挥。
5. 每条必须能回查本批 [Pxx] 页码。教学目标必须可观察、可检测。

## 本批临时 ID 与字段
- id 从 KP-{prefix}-001 开始，只在本批内唯一；合并时系统会统一重编号。
- prerequisites 只能引用本批已出现的临时 ID，无则 []；跨章依赖由后续大纲与教师处理。
- difficulty 只能是 入门/进阶/挑战。
- 字段：id/title/prerequisites/difficulty/objectives/assessment/source_pages/misconceptions。
- objectives 1—3 条；misconceptions 1—3 条，code 用 MIS-{prefix}-<本批序号>-<两位序号>。

输出骨架：
knowledge_points:
  - id: KP-{prefix}-001
    title: ...
    prerequisites: []
    difficulty: 入门
    objectives: [...]
    assessment: ...
    source_pages: "P001-003"
    misconceptions:
      - code: MIS-{prefix}-001-01
        name: ...

## 教材全文片段

{text}
"""

SKIP_TOP_LEVEL = ("版权页", "目录", "致谢", "注释")


def _page_label(pages: list[int]) -> str:
    if not pages:
        return "未标页"
    return f"P{pages[0]:03d}" if len(pages) == 1 else f"P{pages[0]:03d}-P{pages[-1]:03d}"


def _chunk_page_text(section: str, page_texts: list[tuple[int, str]], max_chars: int,
                     start_index: int) -> list[dict]:
    """按页边界组批；单页过长时切片，并重复页码标记。"""
    chunks, current, current_pages = [], [], []
    batch_index = start_index

    def flush():
        nonlocal batch_index, current, current_pages
        if not current:
            return
        text = "\n\n".join(current).strip()
        if text:
            batch_index += 1
            chunks.append({"index": batch_index, "section": section,
                           "pages": _page_label(current_pages), "text": text})
        current, current_pages = [], []

    for page, raw in page_texts:
        text = re.sub(r"\r\n?", "\n", raw).strip()
        if not text:
            continue
        pieces = [text[i:i + max_chars - 30] for i in range(0, len(text), max_chars - 30)]
        for piece in pieces:
            marked = f"[P{page:03d}]\n{piece}"
            if current and sum(len(x) for x in current) + len(marked) > max_chars:
                flush()
            current.append(marked)
            current_pages.append(page)
            if len(marked) >= max_chars:
                flush()
    flush()
    return chunks, batch_index


def pdf_batches(path: Path, max_chars: int = 18_000) -> list[dict]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("读取 PDF 需要 pypdf：python -m pip install pypdf") from exc
    reader = PdfReader(str(path))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("PDF 已加密且空密码无法读取")
    if not reader.pages:
        raise ValueError("PDF 没有页面")

    top_level = []

    def walk(items, depth=0):
        for item in items:
            if isinstance(item, list):
                walk(item, depth + 1)
                continue
            if depth:
                continue
            title = str(getattr(item, "title", "") or item.get("/Title", "")).strip()
            try:
                page = reader.get_destination_page_number(item)
            except Exception:
                continue
            if title:
                top_level.append((title, page))

    walk(reader.outline)
    top_level = sorted(set(top_level), key=lambda x: x[1])
    ranges = []
    if top_level:
        for i, (title, start) in enumerate(top_level):
            if title in SKIP_TOP_LEVEL:
                continue
            end = top_level[i + 1][1] if i + 1 < len(top_level) else len(reader.pages)
            if end > start:
                ranges.append((title, list(range(start, end))))
    else:
        ranges = [("全书（无书签，按连续页段）", list(range(len(reader.pages))))]

    batches, index = [], 0
    any_text = False
    for section, pages in ranges:
        page_texts = []
        for page_index in pages:
            text = reader.pages[page_index].extract_text() or ""
            any_text = any_text or bool(text.strip())
            page_texts.append((page_index + 1, text))
        made, index = _chunk_page_text(section, page_texts, max_chars, index)
        batches.extend(made)
    if not any_text:
        raise ValueError("PDF 提取不到正文文本；扫描件请先 OCR")
    if not batches:
        raise ValueError("PDF 没有可用于教学提取的正文批次")
    return batches


def mindmap_batches(path: Path, max_chars: int = 18_000) -> list[dict]:
    raw = parse_mindmap(path)
    sections = raw.get("c") or [raw]
    batches = []
    for section in sections:
        text = "\n".join(flatten(section)).strip()
        if not text or section.get("l") in SKIP_TOP_LEVEL:
            continue
        for start in range(0, len(text), max_chars):
            piece = text[start:start + max_chars]
            pages = sorted({int(p) for p in re.findall(r"\[P(\d+)\]", piece)})
            batches.append({"index": len(batches) + 1, "section": section.get("l", "未命名章节"),
                            "pages": _page_label(pages), "text": piece})
    if not batches:
        raise ValueError("思维导图没有可提取的教学内容")
    return batches


def load_batches(path: Path, max_chars: int = 18_000) -> list[dict]:
    if path.suffix.lower() == ".pdf":
        return pdf_batches(path, max_chars)
    return mindmap_batches(path, max_chars)


def build_prompt(batch: dict, course_name: str, prefix: str) -> str:
    return PROMPT_TEMPLATE.format(course_name=course_name, prefix=prefix,
                                  batch_id=f"B{batch['index']:03d}", **batch)


def estimate_tokens(batches: list[dict], course_name: str, prefix: str) -> int:
    """粗略上限级估算：输入按字符计，输出随教材规模增长，实际以 API usage 为准。"""
    return sum(len(build_prompt(b, course_name, prefix)) + max(2_500, len(b["text"]) // 3)
               for b in batches)


def _merge_batches(batch_docs: list[tuple[dict, dict]], prefix: str) -> tuple[dict, list[dict]]:
    """统一重编号；完全同名条目合并，跨批先修通过批次+旧 ID 映射。"""
    merged, order, id_map = [], [], {}
    signatures = {}
    for batch, doc in batch_docs:
        for kp in doc.get("knowledge_points", []):
            signature = re.sub(r"\s+", "", kp["title"]).casefold()
            if signature in signatures:
                final_id = signatures[signature]
                target = next(item for item in merged if item["id"] == final_id)
                for field in ("objectives",):
                    target[field] = list(dict.fromkeys(target.get(field, []) + kp.get(field, [])))
                target["source_pages"] = ", ".join(dict.fromkeys(
                    (target.get("source_pages", "") + ", " + kp.get("source_pages", "")).split(", ")))
            else:
                final_id = f"KP-{prefix}-{len(merged) + 1:03d}"
                signatures[signature] = final_id
                target = dict(kp)
                target["id"] = final_id
                target["prerequisites"] = []
                merged.append(target)
                order.append(target)
            id_map[(batch["index"], kp["id"])] = final_id

    lookup = {kp["id"]: kp for kp in merged}
    for batch, doc in batch_docs:
        for original in doc.get("knowledge_points", []):
            target_id = id_map[(batch["index"], original["id"])]
            target = lookup[target_id]
            for old_pre in original.get("prerequisites", []):
                pre = id_map.get((batch["index"], old_pre))
                if pre and pre != target_id and pre not in target["prerequisites"]:
                    target["prerequisites"].append(pre)
    for kp in merged:
        number = kp["id"].rsplit("-", 1)[1]
        for i, mis in enumerate(kp.get("misconceptions", []), 1):
            mis["code"] = f"MIS-{prefix}-{number}-{i:02d}"
        kp.pop("session", None)
        kp.pop("core", None)

    near = []
    for i, left in enumerate(merged):
        for right in merged[i + 1:]:
            ratio = difflib.SequenceMatcher(None, left["title"], right["title"]).ratio()
            if ratio >= 0.88:
                near.append({"left": left["id"], "left_title": left["title"],
                             "right": right["id"], "right_title": right["title"],
                             "similarity": round(ratio, 2)})
    return {"knowledge_points": merged}, near


def _coverage_markdown(batches: list[dict], docs: list[tuple[dict, dict]], near: list[dict]) -> str:
    counts = {batch["index"]: len(doc.get("knowledge_points", [])) for batch, doc in docs}
    lines = ["# 教材来源覆盖表", "",
             "本表用于发现漏章、空批次和疑似重复；它是审阅辅助，不等同于自动证明 100% 完整。", "",
             "| 批次 | 章节 | 页码 | 教材字符 | 候选知识点 | 状态 |",
             "|---|---|---|---:|---:|---|"]
    for batch in batches:
        count = counts.get(batch["index"], 0)
        status = "✅ 已提取" if count else "⚠️ 空批次，需人工确认是否确无教学内容"
        lines.append(f"| B{batch['index']:03d} | {batch['section']} | {batch['pages']} "
                     f"| {len(batch['text'])} | {count} | {status} |")
    lines += ["", f"疑似语义重复（仅提示，不自动删除）：{len(near)} 对。", ""]
    for item in near:
        lines.append(f"- {item['left']}《{item['left_title']}》 ↔ "
                     f"{item['right']}《{item['right_title']}》（相似度 {item['similarity']}）")
    return "\n".join(lines) + "\n"


def run(source: Path, course_name: str, prefix: str, out: Path, dry_run: bool = False,
        resume: bool = False, max_chars: int = 18_000, caller=call_model) -> int:
    batches = load_batches(source, max_chars)
    out.mkdir(parents=True, exist_ok=True)
    (out / "prompts").mkdir(exist_ok=True)
    (out / "batches").mkdir(exist_ok=True)
    fingerprint = hashlib.sha256(source.read_bytes()).hexdigest()
    plan = [{"id": f"B{b['index']:03d}", "section": b["section"], "pages": b["pages"],
             "chars": len(b["text"]), "prompt": f"prompts/B{b['index']:03d}.md"} for b in batches]
    (out / "batches-plan.json").write_text(json.dumps({
        "source": source.name, "sha256": fingerprint, "max_chars": max_chars,
        "batch_count": len(batches), "estimated_tokens": estimate_tokens(batches, course_name, prefix),
        "batches": plan,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    for batch in batches:
        prompt = build_prompt(batch, course_name, prefix)
        (out / "prompts" / f"B{batch['index']:03d}.md").write_text(prompt, encoding="utf-8")
    estimate = estimate_tokens(batches, course_name, prefix)
    print(f"教材拆为 {len(batches)} 批；估算总消耗 ~{estimate:,} tokens（以实际 usage 为准）")
    if dry_run:
        print("dry-run：已写分批提示词、批次计划，未调用模型。")
        return 0

    docs, total_usage = [], 0
    for batch in batches:
        batch_id = f"B{batch['index']:03d}"
        target = out / "batches" / f"{batch_id}.yaml"
        if resume and target.exists():
            doc = yaml.safe_load(target.read_text(encoding="utf-8"))
            print(f"续跑：复用 {batch_id}（{len(doc.get('knowledge_points', []))} 条）")
        else:
            print(f"提取 {batch_id}/{len(batches)}：{batch['section']} {batch['pages']}", flush=True)
            prompt = (out / "prompts" / f"{batch_id}.md").read_text(encoding="utf-8")
            raw, info = caller(prompt, system=SYSTEM_PROMPT)
            doc = extract_yaml(raw)
            problems = validate_candidates(doc, prefix)
            problems += [f"{kp.get('id')}：difficulty 非法" for kp in doc.get("knowledge_points", [])
                         if kp.get("difficulty") not in ("入门", "进阶", "挑战")]
            if problems:
                (out / "batches" / f"{batch_id}-error.yaml").write_text(
                    yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
                (out / "batches" / f"{batch_id}-error.txt").write_text("\n".join(problems), encoding="utf-8")
                print(f"{batch_id} 自检失败，已停止；之前批次保留，可用 --resume 续跑。", file=sys.stderr)
                for problem in problems:
                    print(f"  - {problem}", file=sys.stderr)
                return 1
            target.write_text(yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
            total_usage += info.get("usage", {}).get("total_tokens", 0)
        docs.append((batch, doc))

    merged, near = _merge_batches(docs, prefix)
    problems = validate_candidates(merged, prefix)
    (out / "kp-draft.yaml").write_text(yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (out / "possible-duplicates.yaml").write_text(yaml.safe_dump(near, allow_unicode=True), encoding="utf-8")
    (out / "coverage.md").write_text(_coverage_markdown(batches, docs, near), encoding="utf-8")
    lines = [f"# 细粒度候选知识点：《{course_name}》", "",
             f"共 {len(merged['knowledge_points'])} 条；不限数量，尚未分配课节或必修属性。", "",
             "请先阅读 coverage.md 核对章节覆盖，再逐项审阅 kp-draft.yaml。", "",
             "| ID | 标题 | 难度 | 页码 | 先修 |", "|---|---|---|---|---|"]
    for kp in merged["knowledge_points"]:
        lines.append(f"| {kp['id']} | {kp['title']} | {kp['difficulty']} | {kp['source_pages']} "
                     f"| {', '.join(kp['prerequisites']) or '无'} |")
    lines += ["", "## 机器自检", ""] + ([f"- ⚠️ {p}" for p in problems] or ["- ✅ 格式与先修关系通过"])
    lines += ["", f"实际模型用量（不含复用批次）：{total_usage:,} tokens", "",
              "红线：候选尚未入库；教师签发后才能执行 approve。"]
    (out / "review-card.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"完成：{len(merged['knowledge_points'])} 条候选知识点；覆盖表 → {out / 'coverage.md'}")
    print("⏸ 已停在知识点人工审核红线，不入库、不生成大纲。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="分章细粒度提取完整候选知识点（只写候选）")
    parser.add_argument("source", type=Path, help="PDF 或带页码思维导图 HTML")
    parser.add_argument("--course-name", required=True)
    parser.add_argument("--kp-prefix", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--max-chars", type=int, default=18_000)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    try:
        return run(args.source, args.course_name, args.kp_prefix, args.out,
                   dry_run=args.dry_run, resume=args.resume, max_chars=args.max_chars)
    except (ValueError, OSError) as exc:
        print(f"提取失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
