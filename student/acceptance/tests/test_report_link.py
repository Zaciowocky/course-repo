"""第 14 周进度上报联调跑进 CI：六个模拟学生的工作台连真的课程服务代码（本进程、临时库），每一项都通过。"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import report_link  # noqa: E402


def test_report_progress_link():
    rows = report_link.run()
    assert [r["item"] for r in rows] == ["首次登录先改密", "课程版本闸", "离线补报", "预览即所发", "两档", "只含统计字段",
                                         "report_id 去重", "班级视图", "我的数据（清空）"]
    failed = [r for r in rows if not r["ok"]]
    assert not failed, report_link.report(failed)
