"""课程服务（成员 C 的课程 MCP 服务）的客户端：学生登录、改密、退出、进度上报、我的数据。任务书 2.2、契约 mcp-tools.yaml v0.2。

- 走 REST 端点（mcp-tools.yaml 的 transport.rest）；只在工作台后端里用，浏览器页面拿不到 token
- 连不上（断网、服务没开、超时）抛 Offline；服务回了错误抛 HubError，带契约里的错误码（如 AUTH-401-02）
"""
import json
import re
import urllib.error
import urllib.request

CODE = re.compile(r"[A-Z]+-\d{3}-\d{2}")


class HubError(Exception):
    def __init__(self, status, code, message):
        super().__init__(f"{code} {message}")
        self.status, self.code, self.message = status, code, message


class Offline(HubError):
    def __init__(self, why):
        super().__init__(None, "OFFLINE", f"连不上课程服务（{why}），检查网络后再试")


def _urllib(method, url, headers, body, timeout):
    request = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:                     # 服务回了 4xx / 5xx：不算连不上
        return e.code, e.read()


class Hub:
    def __init__(self, base_url, send=_urllib, timeout=10):
        """send(method, url, headers, body, timeout) → (状态码, 响应字节)；测试时换成不开端口的收发。"""
        if not re.fullmatch(r"https?://[^\s/]+(/[^\s]*)?", base_url):
            raise ValueError("课程服务地址要以 http:// 或 https:// 开头")
        self.base, self.send, self.timeout = base_url.rstrip("/"), send, timeout

    def call(self, method, path, token=None, body=None):
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = None
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body, ensure_ascii=False).encode("utf8"), "application/json"
        try:
            status, raw = self.send(method, self.base + path, headers, data, self.timeout)
        except (OSError, urllib.error.URLError) as e:       # 断网、拒绝连接、超时
            raise Offline(type(e).__name__) from e
        try:
            out = json.loads(raw or b"null")
        except ValueError:
            out = None
        if status >= 400:
            detail = out.get("detail") if isinstance(out, dict) else None
            if isinstance(detail, list) and detail and isinstance(detail[0], dict):    # 入参校验没过（FastAPI 的格式）
                detail = f"请求格式不对：{detail[0].get('msg', '')}"
            text = detail if isinstance(detail, str) else f"课程服务出错（HTTP {status}）"
            found = CODE.match(text)
            raise HubError(status, found.group(0) if found else f"HTTP-{status}", text[found.end():].strip() if found else text)
        return out

    def login(self, username, password):
        return self.call("POST", "/auth/login", body={"username": username, "password": password})

    def change_password(self, token, old, new):
        return self.call("POST", "/auth/password", token, {"old_password": old, "new_password": new})

    def revoke(self, token):
        return self.call("POST", "/auth/revoke", token)

    def course_version(self, token, course_id):
        return self.call("GET", f"/tools/get_course_version?course_id={course_id}", token)

    def report_progress(self, token, report):
        """REST 端点的请求体就是报告本身（MCP 的 tools/call 才包成 {report}）。"""
        return self.call("POST", "/tools/report_progress", token, report)

    def export(self, token):
        return self.call("GET", "/me/export", token)

    def my_issues(self, token):
        return self.call("GET", "/me/issues", token)

    def delete_data(self, token):
        return self.call("POST", "/me/delete-data", token)
