"""一页多知识点：manifest 扫描、课程检查、页面检查的契约验收。"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent

PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>PG-S01-001 多知识点页</title></head>
<body data-kp="KP-DEMO-001">
<!-- pg: PG-S01-001 kp: KP-DEMO-001 kps: KP-DEMO-001, KP-DEMO-002 -->
<main><h1>多知识点页</h1>
<section data-node-id="NODE-S01-001" data-kp="KP-DEMO-001"><h2>一、概念讲解（KP-DEMO-001）</h2>
<p>依据 SRC-001。</p><h3>即学即测（ACT-S01-001）</h3>
<details><summary>答案要点与解析</summary><p>易错点 MIS-DEMO-001-01。</p></details></section>
<section data-node-id="NODE-S01-002" data-kp="KP-DEMO-002"><h2>二、概念讲解（KP-DEMO-002）</h2>
<p>依据 SRC-001。</p><h3>即学即测（ACT-S01-002）</h3>
<details><summary>答案要点与解析</summary><p>易错点 MIS-DEMO-002-01。</p></details></section>
<section data-node-id="NODE-S01-003"><h2>三、交互实验</h2>
<p>判断什么：x；能改什么：y；观察什么：z；独立验证：重置。</p>
<button onclick="reset()">重置</button><div class="feedback"></div></section>
</main><script>function reset(){}
document.dispatchEvent(new CustomEvent('course:answer',{detail:{activity_id:'ACT-S01-001',result:true,misconception:null}}));
</script></body></html>
"""


def make_course(tmp_path: Path) -> Path:
    root = tmp_path / "course"
    (root / "course" / "knowledge").mkdir(parents=True)
    (root / "materials" / "S01").mkdir(parents=True)
    kps = [{"id": f"KP-DEMO-{n:03d}", "title": f"知识点{n}", "difficulty": "入门",
            "prerequisites": [], "objectives": ["能说出要点"], "assessment": "测一测",
            "misconceptions": [{"code": f"MIS-DEMO-{n:03d}-01", "name": "误区"}],
            "sources": ["SRC-001"], "core": True} for n in (1, 2)]
    (root / "course" / "knowledge" / "knowledge_points.yaml").write_text(
        yaml.safe_dump({"knowledge_points": kps}, allow_unicode=True), encoding="utf-8")
    (root / "course" / "knowledge" / "sources.yaml").write_text(
        yaml.safe_dump({"sources": [{"id": "SRC-001", "title": "教材"}]}, allow_unicode=True),
        encoding="utf-8")
    (root / "course" / "syllabus.yaml").write_text(yaml.safe_dump({
        "course": {"id": "DEMO", "title": "演示课", "version": "0.1.0"},
        "sessions": [{"id": "S01", "knowledge_points": ["KP-DEMO-001", "KP-DEMO-002"]}],
    }, allow_unicode=True), encoding="utf-8")
    (root / "materials" / "manifest.yaml").write_text(
        "version: 0.1.0\npages: []\n", encoding="utf-8")
    (root / "materials" / "S01" / "pg-001.html").write_text(PAGE, encoding="utf-8")
    return root


def run(script: str, root: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, str(REPO / "tools" / script), "--root", str(root)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env)


def test_multi_kp_page_manifest_and_checks(tmp_path):
    root = make_course(tmp_path)
    assert run("build_manifest.py", root).returncode == 0
    manifest = yaml.safe_load((root / "materials" / "manifest.yaml").read_text(encoding="utf-8"))
    page = manifest["pages"][0]
    assert page["kp"] == "KP-DEMO-001"
    assert page["kps"] == ["KP-DEMO-001", "KP-DEMO-002"]
    assert [a["kp"] for a in page["activities"]] == ["KP-DEMO-001", "KP-DEMO-002"]
    assert run("check_course.py", root).returncode == 0
    assert run("check_pages.py", root).returncode == 0


def test_multi_kp_page_without_own_act_is_rejected(tmp_path):
    root = make_course(tmp_path)
    page_path = root / "materials" / "S01" / "pg-001.html"
    page_path.write_text(PAGE.replace("ACT-S01-002", "练习"), encoding="utf-8")
    assert run("build_manifest.py", root).returncode == 0
    result = run("check_pages.py", root)
    assert result.returncode == 1
    assert "KP-DEMO-002" in result.stdout
