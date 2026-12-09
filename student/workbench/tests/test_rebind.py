"""课程改版后的再绑定：按迁移清单给补充定去留、画像标待复核与解除、出错还原、断电后接着做。"""
import json
import pathlib
import re
import shutil
import sys
import uuid

import pytest
import yaml

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402
import rebind as rb  # noqa: E402

co = wb.co
OLD, NEW = "0.2.0", "0.3.0"


class Pack:
    """一份能改的课程包副本，模拟老师发新版本。"""

    def __init__(self, root):
        self.root = root
        for part in ("course", "materials"):
            shutil.copytree(wb.REPO / part, root / part)

    def edit(self, rel, change):
        path = self.root / rel
        text = path.read_text(encoding="utf8")
        if rel.endswith(".yaml"):
            data = yaml.safe_load(text)
            change(data)
            text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
        else:
            text = change(text)
        path.write_text(text, encoding="utf8")

    def page(self, page_id):
        return next(p for p in yaml.safe_load((self.root / "materials/manifest.yaml").read_text(encoding="utf8"))["pages"] if p["id"] == page_id)

    def reword(self, page_id, node):
        self.edit(self.page(page_id)["file"], lambda t: t.replace(f'data-node-id="{node}">', f'data-node-id="{node}">\n<p>新写的一句。</p>', 1))

    def cut(self, page_id, node):
        """从页面和 manifest 拿掉一个节点，返回那一段。"""
        found = {}

        def take(text):
            found["html"] = re.search(rf'<section data-node-id="{node}">.*?</section>', text, re.S).group(0)
            return text.replace(found["html"], "")
        self.edit(self.page(page_id)["file"], take)
        self.edit("materials/manifest.yaml", lambda m: next(p for p in m["pages"] if p["id"] == page_id)["slots"].remove(node))
        return found["html"]

    def move(self, node, page_id, to_page, kp):
        """拆页：节点挪到新的一页。"""
        html = self.cut(page_id, node)
        (self.root / "materials/S01/pg-011.html").write_text(f'<html><body data-kp="{kp}">\n{html}\n</body></html>', encoding="utf8")
        self.edit("materials/manifest.yaml", lambda m: m["pages"].append({"id": to_page, "file": "materials/S01/pg-011.html", "kp": kp, "slots": [node]}))

    def kp(self, kp_id, change):
        self.edit("course/knowledge/knowledge_points.yaml", lambda d: change(next(k for k in d["knowledge_points"] if k["id"] == kp_id)))

    def release(self, version=NEW, *changes, frm=OLD):
        """发新版本，附一份从 frm 到 version 的迁移清单；changes 只给一个 None 表示这一版没附清单。"""
        self.edit("course/syllabus.yaml", lambda d: d.update(version=version) or d["course"].update(version=version))
        if changes != (None,):
            doc = {"version": "migrations.v0.1", "course_id": "RAG", "from": frm, "to": version,
                   "changes": [{"note": "改动", **c} for c in changes]}
            (self.root / "materials/migrations").mkdir(exist_ok=True)
            (self.root / f"materials/migrations/{version}.yaml").write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf8")


def make(course, page, node, n=1, code=None):
    """一份对当前课程合格的补充（讲这一页的知识点）。"""
    kp = course.pages[page]["kp"]
    entry, targets = course.kps[kp], list(range(1, len(course.kps[kp]["objectives"]) + 1))
    trigger = {"reason": "misconception", "misconception": code} if code else {"reason": "gap"}
    ov = {"version": "overlay.v0.1", "id": f"OV-{kp[-3:]}-{n:02d}", "course_id": course.id, "course_version": course.version,
          "kp_id": kp, "kp_rev": co.kp_rev(entry), "page_id": page, "node_id": node, "node_rev": course.node(page, node)["rev"],
          "kind": "worked_example", "trigger": {**trigger, "state": "gap", "event_ids": [str(uuid.uuid4())]},
          "targets": targets, "sources": entry["sources"][:1], "title": "补充", "generated_at": "2026-12-01T00:00:00.000Z",
          "blocks": [{"type": "html", "html": "<p>讲解</p>", "covers": targets}], "status": "active"}
    assert co.check(ov, course) == []
    return ov


@pytest.fixture
def env(tmp_path):
    pack = Pack(tmp_path / "pack")
    store = wb.Store(pack.root, tmp_path / "data")
    return pack, store


def put(store, *specs):
    course = store.course()
    for spec in specs:
        assert store.save(make(course, *spec)) == []


def files(store):
    root = store.root / "RAG"
    return {p.relative_to(root).as_posix(): json.loads(p.read_text(encoding="utf8")) for p in sorted(root.glob("PG-*/*.json"))}


def status(store):
    return {k: (v["status"], v["course_version"]) for k, v in files(store).items()}


def test_lists_and_chain(env):
    pack, _ = env
    pack.release("0.2.1", {"type": "layout", "pages": ["PG-S01-002"], "overlay_action": "keep"})
    pack.release(NEW, {"type": "conclusion", "nodes": ["NODE-S01-008"], "overlay_action": "review"}, frm="0.2.1")
    folder = pack.root / "materials/migrations"
    (folder / "0.4.0.yaml").write_text("version: migrations.v0.1\ncourse_id: RAG\nfrom: 0.3.0\nto: 0.4.1\nchanges: []\n", encoding="utf8")
    (folder / "0.5.0.yaml").write_text("version: migrations.v0.1\ncourse_id: XYZ\nfrom: 0.4.0\nto: 0.5.0\nchanges: []\n", encoding="utf8")
    (folder / "0.6.0.yaml").write_text("changes: [", encoding="utf8")
    lists, bad = rb.load_lists(pack.root, "RAG")
    assert set(lists) == {"0.2.0", "0.2.1"}
    assert bad == {"0.4.0.yaml": ["文件名与 to 不一致"], "0.5.0.yaml": ["course_id 不是这门课"], "0.6.0.yaml": ["读不出来：ParserError"]}
    assert [d["to"] for d in rb.chain(lists, "v0.2.0", NEW)[0]] == ["0.2.1", NEW] and rb.chain(lists, OLD, NEW)[1]
    assert rb.chain(lists, "0.1.0", NEW) == ([], False)          # 更早的版本没有清单
    assert rb.chain(lists, NEW, OLD) == ([], False)              # 退回旧版本
    assert rb.chain(lists, OLD, "0.4.0")[1] is False


def test_four_kinds_of_change(env):
    pack, store = env
    put(store, ("PG-S01-002", "NODE-S01-004"), ("PG-S01-003", "NODE-S01-009", 1), ("PG-S01-003", "NODE-S01-013", 2),
        ("PG-S01-003", "NODE-S01-008", 3), ("PG-S01-003", "NODE-S01-007", 4), ("PG-S01-004", "NODE-S01-010"))
    pack.reword("PG-S01-002", "NODE-S01-004")                    # 排版：措辞微调
    pack.move("NODE-S01-009", "PG-S01-003", "PG-S01-011", "KP-RAG-003")
    pack.cut("PG-S01-003", "NODE-S01-013")
    pack.reword("PG-S01-003", "NODE-S01-008")
    pack.kp("KP-RAG-004", lambda k: k.update(retired=True))
    pack.release(NEW, {"type": "layout", "pages": ["PG-S01-002"], "overlay_action": "keep"},
                 {"type": "restructure", "moves": [{"node": "NODE-S01-009", "to_page": "PG-S01-011"}], "overlay_action": "keep"},
                 {"type": "restructure", "nodes": ["NODE-S01-013"], "overlay_action": "disable"},
                 {"type": "conclusion", "nodes": ["NODE-S01-008"], "overlay_action": "review"},
                 {"type": "kp_change", "kps": ["KP-RAG-004"], "overlay_action": "disable"})
    out = rb.run(store)
    assert status(store) == {"PG-S01-002/OV-002-01.json": ("active", NEW), "PG-S01-011/OV-003-01.json": ("active", NEW),
                             "PG-S01-003/OV-003-02.json": ("disabled", OLD), "PG-S01-003/OV-003-03.json": ("needs_review", OLD),
                             "PG-S01-003/OV-003-04.json": ("active", NEW), "PG-S01-004/OV-004-01.json": ("disabled", OLD)}
    why = {o["id"]: (o["result"], o["why"]) for o in out["overlays"]}
    assert why["OV-002-01"] == ("keep", "清单（layout）：keep") and why["OV-003-04"] == ("keep", "清单没写到，内容没变")
    assert why["OV-003-03"] == ("review", "清单（conclusion）：review") and why["OV-004-01"][0] == "disable"
    course = store.course()
    assert [o["id"] for o in store.load(course, "PG-S01-011")[0]] == ["OV-003-01"]
    assert [o["id"] for o in store.load(course, "PG-S01-003")[0]] == ["OV-003-04"]
    assert files(store)["PG-S01-002/OV-002-01.json"]["node_rev"] == course.node("PG-S01-002", "NODE-S01-004")["rev"]
    assert rb.run(store) is None                                  # 都对照过了，再启动不动


@pytest.mark.parametrize("case,expected", [
    ("no-list", ("review", "清单缺了，接不到当前版本，内容变了")),
    ("not-in-list", ("review", "清单没写到，内容变了")),
    ("list-keep", ("keep", "清单（layout）：keep")),
    ("chain-broken", ("review", "清单缺了，接不到当前版本，内容变了")),
    ("keep-but-check-fails", ("review", "挂回后检查不过（misconception: 误区编码不属于 KP-RAG-003）")),
])
def test_list_against_fingerprint(env, case, expected):
    pack, store = env
    ov = make(store.course(), "PG-S01-003", "NODE-S01-007", 1, "MIS-RAG-003-02")
    pack.reword("PG-S01-003", "NODE-S01-007")
    keep = {"type": "layout", "pages": ["PG-S01-003"], "overlay_action": "keep"}
    if case == "keep-but-check-fails":
        pack.kp("KP-RAG-003", lambda k: k.update(misconceptions=[m for m in k["misconceptions"] if m["code"] != "MIS-RAG-003-02"]))
    other = {"type": "layout", "pages": ["PG-S01-002"], "overlay_action": "keep"}
    if case == "chain-broken":                                    # 有 0.2.0 → 0.2.1 的清单（keep），0.2.1 → 0.3.0 的没附
        pack.release("0.2.1", keep)
        pack.release(NEW, None, frm="0.2.1")
    else:
        pack.release(NEW, *{"no-list": [None], "not-in-list": [other], "list-keep": [keep], "keep-but-check-fails": [keep]}[case])
    result, new, why = rb.decide(ov, store.course(), rb.load_lists(pack.root, "RAG")[0])
    assert (result, why) == expected
    assert new["status"] == rb.STATUS[result] and (new["course_version"] == NEW) == (result == "keep")


def test_hits_take_the_strictest_and_follow_moves():
    hops = [{"changes": [{"type": "layout", "pages": ["PG-S01-003"], "overlay_action": "keep"},
                         {"type": "restructure", "moves": [{"node": "NODE-S01-009", "to_page": "PG-S01-011"}], "overlay_action": "keep"}]},
            {"changes": [{"type": "conclusion", "pages": ["PG-S01-011"], "overlay_action": "review"}]}]
    ov = {"page_id": "PG-S01-003", "node_id": "NODE-S01-009", "kp_id": "KP-RAG-003"}
    assert rb.hits(hops, ov) == ("review", ["layout", "restructure", "conclusion"], "PG-S01-011")   # 挪过去以后按新页算
    assert rb.hits(hops, {**ov, "node_id": "NODE-S01-007"}) == ("keep", ["layout"], "PG-S01-003")
    assert rb.hits(hops, {"kp_id": "KP-RAG-003"}) == (None, [], None)                                # 画像的一行只看 kps
    kp_change = [{"changes": [{"type": "kp_change", "kps": ["KP-RAG-003"], "overlay_action": "disable"}]}]
    assert rb.hits(kp_change, {"kp_id": "KP-RAG-003"})[0] == "disable"


def test_move_renumbers_and_review_sticks(env):
    pack, store = env
    put(store, ("PG-S01-003", "NODE-S01-009", 1), ("PG-S01-003", "NODE-S01-008", 2), ("PG-S01-003", "NODE-S01-007", 3))
    disabled = files(store)["PG-S01-003/OV-003-03.json"]
    rb._write(store.root / "RAG/PG-S01-003/OV-003-03.json", {**disabled, "status": "disabled"})
    pack.move("NODE-S01-009", "PG-S01-003", "PG-S01-011", "KP-RAG-003")
    rb._write(store.root / "RAG/PG-S01-011/OV-003-01.json", {**make(store.course(), "PG-S01-011", "NODE-S01-009"), "course_version": NEW})
    pack.reword("PG-S01-003", "NODE-S01-007")
    pack.release(NEW, {"type": "restructure", "moves": [{"node": "NODE-S01-009", "to_page": "PG-S01-011"}], "overlay_action": "keep"},
                 {"type": "conclusion", "nodes": ["NODE-S01-008"], "overlay_action": "review"})
    out = rb.run(store)
    assert [(o["id"], o.get("moved_to")) for o in out["overlays"]] == [("OV-003-01", "PG-S01-011/OV-003-02"), ("OV-003-02", None)]
    assert files(store)["PG-S01-003/OV-003-03.json"] == {**disabled, "status": "disabled"}    # 停用的不因改版恢复
    pack.release("0.4.0", {"type": "layout", "pages": ["PG-S01-003"], "overlay_action": "keep"}, frm=NEW)
    out = rb.run(store)                                           # 待复核的再遇到改版：仍待复核，不重复记
    assert [(o["page_id"], o["id"]) for o in out["overlays"]] == [("PG-S01-011", "OV-003-01"), ("PG-S01-011", "OV-003-02")]
    assert status(store)["PG-S01-003/OV-003-02.json"] == ("needs_review", OLD)


def test_failure_restores_everything(env, monkeypatch):
    pack, store = env
    put(store, ("PG-S01-003", "NODE-S01-008", 1), ("PG-S01-003", "NODE-S01-009", 2))
    before = files(store)
    pack.reword("PG-S01-003", "NODE-S01-008")
    pack.release(NEW, None)
    calls, write = [], rb._write
    monkeypatch.setattr(rb, "_write", lambda p, ov: calls.append(p) or (len(calls) > 1 and 1 / 0) or write(p, ov))
    out = rb.run(store)
    assert out["failed"] == "ZeroDivisionError，已还原到改版前" and out["overlays"] == []
    assert files(store) == before and not (store.root.parent / "_rebind/RAG.backup").exists()
    monkeypatch.setattr(rb, "_write", write)
    assert [o["result"] for o in rb.run(store)["overlays"]] == ["review", "keep"]


def test_power_loss_recovery(env):
    pack, store = env
    put(store, ("PG-S01-003", "NODE-S01-008", 1))
    root, work = store.root / "RAG", store.root.parent / "_rebind"
    shutil.copytree(root, work / "RAG.backup.tmp")               # 备份做到一半断电：原目录没动过，丢掉半份备份
    pack.release(NEW, None)
    assert [o["result"] for o in rb.run(store)["overlays"]] == ["keep"] and not (work / "RAG.backup.tmp").exists()
    pack.release("0.4.0", None, frm=NEW)
    shutil.copytree(root, work / "RAG.backup")                   # 改到一半断电：先还原再重做
    (root / "PG-S01-003/OV-003-01.json").unlink()
    (root / "PG-S01-003/OV-003-09.json").write_text("{", encoding="utf8")
    out = rb.run(store)
    assert [(o["id"], o["from_version"]) for o in out["overlays"]] == [("OV-003-01", NEW)] and out["skipped"] == []
    assert status(store) == {"PG-S01-003/OV-003-01.json": ("active", "0.4.0")}


def test_profile_marked_then_released(env):
    pack, store = env
    store.root.parent.mkdir()
    learner = wb.Learner(store.root.parent / "learner.db", wb.load_knowledge(pack.root))
    answer = {"course_id": "RAG", "session_id": "S01", "op": "answer", "result": "correct", "hint_level": 0, "item_kind": "check"}
    for kp in ("KP-RAG-001", "KP-RAG-002", "KP-RAG-003", "KP-RAG-004"):
        for _ in range(3):
            learner.record_event({**answer, "version": OLD, "kp_id": kp})
    before = {r["kp_id"]: r["state"] for r in learner.con.execute("SELECT kp_id, state FROM kp_state")}
    learner.close()
    pack.kp("KP-RAG-002", lambda k: k.update(assessment="改了考法，清单写了 keep"))
    pack.kp("KP-RAG-004", lambda k: k.update(assessment="改了考法，清单没写到"))
    pack.release(NEW, {"type": "conclusion", "kps": ["KP-RAG-003"], "overlay_action": "review"},
                 {"type": "layout", "kps": ["KP-RAG-002"], "overlay_action": "keep"})
    learner = wb.Learner(store.root.parent / "learner.db", wb.load_knowledge(pack.root))
    out = rb.run(store, lambda: learner)
    assert out["kps_checked"] == 4 and sorted(out["kps_changed"]) == ["KP-RAG-003", "KP-RAG-004"]
    rows = {r["kp_id"]: dict(r) for r in learner.con.execute("SELECT * FROM kp_state")}
    assert {k: (r["state"], r["pending_reason"], r["course_version"], r["updated_by"]) for k, r in rows.items()} == {
        k: (before[k], "kp_changed" if k in ("KP-RAG-003", "KP-RAG-004") else None, NEW, "migration") for k in before}
    assert rows["KP-RAG-002"]["kp_rev"] == co.kp_rev(store.course().kps["KP-RAG-002"])
    learner.record_event({**answer, "version": OLD, "kp_id": "KP-RAG-003"})          # 离线补发的旧版本作答：不算复核
    assert learner.get_kp_state(kp_ids=["KP-RAG-003"])["items"][0]["pending_reason"] == "kp_changed"
    learner.record_event({**answer, "version": NEW, "kp_id": "KP-RAG-003"})          # 新版本上答一次：解除，照常判档
    state = learner.get_kp_state(kp_ids=["KP-RAG-003"])["items"][0]
    assert (state["pending"], state["pending_reason"], state["evidence_count"]) == (0, None, 5)
    assert rb.run(store, lambda: learner) is None
    log = [json.loads(line) for line in (store.root.parent / "_rebind/RAG.jsonl").read_text(encoding="utf8").splitlines()]
    assert len(log) == 1 and log[0]["kps_changed"] == out["kps_changed"]
