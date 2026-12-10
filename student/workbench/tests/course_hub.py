"""测试用的课程服务：就是成员 C 的 services/course-mcp/app.py，用临时库，经 TestClient 收发（不开端口）；offline = True 时像断了网。"""
import importlib.util
import itertools
import pathlib
import sys

from fastapi.testclient import TestClient

SERVICE = pathlib.Path(__file__).resolve().parents[3] / "services" / "course-mcp"
TEACHER = ("teacher", "Teacher@12345")
_count = itertools.count()


class CourseHub:
    def __init__(self, db_path, monkeypatch):
        monkeypatch.setenv("COURSE_MCP_DB", str(db_path))
        monkeypatch.setenv("COURSE_MCP_ADMIN_USER", TEACHER[0])
        monkeypatch.setenv("COURSE_MCP_ADMIN_PASSWORD", TEACHER[1])
        monkeypatch.syspath_prepend(str(SERVICE))
        name = f"course_hub_app_{next(_count)}"                  # 每个测试一份，与服务自己的测试互不影响
        spec = importlib.util.spec_from_file_location(name, SERVICE / "app.py")
        self.svc = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, self.svc)
        spec.loader.exec_module(self.svc)
        self.http, self.offline = TestClient(self.svc.app), False

    def send(self, method, url, headers, body, timeout):
        """给 hub.Hub 用的收发。"""
        if self.offline:
            raise ConnectionRefusedError("课程服务没开")
        r = self.http.request(method, "/" + url.split("://", 1)[1].split("/", 1)[1], headers=headers, content=body)
        return r.status_code, r.content

    def token(self, username, password):
        r = self.http.post("/auth/login", json={"username": username, "password": password})
        assert r.status_code == 200, r.text
        return r.json()["token"]

    def roster(self, *student_ids):
        """教师导入花名册，返回 {学号: 初始密码}。"""
        rows = [{"student_id": s, "name": f"学生{s[-2:]}", "class_name": "01班"} for s in student_ids]
        r = self.http.post("/admin/roster", json={"students": rows}, headers={"Authorization": f"Bearer {self.token(*TEACHER)}"})
        assert r.status_code == 200, r.text
        return {c["student_id"]: c["initial_password"] for c in r.json()["created"]}

    def publish(self, tag, changelog="测试版本", migration_required=False):
        """教师发布课程版本。#104 起版本存库，不再有可改的 COURSE 常量。"""
        r = self.http.post("/admin/course/versions",
                           headers={"Authorization": f"Bearer {self.token(*TEACHER)}"},
                           json={"tag": tag, "changelog": changelog,
                                 "migration_required": migration_required})
        assert r.status_code == 200, r.text
        return r.json()

    def close(self):
        self.svc.store.conn.close()
