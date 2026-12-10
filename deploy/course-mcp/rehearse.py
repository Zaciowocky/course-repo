"""部署预演：在一个「可以随便丢」的 PostgreSQL 库上，把上线后最怕出事的三件事演一遍。

1. 重启：服务停掉再起来，账号、上报、班级视图、审计、已发出的令牌都还在
2. 备份：backup.sh 产出的备份文件包含所有业务表
3. 恢复：把库清空（模拟误删/坏盘），restore.sh 恢复后，一切和灾难前一致

会清空目标库，所以必须加 --wipe-this-database。
用法（学校服务器上上线前跑一次；换了 PG 版本或改了表结构再跑一次）：

    python deploy/course-mcp/rehearse.py \
        --dsn postgresql://course:密码@127.0.0.1:5432/course_rehearsal \
        --wipe-this-database [--pg-bin /usr/lib/postgresql/16/bin] [--port 18000]
"""
from __future__ import annotations

import argparse
import os
import pathlib
import secrets
import signal
import subprocess
import sys
import tempfile
import time

import httpx

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
SERVICE = REPO / "services" / "course-mcp"
STUDENTS = 6  # 多于 5 人，班级视图才会解除抑制
NEW_PASSWORD = "Student#Rehearsal1"


class Rehearsal:
    def __init__(self, args):
        self.args = args
        self.base = f"http://127.0.0.1:{args.port}"
        self.admin_password = "Rehearsal#" + secrets.token_urlsafe(12)
        self.env = dict(
            os.environ,
            COURSE_MCP_ENV="production",
            COURSE_MCP_DSN=args.dsn,
            COURSE_MCP_ADMIN_USER="teacher",
            COURSE_MCP_ADMIN_PASSWORD=self.admin_password,
            COURSE_MCP_BACKUP_DIR=str(pathlib.Path(tempfile.mkdtemp(prefix="course-bak-"))),
            COURSE_MCP_BACKUP_KEEP_DAYS="14",
            PYTHONDONTWRITEBYTECODE="1",
        )
        if args.pg_bin:
            self.env["PG_BIN"] = args.pg_bin
        self.proc: subprocess.Popen | None = None
        self.results: list[tuple[str, bool, str]] = []

    # ---------- 进程 ----------
    def start(self) -> None:
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1",
             "--port", str(self.args.port)],
            cwd=SERVICE, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        deadline = time.time() + 30
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise SystemExit("服务没起来：\n" + self.proc.stdout.read())
            try:
                if httpx.get(self.base + "/readyz", timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.3)
        raise SystemExit("服务 30 秒内没有就绪")

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
            self.proc.wait(timeout=15)
        self.proc = None

    # ---------- 小工具 ----------
    def call(self, method, path, token=None, **kw):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        r = httpx.request(method, self.base + path, headers=headers, timeout=10, **kw)
        if r.status_code >= 400:
            raise AssertionError(f"{method} {path} -> {r.status_code} {r.text}")
        return r.json()

    def login(self, username, password):
        return self.call("POST", "/auth/login", json={"username": username, "password": password})

    def check(self, name, ok, detail=""):
        self.results.append((name, bool(ok), detail))
        print(f"  [{'通过' if ok else '失败'}] {name}{('：' + detail) if detail else ''}", flush=True)

    def wipe(self) -> None:
        import pg8000.native

        sys.path.insert(0, str(SERVICE))
        from store.pg_store import _parse_dsn

        cfg = _parse_dsn(self.args.dsn)
        conn = pg8000.native.Connection(
            user=cfg.get("user", "postgres"), password=cfg.get("password", ""),
            host=cfg.get("host", "127.0.0.1"), port=int(cfg.get("port", 5432)),
            database=cfg.get("dbname", "postgres"))
        conn.run("DROP SCHEMA public CASCADE")
        conn.run("CREATE SCHEMA public")
        conn.close()

    def script(self, name, *args):
        r = subprocess.run(["bash", str(HERE / name), *args, "/dev/null"],
                           env=self.env, capture_output=True, text=True)
        if r.returncode != 0:
            raise AssertionError(f"{name} 失败：\n{r.stdout}\n{r.stderr}")
        return r.stdout

    # ---------- 数据与快照 ----------
    def seed(self) -> dict:
        teacher = self.login("teacher", self.admin_password)["token"]
        rows = [{"student_id": f"R2026{i:03d}", "name": f"演练{i}", "class_name": "演练班"}
                for i in range(1, STUDENTS + 1)]
        created = self.call("POST", "/admin/roster", teacher, json={"students": rows})["created"]
        tokens = {}
        for i, c in enumerate(created, start=1):
            first = self.login(c["username"], c["initial_password"])["token"]
            self.call("POST", "/auth/password", first,
                      json={"old_password": c["initial_password"], "new_password": NEW_PASSWORD})
            token = self.login(c["username"], NEW_PASSWORD)["token"]
            tokens[c["student_id"]] = token
            self.call("POST", "/tools/report_progress", token, json=report(i))
        last = rows[-1]["student_id"]
        self.call("POST", "/tools/report_issue", tokens[last],
                  json={"course_id": "RAG", "kp_id": "KP-RAG-001", "question": "演练求助"})
        # 一名学生清空自己的学习数据，留下一条审计
        self.call("POST", "/me/delete-data", tokens[rows[0]["student_id"]])
        return {"teacher": teacher, "students": tokens}

    def snapshot(self, tokens: dict) -> dict:
        teacher = tokens["teacher"]
        roster = self.call("GET", "/admin/roster", teacher)
        view = self.call("GET", "/tools/get_class_view", teacher)
        audit = self.call("GET", "/admin/audit", teacher, params={"limit": 500})
        issues = self.call("GET", "/tools/list_issues", teacher)
        exports = {sid: len(self.call("GET", "/me/export", tok)["reports"])
                   for sid, tok in tokens["students"].items()}
        return {
            "roster": sorted((s["student_id"], s["must_change_password"]) for s in roster["students"]),
            "class_view": view["kp_stats"],
            "audit": [(e["audit_id"], e["action"], e["target"]) for e in audit["entries"]],
            "issues": [i["issue_id"] for i in issues["issues"]],
            "reports_per_student": exports,
        }

    # ---------- 主流程 ----------
    def run(self) -> int:
        print("== 1. 起服务（production 模式）并造数据", flush=True)
        self.wipe()
        self.start()
        tokens = self.seed()
        before = self.snapshot(tokens)
        kp = before["class_view"][0]
        self.check("班级视图解除抑制", kp["suppressed"] is False, f"{kp['students']} 人")
        self.check("审计已有记录", len(before["audit"]) >= STUDENTS + 2, f"{len(before['audit'])} 条")

        print("== 2. 重启服务", flush=True)
        self.stop()
        self.start()
        after_restart = self.snapshot(tokens)  # 用重启前发的令牌取快照，本身就验证了令牌还在
        self.check("重启后令牌仍有效", True)
        for key in before:
            self.check(f"重启后 {key} 不变", after_restart[key] == before[key])

        print("== 3. 备份", flush=True)
        out = self.script("backup.sh")
        dumps = sorted(pathlib.Path(self.env["COURSE_MCP_BACKUP_DIR"]).glob("course-*.dump"))
        self.check("备份文件已生成并通过自检", len(dumps) == 1, out.strip().splitlines()[-1])

        print("== 4. 模拟灾难：清空整个库", flush=True)
        self.stop()
        self.wipe()
        self.start()  # 服务会在空库上重建表并种一个新教师账号
        empty = self.call("GET", "/admin/roster",
                          self.login("teacher", self.admin_password)["token"])
        self.check("灾难后库确实是空的", empty["total"] == 0)
        old = httpx.get(self.base + "/me/export",
                        headers={"Authorization": f"Bearer {next(iter(tokens['students'].values()))}"})
        self.check("灾难后旧令牌失效", old.status_code == 401)

        print("== 5. 恢复", flush=True)
        self.stop()
        self.script("restore.sh", str(dumps[0]), "--yes")
        self.start()
        restored = self.snapshot(tokens)
        self.check("恢复后令牌重新有效", True)
        for key in before:
            self.check(f"恢复后 {key} 与灾难前一致", restored[key] == before[key])
        again = self.login("R2026002", NEW_PASSWORD)
        self.check("恢复后学生可用新密码登录", bool(again.get("token")))

        print("== 6. 恢复后服务仍可写", flush=True)
        self.call("POST", "/tools/report_progress", again["token"], json=report(99))
        self.check("恢复后可继续上报", True)
        self.stop()

        failed = [name for name, ok, _ in self.results if not ok]
        print(f"\n共 {len(self.results)} 项，失败 {len(failed)} 项", flush=True)
        for name in failed:
            print("  失败：" + name)
        return 1 if failed else 0


def report(n: int) -> dict:
    state = "gap" if n % 2 else "partial"
    return {
        "schema_version": "report.v0.2",
        "report_id": f"0193aaaa-6c4a-7d3e-9f10-{n:012x}",
        "course_id": "RAG", "course_version": "v0.1.0", "session_id": "S01",
        "tier": "standard",
        "period": {"from": "2026-12-01", "to": "2026-12-01"},
        "progress": {"pages_total": 8, "pages_done": 6},
        "kp_stats": [{
            "kp_id": "KP-RAG-001", "state": state, "mastery_band": "low",
            "attempts": 4, "correct_alone": 1, "correct_with_hint": 2, "wrong": 1,
            "hint_level_max": 2,
            "misconceptions": [{"code": "MIS-RAG-001-01", "count": 1}],
            "duration_s": 600,
        }],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dsn", required=True, help="一个可以清空的 PostgreSQL 库")
    parser.add_argument("--wipe-this-database", action="store_true",
                        help="确认目标库可以被清空（必填）")
    parser.add_argument("--pg-bin", help="pg_dump/pg_restore 所在目录，留空用 PATH")
    parser.add_argument("--port", type=int, default=18000)
    args = parser.parse_args()
    if not args.wipe_this_database:
        parser.error("预演会清空目标库；确认是演练库后加 --wipe-this-database")
    rehearsal = Rehearsal(args)
    try:
        return rehearsal.run()
    finally:
        rehearsal.stop()


if __name__ == "__main__":
    sys.exit(main())
