"""补充格式契约（overlay.schema.json、overlay-rules.yaml）与其他契约、样例的一致性。"""
import json
import pathlib

import jsonschema
import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
SAMPLES = sorted((ROOT / "overlay/samples").glob("*.json"))


def read(rel):
    text = (ROOT / rel).read_text(encoding="utf8")
    return json.loads(text) if rel.endswith(".json") else yaml.safe_load(text)


SCHEMA = read("contracts/overlay.schema.json")
PROPS = SCHEMA["properties"]


@pytest.mark.parametrize("path", SAMPLES, ids=lambda p: p.stem)
def test_sample_matches_schema(path):
    overlay = json.loads(path.read_text(encoding="utf8"))
    jsonschema.validate(overlay, SCHEMA)
    assert path.stem == overlay["id"]


def test_samples_exist():
    assert len(SAMPLES) >= 2


def test_kinds_follow_state_gate():
    """schema 里“档位 → 种类”的限制与 state-gate.yaml 完全一致。"""
    states = {s: v for s, v in read("contracts/state-gate.yaml")["states"].items() if v["may_generate_overlay"]}
    bound = {}
    for rule in SCHEMA["allOf"]:
        state = rule["if"]["properties"]["trigger"]["properties"]["state"]["const"]
        bound[state] = rule["then"]["properties"]["kind"]["enum"]
    deck = read("contracts/state-gate.yaml")["deck_pregen"]          # 放映模式预生成（docs/deck-mode.md）
    want = {s: list(v["overlay_kinds"]) for s, v in states.items()}
    for s, rule in deck.items():
        want.setdefault(s, [])
        want[s] += (["insert_slide"] if rule["insert"] != "never" else []) + ["explain_pack"]
    assert bound == {**want, "reading": ["extend_reading"]}
    assert set(PROPS["trigger"]["properties"]["state"]["enum"]) == set(states) | set(deck) | {"reading"}
    assert set(PROPS["kind"]["enum"]) == {k for v in bound.values() for k in v}


def test_enums_and_ids_follow_other_contracts():
    ids = read("contracts/ids.yaml")["prefixes"]
    events = read("contracts/events.schema.json")["properties"]
    choice = SCHEMA["definitions"]["choice_block"]["properties"]
    assert PROPS["id"]["pattern"] == ids["overlay"]["pattern"]
    assert PROPS["node_id"]["pattern"] == ids["node"]["pattern"]
    assert PROPS["page_id"]["pattern"] == ids["page"]["pattern"]
    assert set(choice["item_kind"]["enum"]) <= set(events["item_kind"]["enum"])
    assert SCHEMA["definitions"]["misconception"]["pattern"] == events["misconception"]["pattern"]


@pytest.mark.parametrize("change", [
    {"kind": "variant_practice"}, {"sources": []}, {"blocks": []}, {"status": "deleted"},
    {"student_text": "学生原话"}, {"generated_at": "2026-12-02T09:00:00-05:00"},
    {"trigger": {"reason": "misconception", "state": "gap", "event_ids": ["3f2b8c1e-6d4a-4e0b-9a57-1c2d3e4f5a6b"]}},
    {"blocks": [{"type": "script", "html": "x"}]},
    {"trigger": {"reason": "gap", "state": "gap", "event_ids": []}},                   # 普通补充必须有作答证据
    {"trigger": {"reason": "pregen", "state": "gap", "event_ids": []}},                # pregen 只给放映模式的两种补充
    {"trigger": {"reason": "reading", "state": "gap", "event_ids": []}},
], ids=lambda c: next(iter(c)))
def test_schema_rejects(change):
    overlay = {**json.loads(SAMPLES[0].read_text(encoding="utf8")), **change}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(overlay, SCHEMA)


def test_only_pregen_and_reading_may_have_no_evidence():
    overlay = json.loads(SAMPLES[0].read_text(encoding="utf8"))
    pack = {**overlay, "kind": "explain_pack", "trigger": {"reason": "pregen", "state": "gap", "event_ids": []}}
    jsonschema.validate(pack, SCHEMA)
    jsonschema.validate({**overlay, "kind": "extend_reading", "trigger": {"reason": "reading", "state": "reading", "event_ids": []}}, SCHEMA)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**pack, "trigger": overlay["trigger"]}, SCHEMA)
