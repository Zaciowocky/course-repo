#!/usr/bin/env python3
"""课件页面检查（coursecheck 全量版的页面侧）。

静态检查（默认，无需浏览器）：
  1. 页面头注释 pg:/kp: 与 manifest 一致；<body data-kp> 一致
  2. data-node-id 符合规范、页内唯一、与 manifest slots 一致
  3. 无外部资源依赖（src/href/fetch 一律不得指向 http(s)）
  4. 每页至少一个即学即测活动（ACT-S<课节>-<序号>）
  5. 引用可回查：页面中出现的 SRC-* / KP-* / MIS-* 必须已在知识库登记

浏览器检查（--browser，需 playwright）：
  6. 页面加载无 console 错误、无未捕获异常
  7. 每个 data-node-id 区块可见
  8. 逐个点按页面按钮，过程无 JS 异常（烟雾测试）；含「重置」的按钮点完后页面无异常

  浏览器选择：优先 Playwright 自带的 Chromium（CI 环境），
  本地未安装时回退到系统 Edge（channel="msedge"）。
"""
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]

P_PAGE = r"^PG-S\d{2}-\d{3}$"
P_NODE = r"^NODE-S\d{2}-\d{3}$"
P_ACT = r"^ACT-S\d{2}-\d{3}$"

HEADER = re.compile(r"<!--\s*pg:\s*(\S+)\s+kp:\s*(\S+)(.*?)-->", re.I | re.S)
KPS_LIST = re.compile(r"kps:\s*((?:KP-[A-Z]{3,4}-\d{3})(?:\s*,\s*KP-[A-Z]{3,4}-\d{3})*)", re.I)
SECTION = re.compile(r"<section\b([^>]*)>(.*?)</section>", re.S | re.I)
KP_ATTR = re.compile(r'data-kp="(KP-[A-Z]{3,4}-\d{3})"')
NODE = re.compile(r'data-node-id="([^"]+)"')
BODYKP = re.compile(r"<body[^>]*data-kp=\"([^\"]+)\"")
ACT = re.compile(r"ACT-S\d{2}-\d{3}")
EXTERNAL_ATTR = re.compile(r'(?:src|href)\s*=\s*"https?://', re.I)
EXTERNAL_JS = re.compile(r"(?:fetch|XMLHttpRequest|import)\s*\(\s*['\"]https?://", re.I)
REF_SRC = re.compile(r"SRC-\d{3}")
REF_KP = re.compile(r"KP-[A-Z]{3,4}-\d{3}")
REF_MIS = re.compile(r"MIS-[A-Z]{3,4}-\d{3}-\d{2}")


def load(rel):
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf8"))


def static_checks():
    errors, warnings = [], []
    manifest = load("materials/manifest.yaml")
    reading_mode = manifest.get("mode") == "reading"
    kps = {k["id"]: k for k in load("course/knowledge/knowledge_points.yaml")["knowledge_points"]}
    src_ids = {s["id"] for s in load("course/knowledge/sources.yaml")["sources"]}
    mis_codes = {m["code"] for k in kps.values() for m in (k.get("misconceptions") or [])}

    for page in manifest.get("pages") or []:
        pid, pfile, pkp = page["id"], page["file"], page["kp"]
        path = ROOT / pfile
        if not path.exists():
            errors.append(f"{pid}：文件 {pfile} 不存在")
            continue
        text = path.read_text(encoding="utf8")

        head = HEADER.search(text)
        if not head or head.group(1) != pid or head.group(2) != pkp:
            errors.append(f"{pid}：头注释 pg/kp 与 manifest 不一致")
        body = BODYKP.search(text)
        if not body or body.group(1) != pkp:
            errors.append(f"{pid}：<body data-kp> 缺失或与 manifest 不一致（{pkp}）")

        page_kps = list(page.get("kps") or [pkp])
        if pkp not in page_kps:
            errors.append(f"{pid}：主知识点 {pkp} 不在 kps 里")
        declared = KPS_LIST.search(head.group(3) or "") if head else None
        declared_kps = ([k.strip() for k in declared.group(1).split(",")] if declared else [pkp])
        if declared_kps != page_kps:
            errors.append(f"{pid}：头注释 kps 与 manifest 不一致（{declared_kps} != {page_kps}）")
        activities = {a["id"]: a["kp"] for a in (page.get("activities") or [])}

        nodes = NODE.findall(text)
        for n in nodes:
            if not re.match(P_NODE, n):
                errors.append(f"{pid}：节点 {n} 不符合 NODE-Sxx-xxx 规范")
        if len(nodes) != len(set(nodes)):
            errors.append(f"{pid}：data-node-id 页内重复")
        if sorted(nodes) != sorted(page.get("slots") or []):
            errors.append(f"{pid}：节点与 manifest slots 不一致（请重跑 build_manifest.py）")

        for attrs, chunk in SECTION.findall(text):
            kp_match = KP_ATTR.search(attrs)
            section_kp = kp_match.group(1) if kp_match else pkp
            if section_kp not in page_kps:
                errors.append(f"{pid}：小节 data-kp {section_kp} 不在页面 kps 里")
            for act in dict.fromkeys(ACT.findall(chunk)):
                if activities and activities.get(act) != section_kp:
                    errors.append(
                        f"{pid}：活动 {act} 归到 {activities.get(act)}，但所在小节是 {section_kp}")
        for kp in page_kps:
            if activities and kp not in activities.values():
                errors.append(f"{pid}：知识点 {kp} 没有自己的即学即测活动")

        if EXTERNAL_ATTR.search(text) or EXTERNAL_JS.search(text):
            errors.append(f"{pid}：存在外部资源依赖（页面必须自包含）")

        if not reading_mode:
            acts = set(ACT.findall(text))
            if not acts:
                errors.append(f"{pid}：没有即学即测活动（ACT）")
            for a in acts:
                if not re.match(P_ACT, a):
                    errors.append(f"{pid}：活动 {a} 不符合 ACT-Sxx-xxx 规范")
            if acts and "course:answer" not in text:
                errors.append(f"{pid}：即学即测没有派发 course:answer，学生端工作台拿不到作答")

        for ref in set(REF_SRC.findall(text)):
            if ref not in src_ids:
                errors.append(f"{pid}：引用了未登记的来源 {ref}")
        for ref in set(REF_KP.findall(text)):
            if ref not in kps:
                errors.append(f"{pid}：引用了未登记的知识点 {ref}")
        for ref in set(REF_MIS.findall(text)):
            if ref not in mis_codes:
                errors.append(f"{pid}：引用了未登记的误区编码 {ref}")
    return errors, warnings


def browser_checks():
    errors = []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["缺少 playwright：pip install playwright && python -m playwright install chromium"]
    manifest = load("materials/manifest.yaml")
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception:
            browser = pw.chromium.launch(channel="msedge")  # 本地回退：用系统 Edge
        page = browser.new_page()
        for entry in manifest.get("pages") or []:
            pid, pfile = entry["id"], entry["file"]
            console_errors, page_errors = [], []
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.goto((ROOT / pfile).as_uri())
            page.wait_for_timeout(400)
            for node in entry.get("slots") or []:
                loc = page.locator(f'[data-node-id="{node}"]')
                if loc.count() == 0 or not loc.first.is_visible():
                    errors.append(f"{pid}：节点 {node} 不可见")
            for btn in page.locator("button").all():
                label = ""
                try:
                    label = btn.inner_text()[:20]
                    if not btn.is_enabled():
                        continue
                    try:
                        btn.click(timeout=2500)
                    except Exception:
                        page.wait_for_timeout(300)
                        btn.click(timeout=2500)  # 首击慢热重试一次
                    page.wait_for_timeout(60)
                except Exception as exc:
                    errors.append(f"{pid}：按钮「{label}」点击异常：{type(exc).__name__}")
            for e in console_errors + page_errors:
                errors.append(f"{pid}：浏览器报错 {e[:120]}")
        browser.close()
    return errors


def main():
    global ROOT
    args = sys.argv[1:]
    if "--root" in args:
        ROOT = pathlib.Path(args[args.index("--root") + 1]).resolve()
    use_browser = "--browser" in args
    errors, warnings = static_checks()
    if use_browser:
        errors += browser_checks()
    for m in warnings:
        print("WARN", m)
    for m in errors:
        print("ERROR", m)
    if errors:
        print(f"\n页面检查失败：{len(errors)} 个错误")
        return 1
    mode = "静态 + 浏览器" if use_browser else "静态"
    n = len(load("materials/manifest.yaml").get("pages") or [])
    print(f"页面检查通过（{mode}）：{n} 个页面")
    return 0


if __name__ == "__main__":
    sys.exit(main())
