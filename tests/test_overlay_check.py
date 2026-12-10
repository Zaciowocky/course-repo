"""overlay/check_overlay.py：写入前检查、再绑定、页面约定。"""
import copy
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "overlay"))
import check_overlay as co  # noqa: E402

COURSE = co.Course()
SAMPLES = {p.stem: json.loads(p.read_text(encoding="utf8")) for p in (ROOT / "overlay/samples").glob("*.json")}


@pytest.fixture
def example():
    return copy.deepcopy(SAMPLES["OV-003-01"])


@pytest.fixture
def patch():
    return copy.deepcopy(SAMPLES["OV-001-01"])


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_sample_passes(name):
    assert co.check(SAMPLES[name], COURSE) == []


def rules(overlay):
    return {e.split(":")[0] for e in co.check(overlay, COURSE)}


@pytest.mark.parametrize("rule,change", [
    ("schema", {"sources": []}),
    ("id", {"id": "OV-001-01"}),
    ("id", {"id": "OV-003-01\n"}),
    ("mount", {"course_id": "ABC"}),
    ("mount", {"page_id": "PG-S01-001"}),
    ("mount", {"node_id": "NODE-S01-001"}),
    ("kp", {"kp_id": "KP-RAG-999", "id": "OV-999-01"}),
    ("kp", {"kind": "prerequisite_patch"}),
    ("rev", {"kp_rev": "0" * 16}),
    ("rev", {"node_rev": "0" * 16}),
    ("sources", {"sources": ["SRC-999"]}),
    ("coverage", {"targets": [1, 2]}),
    ("coverage", {"targets": [9]}),
])
def test_rejects(example, rule, change):
    assert rule in rules({**example, **change})


def test_rejects_foreign_misconception(example):
    example["trigger"]["misconception"] = "MIS-RAG-001-01"
    assert rules(example) == {"misconception"}


def test_prerequisite_patch_must_teach_a_prerequisite(patch):
    patch["kind"] = "worked_example"
    assert rules(patch) == {"kp"}


def test_covers_must_stay_within_objectives(example):
    example["blocks"][1]["covers"] = [1, 9]
    assert rules(example) == {"coverage"}


def test_choice_rules(example):
    choice = example["blocks"][-1]
    choice["stem"] += "？"
    assert rules(example) == {"choice"}
    choice["item_hash"] = co.item_hash(choice)
    assert rules(example) == set()
    choice["options"][1]["correct"] = True
    assert rules(example) == {"choice"}


@pytest.mark.parametrize("html", [
    "<script>alert(1)</script>", "<p onclick='x()'>a</p>", "<img src=x onerror=alert(1)>", "<a href='javascript:x'>a</a>",
    "<p id='quiz'>a</p>", "<style>p{}</style>", "<iframe></iframe>", "<svg><p>a</p></svg>", "<!-- x -->", "<!DOCTYPE html>",
    "<?php x?>", "<p>a", "a</p>", "<p><strong>a</p></strong>", "a<script", "<br/onload=x>", "<![CDATA[x]]>", "<!--",
])
def test_html_rejected(example, html):
    assert co.html_errors(html)
    example["blocks"][0]["html"] = html
    assert rules(example) == {"html"}


@pytest.mark.parametrize("html", ["<p>a &lt; b，1 < 2</p>", "a<br>b<br/>c", "<table><tr><td>1</td></tr></table>", "纯文字"])
def test_html_allowed(html):
    assert co.html_errors(html) == []


def test_html_checked_in_every_html_field(example, patch):
    example["blocks"][1]["steps"][1]["html"] = "<img src=x>"
    assert rules(example) == {"html"}
    patch["blocks"][1]["html"] = "<img src=x>"
    assert rules(patch) == {"html"}
    example = copy.deepcopy(SAMPLES["OV-003-01"])
    example["blocks"][-1]["explanation"] = "<img src=x>"
    assert rules(example) == {"html"}


def test_rebind(example):
    course = co.Course()
    assert co.rebind(example, course) == "keep"
    kp = course.kps["KP-RAG-003"]
    kp["session"], kp["pages"] = "S02", []          # 只换位置
    assert co.rebind(example, course) == "keep"
    kp["objectives"] = kp["objectives"][:1]
    assert co.rebind(example, course) == "review"
    assert co.rebind(example, course, "keep") == "keep"
    assert co.rebind(example, course, "keep", chain_complete=False) == "review"     # 清单缺了一份，keep 不算数
    assert co.rebind(example, co.Course(), "review") == "review"                    # 内容没变，清单说复核也复核
    kp["retired"] = True
    assert co.rebind(example, course, "keep") == "disable"
    course = co.Course()
    course.pages["PG-S01-003"]["slots"].remove("NODE-S01-007")
    assert co.rebind(example, course, "keep") == "disable"


def test_node_rev_ignores_whitespace_and_markup():
    rev = lambda html: co.page_nodes(html)[0]["NODE-S01-001"]["rev"]  # noqa: E731
    base = rev('<section data-node-id="NODE-S01-001"><p>a b</p></section>')
    assert rev('<section data-node-id="NODE-S01-001">\r\n <p><b>a</b>\n b</p><script>x</script></section>') == base
    assert rev('<section data-node-id="NODE-S01-001"><p>a c</p></section>') != base


@pytest.mark.parametrize("html", [
    '<div data-node-id="N1"><div data-node-id="N2"></div></div>', '<div data-node-id="N1">',
    '<div data-node-id="N1"></div><div data-node-id="N1"></div>', '<div data-node-id="N1"><p></div></p>',
])
def test_page_node_problems_found(html):
    assert co.page_nodes(html)[1]


def test_stray_end_tag_keeps_node_boundary():
    nodes, errors = co.page_nodes('<div data-node-id="N1"><h2>a</h2>b</p><p>c</p></div><p>d</p>')
    assert errors == [] and nodes == co.page_nodes('<div data-node-id="N1">abc</div>')[0]


@pytest.mark.parametrize("page", COURSE.pages.values(), ids=lambda p: p["id"])
def test_current_pages_follow_conventions(page):
    html = (ROOT / page["file"]).read_text(encoding="utf8")
    assert page["errors"] == []
    assert list(page["nodes"]) == page["slots"]
    assert {n["tag"] for n in page["nodes"].values()} <= set(co.RULES["page_conventions"]["node_tags"])
    assert not re.search(r"nth-child|nth-of-type|SiblingElement|nextElementSibling|Content-Security-Policy|\bwb-", html)
