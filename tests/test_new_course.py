"""new_course 总控脚本的单元测试（不调模型、不碰真实课程目录）。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import new_course  # noqa: E402


@pytest.fixture()
def course_root(tmp_path: Path) -> Path:
    """搭一个最小课程目录：1 个来源、3 个知识点、S01 大纲。"""
    root = tmp_path / "courses" / "demo"
    (root / "course" / "knowledge").mkdir(parents=True)
    (root / "materials" / "S01").mkdir(parents=True)

    kp = lambda n: {  # noqa: E731
        "id": f"KP-DEMO-{n:03d}", "title": f"知识点{n}", "session": "S01",
        "prerequisites": [], "difficulty": "入门", "core": True,
        "objectives": ["能说出要点"], "assessment": "测一测",
        "misconceptions": [{"code": f"MIS-DEMO-{n:03d}-01", "name": "误区"}],
        "sources": ["SRC-001"],
    }
    (root / "course" / "knowledge" / "knowledge_points.yaml").write_text(
        yaml.safe_dump({"knowledge_points": [kp(1), kp(2), kp(3)]}, allow_unicode=True),
        encoding="utf-8")
    (root / "course" / "knowledge" / "sources.yaml").write_text(
        yaml.safe_dump({"sources": [{"id": "SRC-001", "title": "教材"}]}, allow_unicode=True),
        encoding="utf-8")
    (root / "course" / "syllabus.yaml").write_text(
        yaml.safe_dump({"sessions": [
            {"id": "S01", "knowledge_points": ["KP-DEMO-001", "KP-DEMO-002"]},
            {"id": "S02", "knowledge_points": ["KP-DEMO-003"]},
        ]}, allow_unicode=True),
        encoding="utf-8")
    (root / "materials" / "manifest.yaml").write_text(
        yaml.safe_dump({"version": "0.1.0", "pages": [
            {"id": "PG-S01-001", "file": "materials/S01/pg-001.html",
             "kp": "KP-DEMO-001", "slots": []},
        ]}), encoding="utf-8")
    return root


def test_next_task_id_increments(tmp_path: Path):
    year = new_course._this_year()
    assert new_course.next_task_id(tmp_path) == f"TASK-{year}-001"
    (tmp_path / f"TASK-{year}-003").mkdir()
    (tmp_path / "TASK-1999-099").mkdir()  # 其他年份不影响
    (tmp_path / "其他目录").mkdir()
    assert new_course.next_task_id(tmp_path) == f"TASK-{year}-004"


def test_page_plan_filters_session(course_root: Path):
    assert new_course.page_plan(course_root) == [
        ("S01", ["KP-DEMO-001", "KP-DEMO-002"]),
        ("S02", ["KP-DEMO-003"]),
    ]
    assert new_course.page_plan(course_root, "S02") == [("S02", ["KP-DEMO-003"])]


def test_done_kps_from_manifest(course_root: Path):
    assert new_course.done_kps(course_root) == {"KP-DEMO-001"}


def _args(**kw):
    import argparse
    base = dict(root=None, session="S01", kp=None, kps_per_page=1,
                task=None, note="", yes=False)
    base.update(kw)
    return argparse.Namespace(**base)


def test_generate_without_yes_never_calls_model(course_root: Path, monkeypatch, capsys):
    def boom(*a, **kw):
        raise AssertionError("不加 --yes 不该调模型")
    monkeypatch.setattr(new_course, "generate_page", boom)
    monkeypatch.setattr(new_course, "run_tool", boom)
    rc = new_course.cmd_generate(_args(root=course_root))
    assert rc == 0
    assert "未加 --yes" in capsys.readouterr().out


def test_generate_skips_kp_with_existing_page(course_root: Path, monkeypatch, capsys):
    made = []
    monkeypatch.setattr(new_course, "generate_page",
                        lambda brief, root: made.append(brief) or 0)
    monkeypatch.setattr(new_course, "run_tool", lambda *a, **kw: None)
    rc = new_course.cmd_generate(_args(root=course_root, yes=True))
    assert rc == 0
    assert len(made) == 1  # KP-DEMO-001 已有页面，只生成 002
    assert "1 页待生成" in capsys.readouterr().out


def test_generate_groups_multiple_kps_per_page(course_root: Path, monkeypatch):
    made = []
    monkeypatch.setattr(new_course, "generate_page",
                        lambda brief, root: made.append(brief.read_text(encoding="utf-8")) or 0)
    monkeypatch.setattr(new_course, "run_tool", lambda *a, **kw: None)
    rc = new_course.cmd_generate(_args(root=course_root, yes=True, kps_per_page=2,
                                        session=None))
    assert rc == 0
    # S01 有 2 个 KP：一页放下；S02 的 1 个 KP 单独一页
    assert len(made) == 2
    assert "kps: KP-DEMO-001, KP-DEMO-002" in made[0]
    assert "kps: KP-DEMO-003" in made[1]


def test_generate_stops_on_first_failure(course_root: Path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(new_course, "generate_page",
                        lambda brief, root: calls.append(brief) or 1)
    monkeypatch.setattr(new_course, "run_tool", lambda *a, **kw: None)
    rc = new_course.cmd_generate(_args(root=course_root, yes=True))
    assert rc == 1
    assert len(calls) == 1  # 一页失败立即停，不继续烧 token
    assert "流水线已停" in capsys.readouterr().err


def test_generate_all_done_is_noop(course_root: Path, monkeypatch, capsys):
    rc = new_course.cmd_generate(_args(root=course_root, session="S01", kp="KP-DEMO-001"))
    # --kp 点名已有页面：视为有意重做，这里不加 --yes 只展示计划
    assert rc == 0
    rc = new_course.cmd_generate(_args(root=course_root, session="S02", kp="KP-DEMO-404"))
    assert rc == 1  # 不属于该节
    assert "不属于课节" in capsys.readouterr().err


def test_prepare_uses_full_extractor_without_quantity_limits(monkeypatch):
    calls = []
    monkeypatch.setattr(new_course, "run_tool", lambda script, argv, what: calls.append((script, argv)))
    rc = new_course.main([
        "prepare", "--source", "教材.pdf", "--course-name", "新课",
        "--kp-prefix", "NEW", "--task", "TASK-2099-001", "--dry-run",
    ])
    assert rc == 0
    script, argv = calls[0]
    assert script == "extract_knowledge_full.py"
    assert argv[0] == "教材.pdf"
    assert "--kp-min" not in argv and "--kp-max" not in argv
    assert "--dry-run" in argv


def test_outline_passes_audience_and_session_constraints(tmp_path: Path, monkeypatch):
    calls = []
    monkeypatch.setattr(new_course, "run_tool", lambda script, argv, what: calls.append((script, argv)))
    task = tmp_path / "task"
    rc = new_course.main([
        "outline", "--root", str(tmp_path), "--task-dir", str(task),
        "--audience", "大一零基础学生", "--sessions", "10", "--target-kps", "30",
        "--dry-run",
    ])
    assert rc == 0
    script, argv = calls[0]
    assert script == "generate_outline.py"
    assert argv[argv.index("--audience") + 1] == "大一零基础学生"
    assert argv[argv.index("--sessions") + 1] == "10"
    assert argv[argv.index("--target-kps") + 1] == "30"
