"""测试夹具：临时数据库 + 干净的教师账号。"""
import os
import pathlib
import sys
import tempfile

import pytest

SERVICE_ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

TEST_DB = pathlib.Path(tempfile.mkdtemp(prefix="course-mcp-test-")) / "test.db"
os.environ["COURSE_MCP_DB"] = str(TEST_DB)
os.environ.setdefault("COURSE_MCP_ADMIN_USER", "teacher")
os.environ.setdefault("COURSE_MCP_ADMIN_PASSWORD", "Teacher@12345")

import app as svc  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from security import hash_password  # noqa: E402

TEACHER_PASSWORD = "Teacher@12345"
STUDENT_PASSWORD = "Student@12345"

TABLES = [
    "misconceptions", "content_gaps", "kp_stats", "reports",
    "issues", "issue_replies", "announcements", "tokens", "accounts", "audit_log",
    "course_versions",
]


def reset_db() -> None:
    for table in TABLES:
        svc.store.conn.execute(f"DELETE FROM {table}")
    svc.store.conn.commit()
    password_hash, salt = hash_password(TEACHER_PASSWORD)
    svc.store.create_account(
        username="teacher", role="teacher", student_id=None, name="教师",
        class_name=None, password_hash=password_hash, salt=salt,
        must_change=0, source="bootstrap",
    )


@pytest.fixture()
def client():
    reset_db()
    with TestClient(svc.app) as c:
        yield c


@pytest.fixture()
def teacher_token(client):
    r = client.post("/auth/login", json={"username": "teacher", "password": TEACHER_PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def import_students(client, teacher_token, count=1):
    rows = [
        {"student_id": f"20261{i:02d}", "name": f"学生{i}", "class_name": "01班"}
        for i in range(1, count + 1)
    ]
    r = client.post("/admin/roster", json={"students": rows},
                    headers={"Authorization": f"Bearer {teacher_token}"})
    assert r.status_code == 200, r.text
    return r.json()["created"]


def student_token(client, username, initial_password):
    login = client.post("/auth/login", json={"username": username, "password": initial_password})
    assert login.status_code == 200, login.text
    token = login.json()["token"]
    change = client.post("/auth/password",
                         json={"old_password": initial_password, "new_password": STUDENT_PASSWORD},
                         headers={"Authorization": f"Bearer {token}"})
    assert change.status_code == 200, change.text
    relogin = client.post("/auth/login", json={"username": username, "password": STUDENT_PASSWORD})
    assert relogin.status_code == 200, relogin.text
    return relogin.json()["token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}
