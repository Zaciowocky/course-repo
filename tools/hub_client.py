#!/usr/bin/env python3
"""课程中枢（services/course-mcp）的教师端客户端。

只依赖标准库：教师端 Web 与 publish_course 都能直接 import。
中枢不可达时抛 HubError（status=0），调用方负责降级，不要让本地发布或
备课流程被中枢拖死。

口令只从环境变量 / 调用参数传入，不写日志、不落盘。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_USER = os.environ.get("COURSE_MCP_ADMIN_USER", "teacher")
DEFAULT_PASSWORD = os.environ.get("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345")


class HubError(Exception):
    """status=0 表示连不上；其余沿用 HTTP 状态码。"""

    def __init__(self, status: int, detail: str):
        self.status = status
        self.detail = detail
        super().__init__(f"HTTP {status}: {detail}" if status else detail)


class Hub:
    def __init__(self, base_url: str, username: str = DEFAULT_USER,
                 password: str = DEFAULT_PASSWORD, timeout: float = 8.0):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.timeout = timeout
        self._token: str | None = None

    # ---------------------------------------------------------------- 传输
    def _send(self, method: str, path: str, token: str | None = None,
              body=None, raw: str | None = None, content_type: str = "application/json"):
        data = raw.encode("utf-8") if raw is not None else (
            None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8"))
        req = urllib.request.Request(self.base_url + path, data=data, method=method)
        if data is not None:
            req.add_header("Content-Type", content_type)
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                payload = resp.read().decode("utf-8")
        except urllib.error.HTTPError as err:
            payload = err.read().decode("utf-8", "replace")
            try:
                detail = json.loads(payload).get("detail", payload)
            except (json.JSONDecodeError, AttributeError):
                detail = payload
            raise HubError(err.code, str(detail)) from None
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            raise HubError(0, f"中枢不可达：{err}") from None
        if not payload:
            return {}
        try:
            return json.loads(payload)
        except json.JSONDecodeError:
            return {"text": payload}

    def login(self, force: bool = False) -> str:
        """换一个教师 token；缓存的 token 被吊销时 force=True 重登。"""
        if self._token and not force:
            return self._token
        result = self._send("POST", "/auth/login",
                            body={"username": self.username, "password": self.password})
        self._token = result["token"]
        return self._token

    def call(self, method: str, path: str, body=None, raw: str | None = None,
             content_type: str = "application/json"):
        token = self.login()
        try:
            return self._send(method, path, token, body, raw, content_type)
        except HubError as err:
            if err.status != 401:
                raise
            token = self.login(force=True)
            return self._send(method, path, token, body, raw, content_type)

    # ---------------------------------------------------------------- 教师动作
    def health(self) -> bool:
        try:
            self._send("GET", "/readyz")
            return True
        except HubError:
            return False

    def roster(self) -> dict:
        return self.call("GET", "/admin/roster")

    def import_roster(self, students: list[dict], reset_existing: bool = False) -> dict:
        return self.call("POST", "/admin/roster",
                         body={"students": students, "reset_existing": reset_existing})

    def import_roster_csv(self, text: str, reset_existing: bool = False) -> dict:
        query = urllib.parse.urlencode({"reset_existing": str(reset_existing).lower()})
        return self.call("POST", f"/admin/roster/csv?{query}", raw=text,
                         content_type="text/csv")

    def class_view(self, course_id: str = "RAG") -> dict:
        query = urllib.parse.urlencode({"course_id": course_id})
        return self.call("GET", f"/tools/get_class_view?{query}")

    def issues(self, status: str = "pending") -> dict:
        query = urllib.parse.urlencode({"status": status})
        return self.call("GET", f"/tools/list_issues?{query}")

    def reply_issue(self, issue_id: str, reply: str | None = None,
                    status: str = "resolved") -> dict:
        return self.call("POST", f"/admin/issues/{urllib.parse.quote(issue_id, safe='')}",
                         body={"reply": reply, "status": status})

    def versions(self, course_id: str = "RAG") -> dict:
        query = urllib.parse.urlencode({"course_id": course_id})
        return self.call("GET", f"/tools/list_course_versions?{query}")

    def publish_version(self, tag: str, changelog: str, migration_required: bool = False,
                        announce: bool = True, course_id: str = "RAG") -> dict:
        return self.call("POST", "/admin/course/versions", body={
            "course_id": course_id, "tag": tag, "changelog": changelog,
            "migration_required": migration_required, "announce": announce,
        })

    def announcements(self, course_id: str = "RAG") -> dict:
        query = urllib.parse.urlencode({"course_id": course_id})
        return self.call("GET", f"/tools/get_announcements?{query}")
