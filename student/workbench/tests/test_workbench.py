"""工作台后端：课件只读与注入、补充的写入检查与展示、只认本机请求。"""
import hashlib
import json
import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

HERE = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import workbench as wb  # noqa: E402

SAMPLE, PATCH = (json.loads((wb.REPO / f"overlay/samples/{n}.json").read_text(encoding="utf8"))
                 for n in ("OV-003-01", "OV-001-01"))
PAGE = "/api/pages/PG-S01-003/overlays"
WRITE = {"X-Workbench": "1"}


@pytest.fixture
def client(tmp_path):
    app = wb.create_app(data_dir=tmp_path)
    c = TestClient(app, base_url="http://127.0.0.1:18090")
    c.store, c.data = app.state.store, tmp_path
    return c


def put(client, ov):
    return client.post("/api/overlays", json=ov, headers=WRITE)


def shown(client, page=PAGE):
    return [o["id"] for o in client.get(page).json()["overlays"]]


def files(client):
    return [p for p in client.data.rglob("*") if p.is_file()]


def write_raw(client, ov, name=None):
    folder = client.data / "_overlay/RAG/PG-S01-003"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name or ov['id']}.json").write_text(ov if isinstance(ov, str) else json.dumps(ov), encoding="utf8")


def test_every_page_opens_with_our_scripts_and_nothing_else_changed(client):
    for page in client.store.course().pages.values():
        body = client.get("/" + page["file"]).content
        script = wb.INJECT.format(page=page["id"]).encode()
        assert body.count(script) == 1
        assert body.replace(script, b"") == (wb.REPO / page["file"]).read_bytes()
    assert client.get("/materials/index.html").content == (wb.REPO / "materials/index.html").read_bytes()


def test_course_files_never_change(client):
    def digest():
        return {p: hashlib.sha256(p.read_bytes()).hexdigest()
                for d in ("course", "materials") for p in (wb.REPO / d).rglob("*") if p.is_file()}

    before = digest()
    put(client, SAMPLE)
    client.get("/materials/S01/pg-003.html")
    client.delete("/api/overlays/PG-S01-003/OV-003-01", headers=WRITE)
    assert digest() == before


def test_course_package_needs_only_course_and_materials(tmp_path):
    """课程包不带检查器和契约（services/README.md）：工作台用自己的，不执行课程包里的代码。"""
    import shutil
    for d in ("course", "materials"):
        shutil.copytree(wb.REPO / d, tmp_path / "pkg" / d)
    (tmp_path / "pkg/overlay").mkdir()
    (tmp_path / "pkg/overlay/check_overlay.py").write_text("raise RuntimeError('执行了课程包里的代码')", encoding="utf8")
    c = TestClient(wb.create_app(tmp_path / "pkg", tmp_path / "data"), base_url="http://127.0.0.1")
    assert c.get("/materials/S01/pg-003.html").status_code == 200 and put(c, SAMPLE).status_code == 200


@pytest.mark.parametrize("path", [
    "/materials/../course/syllabus.yaml", "/materials/%2e%2e/course/syllabus.yaml", "/materials/..%2fcourse/syllabus.yaml",
    "/materials/..%5ccourse%5csyllabus.yaml", "/materials/C:/Windows/win.ini", "/materials/",
    "/materials/S01/pg-003.html::$DATA", "/wb/workbench.py", "/wb/index.html", "/wb/..%5cworkbench.py", "/docs", "/api/pages/PG-S09-999/overlays",
])
def test_only_listed_files_served(client, path):
    assert client.get(path).status_code == 404


def test_insert_then_show_then_remove(client):
    assert shown(client) == []
    assert put(client, SAMPLE).json()["saved"] and put(client, PATCH).json()["saved"]
    assert shown(client) == ["OV-003-01", "OV-001-01"]           # 按生成时间排
    assert (client.data / "_overlay/RAG/PG-S01-003/OV-003-01.json").exists()
    assert shown(client, "/api/pages/PG-S01-001/overlays") == []
    assert client.delete("/api/overlays/PG-S01-003/OV-003-01", headers=WRITE).status_code == 200
    assert shown(client) == ["OV-001-01"]
    assert client.delete("/api/overlays/PG-S01-003/OV-003-01", headers=WRITE).status_code == 404
    assert client.delete("/api/overlays/..%2f..%2fx/OV-001-01", headers=WRITE).status_code == 404


@pytest.mark.parametrize("change", [
    {"blocks": [{"type": "html", "covers": [1], "html": "<script>alert(1)</script>"}]}, {"page_id": "../../x"},
    {"id": "OV-003-01/../../x"}, {"status": "disabled"}, {"course_id": "ABC"}, {"targets": [1, 2]}, {"node_rev": "0" * 16},
])
def test_bad_overlay_not_written_and_degraded(client, change):
    r = put(client, {**SAMPLE, **change})
    assert r.status_code == 422 and r.json()["degrade_to_hint"] and client.store.degraded == 1
    assert [p.relative_to(client.data).as_posix() for p in files(client)] == ["_reports/overlay_tally.json"]   # 只记了一次降级


def test_node_limit(client):
    for n in range(1, 4):
        assert put(client, {**SAMPLE, "id": f"OV-003-0{n}"}).status_code == 200
    r = put(client, {**SAMPLE, "id": "OV-003-04"})
    assert r.status_code == 422 and "上限" in r.json()["problems"][0]
    assert put(client, {**SAMPLE, "id": "OV-003-03", "title": "改过"}).status_code == 200      # 覆盖自己不算超
    write_raw(client, {**SAMPLE, "id": "OV-003-05"})
    assert len(shown(client)) == 3


def test_tampered_files_hidden_but_others_still_show(client):
    put(client, SAMPLE)
    for n, bad in enumerate(["{ 坏文件", "[1]", "{}", '{"blocks": [1]}']):
        write_raw(client, bad, f"OV-003-8{n}")
    write_raw(client, {**SAMPLE, "id": "OV-003-92", "blocks": [{"type": "html", "covers": [1], "html": "<img src=x>"}]})
    write_raw(client, {**SAMPLE, "id": "OV-003-93"}, "OV-003-94")
    write_raw(client, {**SAMPLE, "id": "OV-003-95", "status": "needs_review"})
    write_raw(client, {**SAMPLE, "id": "OV-003-96", "kp_rev": "0" * 16})
    data = client.get(PAGE).json()
    assert [o["id"] for o in data["overlays"]] == ["OV-003-01"]
    assert len(data["skipped"]) == 8


def test_unknown_block_type_ignored_and_counted(client):
    write_raw(client, {**SAMPLE, "blocks": SAMPLE["blocks"] + [{"type": "video", "url": "x"}]})
    ov = client.get(PAGE).json()["overlays"][0]
    assert ov["ignored_blocks"] == 1 and len(ov["blocks"]) == len(SAMPLE["blocks"])


@pytest.mark.parametrize("method,path", [
    ("POST", "/api/overlays"), ("DELETE", "/api/overlays/PG-S01-003/OV-003-01"),
])
def test_writes_need_workbench_header(client, method, path):
    assert client.request(method, path, json=SAMPLE).status_code == 403
    assert not files(client)


def test_foreign_host_rejected(client):
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 400


@pytest.mark.parametrize("body", [b"", b"not json", b"[]", b"\xff\xfe", b'"x"'])
def test_garbage_body(client, body):
    assert client.post("/api/overlays", content=body, headers=WRITE).status_code == 400


def test_demo_samples_only_when_enabled(client, tmp_path):
    assert client.get("/api/demo/samples").status_code == 404
    demo = TestClient(wb.create_app(data_dir=tmp_path, demo=True), base_url="http://127.0.0.1")
    assert [put(client, s).status_code for s in demo.get("/api/demo/samples").json()] == [200, 200]


def test_index(client):
    if not (HERE / "static/index.html").exists():
        pytest.skip("前端在另一个 PR")
    put(client, SAMPLE)
    text = client.get("/").text
    assert all(f"/{p['file']}" in text for p in client.store.course().pages.values())
    assert "1 份补充" in text and "{{" not in text and 'class="demo" hidden' in text


def test_student_data_is_ignored_by_git():
    assert "data/" in (HERE / ".gitignore").read_text(encoding="utf8").split()
