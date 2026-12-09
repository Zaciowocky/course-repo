"""跨版本再绑定测试跑进 CI：四类变更各有合法与异常样例，加上复核闭环、跨版本、出错与断电恢复，全部通过。"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import rebind_cases  # noqa: E402

FOUR = ("排版 layout", "节点调整 restructure", "结论修订 conclusion", "知识点替换 kp_change")


def test_rebind_cases():
    rows = rebind_cases.run()
    assert {r["kind"] for r in rows} == {*FOUR, "跨版本", "恢复"}
    for kind in FOUR:
        assert {r["legal"] for r in rows if r["kind"] == kind} >= {"合法", "异常"}, kind
    failed = [r for r in rows if not r["ok"]]
    assert not failed, rebind_cases.report(failed)


def test_report_marks_failures():
    out = rebind_cases.report([rebind_cases.row("恢复", "异常", "样例", {"007": "挂回"}, {"007": "复核"})])
    assert "| 007 挂回 | 007 复核 | **不通过** |" in out and out.endswith("0 / 1 项通过")
