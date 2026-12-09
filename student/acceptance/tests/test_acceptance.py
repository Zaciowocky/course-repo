"""整体验收跑进 CI：四个模拟学生走完整条链路，任务书 3.2 阶段③的每条标准都有检查，且全部通过。"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import simulate  # noqa: E402


def test_stage3_acceptance():
    rows = simulate.run()
    assert {r["item"] for r in rows} == {"两层 warm-up", "事件与记忆库", "扩展针对缺口", "核心目标覆盖率 100%", "按期推送变式题"}
    failed = [r for r in rows if not r["ok"]]
    assert not failed, simulate.report(failed)


def test_report_marks_failures():
    out = simulate.report([{"item": "按期推送变式题", "who": "小误 第 3 天", "expect": "[3]", "got": "[]", "ok": False}])
    assert "**不通过**" in out and out.endswith("0 / 1 项通过")
