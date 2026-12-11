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
    flipped = ("1" if sig[0] != "1" else "2") + sig[1:]
    assert not server._session_ok(f"{exp}.{flipped}")
    assert not server._session_ok("1.abc")


def test_approval_proxy_uses_action_endpoint(monkeypatch):
    calls = []

    def fake(path, method="GET", body=None):
        calls.append((path, method, body))
        if path == "/tools/pending_approvals":
            return {"approvals": [
                {"approval_id": "APR-1", "action": "publish_course"},
                {"approval_id": "APR-2", "action": "send_issue_reply"},
                {"approval_id": "APR-3", "action": "revise_page"}]}
        return {"ok": True}

    monkeypatch.setattr(server, "teacher_api", fake)
    monkeypatch.setattr(server, "UI_PASSWORD", "")
    client = TestClient(server.app)

    assert client.get("/api/approvals").status_code == 200
    assert client.post("/api/approvals/APR-1/confirm").status_code == 200
    assert calls[-1] == ("/tools/publish_course", "POST", {"approval_id": "APR-1"})
    assert client.post("/api/approvals/APR-2/confirm").status_code == 200
    assert calls[-1] == ("/tools/send_issue_reply", "POST", {"approval_id": "APR-2"})
    assert client.post("/api/approvals/APR-3/confirm").status_code == 200
    assert calls[-1] == ("/tools/revise_page", "POST", {"approval_id": "APR-3"})
    assert client.post("/api/approvals/APR-404/confirm").status_code == 404