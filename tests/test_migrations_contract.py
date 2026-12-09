"""迁移清单契约（migrations.schema.json）的样例，以及它与 ids.yaml、overlay-rules.yaml 的一致性。"""
import copy
import json
import pathlib

import jsonschema
import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]


def read(rel):
    text = (ROOT / rel).read_text(encoding="utf8")
    return json.loads(text) if rel.endswith(".json") else yaml.safe_load(text)


SCHEMA = read("contracts/migrations.schema.json")
FOUR_TYPES = {
    "layout": {"pages": ["PG-S01-002"], "overlay_action": "keep", "note": "换版式，文字不变"},
    "restructure": {"moves": [{"node": "NODE-S01-009", "to_page": "PG-S01-011"}], "nodes": ["NODE-S01-013"],
                    "overlay_action": "keep", "note": "拆页，后半挪到新页"},
    "conclusion": {"nodes": ["NODE-S01-008"], "kps": ["KP-RAG-003"], "overlay_action": "review", "note": "改了结论"},
    "kp_change": {"kps": ["KP-RAG-005"], "overlay_action": "disable", "note": "停用 KP-RAG-005"},
}
SAMPLE = {"version": "migrations.v0.1", "course_id": "RAG", "from": "0.2.0", "to": "0.3.0",
          "changes": [{"type": t, **c} for t, c in FOUR_TYPES.items()]}


def errors(doc):
    return list(jsonschema.Draft7Validator(SCHEMA).iter_errors(doc))


def test_sample_with_four_types():
    jsonschema.Draft7Validator.check_schema(SCHEMA)
    assert not errors(SAMPLE)


def test_pure_addition_has_no_changes():
    """v0.1.1 只加了一个节点：清单可以没有变更。"""
    assert not errors({"version": "migrations.v0.1", "course_id": "RAG", "from": "0.1.0", "to": "0.1.1", "changes": []})


def test_readme_example_is_valid():
    text = (ROOT / "contracts/README.md").read_text(encoding="utf8")
    block = text.split("### migrations v0.1")[1].split("```yaml\n")[1].split("```")[0]
    assert not errors(yaml.safe_load(block))


@pytest.mark.parametrize("break_it", [
    lambda d: d["changes"][0].update(moves=[{"node": "NODE-S01-001", "to_page": "PG-S01-002"}]),   # 只有 restructure 能挪节点
    lambda d: d["changes"][0].pop("pages"),                                                      # 没写改了哪里
    lambda d: d["changes"][0].update(overlay_action="delete"),
    lambda d: d["changes"][0].update(type="typo"),
    lambda d: d["changes"][0].pop("note"),
    lambda d: d["changes"][1]["moves"][0].pop("to_page"),
    lambda d: d["changes"][2].update(nodes=[]),
    lambda d: d.update({"from": "v0.2.0"}),                                                     # 写法同 course.version，不带 v
    lambda d: d.update(version="migrations.v0.2"),
    lambda d: d.update(extra=1),
], ids=["moves-not-restructure", "no-scope", "bad-action", "bad-type", "no-note", "move-without-page",
        "empty-nodes", "tag-style-version", "unknown-version", "extra-field"])
def test_rejects(break_it):
    doc = copy.deepcopy(SAMPLE)
    break_it(doc)
    assert errors(doc)


def test_ids_follow_ids_yaml():
    ids = read("contracts/ids.yaml")["prefixes"]
    defs = SCHEMA["definitions"]
    assert defs["page"]["pattern"] == ids["page"]["pattern"]
    assert defs["node"]["pattern"] == ids["node"]["pattern"]
    assert defs["kp"]["pattern"] == ids["knowledge"]["pattern"]
    assert SCHEMA["properties"]["course_id"]["pattern"] == ids["course"]["pattern"]


def test_actions_and_types_follow_other_contracts():
    """处理方式与 overlay-rules.yaml 的 rebind_status 一一对应；变更类型是任务书 4.5 的四类。"""
    change = SCHEMA["definitions"]["change"]["properties"]
    rules = read("contracts/overlay-rules.yaml")
    assert set(change["overlay_action"]["enum"]) == set(rules["rebind_status"])
    assert set(change["type"]["enum"]) == set(FOUR_TYPES)
    assert set(rules["rebind_status"].values()) == set(read("contracts/overlay.schema.json")["properties"]["status"]["enum"])
    assert [r["action"] for r in rules["rebind"]] == ["disable", "disable", "review", "keep", "review", "keep"]
