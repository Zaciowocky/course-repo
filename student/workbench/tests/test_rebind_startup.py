"""开工作台时自动再绑定；学伴按新内容重写的补充写入后，待复核的旧补充停用。"""
import json
import pathlib
import sys

from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "tests"))
import workbench as wb  # noqa: E402
import rebind as rb  # noqa: E402
from test_rebind import NEW, OLD, Pack, make  # noqa: E402

ANSWER = {"course_id": "RAG", "version": OLD, "session_id": "S01", "kp_id": "KP-RAG-003", "op": "answer",
          "result": "correct", "hint_level": 0, "item_kind": "check"}


def open_app(pack, data):
    app = wb.create_app(course_dir=pack.root, data_dir=data)
    return app, TestClient(app, base_url="http://127.0.0.1:18090")


def test_startup_rebinds_overlays_and_profile(tmp_path):
    pack = Pack(tmp_path / "pack")
    app, _ = open_app(pack, tmp_path / "data")
    assert app.state.rebind is None and wb.rebind_note(app.state.rebind) is None
    store, learner = app.state.store, app.state.events.open()
    for spec in (("PG-S01-003", "NODE-S01-007", 1), ("PG-S01-003", "NODE-S01-008", 2)):
        assert store.save(make(store.course(), *spec)) == []
    for _ in range(3):
        learner.record_event(ANSWER)
    learner.close()
    pack.reword("PG-S01-003", "NODE-S01-008")
    pack.release(NEW, {"type": "conclusion", "nodes": ["NODE-S01-008"], "kps": ["KP-RAG-003"], "overlay_action": "review"})
    app, c = open_app(pack, tmp_path / "data")                       # 换了版本以后再开工作台
    assert wb.rebind_note(app.state.rebind) == "课程 RAG 现在是 0.3.0：补充挂回 0、待复核 2、停用 0；画像里 1 个知识点待复核"
    body = c.get("/api/pages/PG-S01-003/overlays").json()
    assert body["overlays"] == [] and [s["id"] for s in body["skipped"]] == ["OV-003-01", "OV-003-02"]
    state = app.state.events.open().get_kp_state(kp_ids=["KP-RAG-003"])["items"][0]
    assert (state["pending"], state["pending_reason"]) == (1, "kp_changed")
    app.state.events.learner.close()
    again, _ = open_app(pack, tmp_path / "data")
    assert again.state.rebind is None                                   # 都对照过了，再开不动


def test_rewritten_overlay_replaces_the_one_under_review(tmp_path):
    pack = Pack(tmp_path / "pack")
    store = wb.Store(pack.root, tmp_path / "data")
    for spec in (("PG-S01-003", "NODE-S01-008", 1), ("PG-S01-003", "NODE-S01-009", 2)):
        assert store.save(make(store.course(), *spec)) == []
    pack.reword("PG-S01-003", "NODE-S01-008")
    pack.reword("PG-S01-003", "NODE-S01-009")
    pack.release(NEW, None)
    assert [o["result"] for o in rb.run(store)["overlays"]] == ["review", "review"]
    assert store.save(make(store.course(), "PG-S01-003", "NODE-S01-008", 3)) == []     # 学伴按新内容重写了 008 上的
    folder = store.root / "RAG/PG-S01-003"
    status = {p.stem: json.loads(p.read_text(encoding="utf8"))["status"] for p in folder.glob("*.json")}
    assert status == {"OV-003-01": "disabled", "OV-003-02": "needs_review", "OV-003-03": "active"}
    assert [o["id"] for o in store.load(store.course(), "PG-S01-003")[0]] == ["OV-003-03"]


def test_failed_rebind_does_not_block_startup(tmp_path, monkeypatch):
    monkeypatch.setattr(rb, "run", lambda *a: 1 / 0)
    app, c = open_app(Pack(tmp_path / "pack"), tmp_path / "data")
    assert app.state.rebind == {"failed": "ZeroDivisionError"} and c.get("/").status_code == 200
    assert wb.rebind_note(app.state.rebind) == "课程改版后的再绑定没做成（ZeroDivisionError），下次启动再试"
    out = {"course_id": "RAG", "version": NEW, "overlays": [{"result": "keep"}], "kps_changed": [], "bad_lists": {"0.3.0.yaml": ["…"]},
           "failed": "OSError，已还原到改版前", "profile_failed": "LocalError"}
    assert wb.rebind_note(out) == ("课程 RAG 现在是 0.3.0：补充挂回 1、待复核 0、停用 0；画像里 0 个知识点待复核；1 份迁移清单不合格，当作没有；"
                                   "补充没改成（OSError，已还原到改版前）；画像没对照完（LocalError）")
