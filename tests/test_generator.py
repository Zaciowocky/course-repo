"""tools/make_prompt.py 与 tools/generate_page.py 的单元测试：全部离线，模型调用用假函数注入。"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import generate_page as gp  # noqa: E402
import make_prompt as mp  # noqa: E402

TASK = {
    "task_id": "TASK-2026-099",
    "base_version": "v0.1.0",
    "scope": {
        "sessions": ["S01"],
        "knowledge_points": ["KP-RAG-002"],
        "allow_write": ["materials/S01/"],
    },
    "brief": "给学生讲清检索结果和生成内容怎么衔接",
}

GOOD_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>PG-S01-005 测试页</title></head>
<body data-kp="KP-RAG-002">
<!-- pg: PG-S01-005 kp: KP-RAG-002 -->
<main>
<h1>测试页</h1>
<section data-node-id="NODE-S01-020"><h2>一、概念讲解</h2><p>依据 SRC-001。</p></section>
<section data-node-id="NODE-S01-021"><h2>二、交互实验</h2>
<p>判断什么：x；能改什么：y；观察什么：z；独立验证：重置。</p>
<button onclick="reset()">重置</button><div class="feedback"></div></section>
<section data-node-id="NODE-S01-022"><h2>三、即学即测（ACT-S01-004）</h2>
<details><summary>答案要点与解析</summary><p>易错点对应误区 MIS-RAG-002-01。</p></details></section>
</main>
<script>function reset(){}</script>
</body>
</html>
"""


# ---------- make_prompt ----------

def test_build_brief_assigns_next_page_and_cites_repo_facts():
    brief, front = mp.build_brief(TASK)
    assert front["page_id"] == "PG-S01-005"  # S01 现有 4 页，顺延
    assert front["kp"] == "KP-RAG-002"
    assert front["kps"] == "KP-RAG-002"
    assert front["file"] == "materials/S01/pg-005.html"
    assert "MIS-RAG-002-01" in brief  # 误区编码来自知识库
    assert "SRC-001" in brief  # 该 KP 的已登记来源
    assert "页面骨架规范" in brief
    assert "给学生讲清检索结果和生成内容怎么衔接" in brief


def test_build_brief_groups_kps_per_page():
    task = {**TASK, "kps_per_page": 2,
            "scope": {**TASK["scope"], "knowledge_points": ["KP-RAG-001", "KP-RAG-002"]}}
    brief, front = mp.build_brief(task)
    assert front["kps"] == "KP-RAG-001, KP-RAG-002"
    assert front["kp"] == "KP-RAG-001"
    assert "本页覆盖 2 个知识点" in brief
    assert "KP-RAG-002" in brief


def test_build_brief_rejects_unregistered_kp():
    bad = {**TASK, "scope": {**TASK["scope"], "knowledge_points": ["KP-RAG-999"]}}
    with pytest.raises(mp.TaskError, match="未登记"):
        mp.build_brief(bad)


def test_build_brief_rejects_empty_kp_list():
    bad = {**TASK, "scope": {**TASK["scope"], "knowledge_points": []}}
    with pytest.raises(mp.TaskError):
        mp.build_brief(bad)


# ---------- generate_page 的纯函数 ----------

MULTI_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>PG-S01-005 多知识点测试页</title></head>
<body data-kp="KP-RAG-001">
<!-- pg: PG-S01-005 kp: KP-RAG-001 kps: KP-RAG-001, KP-RAG-002 -->
<main>
<h1>多知识点页</h1>
<section data-node-id="NODE-S01-020" data-kp="KP-RAG-001"><h2>一、概念讲解（KP-RAG-001）</h2><p>依据 SRC-001。</p>
<h3>即学即测（ACT-S01-004）</h3><details><summary>答案要点与解析</summary><p>误区 MIS-RAG-001-01。</p></details></section>
<section data-node-id="NODE-S01-021" data-kp="KP-RAG-002"><h2>二、概念讲解（KP-RAG-002）</h2><p>依据 SRC-001。</p>
<h3>即学即测（ACT-S01-005）</h3><details><summary>答案要点与解析</summary><p>误区 MIS-RAG-002-01。</p></details></section>
<section data-node-id="NODE-S01-022"><h2>三、交互实验</h2>
<p>判断什么：x；能改什么：y；观察什么：z；独立验证：重置。</p><button onclick="reset()">重置</button><div class="feedback"></div></section>
</main>
<script>function reset(){}</script>
</body>
</html>
"""


def test_parse_front_matter_and_extract_html():
    brief, _ = mp.build_brief(TASK)
    meta = gp.parse_front_matter(brief)
    assert meta["page_id"] == "PG-S01-005"
    fenced = "好的，以下是页面：\n```html\n" + GOOD_PAGE + "```\n希望对你有帮助"
    assert gp.extract_html(fenced).startswith("<!DOCTYPE html>")
    with pytest.raises(ValueError):
        gp.extract_html("对不起，我不会")


def test_check_html_accepts_good_page():
    assert gp.check_html(GOOD_PAGE, "PG-S01-005", "KP-RAG-002") == []


def test_check_html_accepts_multi_kp_page():
    assert gp.check_html(MULTI_PAGE, "PG-S01-005", "KP-RAG-001",
                         ["KP-RAG-001", "KP-RAG-002"]) == []


def test_check_html_rejects_multi_kp_without_own_act():
    broken = MULTI_PAGE.replace("ACT-S01-005", "练习")
    errors = gp.check_html(broken, "PG-S01-005", "KP-RAG-001",
                           ["KP-RAG-001", "KP-RAG-002"])
    assert any("KP-RAG-002" in e and "即学即测" in e for e in errors), errors


def test_check_html_requires_assigned_act():
    acts = {"KP-RAG-001": "ACT-S01-004", "KP-RAG-002": "ACT-S01-005"}
    assert gp.check_html(MULTI_PAGE, "PG-S01-005", "KP-RAG-001",
                         ["KP-RAG-001", "KP-RAG-002"], None, acts) == []
    bad = MULTI_PAGE.replace("ACT-S01-005", "ACT-S01-009")
    errors = gp.check_html(bad, "PG-S01-005", "KP-RAG-001",
                           ["KP-RAG-001", "KP-RAG-002"], None, acts)
    assert any("没有使用分配的活动" in e for e in errors), errors


def test_check_html_rejects_kps_declaration_mismatch():
    broken = MULTI_PAGE.replace("kps: KP-RAG-001, KP-RAG-002", "kps: KP-RAG-001")
    errors = gp.check_html(broken, "PG-S01-005", "KP-RAG-001",
                           ["KP-RAG-001", "KP-RAG-002"])
    assert any("头注释 kps 不符" in e for e in errors), errors


@pytest.mark.parametrize("mutate,expect", [
    (lambda h: h.replace("<!-- pg: PG-S01-005 kp: KP-RAG-002 -->", ""), "缺少 <!-- pg:"),
    (lambda h: h.replace("PG-S01-005", "PG-S01-006"), "页面 ID 不符"),
    (lambda h: h.replace("<script>function reset(){}</script>", '<script src="https://evil.cdn/x.js"></script>'), "禁止外部脚本"),
    (lambda h: h.replace("NODE-S01-020", "NODE-S02-020"), "课节号与页面"),
    (lambda h: h.replace("ACT-S01-004", "练习"), "缺少即学即测编号"),
    (lambda h: h.replace("MIS-RAG-002-01", "某个误区"), "未标注误区编码"),
    (lambda h: h.replace("概念", "知识"), "缺少必备环节：概念"),
])
def test_check_html_rejects_bad_pages(mutate, expect):
    errors = gp.check_html(mutate(GOOD_PAGE), "PG-S01-005", "KP-RAG-002")
    assert any(expect in e for e in errors), errors


# ---------- generate 端到端（假模型） ----------

def _fake_caller_good(brief):
    return GOOD_PAGE, {"model": "fake", "base_url": "http://fake", "usage": {}}


def _fake_caller_bad(brief):
    return GOOD_PAGE.replace("ACT-S01-004", "练习"), {"model": "fake", "base_url": "http://fake", "usage": {}}


def test_generate_writes_page_when_checks_pass(tmp_path):
    brief_path = tmp_path / "brief.md"
    brief, _ = mp.build_brief(TASK)
    brief_path.write_text(brief, encoding="utf-8")
    out = tmp_path / "pg-005.html"
    rc = gp.generate(brief_path, out, caller=_fake_caller_good, verify=False)
    assert rc == 0
    assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_generate_discards_page_when_selfcheck_fails(tmp_path):
    brief_path = tmp_path / "brief.md"
    brief, _ = mp.build_brief(TASK)
    brief_path.write_text(brief, encoding="utf-8")
    out = tmp_path / "pg-005.html"
    rc = gp.generate(brief_path, out, caller=_fake_caller_bad, verify=False)
    assert rc == 1
    assert not out.exists()


def test_generate_rejects_node_id_collision(tmp_path):
    brief_path = tmp_path / "brief.md"
    brief, _ = mp.build_brief(TASK)
    brief_path.write_text(brief, encoding="utf-8")
    out = tmp_path / "pg-005.html"
    # 模型若占用已有节点（NODE-S01-001 属于 PG-S01-001），必须被拒
    colliding = GOOD_PAGE.replace("NODE-S01-020", "NODE-S01-001")
    rc = gp.generate(
        brief_path, out,
        caller=lambda b: (colliding, {"model": "fake", "base_url": "http://fake", "usage": {}}),
        verify=False,
    )
    assert rc == 1
    assert not out.exists()


def test_brief_lists_used_node_ids():
    brief, _ = mp.build_brief(TASK)
    assert "已占用的节点编号" in brief
    assert "NODE-S01-001" in brief


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
