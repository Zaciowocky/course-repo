"""第 17 周个性化学习演示的彩排自检进 CI：两个模拟学生照讲稿走一遍（替身学伴、本进程里的中枢），每项都要通过。"""
import importlib.util
import pathlib

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "demo" / "run_personal.py"


def test_rehearsal_passes(capsys):
    spec = importlib.util.spec_from_file_location("run_personal", SCRIPT)
    rp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rp)
    ok = rp.check()
    out = capsys.readouterr().out
    assert ok, out
    assert out.strip().splitlines()[-1] == "通过"
