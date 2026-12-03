"""花名册 CSV 导入的测试。"""
from conftest import auth


CSV_CN = """学号,姓名,班级
2026201,张三,01班
2026202,李四,01班
2026203,王五,02班
"""

CSV_EN = """student_id,name,class_name
2026301,Alice,02班
"""


def test_import_csv_chinese_header(client, teacher_token):
    r = client.post("/admin/roster/csv", content=CSV_CN.encode("utf-8"),
                    headers={**auth(teacher_token), "Content-Type": "text/csv"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["created"]) == 3
    assert {item["student_id"] for item in body["created"]} == {"2026201", "2026202", "2026203"}


def test_import_csv_with_bom(client, teacher_token):
    payload = "\ufeff" + CSV_EN
    r = client.post("/admin/roster/csv", content=payload.encode("utf-8"),
                    headers={**auth(teacher_token), "Content-Type": "text/csv"})
    assert r.status_code == 200, r.text
    assert r.json()["created"][0]["student_id"] == "2026301"


def test_import_csv_missing_header(client, teacher_token):
    r = client.post("/admin/roster/csv", content="foo,bar\n1,2\n".encode("utf-8"),
                    headers={**auth(teacher_token), "Content-Type": "text/csv"})
    assert r.status_code == 422
    assert "DATA-422-06" in r.json()["detail"]


def test_import_csv_then_login(client, teacher_token):
    body = client.post("/admin/roster/csv", content=CSV_CN.encode("utf-8"),
                       headers={**auth(teacher_token), "Content-Type": "text/csv"}).json()
    first = body["created"][0]
    login = client.post("/auth/login",
                        json={"username": first["username"],
                              "password": first["initial_password"]})
    assert login.status_code == 200
    assert login.json()["must_change_password"] is True


def test_csv_import_forbidden_for_student(client, teacher_token):
    body = client.post("/admin/roster/csv", content=CSV_EN.encode("utf-8"),
                       headers={**auth(teacher_token), "Content-Type": "text/csv"}).json()
    first = body["created"][0]
    login = client.post("/auth/login",
                        json={"username": first["username"],
                              "password": first["initial_password"]}).json()
    r = client.post("/admin/roster/csv", content=CSV_EN.encode("utf-8"),
                    headers={**auth(login["token"]), "Content-Type": "text/csv"})
    assert r.status_code == 403
