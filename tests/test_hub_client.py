"""中枢客户端：登录缓存、401 重登、离线降级、CSV 原文与版本登记请求。"""

from __future__ import annotations

import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import hub_client  # noqa: E402


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload, ensure_ascii=False).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def http_error(req, code: int, detail: str) -> urllib.error.HTTPError:
    body = io.BytesIO(json.dumps({"detail": detail}, ensure_ascii=False).encode("utf-8"))
    return urllib.error.HTTPError(req.full_url, code, detail, {}, body)


def install(monkeypatch, handler):
    def fake_urlopen(req, timeout=None):
        result = handler(req)
        if isinstance(result, BaseException):
            raise result
        return FakeResponse(result)
    monkeypatch.setattr(hub_client.urllib.request, "urlopen", fake_urlopen)


def test_login_is_cached_and_token_sent(monkeypatch):
    calls = []

    def handler(req):
        calls.append((req.get_method(), req.full_url, req.headers.get("Authorization")))
        if req.full_url.endswith("/auth/login"):
            return {"token": "T1"}
        return {"students": []}

    install(monkeypatch, handler)
    hub = hub_client.Hub("http://hub.local")
    assert hub.roster() == {"students": []}
    assert hub.roster() == {"students": []}
    assert [method for method, _, _ in calls] == ["POST", "GET", "GET"]
    assert calls[1][2] == "Bearer T1"
    assert calls[1][1] == "http://hub.local/admin/roster"


def test_401_relogins_once(monkeypatch):
    state = {"logins": 0, "actions": 0, "tokens": []}

    def handler(req):
        if req.full_url.endswith("/auth/login"):
            state["logins"] += 1
            return {"token": f"T{state['logins']}"}
        state["actions"] += 1
        state["tokens"].append(req.headers.get("Authorization"))
        if state["actions"] == 1:
            return http_error(req, 401, "AUTH-401-03 token 已吊销")
        return {"issues": []}

    install(monkeypatch, handler)
    hub = hub_client.Hub("http://hub.local")
    assert hub.issues("pending") == {"issues": []}
    assert state["logins"] == 2
    assert state["tokens"] == ["Bearer T1", "Bearer T2"]


def test_unreachable_raises_status_zero(monkeypatch):
    def handler(req):
        return urllib.error.URLError("connection refused")

    install(monkeypatch, handler)
    hub = hub_client.Hub("http://hub.local")
    with pytest.raises(hub_client.HubError) as info:
        hub.roster()
    assert info.value.status == 0
    assert "中枢不可达" in info.value.detail


def test_error_detail_is_preserved(monkeypatch):
    def handler(req):
        if req.full_url.endswith("/auth/login"):
            return {"token": "T1"}
        return http_error(req, 422, "DATA-422-09 版本号须形如 v1.2.3")

    install(monkeypatch, handler)
    hub = hub_client.Hub("http://hub.local")
    with pytest.raises(hub_client.HubError) as info:
        hub.publish_version("bad", "x")
    assert info.value.status == 422
    assert "DATA-422-09" in info.value.detail


def test_csv_import_sends_raw_text_and_reset_flag(monkeypatch):
    seen = {}

    def handler(req):
        if req.full_url.endswith("/auth/login"):
            return {"token": "T1"}
        seen["url"] = req.full_url
        seen["body"] = req.data.decode("utf-8")
        seen["content_type"] = req.headers.get("Content-type")
        return {"created": [{"student_id": "2026001", "initial_password": "abc12345"}]}

    install(monkeypatch, handler)
    hub = hub_client.Hub("http://hub.local")
    result = hub.import_roster_csv("学号,姓名\n2026001,张三", reset_existing=True)
    assert result["created"][0]["student_id"] == "2026001"
    assert "reset_existing=true" in seen["url"]
    assert "2026001" in seen["body"]
    assert seen["content_type"] == "text/csv"


def test_publish_version_payload(monkeypatch):
    seen = {}

    def handler(req):
        if req.full_url.endswith("/auth/login"):
            return {"token": "T1"}
        seen.update(json.loads(req.data.decode("utf-8")))
        return {"latest_tag": "v0.2.1"}

    install(monkeypatch, handler)
    hub = hub_client.Hub("http://hub.local")
    assert hub.publish_version("v0.2.1", "补第 3 页", migration_required=True,
                               announce=False)["latest_tag"] == "v0.2.1"
    assert seen == {"course_id": "RAG", "tag": "v0.2.1", "changelog": "补第 3 页",
                    "migration_required": True, "announce": False}
