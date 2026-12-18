#!/usr/bin/env python3
"""把一份已有的 s-push-v1 deck.html 导入为一门放映课程。

无教师端界面，按五个阶段提供命令行入口：

  prepare  上传 deck，抽每页文字
  extract  请 OpenClaw course-pipeline 产出知识点与页面映射（或 --mapping 接收人工映射）
  review   生成映射审核表
  build    教师确认审核后，生成阅读外壳、清单并跑课程检查
  publish  复用现有 publish_course.py 发布

OpenClaw 连接走环境变量（默认适配本机 Docker）：
  OPENCLAW_CONTAINER   默认 openclaw-openclaw-gateway-1
  OPENCLAW_AGENT       默认 course-pipeline
  OPENCLAW_WORKSPACE   容器内仓库工作区，默认 /home/node/.openclaw/workspace/course-repo
  OPENCLAW_TIMEOUT     等待秒数，默认 900
"""
from __future__ import annotations

import argparse
import html
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import time

import yaml

from deck_course import detect as detect_deck
from deck_outline import deck_title, write_outline

REPO = pathlib.Path(__file__).resolve().parents[1]
OPENCLAW_CONTAINER = os.environ.get("OPENCLAW_CONTAINER", "openclaw-openclaw-gateway-1")
OPENCLAW_AGENT = os.environ.get("OPENCLAW_AGENT", "course-pipeline")
OPENCLAW_WORKSPACE = os.environ.get("OPENCLAW_WORKSPACE", "/home/node/.openclaw/workspace/course-repo")
OPENCLAW_TIMEOUT = int(os.environ.get("OPENCLAW_TIMEOUT", "900"))
COURSE_ID = re.compile(r"^[A-Z]{3,4}$")
SESSION = re.compile(r"^S[0-9]{2}$")
KP_ALLOWED = ("id", "title", "session", "prerequisites", "difficulty", "objectives",
              "assessment", "core", "sources", "pages", "misconceptions")


class ImportError_(RuntimeError):
    """导入过程中的可读错误。"""


def _load_task(task: pathlib.Path) -> dict:
    meta = task / "meta.json"
    if not meta.exists():
        raise ImportError_(f"任务目录里没有 meta.json：{task}（先运行 prepare）")
    return json.loads(meta.read_text(encoding="utf-8"))


def _read_outline(task: pathlib.Path) -> list[dict]:
    path = task / "outline.json"
    if not path.exists():
        raise ImportError_(f"任务目录里没有 outline.json：{task}")
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["slides"] if isinstance(data, dict) else data

def _load_mapping(path: pathlib.Path) -> dict:
    if not path.exists():
        raise ImportError_(f"找不到映射文件：{path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ImportError_(f"映射不是合法 YAML：{exc}") from exc
    if not isinstance(data, dict):
        raise ImportError_("映射 YAML 顶层必须是对象")
    return data


def _normalise_mapping(raw: dict, meta: dict) -> dict:
    n = int(meta["page_count"])
    page_map = {}
    for k, v in (raw.get("page_map") or {}).items():
        try:
            page_map[int(k)] = str(v)
        except (TypeError, ValueError) as exc:
            raise ImportError_(f"page_map 的键必须是页号：{k!r}") from exc
    if sorted(page_map) != list(range(1, n + 1)):
        missing = [i for i in range(1, n + 1) if i not in page_map]
        raise ImportError_(f"page_map 必须覆盖 1..{n}；缺 {missing[:20]}")
    kps = raw.get("knowledge_points")
    if not isinstance(kps, list) or not kps:
        raise ImportError_("映射里没有 knowledge_points")
    clean = []
    for kp in kps:
        if not isinstance(kp, dict):
            raise ImportError_("knowledge_points 里有一项不是对象")
        out = {k: kp[k] for k in KP_ALLOWED if k in kp}
        out.setdefault("session", meta.get("session", "S01"))
        out.setdefault("prerequisites", [])
        out.setdefault("difficulty", "入门")
        out.setdefault("core", True)
        out.setdefault("sources", ["SRC-001"])
        out.setdefault("misconceptions", [])
        if out.get("difficulty") == "综合":
            out["difficulty"] = "挑战"
        clean.append(out)
    ids = {k.get("id") for k in clean}
    unknown = sorted({v for v in page_map.values() if v not in ids})
    if unknown:
        raise ImportError_(f"page_map 引用了不存在的知识点：{unknown}")
    return {"course": {"id": meta["course_id"], "title": meta["course_title"]},
            "knowledge_points": clean, "page_map": page_map}


def _mapping_errors(mapping: dict, meta: dict) -> list[str]:
    errors = []
    n = int(meta["page_count"])
    kps = mapping["knowledge_points"]
    ids = set()
    for kp in kps:
        kid = kp.get("id")
        if not isinstance(kid, str) or not re.fullmatch(r"KP-[A-Z]{3,4}-[0-9]{3}", kid):
            errors.append(f"知识点 id 不符合规范：{kid!r}")
        if kid in ids:
            errors.append(f"知识点 id 重复：{kid}")
        ids.add(kid)
        for field in ("title", "objectives", "assessment", "sources"):
            if not kp.get(field):
                errors.append(f"{kid} 缺少 {field}")
        if kp.get("difficulty") not in ("入门", "进阶", "挑战"):
            errors.append(f"{kid} difficulty 只能是 入门/进阶/挑战，当前 {kp.get('difficulty')!r}")
        for pr in kp.get("prerequisites") or []:
            if not isinstance(pr, str):
                errors.append(f"{kid} prerequisites 必须是字符串数组")
        if any(isinstance(s, str) is False for s in kp.get("sources") or []):
            errors.append(f"{kid} sources 必须是字符串数组")
    predicted = {kp.get("id") for kp in kps}
    for page in range(1, n + 1):
        kid = mapping["page_map"].get(page)
        if kid not in predicted:
            errors.append(f"第 {page} 页映射到未知知识点 {kid}")
    if not (1 <= len(kps) <= max(12, n)):
        errors.append(f"知识点数量看起来不合理：{len(kps)} 个 / {n} 页")
    return errors


def _review_markdown(meta: dict, slides: list[dict], mapping: dict) -> str:
    lines = [f"# 导入审核：{meta['course_title']}（{meta['course_id']}）", "",
             f"- 页面数量：{meta['page_count']}",
             f"- 抽文字方式：{meta.get('extraction', 'static')}",
             f"- 知识点数量：{len(mapping['knowledge_points'])}",
             f"- 待审核文件：`mapping.yaml`",
             "- 审核后构建需要加 `--confirm-reviewed`（表示教师看过页面映射与知识点）。", "",
             "## 知识点", "", "| ID | 标题 | 难度 | 核心 | 目标数 |", "|---|---|---|---|---|"]
    for kp in mapping["knowledge_points"]:
        lines.append(f"| {kp.get('id')} | {kp.get('title')} | {kp.get('difficulty')} | "
                     f"{'是' if kp.get('core', True) else '否'} | {len(kp.get('objectives') or [])} |")
    lines += ["", "## 每页对应知识点", "", "| Slide | 标题 | 知识点 |", "|---|---|---|"]
    for slide in slides:
        n = slide["n"]
        lines.append(f"| {n} | {slide['title']} | {mapping['page_map'].get(n, '')} |")
    return "\n".join(lines) + "\n"


def _write_review(task: pathlib.Path, meta: dict, slides: list[dict], mapping: dict) -> None:
    (task / "review.md").write_text(_review_markdown(meta, slides, mapping), encoding="utf-8")


def _agent_slug(task: pathlib.Path) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", task.name).strip("-")[:48]
    return slug or "deck-import"


def _kp_range(n: int) -> tuple[int, int]:
    if n >= 60:
        return 12, 24
    if n >= 20:
        return 6, 16
    if n >= 8:
        return 4, 10
    return 2, 6


def _agent_prompt(meta: dict) -> str:
    n = int(meta["page_count"])
    lo, hi = _kp_range(n)
    agent_task = meta.get("agent_task") or ""
    base = f"{OPENCLAW_WORKSPACE.rstrip('/')}/deck-import/{agent_task}"
    return f"""# 任务：从一份已有 HTML deck 的知识点映射

你是一名课程知识点抽取与页面映射助手。只做这一件事：读下面这份页面大纲，产出知识点
与“每页讲的是哪个知识点”的映射，写入指定文件。

## 输入文件（容器内路径）
- 页面大纲：{base}/outline.txt

## 输出文件
- 写入：{base}/mapping.yaml

## 必须遵守
- 课程 id：{meta['course_id']}；课程标题：{meta['course_title']}；课节：{meta['session']}。
- 课件一共 {n} 页；page_map 必须覆盖 1..{n}，且每页只映射到一个主要知识点。
- 知识点数量控制在 {lo} 到 {hi} 个，按大纲中实际的知识边界合并，不要一页一个硬拆。
- 每个知识点必须包含：id、title、session、prerequisites、difficulty、objectives、assessment、core、sources、misconceptions。
- id 格式 `KP-{meta['course_id']}-NNN`（如 `KP-{meta['course_id']}-001`），互不重复。
- difficulty 只能是 入门 / 进阶 / 挑战；core 是布尔值；objectives 至少 1 条；assessment 至少 4 个字。
- sources 固定写 ["SRC-001"]；misconceptions 每项 {{code, name}}，code 格式 `MIS-{meta['course_id']}-NNN-NN`。
- 不要写 knowledge.schema 之外的字段（例如 source_pages）。
- 只使用大纲里的内容；不要编造大纲里没有的事实。大纲里标注的“画布文字”也算内容。
- 不要修改除 mapping.yaml 以外的任何文件；写完后在回复里报告知识点数、页数，不要贴完整 YAML。

## mapping.yaml 形态示例（内容必须替换成真实结果）
course:
  id: {meta['course_id']}
  title: {meta['course_title']}
knowledge_points:
  - id: KP-{meta['course_id']}-001
    title: ...
    session: {meta['session']}
    prerequisites: []
    difficulty: 入门
    objectives:
      - ...
    assessment: ...
    core: true
    sources: [SRC-001]
    misconceptions: []
page_map:
  1: KP-{meta['course_id']}-001
  ...（一直到 {n}）
"""


def _docker(args: list[str], timeout: int | None = None) -> subprocess.CompletedProcess:
    if not shutil.which("docker"):
        raise ImportError_("找不到 docker 命令。请安装/启动 Docker，或用 extract --mapping 传入人工映射。")
    return subprocess.run(["docker", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def _run_agent(task: pathlib.Path, meta: dict) -> None:
    slug = meta.setdefault("agent_task", _agent_slug(task))
    base = f"{OPENCLAW_WORKSPACE.rstrip('/')}/deck-import/{slug}"
    prompt_host = task / "prompt.md"
    prompt_host.write_text(_agent_prompt(meta), encoding="utf-8")
    # 任务元数据要落盘，agent_task 下次保持同一个路径
    (task / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    mk = _docker(["exec", OPENCLAW_CONTAINER, "mkdir", "-p", base])
    if mk.returncode != 0:
        raise ImportError_(f"OpenClaw 容器不可用：{OPENCLAW_CONTAINER}\n{mk.stderr.strip()}")
    for name in ("outline.txt", "prompt.md"):
        cp = _docker(["cp", str(task / name), f"{OPENCLAW_CONTAINER}:{base}/{name}"])
        if cp.returncode != 0:
            raise ImportError_(f"复制 {name} 到容器失败：{cp.stderr.strip()}")
    message_file = f"{base}/prompt.md"
    command = ("openclaw agent --agent " + shlex.quote(OPENCLAW_AGENT) +
               " --session-id " + shlex.quote(slug) +
               " --message-file " + shlex.quote(message_file) +
               " --json")
    print(f"调用 OpenClaw {OPENCLAW_AGENT}（容器 {OPENCLAW_CONTAINER}，超时 {OPENCLAW_TIMEOUT}s）……")
    proc = subprocess.run(["docker", "exec", OPENCLAW_CONTAINER, "sh", "-lc", command],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=OPENCLAW_TIMEOUT)
    (task / "agent.log").write_text(
        f"$ docker exec {OPENCLAW_CONTAINER} sh -lc {command}\n\n"
        f"--- stdout ---\n{proc.stdout}\n--- stderr ---\n{proc.stderr}\n",
        encoding="utf-8")
    if proc.returncode != 0:
        raise ImportError_(f"OpenClaw agent 返回 {proc.returncode}；详情见 {task / 'agent.log'}")
    cp = _docker(["cp", f"{OPENCLAW_CONTAINER}:{base}/mapping.yaml", str(task / "mapping.yaml")])
    if cp.returncode != 0:
        raise ImportError_(f"agent 没有产出 mapping.yaml；详情见 {task / 'agent.log'}\n{cp.stderr.strip()}")


def cmd_prepare(args) -> int:
    deck = args.deck.resolve()
    if not deck.is_file():
        raise ImportError_(f"deck 文件不存在：{deck}")
    task = args.task.resolve()
    if task.exists():
        if not args.force:
            raise ImportError_(f"任务目录已存在：{task}（要重置请加 --force）")
        shutil.rmtree(task)
    task.mkdir(parents=True)
    course_id = args.course_id.strip().upper()
    if not COURSE_ID.fullmatch(course_id):
        raise ImportError_("course id 必须是 3–4 个大写字母（如 LLM、DEAL）")
    session = args.session.strip().upper()
    if not SESSION.fullmatch(session):
        raise ImportError_("session 必须是 S01、S02 这类格式")
    title = (args.course_title or deck_title(deck) or "放映课件").strip()
    slides, mode = write_outline(deck, task, browser=not args.static_text, course_title=title)
    shutil.copy2(deck, task / "deck.html")
    meta = {"course_id": course_id, "course_title": title, "session": session,
            "page_count": len(slides), "extraction": mode, "deck": "deck.html",
            "created": time.strftime("%Y-%m-%d %H:%M:%S")}
    (task / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"任务已建立：{task}")
    print(f"{len(slides)} 页，抽文字方式：{mode}；下一次运行 extract 生成知识点映射。")
    return 0


def cmd_extract(args) -> int:
    task = args.task.resolve()
    meta = _load_task(task)
    slides = _read_outline(task)
    if args.mapping:
        shutil.copy2(args.mapping.resolve(), task / "mapping.yaml")
    else:
        _run_agent(task, meta)
    mapping = _normalise_mapping(_load_mapping(task / "mapping.yaml"), meta)
    errors = _mapping_errors(mapping, meta)
    if errors:
        raise ImportError_("mapping 自检未通过：\n" + "\n".join("  - " + e for e in errors))
    (task / "mapping.yaml").write_text(yaml.safe_dump(mapping, allow_unicode=True, sort_keys=False),
                                       encoding="utf-8")
    _write_review(task, meta, slides, mapping)
    print(f"知识点 {len(mapping['knowledge_points'])} 个；审核表：{task / 'review.md'}")
    print("请老师审核 mapping.yaml；确认后运行 build（必须加 --confirm-reviewed）。")
    return 0


def cmd_review(args) -> int:
    task = args.task.resolve()
    meta = _load_task(task)
    slides = _read_outline(task)
    mapping = _normalise_mapping(_load_mapping(task / "mapping.yaml"), meta)
    errors = _mapping_errors(mapping, meta)
    if errors:
        raise ImportError_("mapping 自检未通过：\n" + "\n".join("  - " + e for e in errors))
    _write_review(task, meta, slides, mapping)
    print((task / "review.md").read_text(encoding="utf-8"))
    return 0


def _clean_kps(raw: list[dict], meta: dict) -> list[dict]:
    clean = []
    for kp in raw:
        out = {k: kp[k] for k in KP_ALLOWED if k in kp}
        out["session"] = meta.get("session", "S01")
        out["prerequisites"] = out.get("prerequisites") or []
        out["difficulty"] = "挑战" if out.get("difficulty") == "综合" else out.get("difficulty", "入门")
        out["core"] = bool(out.get("core", True))
        out["sources"] = out.get("sources") or ["SRC-001"]
        out["misconceptions"] = out.get("misconceptions") or []
        clean.append(out)
    return clean


def cmd_build(args) -> int:
    if not args.confirm_reviewed:
        raise ImportError_("请先看 review.md 和 mapping.yaml，确认后再加 --confirm-reviewed 构建")
    task = args.task.resolve()
    meta = _load_task(task)
    slides = _read_outline(task)
    raw = _load_mapping(task / "mapping.yaml")
    mapping = _normalise_mapping(raw, meta)
    errors = _mapping_errors(mapping, meta)
    if errors:
        raise ImportError_("mapping 自检未通过：\n" + "\n".join("  - " + e for e in errors))
    out = args.out.resolve()
    if out.exists():
        if not args.force:
            raise ImportError_(f"目标课程目录已存在：{out}（要覆盖请加 --force）")
        shutil.rmtree(out)
    course_id, title, session = meta["course_id"], meta["course_title"], meta["session"]
    n = int(meta["page_count"])
    kps = _clean_kps(mapping["knowledge_points"], meta)
    knowledge = out / "course" / "knowledge"
    pages_dir = out / "materials" / session
    deck_dir = out / "materials" / "deck"
    knowledge.mkdir(parents=True)
    pages_dir.mkdir(parents=True)
    deck_dir.mkdir(parents=True)
    shutil.copy2(task / "deck.html", deck_dir / "deck.html")
    titles = {s["n"]: s.get("title") or f"第 {s['n']} 页" for s in slides}
    (knowledge / "knowledge_points.yaml").write_text(
        yaml.safe_dump({"version": "0.1.0", "knowledge_points": kps}, allow_unicode=True, sort_keys=False),
        encoding="utf-8")
    (knowledge / "sources.yaml").write_text(
        yaml.safe_dump({"version": "0.1.0", "sources": [{
            "id": "SRC-001", "title": title, "kind": "course", "tier": "指定",
            "publisher": "课程组", "url": "local", "fetched": time.strftime("%Y-%m-%d"),
            "applies_to": [k["id"] for k in kps], "usage": "老师导入的既有 HTML deck",
        }]}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (out / "course" / "syllabus.yaml").write_text(
        yaml.safe_dump({
            "version": "0.1.0",
            "course": {"id": course_id, "title": title, "version": "0.1.0",
                       "mode": "reading", "semester": "2026-autumn"},
            "sessions": [{"id": session, "title": f"完整课件（{n} 页）",
                          "knowledge_points": [k["id"] for k in kps]}],
        }, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (out / "materials" / "manifest.yaml").write_text("version: 0.1.0\npages: []\n", encoding="utf-8")
    for slide in slides:
        n_slide = slide["n"]
        kp = mapping["page_map"][n_slide]
        page_id = f"PG-{session}-{n_slide:03d}"
        node_id = f"NODE-{session}-{n_slide:03d}"
        page_title = html.escape(titles.get(n_slide) or f"第 {n_slide} 页", quote=True)
        (pages_dir / f"pg-{n_slide:03d}.html").write_text(
            _wrapper(meta, page_title, page_id, kp, node_id, n_slide), encoding="utf-8")
    for script in ("tools/build_manifest.py", "tools/check_course.py", "tools/check_pages.py"):
        proc = subprocess.run([sys.executable, str(REPO / script), "--root", str(out)],
                              cwd=REPO, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            print(proc.stdout)
            print(proc.stderr, file=sys.stderr)
            raise ImportError_(f"课程检查失败：{script}")
        print(f"{script}: ok")
    ref = detect_deck(out)
    if ref is None or len(ref.slides) != n:
        raise ImportError_("生成后没有识别出完整放映课件（deck/slide 对不上）")
    print(f"课程已生成：{out}（{len(kps)} 个知识点，{n} 张幻灯片）")
    print(f"下一步：python tools/deck_import.py publish --out \"{out}\"（或走现有教师端发布）")
    return 0


def _wrapper(meta: dict, title: str, page_id: str, kp: str, node_id: str, n: int) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} · {html.escape(meta['course_title'])}</title>
<style>
html, body {{ margin: 0; padding: 0; background: #AFBAC9; }}
body {{ min-height: 100vh; overflow-y: auto; padding-bottom: 76px; }}
.reading-stage {{ display: block; width: 100vw; height: 100vh; min-height: 720px; }}
.reading-stage iframe {{ display: block; width: 100%; height: 100%; border: 0; }}
</style>
</head>
<body data-kp="{kp}">
<!-- pg: {page_id} kp: {kp} -->
<section class="reading-stage" data-node-id="{node_id}" data-kp="{kp}">
<iframe src="../deck/deck.html#p{n}" title="第 {n} 页：{title}"></iframe>
</section>
</body>
</html>
"""


def cmd_publish(args) -> int:
    out = args.out.resolve()
    if not (out / "course" / "syllabus.yaml").exists():
        raise ImportError_(f"不是课程目录：{out}")
    cmd = [sys.executable, str(REPO / "tools" / "publish_course.py"), "--root", str(out), "--yes"]
    if args.hub:
        cmd += ["--hub", args.hub, "--publish-version"]
        if args.course_id:
            cmd += ["--course-id", args.course_id]
        if args.tag:
            cmd += ["--tag", args.tag]
    if args.no_announce:
        cmd += ["--no-announce"]
    return subprocess.run(cmd, cwd=REPO).returncode


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="已有 HTML deck → 放映课程（命令行，不新增 UI）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="上传 deck 并抽每页文字")
    p.add_argument("--deck", required=True, type=pathlib.Path)
    p.add_argument("--task", required=True, type=pathlib.Path, help="候选任务目录")
    p.add_argument("--course-id", required=True, help="3–4 个大写字母，如 LLM")
    p.add_argument("--course-title")
    p.add_argument("--session", default="S01")
    p.add_argument("--static-text", action="store_true", help="不启浏览器，只解析静态 HTML")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_prepare)
    p = sub.add_parser("extract", help="请 OpenClaw course-pipeline 生成知识点/页面映射")
    p.add_argument("--task", required=True, type=pathlib.Path)
    p.add_argument("--mapping", type=pathlib.Path, help="不调 agent，直接采用这份人工映射")
    p.set_defaults(func=cmd_extract)
    p = sub.add_parser("review", help="重新生成映射审核表")
    p.add_argument("--task", required=True, type=pathlib.Path)
    p.set_defaults(func=cmd_review)
    p = sub.add_parser("build", help="审核后生成课程包并跑检查")
    p.add_argument("--task", required=True, type=pathlib.Path)
    p.add_argument("--out", required=True, type=pathlib.Path)
    p.add_argument("--confirm-reviewed", action="store_true", help="教师已看过 review.md 与 mapping.yaml")
    p.add_argument("--force", action="store_true", help="覆盖已存在的目标课程目录")
    p.set_defaults(func=cmd_build)
    p = sub.add_parser("publish", help="复用现有 publish_course.py 发布")
    p.add_argument("--out", required=True, type=pathlib.Path, help="已生成的课程目录")
    p.add_argument("--hub", help="同时登记中枢版本（COURSE_MCP_URL）")
    p.add_argument("--course-id", help="中枢课程 id，默认由发布工具环境或中枢决定")
    p.add_argument("--tag", help="中枢版本号")
    p.add_argument("--no-announce", action="store_true")
    p.set_defaults(func=cmd_publish)
    args = ap.parse_args(argv)
    try:
        return args.func(args)
    except ImportError_ as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    except subprocess.TimeoutExpired:
        print(f"错误：等待 OpenClaw 超时（{OPENCLAW_TIMEOUT}s），可调大 OPENCLAW_TIMEOUT 后重跑。", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
