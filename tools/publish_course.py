#!/usr/bin/env python3
"""publish_course：教师审核后，把单门课程发布到独立 Git 分支。

默认只展示发布计划；--yes 才会 fetch / commit / push。
发布在临时 git worktree 中完成：不切换教师当前分支、不暂存无关改动，
只复制所选课程的 course/ 与 materials/（独立课程则只复制 courses/<slug>/）。

用法：
  python tools/publish_course.py --root .                 # 只看计划
  python tools/publish_course.py --root . --yes           # 发布主课程
  python tools/publish_course.py --root courses/demo --yes

push 成功后输出 PR_URL=<GitHub compare URL>。未接 GitHub API 时，由教师端
打开这个预填 PR 页面；不会直接推 main，也不会绕过团队评审。
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlsplit

REPO_ROOT = Path(__file__).resolve().parent.parent


class PublishError(Exception):
    """发布前置条件、校验或 Git 操作失败。"""


def run_cmd(cwd: Path, argv: list[str]) -> str:
    """运行命令并回显输出；失败时不留半套发布状态。"""
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        argv, cwd=cwd, env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    output = (proc.stdout or "") + (proc.stderr or "")
    if output:
        print(output, end="" if output.endswith("\n") else "\n")
    if proc.returncode:
        raise PublishError(f"命令失败（{proc.returncode}）：{' '.join(argv[:2])}")
    return proc.stdout or ""


def git(repo: Path, *args: str) -> str:
    return run_cmd(repo, ["git", "-C", str(repo), *args])


def release_paths(root: Path, repo: Path) -> tuple[list[Path], Path, str]:
    """返回复制/提交路径、课程相对根目录、分支用 slug。"""
    root, repo = root.resolve(), repo.resolve()
    if root == repo:
        return [Path("course"), Path("materials")], Path("."), "main-course"
    try:
        rel = root.relative_to(repo)
    except ValueError as exc:
        raise PublishError("课程根目录必须位于仓库内") from exc
    if len(rel.parts) != 2 or rel.parts[0] != "courses":
        raise PublishError("独立课程必须位于仓库的 courses/<课程目录>/ 下")
    slug = re.sub(r"[^a-z0-9-]+", "-", rel.name.lower()).strip("-")
    if not slug:
        raise PublishError("课程目录名不适合作为发布分支名")
    return [rel], rel, slug


def copy_release(repo: Path, worktree: Path, paths: list[Path]) -> None:
    """镜像所选目录；历史备份和缓存永不进入发布提交。"""
    for rel in paths:
        src, dst = repo / rel, worktree / rel
        if not src.is_dir():
            raise PublishError(f"课程目录不存在：{src}")
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(
            src, dst,
            ignore=shutil.ignore_patterns("_history", "__pycache__", ".pytest_cache", "*.pyc"),
        )


def validate_release(worktree: Path, root_rel: Path) -> None:
    """在隔离副本中重建清单并做课程/页面检查，不碰教师工作区。"""
    course_root = worktree / root_rel
    for script in ("build_manifest.py", "check_course.py", "check_pages.py"):
        argv = [sys.executable, str(worktree / "tools" / script), "--root", str(course_root)]
        run_cmd(worktree, argv)


def pull_request_url(remote_url: str, base: str, branch: str) -> str | None:
    """支持 GitHub SSH/HTTPS remote；非 GitHub（如本地测试远程）返回 None。"""
    value = remote_url.strip()
    host = path = None
    if value.startswith(("ssh://", "https://", "http://")):
        parsed = urlsplit(value)
        host, path = parsed.hostname, parsed.path.strip("/")
    else:
        match = re.match(r"(?:[^@]+@)?([^:]+):(.+)$", value)
        if match:
            host, path = match.group(1), match.group(2).strip("/")
    if host == "ssh.github.com":
        host = "github.com"
    if host != "github.com" or not path:
        return None
    repo_path = path.removesuffix(".git")
    return (f"https://github.com/{repo_path}/compare/{quote(base, safe='')}"
            f"...{quote(branch, safe='/')}?expand=1")


def publish(root: Path, repo: Path = REPO_ROOT, remote: str = "origin",
            base: str = "main", yes: bool = False) -> int:
    paths, root_rel, slug = release_paths(root, repo)
    repo = repo.resolve()
    print(f"发布课程：{root_rel}；范围：{', '.join(p.as_posix() for p in paths)}")
    print("发布规则：临时 worktree → 重建 manifest → 课程/页面校验 → 独立分支 push")
    if not yes:
        print("（未加 --yes，仅展示计划；没有 fetch、commit 或 push）")
        return 0

    git(repo, "fetch", remote, base)
    branch = f"publish/{slug}-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    parent = Path(tempfile.mkdtemp(prefix="course-publish-"))
    worktree = parent / "worktree"
    added = False
    try:
        git(repo, "worktree", "add", "--detach", str(worktree), f"{remote}/{base}")
        added = True
        copy_release(repo, worktree, paths)
        validate_release(worktree, root_rel)
        path_args = [p.as_posix() for p in paths]
        status = git(worktree, "status", "--porcelain", "--", *path_args).strip()
        if not status:
            print("远程 main 已是这个课程版本，无需创建新提交或 PR。")
            return 0
        git(worktree, "checkout", "-b", branch)
        git(worktree, "add", "--", *path_args)
        git(worktree, "-c", "commit.gpgsign=false", "commit", "-m",
            f"course: 教师审核发布 {slug}（#1）")
        git(worktree, "push", remote, f"HEAD:refs/heads/{branch}")
        print(f"PUBLISH_BRANCH={branch}")
        pr_url = pull_request_url(git(repo, "config", "--get", f"remote.{remote}.url"), base, branch)
        if pr_url:
            print(f"PR_URL={pr_url}")
        return 0
    finally:
        if added:
            try:
                git(repo, "worktree", "remove", "--force", str(worktree))
            except PublishError as exc:
                print(f"⚠️ 临时 worktree 清理失败，请稍后手动清理：{exc}", file=sys.stderr)
        shutil.rmtree(parent, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="教师审核后发布单门课程到独立 Git 分支")
    parser.add_argument("--root", type=Path, required=True, help="仓库根目录（主课程）或 courses/<slug>")
    parser.add_argument("--repo", type=Path, default=REPO_ROOT, help=argparse.SUPPRESS)
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--base", default="main")
    parser.add_argument("--yes", action="store_true", help="确认已人工审核，允许 commit 和 push")
    args = parser.parse_args(argv)
    try:
        return publish(args.root, repo=args.repo, remote=args.remote, base=args.base, yes=args.yes)
    except PublishError as exc:
        print(f"❌ 发布已停止：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
