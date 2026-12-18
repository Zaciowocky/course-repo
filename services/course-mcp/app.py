"""课程 MCP 服务（mock 阶段）。

账号模型由老师导入花名册建立，学生用「学号 + 初始密码」登录；
上报报文按 contracts/report.schema.json 校验；数据落 SQLite（换 PostgreSQL 只需换仓储实现）。

启动时若库里没有任何账号，会用环境变量创建一个开发用教师账号并打印警告。
"""
from __future__ import annotations

import json
import os
import re
import time
import pathlib
import secrets
from collections import defaultdict

import jsonschema
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from security import (
    hash_password,
    hash_token,
    new_initial_password,
    new_token,
    verify_password,
)
from store import SqliteStore, utcnow

ROOT = pathlib.Path(__file__).resolve().parents[2]
REPORT_SCHEMA = json.loads((ROOT / "contracts" / "report.schema.json").read_text("utf8"))
VALIDATOR = jsonschema.Draft7Validator(REPORT_SCHEMA)

DB_PATH = os.environ.get("COURSE_MCP_DB", str(pathlib.Path(__file__).parent / "course-mcp.db"))
TOKEN_TTL_HOURS = int(os.environ.get("COURSE_MCP_TOKEN_TTL_HOURS", "168"))
ADMIN_USER = os.environ.get("COURSE_MCP_ADMIN_USER", "teacher")
DEFAULT_ADMIN_PASSWORD = "Teacher@12345"
ADMIN_PASSWORD = os.environ.get("COURSE_MCP_ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)
MIN_PASSWORD_LENGTH = 8
# production：真实部署。会拒绝 SQLite、拒绝默认/过短的种子教师密码，且不在日志里打印密码
ENV = os.environ.get("COURSE_MCP_ENV", "development")

COURSE_ID = os.environ.get("COURSE_MCP_COURSE_ID", "RAG")
REPORT_SCHEMA_VERSION = "report.v0.2"
# 库里还没有任何版本时登记的首版；之后由教师 publish_course_version 发布新版
INITIAL_VERSION = {"tag": "v0.1.0",
                   "changelog": os.environ.get("COURSE_MCP_INITIAL_CHANGELOG", "首版：检索增强生成基本结构"),
                   "migration_required": False}
TAG_PATTERN = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")

# 班级视图的小样本阈值（任务书 4.4；默认 5，演示可用 COURSE_MCP_MIN_SAMPLE 覆盖）
DEFAULT_MIN_SAMPLE = 5


def _min_sample_from_env(default: int = DEFAULT_MIN_SAMPLE) -> int:
    raw = (os.environ.get("COURSE_MCP_MIN_SAMPLE") or str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"COURSE_MCP_MIN_SAMPLE 必须是正整数，当前是 {raw!r}") from exc
    if value < 1:
        raise ValueError(f"COURSE_MCP_MIN_SAMPLE 必须 >= 1，当前是 {value}")
    return value


MIN_SAMPLE = _min_sample_from_env()
UNMASTERED_RATIO = 0.6
HINT_GAP = 0.25
MISCONCEPTION_SHARE = 0.30
CONTENT_GAP_STUDENTS = 3
STATE_ORDER = ["unseen", "gap", "partial", "transfer"]

app = FastAPI(title="课程 MCP 服务", version="0.3.0")

# 有 COURSE_MCP_DSN 就用 PostgreSQL，否则用 SQLite（测试与本地开发默认）
DSN = os.environ.get("COURSE_MCP_DSN")


def check_production_config() -> None:
    """生产模式的启动前检查：配置不对就直接起不来，别等上线后才发现。"""
    if ENV != "production":
        return
    problems = []
    if not DSN:
        problems.append("生产模式必须设置 COURSE_MCP_DSN（PostgreSQL），不能用 SQLite")
    if ADMIN_PASSWORD == DEFAULT_ADMIN_PASSWORD:
        problems.append("COURSE_MCP_ADMIN_PASSWORD 仍是默认值，请改掉")
    elif len(ADMIN_PASSWORD) < 12:
        problems.append("COURSE_MCP_ADMIN_PASSWORD 至少 12 位")
    if problems:
        raise RuntimeError("生产配置检查未通过：\n- " + "\n- ".join(problems))


check_production_config()
if DSN:
    from store.pg_store import PgStore

    store = PgStore(DSN)
else:
    store = SqliteStore(DB_PATH)
bearer_scheme = HTTPBearer(auto_error=False, description="登录接口返回的 token")


# ---------- 启动：种子数据 ----------
def bootstrap() -> None:
    _versions()
    if store.count_accounts():
        return
    password_hash, salt = hash_password(ADMIN_PASSWORD)
    store.create_account(
        username=ADMIN_USER, role="teacher", student_id=None, name="教师",
        class_name=None, password_hash=password_hash, salt=salt,
        must_change=0, source="bootstrap",
    )
    if ENV == "production":
        print(f"[course-mcp] 已创建种子教师账号 {ADMIN_USER}（密码见环境变量）", flush=True)
    else:
        print(f"[dev] 已创建教师账号 {ADMIN_USER} / {ADMIN_PASSWORD}", flush=True)



# ---------- 入参 ----------
class LoginIn(BaseModel):
    username: str = Field(min_length=1)
    password: str = Field(min_length=1)


class PasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH)


class RosterRow(BaseModel):
    student_id: str = Field(min_length=2)
    name: str = Field(min_length=1)
    class_name: str | None = None


class RosterIn(BaseModel):
    students: list[RosterRow] = Field(min_length=1)
    reset_existing: bool = False


class PublishVersionIn(BaseModel):
    course_id: str = "RAG"
    tag: str
    changelog: str
    migration_required: bool = False
    announce: bool = True


class AnnouncementIn(BaseModel):
    course_id: str = "RAG"
    title: str
    body: str
    tag: str | None = None


class IssueUpdateIn(BaseModel):
    status: str = "resolved"
    reply: str | None = None


class IssueIn(BaseModel):
    course_id: str
    kp_id: str
    question: str = Field(min_length=1)
    context: dict = Field(default_factory=dict)


# ---------- 鉴权 ----------
def current_user_raw(cred: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> dict:
    """只校验令牌本身；首次登录未改密的拦截在 current_user 里。"""
    if cred is None or not cred.credentials:
        raise HTTPException(status_code=401, detail="AUTH-401-01 缺少 token")
    token_hash = hash_token(cred.credentials.strip())
    record = store.get_token(token_hash)
    if not record:
        raise HTTPException(status_code=401, detail="AUTH-401-01 token 无效")
    if record["revoked"]:
        raise HTTPException(status_code=401, detail="AUTH-401-03 token 已吊销")
    if record["expires_at"] <= utcnow():
        raise HTTPException(status_code=401, detail="AUTH-401-02 token 已过期")
    return {**record, "_token_hash": token_hash}


def current_user(user: dict = Depends(current_user_raw)) -> dict:
    if user.get("must_change"):
        raise HTTPException(status_code=403, detail="AUTH-403-05 请先修改初始密码")
    return user


def require_role(role: str):
    def _dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] != role:
            raise HTTPException(status_code=403, detail="AUTH-403-01 越权访问")
        return user
    return _dep


# ---------- 审计 ----------
AUDIT_ACTIONS = (
    "auth.password_change",   # 改密（含首次登录改初始密码）
    "auth.revoke",            # 吊销令牌
    "roster.import",          # 导入花名册（含重置已有学生的密码）
    "student.delete_data",    # 学生清空自己的学习数据
    "student.delete_account", # 学生注销自己的账号
    "admin.delete_student",   # 教师删除学生（数据 + 账号）
    "admin.export_student",   # 教师导出某个学生的全部数据
    "course.publish",         # 教师发布新版课件
    "announcement.publish",   # 教师发公告
    "issue.update",           # 教师回复 / 关闭求助
)


def _audit(user: dict, action: str, target: str | None = None, detail: dict | None = None) -> None:
    """记一条审计。只放动作、对象与计数，不放上报内容或求助原文。"""
    assert action in AUDIT_ACTIONS, action
    store.add_audit(actor=user["username"], actor_role=user["role"], action=action,
                    target=target, detail=detail)


# ---------- 账号 ----------
@app.post("/auth/login")
def login(body: LoginIn) -> dict:
    account = store.get_account(body.username)
    if not account or not verify_password(body.password, account["password_hash"], account["salt"]):
        raise HTTPException(status_code=401, detail="AUTH-401-04 用户名或密码错误")
    token = new_token()
    issued = utcnow()
    expires = _plus_hours(issued, TOKEN_TTL_HOURS)
    store.add_token(hash_token(token), account["username"], account["role"], issued, expires)
    store.touch_login(account["username"], issued)
    return {
        "token": token,
        "role": account["role"],
        "username": account["username"],
        "student_id": account["student_id"],
        "name": account["name"],
        "must_change_password": bool(account["must_change"]),
        "expires_at": expires,
    }


@app.post("/auth/password")
def change_password(body: PasswordIn, user: dict = Depends(current_user_raw)) -> dict:
    account = store.get_account(user["username"])
    if not verify_password(body.old_password, account["password_hash"], account["salt"]):
        raise HTTPException(status_code=401, detail="AUTH-401-04 原密码错误")
    if body.old_password == body.new_password:
        raise HTTPException(status_code=422, detail="DATA-422-05 新密码不能与原密码相同")
    password_hash, salt = hash_password(body.new_password)
    store.set_password(user["username"], password_hash, salt, must_change=0)
    _audit(user, "auth.password_change", user["username"],
           {"was_initial": bool(user.get("must_change"))})
    return {"ok": True, "username": user["username"]}


@app.post("/auth/revoke")
def revoke(user: dict = Depends(current_user_raw)) -> dict:
    store.revoke_token(user["_token_hash"])
    _audit(user, "auth.revoke", user["username"])
    return {"revoked": True, "username": user["username"]}


# ---------- 花名册（教师） ----------
@app.post("/admin/roster")
def import_roster(body: RosterIn, user: dict = Depends(require_role("teacher"))) -> dict:
    """导入花名册（JSON）：按学号建账号，返回一次性初始密码。"""
    return _import_rows([row.model_dump() for row in body.students], body.reset_existing, user)


@app.post("/admin/roster/csv")
async def import_roster_csv(request: Request, reset_existing: bool = False,
                            user: dict = Depends(require_role("teacher"))) -> dict:
    """导入花名册（CSV 原文）。

    表头支持中英文两种写法，例如：学号,姓名,班级 或 student_id,name,class_name
    直接 `curl --data-binary @花名册.csv` 即可，不需要 multipart。
    """
    raw = (await request.body()).decode("utf-8-sig")
    return _import_rows(_parse_roster_csv(raw), reset_existing, user)


def _parse_roster_csv(raw: str) -> list[dict]:
    import csv
    import io

    aliases = {
        "student_id": {"student_id", "学号", "id"},
        "name": {"name", "姓名", "名字"},
        "class_name": {"class_name", "班级", "班"},
    }
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames:
        raise HTTPException(status_code=422, detail="DATA-422-06 CSV 为空或缺少表头")
    mapping = {}
    for field in reader.fieldnames:
        key = (field or "").strip().lower()
        for target, names in aliases.items():
            if key in names:
                mapping[field] = target
    if "student_id" not in mapping.values() or "name" not in mapping.values():
        raise HTTPException(status_code=422,
                            detail="DATA-422-06 CSV 表头需包含「学号」与「姓名」")
    rows = []
    for line in reader:
        item = {mapping[k]: (v or "").strip() for k, v in line.items() if k in mapping}
        if not item.get("student_id"):
            continue
        rows.append({"student_id": item["student_id"],
                     "name": item.get("name") or item["student_id"],
                     "class_name": item.get("class_name")})
    if not rows:
        raise HTTPException(status_code=422, detail="DATA-422-06 CSV 里没有有效数据行")
    return rows


def _import_rows(rows: list[dict], reset_existing: bool, user: dict) -> dict:
    created, reset, skipped = [], [], []
    for row in rows:
        existing = store.get_account(row["student_id"])
        if existing and existing["role"] != "student":
            # 学号与教师用户名撞车时绝不能重置——否则一张花名册就能接管教师账号
            skipped.append({"student_id": row["student_id"], "reason": "与非学生账号重名"})
            continue
        if existing:
            if not reset_existing:
                skipped.append({"student_id": row["student_id"], "reason": "已存在"})
                continue
            password = new_initial_password()
            password_hash, salt = hash_password(password)
            store.set_password(row["student_id"], password_hash, salt, must_change=1)
            reset.append({"student_id": row["student_id"], "username": row["student_id"],
                          "initial_password": password})
            continue
        password = new_initial_password()
        password_hash, salt = hash_password(password)
        store.create_account(
            username=row["student_id"], role="student", student_id=row["student_id"],
            name=row.get("name"), class_name=row.get("class_name"), password_hash=password_hash,
            salt=salt, must_change=1, source="roster",
        )
        created.append({"student_id": row["student_id"], "username": row["student_id"],
                        "name": row.get("name"), "initial_password": password})
    _audit(user, "roster.import", None, {
        "created": len(created),
        "skipped": len(skipped),
        "reset": len(reset),
        # 重置密码是高风险动作，单独列出被重置的学号（不含密码）
        "reset_student_ids": [r["student_id"] for r in reset],
    })
    return {
        "created": created,
        "reset": reset,
        "skipped": skipped,
        "note": "初始密码只在此处返回一次，请导出后发给学生；学生首次登录必须改密。",
    }


@app.get("/admin/roster")
def list_roster(user: dict = Depends(require_role("teacher"))) -> dict:
    rows = []
    for acc in store.list_accounts("student"):
        rows.append({
            "student_id": acc["student_id"],
            "username": acc["username"],
            "name": acc["name"],
            "class_name": acc["class_name"],
            "must_change_password": bool(acc["must_change"]),
            "last_login_at": acc["last_login_at"],
        })
    return {"students": rows, "total": len(rows)}


# ---------- 工具 ----------
# ---------- 工具逻辑（REST 与 MCP 共用） ----------
def _require(user: dict, role: str) -> None:
    if user["role"] != role:
        raise HTTPException(status_code=403, detail="AUTH-403-01 越权访问")


def _check_course(course_id: str) -> None:
    if course_id != COURSE_ID:
        raise HTTPException(status_code=404, detail="DATA-404-01 课程不存在")


def _versions() -> list[dict]:
    versions = store.list_course_versions(COURSE_ID)
    if not versions:
        # 库被清空或是全新库：补登首版，保证「最新版本」永远存在
        store.add_course_version(course_id=COURSE_ID, published_by="bootstrap", **INITIAL_VERSION)
        versions = store.list_course_versions(COURSE_ID)
    return versions


def accepted_versions(versions: list[dict]) -> list[str]:
    """上报能用的版本：最近一次「要求迁移」的版本及其之后发布的所有版本。

    没有任何版本要求迁移时，发布过的版本都接受——老师发了小修版，
    还没刷新课件的学生照样能上报；发了要求迁移的版本，旧版上报才被拒。
    """
    start = 0
    for i, v in enumerate(versions):
        if v["migration_required"]:
            start = i
    return [v["tag"] for v in versions[start:]]


def tool_get_course_version(course_id: str, user: dict) -> dict:
    _check_course(course_id)
    versions = _versions()
    latest = versions[-1]
    return {
        "course_id": COURSE_ID,
        "latest_tag": latest["tag"],
        "changelog": latest["changelog"],
        "migration_required": latest["migration_required"],
        "published_at": latest["published_at"],
        "accepted_versions": accepted_versions(versions),
        "report_schema_version": REPORT_SCHEMA_VERSION,
    }


def tool_list_course_versions(course_id: str, user: dict) -> dict:
    _check_course(course_id)
    return {"course_id": COURSE_ID, "versions": _versions()}


def tool_publish_course_version(args: dict, user: dict) -> dict:
    _require(user, "teacher")
    _check_course(args.get("course_id", COURSE_ID))
    tag = (args.get("tag") or "").strip()
    changelog = (args.get("changelog") or "").strip()
    migration_required = bool(args.get("migration_required", False))
    if not TAG_PATTERN.match(tag):
        raise HTTPException(status_code=422, detail="DATA-422-09 版本号须形如 v1.2.3")
    if not changelog or len(changelog) > 2000:
        raise HTTPException(status_code=422, detail="DATA-422-09 changelog 不能为空且不超过 2000 字")
    latest = _versions()[-1]["tag"]
    if _tag_key(tag) <= _tag_key(latest):
        raise HTTPException(status_code=409,
                            detail=f"DATA-409-02 新版本号须大于当前版本 {latest}")
    if not store.add_course_version(course_id=COURSE_ID, tag=tag, changelog=changelog,
                                    migration_required=migration_required,
                                    published_by=user["username"]):
        raise HTTPException(status_code=409, detail=f"DATA-409-02 版本 {tag} 已发布")
    _audit(user, "course.publish", tag, {"from": latest,
                                          "migration_required": migration_required})
    announcement = None
    if args.get("announce", True):
        announcement = _publish_announcement(
            user, title=f"课件已更新到 {tag}", body=changelog, tag=tag)
    result = tool_get_course_version(COURSE_ID, user)
    result["announcement"] = announcement
    return result


def _publish_announcement(user: dict, *, title: str, body: str, tag: str | None) -> dict:
    item = {"id": f"ANN-{time.time_ns()}", "course_id": COURSE_ID, "title": title,
            "body": body, "tag": tag, "published_at": utcnow()}
    store.add_announcement(item)
    _audit(user, "announcement.publish", item["id"], {"tag": tag})
    return item


def tool_publish_announcement(args: dict, user: dict) -> dict:
    _require(user, "teacher")
    _check_course(args.get("course_id", COURSE_ID))
    title = (args.get("title") or "").strip()
    body = (args.get("body") or "").strip()
    if not title or len(title) > 100 or not body or len(body) > 5000:
        raise HTTPException(status_code=422,
                            detail="DATA-422-09 公告标题 1–100 字、正文 1–5000 字")
    return _publish_announcement(user, title=title, body=body, tag=args.get("tag"))


def tool_update_issue_status(args: dict, user: dict) -> dict:
    _require(user, "teacher")
    issue_id = args.get("issue_id") or ""
    status = args.get("status", "resolved")
    reply = (args.get("reply") or "").strip() or None
    if status not in ("pending", "resolved"):
        raise HTTPException(status_code=422, detail="DATA-422-09 status 只能是 pending 或 resolved")
    if reply is not None and len(reply) > 5000:
        raise HTTPException(status_code=422, detail="DATA-422-09 回复不超过 5000 字")
    if not store.set_issue_status(issue_id, status=status, reply=reply,
                                  replied_by=user["username"]):
        raise HTTPException(status_code=404, detail="DATA-404-03 求助不存在")
    _audit(user, "issue.update", issue_id, {"status": status, "replied": reply is not None})
    return {"issue_id": issue_id, "status": status, "replied": reply is not None}


def tool_list_my_issues(user: dict) -> dict:
    _require(user, "student")
    issues = store.list_student_issues(user["student_id"])
    for item in issues:
        item.pop("student_id", None)
    return {"issues": issues}


def tool_get_announcements(course_id: str, user: dict) -> dict:
    return {"course_id": course_id, "announcements": store.list_announcements(course_id)}


def tool_report_progress(report: dict, user: dict) -> dict:
    _require(user, "student")
    try:
        VALIDATOR.validate(report)
    except jsonschema.ValidationError as err:
        path = ".".join(str(p) for p in err.absolute_path) or "<root>"
        raise HTTPException(status_code=422, detail=f"DATA-422-01 {path}: {err.message}")
    if report["course_id"] != COURSE_ID:
        return {"accepted": 0, "rejected": 1, "errors": ["DATA-422-04 课程不存在"]}
    versions = _versions()
    if report["course_version"] not in accepted_versions(versions):
        latest = versions[-1]["tag"]
        return {"accepted": 0, "rejected": 1,
                "errors": [f"DATA-422-03 课程版本不匹配（当前 {latest}，请更新课件后重新上报）"]}
    if not store.add_report(report, user["student_id"], utcnow()):
        return {"accepted": 0, "rejected": 1, "errors": ["DATA-409-01 report_id 重复"]}
    return {"accepted": 1, "rejected": 0, "errors": []}


def tool_report_issue(body: dict, user: dict) -> dict:
    _require(user, "student")
    question = (body.get("question") or "").strip()
    if not question:
        raise HTTPException(status_code=422, detail="DATA-422-07 question 不能为空")
    # 秒级时间戳 + 随机后缀：同一秒多名学生求助也不会撞主键
    issue_id = f"ISS-{int(_now_epoch()):06d}-{secrets.token_hex(3)}"
    store.add_issue({
        "issue_id": issue_id,
        "student_id": user["student_id"],
        "course_id": body.get("course_id", COURSE_ID),
        "kp_id": body.get("kp_id", ""),
        "question": question,
        "context": body.get("context") or {},
        "status": "pending",
        "created_at": utcnow(),
    })
    return {"issue_id": issue_id, "eta": "一个工作日内"}


def tool_get_class_view(course_id: str, user: dict) -> dict:
    _require(user, "teacher")
    rows = store.latest_per_student()
    per_kp: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        per_kp[row["kp_id"]].append(row)

    kp_stats = []
    for kp_id in sorted(per_kp):
        group = per_kp[kp_id]
        n = len(group)
        if n < MIN_SAMPLE:
            kp_stats.append({"kp_id": kp_id, "students": n, "suppressed": True})
            continue

        dist = {s: 0 for s in STATE_ORDER}
        for row in group:
            dist[row["state"]] = dist.get(row["state"], 0) + 1

        standard = [r for r in group if r["tier"] == "standard"]
        alone_rate = _rate(standard, "correct_alone")
        hint_rate = _rate(standard, "correct_with_hint")
        unmastered = round((dist["gap"] + dist["unseen"]) / n, 3)

        by_code: dict[str, int] = defaultdict(int)
        for row in group:
            for code in {m["code"] for m in row["misconceptions"]}:
                by_code[code] += 1
        misconceptions = [
            {"code": code, "students": cnt, "share": round(cnt / n, 3)}
            for code, cnt in sorted(by_code.items(), key=lambda kv: -kv[1])
        ]

        markers = []
        if unmastered >= UNMASTERED_RATIO:
            markers.append("unmastered_high")
        if alone_rate is not None and hint_rate is not None and hint_rate - alone_rate >= HINT_GAP:
            markers.append("hint_dependent")
        if any(m["share"] >= MISCONCEPTION_SHARE for m in misconceptions):
            markers.append("misconception_common")

        kp_stats.append({
            "kp_id": kp_id,
            "students": n,
            "suppressed": False,
            "distribution": dist,
            "unmastered_ratio": unmastered,
            "correct_alone_rate": alone_rate,
            "correct_with_hint_rate": hint_rate,
            "misconceptions": misconceptions,
            "markers": markers,
        })

    gaps = [g for g in store.content_gap_students() if g["students"] >= CONTENT_GAP_STUDENTS]
    return {
        "course_id": course_id,
        "min_sample": MIN_SAMPLE,
        "kp_stats": kp_stats,
        "content_gaps": gaps,
        "reading_pages": store.reading_view(course_id),
    }


def tool_list_issues(status: str, user: dict) -> dict:
    _require(user, "teacher")
    return {"issues": store.list_issues(status)}


def tool_import_roster(students: list[dict], reset_existing: bool, user: dict) -> dict:
    _require(user, "teacher")
    return _import_rows(students, reset_existing, user)


def tool_list_roster(user: dict) -> dict:
    _require(user, "teacher")
    rows = []
    for acc in store.list_accounts("student"):
        rows.append({
            "student_id": acc["student_id"],
            "username": acc["username"],
            "name": acc["name"],
            "class_name": acc["class_name"],
            "must_change_password": bool(acc["must_change"]),
            "last_login_at": acc["last_login_at"],
        })
    return {"students": rows, "total": len(rows)}


# ---------- REST ----------
@app.get("/tools/get_course_version")
def get_course_version(course_id: str = "RAG", user: dict = Depends(current_user)) -> dict:
    return tool_get_course_version(course_id, user)


@app.get("/tools/list_course_versions")
def list_course_versions(course_id: str = "RAG", user: dict = Depends(current_user)) -> dict:
    return tool_list_course_versions(course_id, user)


@app.post("/admin/course/versions")
def publish_course_version(body: PublishVersionIn,
                           user: dict = Depends(require_role("teacher"))) -> dict:
    """发布新版课件：登记版本号与变更说明，默认同时发一条公告。"""
    return tool_publish_course_version(body.model_dump(), user)


@app.post("/admin/announcements")
def publish_announcement(body: AnnouncementIn,
                         user: dict = Depends(require_role("teacher"))) -> dict:
    return tool_publish_announcement(body.model_dump(), user)


@app.post("/admin/issues/{issue_id}")
def update_issue_status(issue_id: str, body: IssueUpdateIn,
                        user: dict = Depends(require_role("teacher"))) -> dict:
    """回复并 / 或关闭一条求助。学生在 GET /me/issues 看到回复。"""
    return tool_update_issue_status({"issue_id": issue_id, **body.model_dump()}, user)


@app.get("/me/issues")
def list_my_issues(user: dict = Depends(require_role("student"))) -> dict:
    return tool_list_my_issues(user)


@app.get("/tools/get_announcements")
def get_announcements(course_id: str = "RAG", user: dict = Depends(current_user)) -> dict:
    return tool_get_announcements(course_id, user)


@app.post("/tools/report_progress")
def report_progress(body: dict, user: dict = Depends(require_role("student"))) -> dict:
    return tool_report_progress(body, user)


@app.post("/tools/report_issue")
def report_issue(body: IssueIn, user: dict = Depends(require_role("student"))) -> dict:
    return tool_report_issue(body.model_dump(), user)


@app.get("/tools/get_class_view")
def get_class_view(course_id: str = "RAG", user: dict = Depends(require_role("teacher"))) -> dict:
    return tool_get_class_view(course_id, user)


@app.get("/tools/list_issues")
def list_issues(status: str = "pending", user: dict = Depends(require_role("teacher"))) -> dict:
    return tool_list_issues(status, user)


# ---------- MCP（JSON-RPC 2.0 over HTTP） ----------
TOOL_SPECS: dict[str, dict] = {
    "get_course_version": {
        "description": "取课程当前版本、变更说明与应使用的上报格式版本",
        "roles": ("student", "teacher"),
        "inputSchema": {
            "type": "object",
            "properties": {"course_id": {"type": "string", "default": "RAG"}},
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_get_course_version(args.get("course_id", "RAG"), user),
    },
    "get_announcements": {
        "description": "取课程公告",
        "roles": ("student", "teacher"),
        "inputSchema": {
            "type": "object",
            "properties": {"course_id": {"type": "string", "default": "RAG"}},
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_get_announcements(args.get("course_id", "RAG"), user),
    },
    "report_progress": {
        "description": "上报一节课的学习统计，报文按 report.schema.json 校验",
        "roles": ("student",),
        "inputSchema": {
            "type": "object",
            "properties": {"report": {"type": "object", "description": "report.v0.2 报文"}},
            "required": ["report"],
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_report_progress(args["report"], user),
    },
    "report_issue": {
        "description": "学生主动求助，教师可在 list_issues 看到",
        "roles": ("student",),
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_id": {"type": "string", "default": "RAG"},
                "kp_id": {"type": "string"},
                "question": {"type": "string"},
                "context": {"type": "object"},
            },
            "required": ["kp_id", "question"],
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_report_issue(args, user),
    },
    "get_class_view": {
        "description": "班级视图：分档分布、未掌握比例、共性误区与内容缺口（少于 min_sample 人抑制）",
        "roles": ("teacher",),
        "inputSchema": {
            "type": "object",
            "properties": {"course_id": {"type": "string", "default": "RAG"}},
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_get_class_view(args.get("course_id", "RAG"), user),
    },
    "list_issues": {
        "description": "列出学生求助",
        "roles": ("teacher",),
        "inputSchema": {
            "type": "object",
            "properties": {"status": {"type": "string", "enum": ["pending", "resolved"]}},
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_list_issues(args.get("status", "pending"), user),
    },
    "import_roster": {
        "description": "导入花名册，按学号建账号并返回一次性初始密码",
        "roles": ("teacher",),
        "inputSchema": {
            "type": "object",
            "properties": {
                "students": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "student_id": {"type": "string"},
                            "name": {"type": "string"},
                            "class_name": {"type": "string"},
                        },
                        "required": ["student_id", "name"],
                    },
                },
                "reset_existing": {"type": "boolean", "default": False},
            },
            "required": ["students"],
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_import_roster(
            args["students"], bool(args.get("reset_existing", False)), user),
    },
    "list_course_versions": {
        "description": "列出课程已发布的全部版本（从旧到新）",
        "roles": ("student", "teacher"),
        "inputSchema": {
            "type": "object",
            "properties": {"course_id": {"type": "string", "default": "RAG"}},
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_list_course_versions(args.get("course_id", "RAG"), user),
    },
    "publish_course_version": {
        "description": "发布新版课件：版本号须大于当前；migration_required=true 时旧版上报将被拒",
        "roles": ("teacher",),
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_id": {"type": "string", "default": "RAG"},
                "tag": {"type": "string", "pattern": "^v\\d+\\.\\d+\\.\\d+$"},
                "changelog": {"type": "string"},
                "migration_required": {"type": "boolean", "default": False},
                "announce": {"type": "boolean", "default": True},
            },
            "required": ["tag", "changelog"],
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_publish_course_version(args, user),
    },
    "publish_announcement": {
        "description": "发课程公告，学生端 get_announcements 可见",
        "roles": ("teacher",),
        "inputSchema": {
            "type": "object",
            "properties": {
                "course_id": {"type": "string", "default": "RAG"},
                "title": {"type": "string"},
                "body": {"type": "string"},
                "tag": {"type": "string"},
            },
            "required": ["title", "body"],
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_publish_announcement(args, user),
    },
    "update_issue_status": {
        "description": "回复并 / 或关闭一条学生求助",
        "roles": ("teacher",),
        "inputSchema": {
            "type": "object",
            "properties": {
                "issue_id": {"type": "string"},
                "status": {"type": "string", "enum": ["pending", "resolved"]},
                "reply": {"type": "string"},
            },
            "required": ["issue_id"],
            "additionalProperties": False,
        },
        "handler": lambda args, user: tool_update_issue_status(args, user),
    },
    "list_my_issues": {
        "description": "学生查看自己的求助与教师回复",
        "roles": ("student",),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "handler": lambda args, user: tool_list_my_issues(user),
    },
    "list_roster": {
        "description": "列出花名册与登录状态",
        "roles": ("teacher",),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "handler": lambda args, user: tool_list_roster(user),
    },
}

PROTOCOL_VERSION = "2025-06-18"


def _jsonrpc_error(request_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _tools_for(user: dict) -> list[dict]:
    return [
        {"name": name, "description": spec["description"], "inputSchema": spec["inputSchema"]}
        for name, spec in TOOL_SPECS.items()
        if user["role"] in spec["roles"]
    ]


@app.post("/mcp")
def mcp_endpoint(body: dict, user: dict = Depends(current_user)):
    """最小可用的 MCP 传输层：initialize / tools/list / tools/call / ping。

    只做 JSON-RPC 2.0 over HTTP（POST 单次调用，不维持 SSE 会话）；
    工具逻辑与 REST 完全共用，不存在两套实现。
    """
    if body.get("jsonrpc") != "2.0":
        return _jsonrpc_error(body.get("id"), -32600, "Invalid Request: 需要 jsonrpc=2.0")

    method = body.get("method")
    request_id = body.get("id")
    params = body.get("params") or {}

    if method == "initialize":
        return {"jsonrpc": "2.0", "id": request_id, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "course-mcp", "version": app.version},
        }}

    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": _tools_for(user)}}

    if method == "tools/call":
        name = params.get("name")
        spec = TOOL_SPECS.get(name)
        if spec is None:
            return _jsonrpc_error(request_id, -32602, f"Unknown tool: {name}")
        if user["role"] not in spec["roles"]:
            return _jsonrpc_error(request_id, -32001, "AUTH-403-01 越权访问")
        arguments = params.get("arguments") or {}
        try:
            result = spec["handler"](arguments, user)
        except HTTPException as err:
            # 工具级错误按 MCP 约定放进 content，isError=true，便于模型自行纠正
            return {"jsonrpc": "2.0", "id": request_id, "result": {
                "content": [{"type": "text", "text": json.dumps({"error": err.detail},
                                                                 ensure_ascii=False)}],
                "isError": True,
            }}
        return {"jsonrpc": "2.0", "id": request_id, "result": {
            "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
            "isError": False,
        }}

    if isinstance(method, str) and method.startswith("notifications/"):
        return JSONResponse(status_code=202, content={"jsonrpc": "2.0", "result": None})

    return _jsonrpc_error(request_id, -32601, f"Method not found: {method}")


# ---------- 数据主体权利（导出 / 删除） ----------
@app.get("/me/export")
def export_my_data(user: dict = Depends(require_role("student"))) -> dict:
    """学生导出自己的全部数据：账号信息、所有上报原文、求助记录。"""
    data = store.export_student(user["student_id"])
    if data is None:
        raise HTTPException(status_code=404, detail="DATA-404-02 学生不存在")
    return data


@app.post("/me/delete-data")
def delete_my_learning_data(user: dict = Depends(require_role("student"))) -> dict:
    """只删学习数据（上报与求助），保留账号，用于「清空我的学习记录」。"""
    counts = store.delete_student_data(user["student_id"])
    _audit(user, "student.delete_data", user["student_id"], {"deleted": counts})
    return {"deleted": counts, "note": "账号保留，学习数据已删除且不可恢复。"}


@app.delete("/me")
def delete_my_account(user: dict = Depends(require_role("student"))) -> dict:
    """连账号一起删：先清学习数据，再删账号与令牌。"""
    counts = store.delete_student_data(user["student_id"])
    removed = store.delete_account(user["username"])
    _audit(user, "student.delete_account", user["student_id"],
           {"deleted": counts, "account_removed": removed})
    return {"deleted": counts, "account_removed": removed}


@app.get("/admin/students/{student_id}/export")
def admin_export_student(student_id: str, user: dict = Depends(require_role("teacher"))) -> dict:
    data = store.export_student(student_id)
    if data is None:
        raise HTTPException(status_code=404, detail="DATA-404-02 学生不存在")
    _audit(user, "admin.export_student", student_id,
           {"reports": len(data["reports"]), "issues": len(data["issues"])})
    return data


@app.delete("/admin/students/{student_id}")
def admin_delete_student(student_id: str, user: dict = Depends(require_role("teacher"))) -> dict:
    account = store.get_account(student_id)
    if not account or account["role"] != "student":
        # 只删学生；教师账号走这个接口一律当作不存在，避免误删自己或同事
        raise HTTPException(status_code=404, detail="DATA-404-02 学生不存在")
    counts = store.delete_student_data(student_id)
    removed = store.delete_account(student_id)
    if not removed:
        raise HTTPException(status_code=404, detail="DATA-404-02 学生不存在")
    _audit(user, "admin.delete_student", student_id, {"deleted": counts})
    return {"deleted": counts, "account_removed": True}


@app.get("/admin/audit")
def list_audit(action: str | None = None, target: str | None = None,
               limit: int = Query(100, ge=1, le=500),
               user: dict = Depends(require_role("teacher"))) -> dict:
    """查审计日志，按时间倒序。可按动作、对象（学号/用户名）过滤。"""
    if action is not None and action not in AUDIT_ACTIONS:
        raise HTTPException(status_code=422, detail=f"DATA-422-08 未知动作：{action}")
    return {"entries": store.list_audit(action=action, target=target, limit=limit),
            "actions": list(AUDIT_ACTIONS)}


# ---------- 运维 ----------
@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/readyz")
def readyz() -> dict:
    checks = {}
    try:
        store.ping()
        checks["database"] = "ok"
    except Exception as exc:  # pragma: no cover - 只有库坏了才会走到
        checks["database"] = f"error: {exc}"
    checks["contracts"] = "ok" if REPORT_SCHEMA.get("properties") else "error"
    ok = all(v == "ok" for v in checks.values())
    if not ok:
        raise HTTPException(status_code=503, detail={"status": "not ready", "checks": checks})
    return {"status": "ready", "checks": checks}


# ---------- 工具函数 ----------
def _tag_key(tag: str) -> tuple[int, int, int]:
    match = TAG_PATTERN.match(tag)
    return tuple(int(x) for x in match.groups()) if match else (-1, -1, -1)


def _rate(rows: list[dict], field: str) -> float | None:
    total = sum((r.get(field) or 0) + (r.get("wrong") or 0) for r in rows)
    if total == 0:
        return None
    return round(sum((r.get(field) or 0) for r in rows) / total, 3)


def _plus_hours(iso: str, hours: int) -> str:
    from datetime import datetime, timedelta

    base = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (base + timedelta(hours=hours)).isoformat(timespec="seconds").replace("+00:00", "Z")


def _now_epoch() -> float:
    import time

    return time.time()


# 放在末尾：bootstrap 用到的函数都已定义
bootstrap()
