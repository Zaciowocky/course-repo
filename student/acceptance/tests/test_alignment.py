"""实验一跑进 CI：8 页 × 7 种画像要补充、越级要补充、学伴故意写错，全部符合预期；关掉写入前检查时抓得出来。"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import alignment  # noqa: E402


def test_alignment_experiment():
    rows = alignment.run()
    assert {r["group"] for r in rows} == {"针对缺口", "越级", "故障"}
    target = [r for r in rows if r["group"] == "针对缺口"]
    assert len(target) == 8 * 7 - 1                                    # 第一页没有先修
    assert {r["what"] for r in rows if r["group"] == "故障"} == {*alignment.FAULTS, "改回正常"}
    failed = [r for r in rows if not r["ok"]]
    assert not failed, alignment.report(failed)


def test_catches_missing_checks(monkeypatch):
    """写入前检查关掉（什么都放行），学伴写错的补充就会写进去，实验应当报不通过。"""
    monkeypatch.setattr(alignment.sim.wb.co, "check", lambda ov, course: [])
    rows = alignment.run(pages=["PG-S01-002"])
    bad = {r["what"] for r in rows if not r["ok"]}
    assert {"塞脚本", "来源没登记", "漏一条目标"} <= bad


def test_report_marks_failures():
    row = {"group": "越级", "page": "PG-S01-001", "who": "初步掌握", "what": "点名要 transfer_task", "expect": "degraded", "got": "saved",
           "ok": False}
    out = alignment.report([row])
    assert "**不通过**" in out and out.endswith("共 1 项，0 项符合预期")
