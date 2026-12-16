"""学生在课程服务上的账号：学号 + 初始密码登录，首次登录先改密（契约 mcp-tools.yaml v0.2 的 auth）。

- 本机只存登录拿到的 token、学号、姓名、过期时间和“要不要先改密”，存在 <data>/_reports/account.json；不存密码
- 页面只看得到登录状态，看不到 token
- 退出时先请课程服务吊销 token，连不上也照样删掉本机的
"""
import contextlib
import json
import pathlib
import threading
from datetime import datetime, timezone

from hub import HubError
from learner.store import LocalError
from review import save_json

MIN_PASSWORD = 8                                      # 与课程服务的 MIN_PASSWORD_LENGTH 一致


class Account:
    def __init__(self, data_dir, hub, now=lambda: datetime.now(timezone.utc)):
        self.path, self.hub, self.now = pathlib.Path(data_dir) / "_reports" / "account.json", hub, now
        self._lock = threading.Lock()

    def _load(self):
        try:
            return json.loads(self.path.read_text(encoding="utf8"))
        except (FileNotFoundError, ValueError):
            return None

    def _expired(self, a):
        return datetime.fromisoformat(a["expires_at"].replace("Z", "+00:00")) <= self.now()

    def view(self):
        a = self._load()
        if not a:
            return {"logged_in": False}
        return {"logged_in": True, "student_id": a["student_id"], "name": a["name"], "expires_at": a["expires_at"],
                "expired": self._expired(a), "must_change_password": a["must_change_password"]}

    def login(self, student_id, password):
        if not isinstance(student_id, str) or not isinstance(password, str) or not student_id.strip() or not password:
            raise LocalError("LOCAL-422-01", "学号和密码都要填")
        out = self.hub.login(student_id.strip(), password)
        if out.get("role") != "student":                     # 教师账号不能在学生工作台登录：吊销刚拿到的 token，不存
            with contextlib.suppress(HubError):
                self.hub.revoke(out["token"])
            raise LocalError("LOCAL-422-01", "这里只能用学生账号登录")
        with self._lock:
            save_json(self.path, {"student_id": out["student_id"], "name": out["name"], "token": out["token"],
                                  "expires_at": out["expires_at"], "must_change_password": out["must_change_password"]})
        return self.view()

    def change_password(self, old, new):
        a = self._need()
        if not isinstance(old, str) or not isinstance(new, str) or len(new) < MIN_PASSWORD:
            raise LocalError("LOCAL-422-01", f"新密码至少 {MIN_PASSWORD} 位")
        if old == new:
            raise LocalError("LOCAL-422-01", "新密码不能与原密码相同")
        self.hub.change_password(a["token"], old, new)
        with self._lock:
            save_json(self.path, {**a, "must_change_password": False})
        return self.view()

    def logout(self):
        a = self._load()
        if a:
            with contextlib.suppress(HubError):              # 连不上或 token 已失效：本机照样删
                self.hub.revoke(a["token"])
        with self._lock:
            self.path.unlink(missing_ok=True)
        return self.view()

    def export(self):
        """我在课程服务上的数据：账号信息、发过的报告、求助记录（契约 data_rights.export）。"""
        return self.hub.export(self.token())

    def my_issues(self):
        return self.hub.my_issues(self.token())

    def delete_data(self, confirm):
        """清空我在课程服务上的学习数据，账号保留，不能恢复；本机的记录不动（data_rights.delete_data）。"""
        if confirm is not True:
            raise LocalError("LOCAL-422-01", "清空不能恢复，要带 confirm: true")
        return self.hub.delete_data(self.token())

    def token(self):
        """上报和“我的数据”用：没登录、过期、还没改初始密码都不给。"""
        a = self._need()
        if a["must_change_password"]:
            raise LocalError("LOCAL-403-05", "请先修改初始密码")
        return a["token"]

    def _need(self):
        a = self._load()
        if not a:
            raise LocalError("LOCAL-401-01", "还没登录课程服务")
        if self._expired(a):
            raise LocalError("LOCAL-401-02", "登录已过期，请重新登录")
        return a
