"""课程同步：查新版本、下载、学到一半不切换、换完再绑定。老师的课程仓库用临时 git 仓库模拟，学生的课程包是它的 clone。"""
import json
import pathlib
import shutil
import subprocess
import sys
import types

import pytest

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))
import workbench as wb  # noqa: E402
import sync as sy  # noqa: E402
from test_rebind import NEW, OLD, Pack, make  # noqa: E402


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), "-c", "user.name=老师", "-c", "user.email=teacher@example.com", *args],
                          check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def publish(pack, version, *changes):
    """老师发版：改好的课程包提交、打 tag。"""
    if version != OLD:
        pack.release(version, *changes)
    git(pack.root, "add", "-A")
    git(pack.root, "commit", "-q", "-m", f"发布 {version}")
    git(pack.root, "tag", f"v{version}")


@pytest.fixture
def w(tmp_path):
    """老师的课程仓库（发了 v0.2.0）和学生 clone 下来的课程包。"""
    pack = Pack(tmp_path / "teacher")
    git(pack.root, "init", "-q")
    publish(pack, OLD)
    course, data = tmp_path / "course", tmp_path / "data"
    assert sy.clone(str(pack.root), course) == f"v{OLD}"
    store = wb.Store(course, data)
    events = wb.Events(store, data)
    yield types.SimpleNamespace(pack=pack, course=course, data=data, store=store, events=events, sync=sy.Sync(store, events, data))
    if events.learner:
        events.learner.close()


def learn(w, page, result="correct"):
    w.events.record({"page_id": page, "op": "page_enter"})
    w.events.record({"page_id": page, "op": "answer", "activity_id": f"ACT-{page[3:6]}-{page[-3:]}", "result": result})


def on_disk(w):
    return wb.co.Course(w.course).version


def test_check_downloads_without_switching(w):
    state = w.sync.state()
    assert (state["current"], state["latest"], state["enabled"], state["stale"], state["busy"]) == (OLD, None, True, True, [])
    publish(w.pack, NEW)
    status, state = w.sync.check()
    assert status == 200
    assert (state["latest"], state["newer"], state["downloaded"], state["source"], state["stale"]) == (f"v{NEW}", True, f"v{NEW}", "git", False)
    assert on_disk(w) == OLD and f"v{NEW}" in git(w.course, "tag", "--list").split()       # 拿到了，眼前的没换
    assert w.sync.check()[1]["downloaded"] == f"v{NEW}"                                    # 再查不重复下载


def test_half_finished_lesson_waits_unless_confirmed(w):
    learn(w, "PG-S01-001")                                      # S01 四页只做对了第一页的即学即测
    publish(w.pack, NEW)
    w.sync.check()
    assert w.sync.state()["busy"] == [{"session_id": "S01", "done": 1, "total": 4}]
    status, out = w.sync.switch()
    assert status == 409 and out["busy"][0]["session_id"] == "S01" and on_disk(w) == OLD
    status, out = w.sync.switch(confirm=True)
    assert status == 200 and (out["from"], out["to"]) == (OLD, NEW) and on_disk(w) == NEW
    lesson = w.events.open().get_lesson_state(course_id="RAG", session_id="S01")["lesson"]
    assert lesson["pinned_version"] == NEW                      # 学生确认了：这节课改固定在新版本
    state = w.sync.state()
    assert (state["current"], state["downloaded"], state["switched"]["to"]) == (NEW, None, NEW)
    assert w.sync.switch()[0] == 409                            # 没有更新的了


def test_switch_rebinds_overlays(w):
    assert w.store.save(make(w.store.course(), "PG-S01-003", "NODE-S01-008")) == []
    w.pack.reword("PG-S01-003", "NODE-S01-008")
    publish(w.pack, NEW, None)                                  # 改了措辞，没附迁移清单：按指纹判，复核
    w.sync.check()
    assert w.sync.switch()[1]["rebind"] == {"keep": 0, "review": 1, "disable": 0, "kps_changed": 0}
    ov = json.loads((w.store.root / "RAG/PG-S01-003/OV-003-01.json").read_text(encoding="utf8"))
    assert (ov["status"], ov["course_version"]) == ("needs_review", OLD)            # 待复核的留着原来的版本（rebind.py）


def test_does_not_touch_edited_or_foreign_course(w, tmp_path):
    publish(w.pack, NEW)
    w.sync.check()
    page = w.course / "materials/S01/pg-001.html"
    page.write_text(page.read_text(encoding="utf8") + "<!-- 改过 -->", encoding="utf8")
    status, out = w.sync.switch()
    assert status == 409 and "改过" in out["detail"] and on_disk(w) == OLD

    store = wb.Store(wb.REPO, tmp_path / "dev")                 # 开发时课程包就是工作台的仓库
    dev = sy.Sync(store, wb.Events(store, tmp_path / "dev"), tmp_path / "dev")
    state = dev.state()
    assert not state["enabled"] and "工作台所在的仓库" in state["why_not"] and not state["stale"]
    assert dev.check()[0] == 409 and dev.switch(confirm=True)[0] == 409

    plain = tmp_path / "plain"
    shutil.copytree(w.pack.root, plain, ignore=shutil.ignore_patterns(".git"))
    store = wb.Store(plain, tmp_path / "plain-data")
    assert "不是 git clone" in sy.Sync(store, wb.Events(store, tmp_path / "plain-data"), tmp_path / "plain-data").why_not()


def test_offline_changes_nothing(w, tmp_path):
    publish(w.pack, NEW)
    w.pack.root.rename(tmp_path / "moved")                      # 连不上老师的仓库
    status, state = w.sync.check()
    assert status == 200 and "ls-remote" in state["problem"] and state["latest"] is None and state["downloaded"] is None
    assert on_disk(w) == OLD


class Account:
    """登录了的账号替身：hub.course_version 回 answer，或抛 answer 这个异常。"""

    def __init__(self, answer):
        self.answer, self.hub = answer, self

    def token(self):
        return "t"

    def course_version(self, token, course_id):
        if isinstance(answer := self.answer, Exception):
            raise answer
        return answer


def test_asks_course_hub_first_then_git(w):
    publish(w.pack, NEW)
    status, state = sy.Sync(w.store, w.events, w.data, Account({"latest_tag": f"v{NEW}", "changelog": "S01 第 3 页改了措辞"})).check()
    assert (status, state["source"], state["changelog"], state["downloaded"]) == (200, "hub", "S01 第 3 页改了措辞", f"v{NEW}")
    _, state = sy.Sync(w.store, w.events, w.data, Account(wb.hb.HubError(0, "OFFLINE", "连不上"))).check()
    assert (state["source"], state["latest"]) == ("git", f"v{NEW}")
    assert sy.Sync(w.store, w.events, w.data, Account(None)).check()[1]["source"] == "git"           # 回了个空
    _, state = sy.Sync(w.store, w.events, w.data, Account({"latest_tag": "v9.9.9"})).check()
    assert "v9.9.9" in state["problem"] and state["downloaded"] == f"v{NEW}"      # 课程服务说有、仓库里没有：不动


def test_clone_takes_newest_tag(w, tmp_path):
    publish(w.pack, NEW)
    assert sy.clone(str(w.pack.root), tmp_path / "again") == f"v{NEW}"
    assert wb.co.Course(tmp_path / "again").version == NEW
    with pytest.raises(sy.SyncError):
        sy.clone(str(tmp_path / "nowhere"), tmp_path / "none")
    assert (sy.newest(["v0.10.0", "v0.9.1", "draft", "0.2.0"]), sy.newer("v0.3.0", "0.2.0"), sy.newer(None, "0.2.0")) == ("v0.10.0", True, False)
