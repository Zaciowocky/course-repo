#!/usr/bin/env python3
"""扫描 materials/ 下的课件页面，反向生成 materials/manifest.yaml。

契约约定：manifest 由检查脚本扫描页面中的 data-kp / data-node-id 反向生成，
不由人手写，保证装配图纸与页面实际内容不漂移。

页面约定：
- 文件头注释 `<!-- pg: PG-S01-001 kp: KP-RAG-001 -->` 声明页面 ID 与主知识点；
  一页多知识点时追加 `kps: KP-RAG-001, KP-RAG-002`（主知识点必须排在第一个）。
- 页面内扩展节点用 `data-node-id="NODE-S01-001"` 标记；
- 一页多知识点时，每个知识点一个 `<section data-kp="KP-...">`，里面放自己的 ACT；
  没有 data-kp 的小节继承页面主知识点（兼容旧单知识点页面）。
- 无头注释的 HTML（如 index.html）视为导航页，不进入 manifest。
"""
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
MATERIALS = ROOT / "materials"
MANIFEST = MATERIALS / "manifest.yaml"

HEADER = re.compile(
    r"<!--\s*pg:\s*(PG-S\d{2}-\d{3})\s+kp:\s*(KP-[A-Z]{3,4}-\d{3})(.*?)-->", re.I | re.S)
KPS_LIST = re.compile(r"kps:\s*((?:KP-[A-Z]{3,4}-\d{3})(?:\s*,\s*KP-[A-Z]{3,4}-\d{3})*)", re.I)
SECTION = re.compile(r"<section\b([^>]*)>(.*?)</section>", re.S | re.I)
NODE_ATTR = re.compile(r'data-node-id="(NODE-S\d{2}-\d{3})"')
KP_ATTR = re.compile(r'data-kp="(KP-[A-Z]{3,4}-\d{3})"')
ACT = re.compile(r"ACT-S\d{2}-\d{3}")
TITLE = re.compile(r"<title>\s*(.*?)\s*</title>", re.S | re.I)


def _ordered(values):
    return list(dict.fromkeys(values))


def scan_pages(root=None):
    """扫描全部课件页面，返回 manifest pages 列表（按页面 ID 排序）。"""
    root = pathlib.Path(root) if root else ROOT
    materials = root / "materials"
    pages = []
    if not materials.exists():
        return pages
    for html in sorted(materials.rglob("*.html")):
        # 修订原版备份只用于留痕/回滚，不是已发布课件，不能进入 manifest。
        if "_history" in html.relative_to(materials).parts:
            continue
        text = html.read_text(encoding="utf8")
        head = HEADER.search(text)
        if not head:
            continue
        primary = head.group(2)
        declared = KPS_LIST.search(head.group(3) or "")
        kps = _ordered([primary] + ([k.strip() for k in declared.group(1).split(",")]
                                   if declared else []))
        slots, activities, section_kps = [], [], []
        for attrs, body in SECTION.findall(text):
            node = NODE_ATTR.search(attrs)
            if not node:
                continue
            slots.append(node.group(1))
            kp_match = KP_ATTR.search(attrs)
            kp = kp_match.group(1) if kp_match else primary
            section_kps.append(kp)
            for act in _ordered(ACT.findall(body)):
                activities.append({"id": act, "kp": kp, "node": node.group(1)})
        if not activities:  # 旧页面：ACT 可能只写在脚本里，归到主知识点
            activities = [{"id": act, "kp": primary} for act in _ordered(ACT.findall(text))]
        kps = _ordered(kps + [a["kp"] for a in activities] + section_kps)
        title = TITLE.search(text)
        page = {
            "id": head.group(1),
            "file": html.relative_to(root).as_posix(),
            "kp": primary,
            "kps": kps,
            "title": title.group(1) if title else "",
            "slots": _ordered(slots),
        }
        if activities:
            page["activities"] = activities
        pages.append(page)
    pages.sort(key=lambda p: p["id"])
    return pages


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="扫描 materials/ 反向生成 manifest.yaml")
    parser.add_argument("--root", default=None, help="课程根目录（默认脚本所在仓库）")
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root).resolve() if args.root else ROOT
    manifest_path = root / "materials" / "manifest.yaml"
    pages = scan_pages(root)
    version = "0.1.0"
    if manifest_path.exists():
        old = yaml.safe_load(manifest_path.read_text(encoding="utf8")) or {}
        version = old.get("version", version)
    doc = {
        "version": version,
        # 契约：本文件由 tools/build_manifest.py 扫描生成，禁止手改
        "pages": pages,
    }
    syllabus_path = root / "course" / "syllabus.yaml"
    if syllabus_path.exists():
        syllabus = yaml.safe_load(syllabus_path.read_text(encoding="utf8")) or {}
        mode = (syllabus.get("course") or {}).get("mode")
        if mode:
            doc["mode"] = mode
    manifest_path.write_text(
        "# 由 tools/build_manifest.py 扫描生成，请勿手写；改动请改页面后重新生成\n"
        + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False),
        encoding="utf8",
    )
    print(f"manifest 已生成：{len(pages)} 个页面，"
          f"{sum(len(p['slots']) for p in pages)} 个扩展节点")


if __name__ == "__main__":
    sys.exit(main())
