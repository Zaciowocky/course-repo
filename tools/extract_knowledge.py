#!/usr/bin/env python3
"""extract_knowledge：从教材（思维导图/文本）提取候选知识点，产出审阅卡。

红线：只写"候选文件"（candidates/ 目录），绝不直接写正式知识库 course/。
教师审阅通过后才由 tools/approve_knowledge.py 合并入库。

用法：
  python tools/extract_knowledge.py --mindmap 导图.html --course-name "成功定律" --kp-prefix SUC --out candidates/TASK-2026-102
  python tools/extract_knowledge.py ... --dry-run    # 只生成提示词，不调模型

模型配置走环境变量（与 generate_page.py 相同）：COURSE_GEN_BASE_URL / API_KEY / MODEL / PROXY。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_page import call_model  # noqa: E402

SYSTEM_PROMPT = (
    "你是课程知识点提取器。教师给你一本书的结构化提纲，你提炼出适合开课的核心知识点。"
    "只输出 YAML，不要任何解释、不要 Markdown 代码围栏。"
)

PROMPT_TEMPLATE = """请从下面这本书的完整提纲中，为课程《{course_name}》提取核心知识点。

## 提取规则

1. 数量：{kp_min}—{kp_max} 个知识点（宁缺毋滥；覆盖全书主线，跳过译者序/致谢/注释）。
2. ID：知识点用 KP-{prefix}-<三位序号>（从 001 开始）；误区编码用 MIS-{prefix}-<知识点序号>-<两位序号>。
3. 每个知识点必须包含以下字段（严格按此 YAML 格式）：
   - id / title / session（课节，先统一填 S01）/ prerequisites（先修，只能从本批知识点里选，无则 []）
   - difficulty（入门/进阶/综合）/ objectives（2—3 条可衡量的教学目标）/ assessment（一句话验收标准）
   - core（true/false，选修拓展标 false）/ source_pages（依据页码，从提纲的 [Pxx] 标注整理，如 "P12-18, P22"）
   - misconceptions（2—3 条学生最易犯的错误理解，每条含 code 与 name）
4. 知识点之间要有合理的先修链，不成环。
5. 教学目标要"可验证"（能做什么），不要"了解/掌握"这种虚词。

## 输出格式

```yaml
knowledge_points:
  - id: KP-{prefix}-001
    title: ...
    session: S01
    prerequisites: []
    difficulty: 入门
    objectives: [...]
    assessment: ...
    core: true
    source_pages: "P..."
    misconceptions:
      - code: MIS-{prefix}-001-01
        name: ...
```

## 书的提纲（带页码 [Pxx]）

{outline}
"""


def parse_mindmap(path: Path) -> dict:
    html = path.read_text(encoding="utf-8")
    m = re.search(r"const RAW\s*=\s*(\{.*?\});\s*\nconst", html, re.S)
    if not m:
        raise ValueError("导图里找不到 RAW 数据（不是预期的带页码思维导图格式）")
    return json.loads(m.group(1))


def flatten(node: dict, depth: int = 0, max_depth: int = 4) -> list[str]:
    """把树压成缩进文本，省 token；超过 max_depth 的枝叶合并成一句。"""
    indent = "  " * depth
    children = node.get("c", [])
    if depth >= max_depth and children:
        leaves = []

        def collect(n):
            if not n.get("c"):
                leaves.append(n["l"])
            for c in n.get("c", []):
                collect(c)

        collect(node)
        return [indent + "；".join(leaves)]
    lines = [indent + node["l"]]
    for c in children:
        lines.extend(flatten(c, depth + 1, max_depth))
    return lines


def parse_pdf(path: Path, max_chars: int = 30_000) -> str:
    """PDF 书签优先；无书签时逐页采样，明确提示教师审阅兜底。"""
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError("读取 PDF 需要 pypdf，请先运行：python -m pip install pypdf") from exc

    reader = PdfReader(str(path))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("PDF 已加密且空密码无法读取，请先解除密码保护")
    page_count = len(reader.pages)
    if not page_count:
        raise ValueError("PDF 没有页面")

    # 有书签：保留层级与 PDF 物理页码，这正是知识点提取最需要的全书结构。
    lines: list[str] = []

    def walk(items, depth=0):
        for item in items:
            if isinstance(item, list):
                walk(item, depth + 1)
                continue
            title = str(getattr(item, "title", "") or item.get("/Title", "")).strip()
            if not title:
                continue
            try:
                page = reader.get_destination_page_number(item) + 1
            except Exception:  # 外部链接等无页码书签不属于教材结构
                continue
            lines.append(f"{'  ' * min(depth, 4)}{title} [P{page:03d}]")

    walk(reader.outline)
    if lines:
        print(f"PDF 共 {page_count} 页，使用 {len(lines)} 条书签生成提纲")
        return "\n".join(lines)

    # 无书签：不把整本书灌进模型；每页采样并控制总长度，完整性由人工审阅兜底。
    print(f"⚠️ PDF 共 {page_count} 页但没有书签：改用逐页采样提纲。"
          "可能漏掉未采到的内容，请教师重点核对候选知识点覆盖范围。")
    texts = [(page.extract_text() or "") for page in reader.pages]
    for sample_size in (200, 100):
        lines = []
        for number, text in enumerate(texts, 1):
            sample = re.sub(r"\s+", " ", text).strip()[:sample_size]
            if sample:
                lines.append(f"[P{number:03d}] {sample}")
        outline = "\n".join(lines)
        if len(outline) <= max_chars or sample_size == 100:
            if not outline.strip():
                raise ValueError("PDF 没有书签，也提取不到正文文本；扫描件请先 OCR 或改用思维导图")
            if len(outline) > max_chars:
                outline = outline[:max_chars] + "\n……（采样提纲已截断，请教师核对全书覆盖范围）"
            return outline
    raise AssertionError("unreachable")


def validate_candidates(doc: dict, prefix: str) -> list[str]:
    """结构化自检：格式、先修引用、成环、缺字段。"""
    problems = []
    kps = doc.get("knowledge_points") or []
    if not kps:
        return ["模型输出里没有 knowledge_points"]
    ids = [k.get("id", "") for k in kps]
    if len(ids) != len(set(ids)):
        problems.append("知识点 ID 有重复")
    id_set = set(ids)
    for kp in kps:
        kid = kp.get("id", "?")
        if not re.fullmatch(rf"KP-{prefix}-\d{{3}}", kid):
            problems.append(f"{kid}：ID 格式不符 KP-{prefix}-NNN")
        for field in ("title", "objectives", "assessment", "source_pages", "misconceptions"):
            if not kp.get(field):
                problems.append(f"{kid}：缺少字段 {field}")
        for pre in kp.get("prerequisites", []):
            if pre not in id_set:
                problems.append(f"{kid}：先修 {pre} 不在本批知识点里")
        for mis in kp.get("misconceptions", []):
            if not re.fullmatch(rf"MIS-{prefix}-\d{{3}}-\d{{2}}", mis.get("code", "")):
                problems.append(f"{kid}：误区编码格式不符 {mis.get('code')}")
    # 先修成环检测
    graph = {k["id"]: k.get("prerequisites", []) for k in kps}
    visiting, done = set(), set()

    def dfs(n):
        if n in visiting:
            return True
        if n in done:
            return False
        visiting.add(n)
        for p in graph.get(n, []):
            if p in graph and dfs(p):
                return True
        visiting.discard(n)
        done.add(n)
        return False

    if any(dfs(k) for k in graph):
        problems.append("先修关系成环")
    return problems


def render_review_card(doc: dict, course_name: str, problems: list[str], usage: dict) -> str:
    kps = doc["knowledge_points"]
    lines = [
        f"# 候选知识点审阅卡：《{course_name}》",
        "",
        f"共 **{len(kps)}** 个候选知识点。请逐项标注：✅ 批准 / ✏️ 改一句（直接在卡上改）/ ❌ 驳回。",
        "批准后运行 `tools/approve_knowledge.py` 合并入库；全部驳回则调整提示词重提。",
        "",
        "| # | ID | 标题 | 难度 | 必修 | 先修 | 依据页码 | 教学目标（摘要） | 误区 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for i, kp in enumerate(kps, 1):
        obj = kp.get("objectives", [""])[0][:20] + "…"
        pres = ", ".join(kp.get("prerequisites", [])) or "无"
        mis = len(kp.get("misconceptions", []))
        core = "是" if kp.get("core") else "拓展"
        lines.append(
            f"| {i} | {kp['id']} | {kp['title']} | {kp.get('difficulty','')} | {core} "
            f"| {pres} | {kp.get('source_pages','')} | {obj} | {mis} 条 |"
        )
    lines += ["", "## 逐项详情", ""]
    for kp in kps:
        lines.append(f"### {kp['id']} {kp['title']}")
        lines.append("")
        for o in kp.get("objectives", []):
            lines.append(f"- 目标：{o}")
        lines.append(f"- 验收：{kp.get('assessment', '')}")
        for m in kp.get("misconceptions", []):
            lines.append(f"- 误区 {m['code']}：{m['name']}")
        lines.append("")
    lines.append("## 机器自检")
    lines.append("")
    if problems:
        lines += [f"- ⚠️ {p}" for p in problems]
    else:
        lines.append("- ✅ 格式、先修链、误区编码全部通过")
    lines += [
        "",
        f"（提取用量：{usage.get('total_tokens', '?')} tokens）",
        "",
    ]
    return "\n".join(lines)


def extract_yaml(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:yaml)?\s*", "", text)
    text = re.sub(r"```\s*$", "", text)
    return yaml.safe_load(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="从教材提纲提取候选知识点（只写候选，不入库）")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--mindmap", type=Path, help="带页码的思维导图 HTML")
    source.add_argument("--pdf", type=Path, help="PDF 教材（优先使用书签目录）")
    parser.add_argument("--course-name", required=True)
    parser.add_argument("--kp-prefix", required=True, help="知识点 ID 前缀，如 SUC")
    parser.add_argument("--kp-min", type=int, default=6)
    parser.add_argument("--kp-max", type=int, default=12)
    parser.add_argument("--out", type=Path, required=True, help="候选文件输出目录")
    parser.add_argument("--dry-run", action="store_true", help="只生成提示词")
    parser.add_argument("--caller", default=None, help=argparse.SUPPRESS)  # 测试注入
    args = parser.parse_args(argv)

    if args.pdf:
        outline = parse_pdf(args.pdf)
    else:
        raw = parse_mindmap(args.mindmap)
        outline = "\n".join(flatten(raw))
    prompt = PROMPT_TEMPLATE.format(
        course_name=args.course_name, prefix=args.kp_prefix,
        kp_min=args.kp_min, kp_max=args.kp_max, outline=outline,
    )
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "prompt.md").write_text(prompt, encoding="utf-8")
    print(f"提纲 {len(outline)} 字符，提示词已写入 {args.out}/prompt.md")
    if args.dry_run:
        return 0

    caller = args.caller or call_model
    raw_text, info = caller(prompt, system=SYSTEM_PROMPT)
    doc = extract_yaml(raw_text)
    problems = validate_candidates(doc, args.kp_prefix)

    (args.out / "kp-draft.yaml").write_text(
        yaml.safe_dump(doc, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    card = render_review_card(doc, args.course_name, problems, info.get("usage", {}))
    (args.out / "review-card.md").write_text(card, encoding="utf-8")
    print(f"候选知识点 {len(doc.get('knowledge_points', []))} 个 → {args.out}/kp-draft.yaml")
    print(f"审阅卡 → {args.out}/review-card.md")
    if problems:
        print(f"⚠️ 机器自检发现 {len(problems)} 个问题（详见审阅卡）")
    print("红线提醒：候选尚未入库，请教师审阅后再运行 approve_knowledge.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
