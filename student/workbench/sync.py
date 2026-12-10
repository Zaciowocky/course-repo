"""课程同步：查新版本、下载、学到一半不切换。任务书 2.2（调用 get_course_version）、3.2 阶段②（学生端获取指定版本，
学习中途内容不变）；开题报告 4.3.1。

课程包是课程仓库的一份 git clone（工作台的 --course 指向它），老师每发一版打一个 tag，如 v0.3.0。
  查        登录了问课程服务 get_course_version；没登录或连不上，问 git 远端有哪些 tag（git ls-remote）
  下载      git fetch 拿到新 tag，眼前的课件不动
  切换      没有学到一半的课节才换，或学生确认；git checkout 到新 tag，再按迁移清单再绑定（rebind.py）
  学到一半  进过这一课节的页（lesson_state 有这一行），这一课节各页的即学即测还没全部做对
开工作台时，下载好的新版本在没有学到一半的课节时自动换上（不连网）。
课程包就是工作台所在的仓库（开发时的默认）、或不是 git clone 时，只看不动。不执行课程包里的任何代码。
记录在 <data>/_sync/<课程>.json：最近一次查到的版本、什么时候查的、下载好待换的版本、上一次换版本。

    python student/workbench/sync.py clone <课程仓库地址> <目录>     # 第一次：clone 下来并切到最新的版本
"""
import json
import logging
import os
import pathlib
import re
import subprocess
import sys
import threading
from datetime import timedelta

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "overlay"))
sys.path.insert(0, str(HERE.parents[1] / "student"))
import check_overlay as co  # noqa: E402
import hub as hb  # noqa: E402
import rebind as rb  # noqa: E402
import review as rv  # noqa: E402
from learner import profile  # noqa: E402
from learner.store import LocalError, utc_now  # noqa: E402

SEMVER = re.compile(r"v?(\d+)\.(\d+)\.(\d+)")
ACTIVITY = re.compile(r"ACT-S\d{2}-\d{3}")
STALE = timedelta(hours=6)                     # 页面打开时，离上次查超过这么久就再查一次
log = logging.getLogger("workbench.sync")


class SyncError(Exception):
    """git 或网络出错：这次不动，原样告诉页面。"""


def semver(tag):
    m = SEMVER.fullmatch(str(tag or ""))
    return tuple(int(x) for x in m.groups()) if m else None


def newer(tag, than):
    return semver(tag) is not None and semver(than) is not None and semver(tag) > semver(than)


def newest(tags):
    return max((t for t in tags if semver(t)), key=semver, default=None)


def git(folder, *args, timeout=120):
    """在课程包目录跑一条 git 命令，返回输出。不弹登录框（公开仓库用不着），出错抛 SyncError。"""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    try:
        out = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SyncError(f"git {args[0]} 没做成（{type(e).__name__}）") from e
    if out.returncode:
        last = (out.stderr or out.stdout).strip().splitlines()
        raise SyncError(f"git {args[0]} 没做成：{last[-1] if last else out.returncode}")
    return out.stdout.strip()


def remote_tags(folder):
    lines = git(folder, "ls-remote", "--tags", "origin", timeout=60).splitlines()
    return [ln.split("refs/tags/", 1)[1] for ln in lines if "refs/tags/" in ln and not ln.endswith("^{}")]


def activities(store, course):
    """{课节: 这一课节各页的即学即测编号}，从页面里找 ACT-Sxx-yyy。"""
    acts = {}
    for page in course.pages.values():
        text = (store.course_dir / page["file"]).read_text(encoding="utf8")
        acts.setdefault(page["id"].split("-")[1], set()).update(ACTIVITY.findall(text))
    return acts


def busy(learner, store, course):
    """学到一半的课节：[{session_id, done, total}]。"""
    acts, out = activities(store, course), []
    for row in learner.lessons(course.id):
        todo = acts.get(row["session_id"], set())
        done = sum(row["activity_status"].get(a) == "done" for a in todo)
        if done < len(todo):
            out.append({"session_id": row["session_id"], "done": done, "total": len(todo)})
    return out


class Sync:
    def __init__(self, store, events, data_dir, account=None):
        self.store, self.events, self.account = store, events, account
        self.root, self._lock, self.now = pathlib.Path(data_dir) / "_sync", threading.Lock(), utc_now

    def why_not(self):
        """不能换版本的原因；能换返回 None。"""
        here = self.store.course_dir.resolve()
        if here == co.ROOT.resolve():
            return "课程包就是工作台所在的仓库（开发时的默认），不自动换版本"
        try:
            top = git(here, "rev-parse", "--show-toplevel", timeout=30)
        except SyncError:
            return "课程包不是 git clone，换版本要重新下载课程包"
        return None if pathlib.Path(top).resolve() == here else "课程包不在 git 仓库的根目录"

    def _path(self, course):
        return self.root / f"{course.id}.json"

    def _load(self, course):
        try:
            return json.loads(self._path(course).read_text(encoding="utf8"))
        except (OSError, ValueError):            # 没有或手改坏了：当作还没查过
            return {}

    def _busy(self, course):
        try:
            return busy(self.events.open(), self.store, course)
        except LocalError:                       # 画像一时打不开：当作有学到一半的，不自动换
            return None

    def state(self):
        course, why = self.store.course(), self.why_not()
        rec = self._load(course)
        checked = rec.get("checked_at")
        stale = not checked or profile.parse_ts(self.now()) - profile.parse_ts(checked) > STALE
        ready = rec.get("downloaded") if newer(rec.get("downloaded"), course.version) else None
        return {"course_id": course.id, "current": course.version, "latest": rec.get("latest"),
                "newer": newer(rec.get("latest"), course.version), "downloaded": ready, "changelog": rec.get("changelog", ""),
                "source": rec.get("source"), "checked_at": checked, "stale": why is None and stale, "busy": self._busy(course),
                "switched": rec.get("switched"), "enabled": why is None, "why_not": why}

    def _ask(self, course):
        """最新版本：(tag, 改了什么, 来源)。登录了先问课程服务，问不到再问 git 远端。"""
        if self.account is not None:
            try:
                out = self.account.hub.course_version(self.account.token(), course.id)
                if isinstance(out, dict) and semver(out.get("latest_tag")):
                    return out["latest_tag"], out.get("changelog") or "", "hub"
            except (LocalError, hb.HubError) as e:          # 没登录、没改密、连不上：改问 git
                log.info("课程服务没问到版本（%s），改问 git", e)
        return newest(remote_tags(self.store.course_dir)), "", "git"

    def check(self):
        """查最新版本，比本机新就下载（不换）。返回 (HTTP 状态码, 状态)；网络或 git 出错时状态里带 problem。"""
        with self._lock:
            why = self.why_not()
            if why:
                return 409, {**self.state(), "problem": why}
            course = self.store.course()
            rec = self._load(course)
            try:
                latest, changelog, source = self._ask(course)
                if newer(latest, course.version) and latest != rec.get("downloaded"):
                    git(self.store.course_dir, "fetch", "origin", f"refs/tags/{latest}:refs/tags/{latest}")
                    rec["downloaded"] = latest
            except SyncError as e:
                return 200, {**self.state(), "problem": str(e)}
            rec.update(latest=latest, changelog=changelog, source=source, checked_at=self.now())
            rv.save_json(self._path(course), rec)
            return 200, self.state()

    def switch(self, confirm=False):
        """换到下载好的新版本。有学到一半的课节要 confirm；换完按迁移清单再绑定。返回 (HTTP 状态码, 响应体)。"""
        with self._lock:
            why = self.why_not()
            if why:
                return 409, {"detail": why}
            course = self.store.course()
            rec = self._load(course)
            target = rec.get("downloaded")
            if not newer(target, course.version):
                return 409, {"detail": "没有下载好的新版本"}
            left = self._busy(course)
            if left != [] and not confirm:
                return 409, {"detail": "有课节还没学完，学完再换，或确认现在就换", "busy": left}
            try:
                if git(self.store.course_dir, "status", "--porcelain", "--untracked-files=no"):
                    return 409, {"detail": "课程包里有被改过的文件，不能换版本；请重新下载课程包"}
                git(self.store.course_dir, "-c", "advice.detachedHead=false", "checkout", "--detach", f"refs/tags/{target}")
            except SyncError as e:
                return 503, {"detail": str(e)}
            new = self.store.course()
            if left:                                  # 学生确认了：这几节课改固定在新版本
                self.events.open().repin(course.id, [b["session_id"] for b in left], new.version)
            out = {"from": course.version, "to": new.version, "tag": target, "at": self.now()}
            if rb.plain(target) != rb.plain(new.version):
                out["warning"] = f"课程包里写的版本是 {new.version}，和 tag {target} 不一致"
            rec.pop("downloaded")
            rv.save_json(self._path(course), {**rec, "switched": out})
            return 200, {**out, "rebind": self._rebind()}

    def _rebind(self):
        """换完版本按迁移清单处理补充和画像，只回各结论的份数。出错不影响换版本，下次开工作台再做。"""
        try:
            done = rb.run(self.store, self.events.open)
        except Exception as e:
            log.warning("再绑定没做成（%s），下次开工作台再试", e)
            return {"failed": type(e).__name__}
        if not done:
            return None
        results = [o["result"] for o in done["overlays"]]
        return {r: results.count(r) for r in ("keep", "review", "disable")} | {"kps_changed": len(done["kps_changed"])}

    def at_start(self):
        """开工作台时：下载好的新版本，没有学到一半的课节就换上，不连网。出错不挡住开工作台。"""
        try:
            if self.why_not():
                return None
            course = self.store.course()
            if newer(self._load(course).get("downloaded"), course.version) and self._busy(course) == []:
                return self.switch()[1]
        except Exception as e:
            log.warning("换版本没做成（%s），下次启动再试", e)
            return {"detail": type(e).__name__}
        return None


def clone(url, folder):
    """第一次：把课程仓库 clone 到 folder，切到最新的版本 tag。返回 tag。"""
    folder = pathlib.Path(folder).resolve()
    folder.parent.mkdir(parents=True, exist_ok=True)
    git(folder.parent, "clone", "--quiet", url, str(folder), timeout=600)
    tag = newest(git(folder, "tag", "--list").splitlines())
    if tag is None:
        raise SyncError("课程仓库还没有发布过版本（没有 tag）")
    git(folder, "-c", "advice.detachedHead=false", "checkout", "--detach", f"refs/tags/{tag}")
    return tag


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "clone":
        sys.exit(__doc__.strip().splitlines()[-1].strip())
    try:
        print(f"已下载课程，当前版本 {clone(sys.argv[2], sys.argv[3])}；开工作台时用 --course {sys.argv[3]}")
    except SyncError as e:
        sys.exit(str(e))
