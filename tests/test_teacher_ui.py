"""教师端五阶段 API 回归：不调模型、不写正式课程，只验证遥控器契约。

覆盖：课程/知识总库视图、候选任务列表与恢复信息、草稿保存、覆盖表读取、
分批报价与提取请求记录、大纲报价/读取/保存、签发请求留痕、路径越界防护。
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

UI_SERVER = Path(__file__).resolve().parent.parent / "teacher-ui" / "server.py"
spec = importlib.util.spec_from_file_location("teacher_ui_server", UI_SERVER)
server = importlib.util.module_from_spec(spec)
sys.modules["teacher_ui_server"] = server
spec.loader.exec_module(server)


def write_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")


def kps() -> list[dict]:
    return [
        {"id": "KP-SUC-001", "title": "成功的定义", "difficulty": "入门",
         "prerequisites": [], "objectives": ["能解释"], "assessment": "口头解释",
         "pages": [], "sources": ["SRC-001"], "session": "S01", "core": True},
        {"id": "KP-SUC-002", "title": "能力与运气", "difficulty": "进阶",
         "prerequisites": ["KP-SUC-001"], "objectives": ["能区分"], "assessment": "案例分析",
         "pages": [], "sources": ["SRC-001"], "session": "S01", "core": True},
        {"id": "KP-SUC-003", "title": "网络效应", "difficulty": "挑战",
         "prerequisites": [], "objectives": ["能举例"], "assessment": "小测",
         "pages": [], "sources": ["SRC-001"], "core": False},
    ]


@pytest.fixture()
def repo(tmp_path: Path, monkeypatch) -> Path:
    root = tmp_path / "repo"
    write_yaml(root / "course" / "knowledge" / "knowledge_points.yaml",
               {"knowledge_points": kps()})
    write_yaml(root / "course" / "knowledge" / "sources.yaml", {"sources": []})
    write_yaml(root / "course" / "syllabus.yaml", {
        "version": "0.1.0",
        "course": {"id": "SUC", "title": "成功定律", "version": "0.1.0"},
        "sessions": [{"id": "S01", "title": "成功是什么", "duration_minutes": 45,
                      "objectives": ["能解释"], "knowledge_points": ["KP-SUC-001", "KP-SUC-002"]}],
        "unassigned_knowledge_points": ["KP-SUC-003"],
    })
    (root / "materials").mkdir(parents=True)
    (root / "materials" / "manifest.yaml").write_text("version: 0.1.0\npages: []\n", encoding="utf-8")
    (root / "candidates" / "TASK-2026-001").mkdir(parents=True)
    write_yaml(root / "candidates" / "TASK-2026-001" / "kp-draft.yaml", {
        "knowledge_points": [
            {"id": "KP-SUC-001", "title": "成功的定义", "difficulty": "入门",
             "prerequisites": [], "objectives": ["能解释"], "assessment": "口头解释",
             "source_pages": "P001-003", "misconceptions": [{"code": "MIS-SUC-001-01", "name": "把成功等同财富"}]},
            {"id": "KP-SUC-002", "title": "能力与运气", "difficulty": "进阶",
             "prerequisites": ["KP-SUC-001"], "objectives": ["能区分"], "assessment": "案例分析",
             "source_pages": "P004-007", "misconceptions": []},
        ]})
    (root / "candidates" / "TASK-2026-001" / "coverage.md").write_text(
        "# 教材来源覆盖表\n\n| 批次 | 章节 | 页码 |\n|---|---|---|\n| B001 | 第一章 | P001-007 |\n",
        encoding="utf-8")
    write_yaml(root / "candidates" / "TASK-2026-001" / "possible-duplicates.yaml", [])
    (root / "candidates" / "TASK-2026-001" / "batches-plan.json").write_text(
        json.dumps({"batch_count": 1, "estimated_tokens": 1234,
                    "batches": [{"id": "B001", "section": "第一章", "pages": "P001-007", "chars": 900}]},
                   ensure_ascii=False), encoding="utf-8")
    write_yaml(root / "candidates" / "TASK-2026-001" / "outline-draft.yaml", {
        "version": "0.1.0",
        "course": {"id": "SUC", "title": "成功定律", "version": "0.1.0"},
        "sessions": [{"id": "S01", "title": "成功是什么", "duration_minutes": 45,
                      "objectives": ["能解释"], "knowledge_points": ["KP-SUC-001", "KP-SUC-002"]}],
        "unassigned_knowledge_points": ["KP-SUC-003"],
    })
    (root / "candidates" / "TASK-2026-001" / "outline-request.json").write_text(
        json.dumps({"audience": "大一学生", "session_count": 1, "minutes": 45,
                    "target_kps": 30, "objectives": "能解释；能应用"}, ensure_ascii=False),
        encoding="utf-8")
    (root / "candidates" / "TASK-2026-001" / "outline-review.md").write_text(
        "# 课程大纲审阅卡\n\n已选 2 条，未选 1 条。\n", encoding="utf-8")
    (root / "candidates" / "TASK-2026-001" / "approve-request.json").write_text(json.dumps({
        "root": "courses/success", "course_id": "SUC", "course_name": "成功定律",
        "src_title": "巴拉巴西成功定律", "src_publisher": "教材"}, ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(server, "REPO_ROOT", root)
    uploads = tmp_path / "uploads"
    monkeypatch.setattr(server, "UPLOAD_DIR", uploads)
    uploads.mkdir()
    monkeypatch.setattr(server, "TASKS_FILE", tmp_path / "tasks.json")
    server.TASKS.clear()
    return root


@pytest.fixture()
def client(repo: Path) -> TestClient:
    return TestClient(server.app)


def test_courses_show_unassigned_and_sessions(client: TestClient):
    data = client.get("/api/courses").json()
    main = next(c for c in data if c["slug"] == "main")
    assert main["kps"] == 3
    assert main["unassigned"] == 1
    assert main["sessions"] == ["S01"]
    assert main["id"] == "SUC" and main["version"] == "0.1.0"
    assert main["session_info"][0]["kps"] == ["KP-SUC-001", "KP-SUC-002"]


def test_knowledge_groups_assigned_and_unassigned(client: TestClient):
    data = client.get("/api/knowledge", params={"root": "main"}).json()
    assert data["total"] == 3
    assert data["sessions"][0]["id"] == "S01"
    assert [k["id"] for k in data["sessions"][0]["knowledge_points"]] == ["KP-SUC-001", "KP-SUC-002"]
    assert [k["id"] for k in data["unassigned"]] == ["KP-SUC-003"]


def test_candidate_list_exposes_resume_stage(client: TestClient):
    rows = client.get("/api/candidates").json()
    task = next(r for r in rows if r["task"] == "TASK-2026-001")
    assert task["stage"] == "outline"
    assert task["kp_count"] == 2
    assert task["root"] == "courses/success"


def test_draft_roundtrip_and_rejection(client: TestClient):
    draft = client.get("/api/candidates/TASK-2026-001/draft").json()
    draft["knowledge_points"] = draft["knowledge_points"][:1]
    assert client.put("/api/candidates/TASK-2026-001/draft",
                      json={"data": draft}).json() == {"ok": True}
    assert len(client.get("/api/candidates/TASK-2026-001/draft").json()["knowledge_points"]) == 1
    assert client.put("/api/candidates/TASK-2026-001/draft", json={"data": {"x": 1}}).status_code == 400


def test_coverage_returns_review_material(client: TestClient):
    data = client.get("/api/candidates/TASK-2026-001/coverage").json()
    assert "教材来源覆盖表" in data["coverage"]
    assert data["batch_count"] == 1
    assert data["estimated_tokens"] == 1234
    assert data["batches"][0]["id"] == "B001"


def test_extract_estimate_saves_request_without_model(client: TestClient, repo: Path, monkeypatch):
    calls = []

    def fake_sync(argv):
        calls.append(argv)
        task = repo / "candidates" / "TASK-2026-002"
        task.mkdir(parents=True)
        (task / "batches-plan.json").write_text(json.dumps({
            "batch_count": 2, "estimated_tokens": 4321,
            "batches": [{"id": "B001", "section": "一", "pages": "P001", "chars": 10},
                        {"id": "B002", "section": "二", "pages": "P002", "chars": 20}]}),
            encoding="utf-8")
        return 0, "== 阶段 1/5：分章细粒度提取完整知识点（任务号 TASK-2026-002）\ndry-run：已写分批提示词"

    monkeypatch.setattr(server, "run_sync", fake_sync)
    files = {"source": ("mind.html", b"<html>demo</html>", "text/html")}
    data = {"course_name": "成功定律", "kp_prefix": "SUC", "max_chars": "18000"}
    resp = client.post("/api/extract/estimate", files=files, data=data)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["task"] == "TASK-2026-002"
    assert body["batch_count"] == 2
    assert body["estimated_tokens"] == 4321
    assert calls and "--dry-run" in calls[0]
    request = json.loads((repo / "candidates" / "TASK-2026-002" / "extract-request.json").read_text(encoding="utf-8"))
    assert request["course_name"] == "成功定律"
    assert request["max_chars"] == 18000


def test_extract_run_uses_recorded_request(client: TestClient, repo: Path, monkeypatch):
    task = repo / "candidates" / "TASK-2026-003"
    task.mkdir(parents=True)
    (task / "extract-request.json").write_text(json.dumps({
        "source": "D:/uploads/a.pdf", "course_name": "成功定律", "kp_prefix": "SUC",
        "max_chars": 9000}), encoding="utf-8")
    captured = {}

    def fake_bg(label, argv):
        captured["argv"] = argv
        return "job1"

    monkeypatch.setattr(server, "run_bg", fake_bg)
    assert client.post("/api/extract/run", json={"task": "TASK-2026-003", "resume": True}).json() == {"task": "job1"}
    argv = captured["argv"]
    assert "--task" in argv and "TASK-2026-003" in argv
    assert "--resume" in argv
    assert "--max-chars" in argv and "9000" in argv


def test_outline_estimate_parses_tokens(client: TestClient, monkeypatch):
    def fake_sync(argv):
        return 0, "大纲输入 30 个知识点，1 次模型调用，估算 ~12,345 tokens\ndry-run"

    monkeypatch.setattr(server, "run_sync", fake_sync)
    resp = client.post("/api/outline/estimate", json={
        "root": "main", "task_dir": "TASK-2026-001", "audience": "大一学生",
        "sessions": 1, "minutes": 45, "target_kps": 30, "objectives": "能解释；能应用"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["estimated_tokens"] == 12345


def test_outline_get_and_save_adjustments(client: TestClient):
    data = client.get("/api/candidates/TASK-2026-001/outline").json()
    assert data["draft"]["sessions"][0]["id"] == "S01"
    draft = data["draft"]
    draft["sessions"][0]["knowledge_points"] = ["KP-SUC-001"]
    draft["unassigned_knowledge_points"] = ["KP-SUC-002", "KP-SUC-003"]
    request = data["request"]
    request["audience"] = "大二进阶学生"
    assert client.put("/api/candidates/TASK-2026-001/outline",
                      json={"draft": draft, "request": request}).json() == {"ok": True}
    saved = client.get("/api/candidates/TASK-2026-001/outline").json()
    assert saved["draft"]["unassigned_knowledge_points"] == ["KP-SUC-002", "KP-SUC-003"]
    assert saved["request"]["audience"] == "大二进阶学生"


def test_outline_check_runs_dry_run_only(client: TestClient, monkeypatch):
    calls = []

    def fake_sync(argv):
        calls.append(argv)
        return 0, "自检通过：1 个课节\ndry-run：只做签发前自检"

    monkeypatch.setattr(server, "run_sync", fake_sync)
    resp = client.post("/api/outline/check", json={"root": "main", "task_dir": "TASK-2026-001"})
    assert resp.json()["ok"] is True
    assert "--dry-run" in calls[0]


def test_approve_records_request_and_invokes_pipeline(client: TestClient, repo: Path, monkeypatch):
    captured = {}

    def fake_bg(label, argv):
        captured["argv"] = argv
        return "job2"

    monkeypatch.setattr(server, "run_bg", fake_bg)
    body = {"task_dir": "TASK-2026-001", "root": "main", "course_id": "SUC",
            "course_name": "成功定律", "src_title": "巴拉巴西成功定律"}
    assert client.post("/api/approve", json=body).json() == {"task": "job2"}
    saved = json.loads((repo / "candidates" / "TASK-2026-001" / "approve-request.json").read_text(encoding="utf-8"))
    assert saved["root"] == "main"
    assert saved["course_id"] == "SUC"
    assert "--task-dir" in captured["argv"]


def test_deck_plan_runs_generate_deck_without_model(client: TestClient, repo: Path, monkeypatch):
    calls = []

    def fake_sync(argv):
        calls.append(argv)
        return 0, "== 生成放映课件（成功定律 / SUC）==\n（未加 --yes，只展示计划，未调用模型）"

    monkeypatch.setattr(server, "run_sync", fake_sync)
    r = client.get("/api/deck/plan", params={"root": "main", "slides_per_kp": 3, "replace": "true"})
    assert r.status_code == 200
    assert r.json()["ok"] is True
    argv = calls[0]
    assert "generate-deck" in argv
    assert str(repo) in argv
    assert "--yes" not in argv
    assert "--replace" in argv
    assert "--slides-per-kp" in argv and "3" in argv


def test_deck_generate_starts_background_task(client: TestClient, repo: Path, monkeypatch):
    captured = {}

    def fake_bg(label, argv):
        captured["label"] = label
        captured["argv"] = argv
        return "deck-job"

    monkeypatch.setattr(server, "run_bg", fake_bg)
    body = {"root": "main", "slides_per_kp": 3, "replace": True}
    r = client.post("/api/deck/generate", json=body)
    assert r.status_code == 200
    assert r.json() == {"task": "deck-job"}
    assert "generate-deck" in captured["argv"]
    assert "--yes" in captured["argv"]
    assert "--replace" in captured["argv"]
    assert "--slides-per-kp" in captured["argv"] and "3" in captured["argv"]


def test_deck_generate_validates_slide_count(client: TestClient):
    r = client.post("/api/deck/generate", json={"root": "main", "slides_per_kp": 0})
    assert r.status_code == 400


def test_index_exposes_deck_generation_card():
    text = (UI_SERVER.parent / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="deckSlides"' in text
    assert 'onclick="planDeck()"' in text
    assert "function generateDeck" in text


def test_path_traversal_is_rejected(client: TestClient):
    assert client.get("/api/file", params={"path": "../secret.txt"}).status_code == 400


def test_preview_serves_nested_html_with_relative_paths(client: TestClient, repo: Path):
    (repo / "materials" / "S01").mkdir(parents=True, exist_ok=True)
    (repo / "materials" / "chatgpt").mkdir(parents=True, exist_ok=True)
    wrapper = (repo / "materials" / "S01" / "pg-001.html")
    wrapper.write_text('<iframe src="../chatgpt/deck.html#p1"></iframe>', encoding="utf-8")
    (repo / "materials" / "chatgpt" / "deck.html").write_text("<html></html>", encoding="utf-8")
    r = client.get("/api/preview/materials/S01/pg-001.html")
    assert r.status_code == 200
    assert 'src="../chatgpt/deck.html#p1"' in r.text
    assert client.get("/api/preview/materials/chatgpt/deck.html").status_code == 200
    assert client.get("/api/candidates/..%2F..%2Fetc/coverage").status_code in (400, 404)


# ---------------------------------------------------------------- 班级与中枢

class FakeHub:
    def __init__(self):
        self.calls: list[tuple] = []
        self.error = None
        self.versions_data = {"versions": [
            {"tag": "v0.1.0", "changelog": "首版", "migration_required": False,
             "published_by": "bootstrap", "published_at": "2026-12-01"},
            {"tag": "v0.2.0", "changelog": "第二版", "migration_required": False,
             "published_by": "teacher", "published_at": "2026-12-10"}]}

    def _fail(self):
        if self.error:
            raise server.HubError(*self.error)

    def health(self):
        return self.error is None

    def versions(self, course_id="RAG"):
        self.calls.append(("versions", course_id))
        self._fail()
        return self.versions_data

    def roster(self):
        self.calls.append(("roster",))
        self._fail()
        return {"students": [{"student_id": "2026001", "name": "张三",
                              "class_name": "01班", "must_change_password": True,
                              "last_login_at": None}], "total": 1}

    def import_roster_csv(self, text, reset_existing=False):
        self.calls.append(("import_roster_csv", text, reset_existing))
        self._fail()
        return {"created": [{"student_id": "2026002", "name": "李四",
                             "initial_password": "abc12345"}],
                "reset": [], "skipped": [], "note": "只显示一次"}

    def class_view(self, course_id="RAG"):
        self.calls.append(("class_view", course_id))
        self._fail()
        return {"course_id": course_id, "min_sample": 5, "kp_stats": [
            {"kp_id": "KP-RAG-003", "students": 5, "suppressed": False,
             "distribution": {"unseen": 0, "gap": 2, "partial": 2, "transfer": 1},
             "unmastered_ratio": 0.4, "misconceptions": [], "markers": []}],
            "content_gaps": []}

    def issues(self, status="pending"):
        self.calls.append(("issues", status))
        self._fail()
        return {"issues": [{"issue_id": "ISS-1", "student_id": "2026001",
                            "kp_id": "KP-RAG-003", "question": "为什么？",
                            "status": status, "created_at": "2026-12-10"}]}

    def reply_issue(self, issue_id, reply=None, status="resolved"):
        self.calls.append(("reply_issue", issue_id, reply, status))
        self._fail()
        return {"issue_id": issue_id, "status": status, "replied": reply is not None}

    def publish_version(self, tag, changelog, migration_required=False, announce=True,
                        course_id="RAG"):
        self.calls.append(("publish_version", tag, changelog, migration_required,
                           announce, course_id))
        self._fail()
        return {"latest_tag": tag, "accepted_versions": [tag],
                "announcement": {"id": "ANN-1"} if announce else None}


@pytest.fixture()
def fake_hub(monkeypatch) -> FakeHub:
    hub = FakeHub()
    monkeypatch.setattr(server, "get_hub", lambda: hub)
    monkeypatch.setattr(server, "HUB_COURSE_ID", "RAG")
    return hub


def test_hub_status_reports_latest_version(client: TestClient, fake_hub: FakeHub):
    data = client.get("/api/hub/status").json()
    assert data["reachable"] is True and data["authenticated"] is True
    assert data["latest_tag"] == "v0.2.0"
    assert data["course_id"] == "RAG"


def test_hub_status_offline_degrades(client: TestClient, fake_hub: FakeHub):
    fake_hub.error = (0, "中枢不可达：connection refused")
    data = client.get("/api/hub/status").json()
    assert data["reachable"] is False
    assert data["latest_tag"] == ""


def test_hub_roster_read_and_import(client: TestClient, fake_hub: FakeHub):
    assert client.get("/api/hub/roster").json()["total"] == 1
    r = client.post("/api/hub/roster", json={"csv": "学号,姓名\n2026002,李四",
                                             "reset_existing": True})
    assert r.status_code == 200, r.text
    assert r.json()["created"][0]["initial_password"] == "abc12345"
    assert ("import_roster_csv", "学号,姓名\n2026002,李四", True) in fake_hub.calls
    assert client.post("/api/hub/roster", json={"csv": "  "}).status_code == 400


def test_hub_class_view_uses_course_id(client: TestClient, fake_hub: FakeHub):
    data = client.get("/api/hub/class-view").json()
    assert data["kp_stats"][0]["kp_id"] == "KP-RAG-003"
    assert ("class_view", "RAG") in fake_hub.calls
    client.get("/api/hub/class-view", params={"course_id": "OTHER"})
    assert ("class_view", "OTHER") in fake_hub.calls


def test_hub_issue_reply(client: TestClient, fake_hub: FakeHub):
    assert client.get("/api/hub/issues", params={"status": "pending"}).json()["issues"]
    assert client.get("/api/hub/issues", params={"status": "bad"}).status_code == 400
    r = client.post("/api/hub/issues/ISS-1", json={"reply": "先看第 3 页", "status": "resolved"})
    assert r.json() == {"issue_id": "ISS-1", "status": "resolved", "replied": True}
    assert ("reply_issue", "ISS-1", "先看第 3 页", "resolved") in fake_hub.calls


def test_hub_publish_version(client: TestClient, fake_hub: FakeHub):
    r = client.post("/api/hub/versions", json={"tag": "v0.2.1", "changelog": "补第 3 页",
                                               "migration_required": True, "announce": False})
    assert r.status_code == 200, r.text
    assert r.json()["latest_tag"] == "v0.2.1"
    assert ("publish_version", "v0.2.1", "补第 3 页", True, False, "RAG") in fake_hub.calls
    assert client.post("/api/hub/versions", json={"tag": "", "changelog": "x"}).status_code == 400


def test_hub_errors_map_to_http_status(client: TestClient, fake_hub: FakeHub):
    fake_hub.error = (422, "DATA-422-09 版本号须形如 v1.2.3")
    r = client.get("/api/hub/roster")
    assert r.status_code == 422
    assert "DATA-422-09" in r.json()["detail"]
    fake_hub.error = (0, "中枢不可达：connection refused")
    assert client.get("/api/hub/roster").status_code == 502


def test_publish_can_request_hub_version(client: TestClient, monkeypatch):
    captured = {}

    def fake_bg(label, argv):
        captured["argv"] = argv
        return "job3"

    monkeypatch.setattr(server, "run_bg", fake_bg)
    monkeypatch.setattr(server, "HUB_URL", "http://hub:8000")
    monkeypatch.setattr(server, "HUB_COURSE_ID", "RAG")
    body = {"root": "main", "publish_version": True, "tag": "v0.9.0",
            "course_id": "RAG", "migration_required": True, "announce": False}
    assert client.post("/api/publish", json=body).json() == {"task": "job3"}
    argv = captured["argv"]
    assert "--publish-version" in argv and "--hub" in argv and "http://hub:8000" in argv
    assert "--tag" in argv and "v0.9.0" in argv
    assert "--course-id" in argv and "RAG" in argv
    assert "--migration-required" in argv and "--no-announce" in argv
