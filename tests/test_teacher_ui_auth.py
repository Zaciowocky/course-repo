"""教师端登录与局域网访问的单元测试（不启动真实服务）。"""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "teacher-ui"))

import server  # noqa: E402


def test_healthz_is_public():
    client = TestClient(server.app)
    assert client.get("/healthz").status_code == 200


def test_login_required_and_cookie(monkeypatch):
    monkeypatch.setattr(server, "UI_PASSWORD", "test-pass")
    client = TestClient(server.app, base_url="http://testserver")

    assert client.get("/", follow_redirects=False).status_code == 303
    assert client.get("/api/hub/status").status_code == 401
    assert client.post("/login", data={"password": "wrong"}).status_code == 401

    ok = client.post("/login", data={"password": "test-pass"}, follow_redirects=False)
    assert ok.status_code == 303
    assert "teacher_session" in ok.cookies
    assert client.get("/").status_code == 200
    assert client.get("/api/hub/status").status_code in (200, 502)


def test_session_token_rejects_tampering(monkeypatch):
    monkeypatch.setattr(server, "SESSION_SECRET", "fixed-secret")
    token = server._session_token()
    assert server._session_ok(token)
    exp, sig = token.split(".")
    assert not server._session_ok(f"{exp}.{sig[:-1]}0")
    assert not server._session_ok("1.abc")
