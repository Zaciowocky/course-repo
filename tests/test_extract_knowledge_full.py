"""细粒度教材提取：分批、合并、覆盖、续跑均不调真实模型。"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import extract_knowledge_full as full  # noqa: E402


def make_mindmap(path: Path) -> Path:
    raw = {
        "l": "测试教材",
        "c": [
            {"l": "第一章", "c": [
                {"l": f"第一章第{i}个概念 [P{i:03d}]，包含定义、机制和示例。"}
                for i in range(1, 5)
            ]},
            {"l": "第二章", "c": [
                {"l": f"第二章第{i}个概念 [P{i + 4:03d}]，包含条件与常见误用。"}
                for i in range(1, 5)
            ]},
        ],
    }
    path.write_text("const RAW = " + json.dumps(raw, ensure_ascii=False) + ";\nconst NEXT = 1;", encoding="utf-8")
    return path


def fake_batch_doc(batch_number: int) -> str:
    if batch_number == 1:
        kps = [{
            "id": "KP-TST-001", "title": "概念甲", "prerequisites": [],
            "difficulty": "入门", "objectives": ["能解释概念甲"],
            "assessment": "能独立说明概念甲", "source_pages": "P001",
            "misconceptions": [{"code": "MIS-TST-001-01", "name": "混淆定义"}],
            "session": "S99", "core": True,
        }]
    else:
        kps = [
            {
                "id": "KP-TST-001", "title": "概念甲", "prerequisites": [],
                "difficulty": "入门", "objectives": ["能举例说明概念甲"],
                "assessment": "能独立说明概念甲", "source_pages": "P005",
                "misconceptions": [{"code": "MIS-TST-001-01", "name": "混淆定义"}],
            },
            {
                "id": "KP-TST-002", "title": "概念乙", "prerequisites": ["KP-TST-001"],
                "difficulty": "进阶", "objectives": ["能应用概念乙"],
                "assessment": "能用概念乙解决问题", "source_pages": "P006",
                "misconceptions": [{"code": "MIS-TST-002-01", "name": "忽略先修"}],
            },
        ]
    return yaml.safe_dump({"knowledge_points": kps}, allow_unicode=True, sort_keys=False)


def test_extract_batches_merges_and_covers_all(tmp_path: Path):
    source = make_mindmap(tmp_path / "mindmap.html")
    out = tmp_path / "task"
    calls = []

    def caller(prompt, system):
        import re
        number = int(re.search(r"第 (B\d+) 批", prompt).group(1)[1:])
        calls.append(number)
        return fake_batch_doc(number), {"usage": {"total_tokens": 100}}

    assert full.run(source, "测试课", "TST", out, max_chars=170, caller=caller) == 0
    assert len(calls) == 2
    doc = yaml.safe_load((out / "kp-draft.yaml").read_text(encoding="utf-8"))
    assert len(doc["knowledge_points"]) == 2  # 完全同名只合并，不机械限数
    first, second = doc["knowledge_points"]
    assert first["id"] == "KP-TST-001"
    assert second["prerequisites"] == ["KP-TST-001"]  # 跨批旧 ID 已映射到正式 ID
    assert first["objectives"] == ["能解释概念甲", "能举例说明概念甲"]
    assert "P005" in first["source_pages"]
    assert all("session" not in kp and "core" not in kp for kp in doc["knowledge_points"])
    assert second["misconceptions"][0]["code"] == "MIS-TST-002-01"
    coverage = (out / "coverage.md").read_text(encoding="utf-8")
    assert "B001" in coverage and "B002" in coverage
    assert "⚠️ 空批次" not in coverage
    plan = json.loads((out / "batches-plan.json").read_text(encoding="utf-8"))
    assert plan["batch_count"] == 2
    assert plan["sha256"]


def test_dry_run_never_calls_model(tmp_path: Path):
    source = make_mindmap(tmp_path / "mindmap.html")
    out = tmp_path / "dry"

    def boom(*args, **kwargs):
        raise AssertionError("dry-run 不应调用模型")

    assert full.run(source, "测试课", "TST", out, dry_run=True, caller=boom) == 0
    assert not (out / "kp-draft.yaml").exists()
    assert (out / "prompts" / "B001.md").exists()


def test_resume_reuses_valid_batches(tmp_path: Path):
    source = make_mindmap(tmp_path / "mindmap.html")
    out = tmp_path / "task"

    def caller(prompt, system):
        import re
        number = int(re.search(r"第 (B\d+) 批", prompt).group(1)[1:])
        return fake_batch_doc(number), {"usage": {"total_tokens": 100}}

    assert full.run(source, "测试课", "TST", out, max_chars=170, caller=caller) == 0

    def boom(*args, **kwargs):
        raise AssertionError("resume 不应重跑已存在批次")

    assert full.run(source, "测试课", "TST", out, max_chars=170, resume=True, caller=boom) == 0


def test_same_title_does_not_create_self_prerequisite():
    batches = [{"index": 1}, {"index": 2}]
    docs = [(batch, yaml.safe_load(fake_batch_doc(i + 1))) for i, batch in enumerate(batches)]
    merged, _ = full._merge_batches(docs, "TST")
    assert merged["knowledge_points"][0]["prerequisites"] == []
