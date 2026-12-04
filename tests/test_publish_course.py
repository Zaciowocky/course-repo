"""课程发布链测试：使用本地 bare 远程，真实走 worktree/commit/push，不访问 GitHub。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import publish_course  # noqa: E402


def git(cwd: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(cwd), *args], text=True, encoding="utf-8", errors="replace").strip()


def bare_git(remote: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "--git-dir", str(remote), *args],
        text=True, encoding="utf-8", errors="replace").strip()


@pytest.fixture()
def local_remote(tmp_path: Path) -> tuple[Path, Path]:
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Teacher Test")
    git(repo, "config", "user.email", "teacher@example.com")
    (repo / "course").mkdir()
    (repo / "course" / "outline.txt").write_text("旧大纲\n", encoding="utf-8")
    (repo / "materials" / "S01").mkdir(parents=True)
    (repo / "materials" / "S01" / "page.html").write_text("旧页面\n", encoding="utf-8")
    (repo / "unrelated.txt").write_text("远程原文件\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "base")
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "origin", "main")
    return repo, remote


def publish_branch(output: str) -> str:
    return next(line.split("=", 1)[1] for line in output.splitlines()
                if line.startswith("PUBLISH_BRANCH="))


def test_publish_pushes_only_selected_course(local_remote, monkeypatch, capsys):
    repo, remote = local_remote
    monkeypatch.setattr(publish_course, "validate_release", lambda worktree, root_rel: None)
    (repo / "materials" / "S01" / "page.html").write_text("教师审核后的页面\n", encoding="utf-8")
    history = repo / "materials" / "_history"
    history.mkdir()
    (history / "backup.html").write_text("本地备份\n", encoding="utf-8")
    (repo / "unrelated.txt").write_text("不应被夹带\n", encoding="utf-8")

    assert publish_course.publish(repo, repo=repo, yes=True) == 0
    branch = publish_branch(capsys.readouterr().out)
    assert bare_git(remote, "show", f"{branch}:materials/S01/page.html") == "教师审核后的页面"
    files = bare_git(remote, "ls-tree", "-r", "--name-only", branch)
    assert "unrelated.txt" in files  # base 原有版本仍在
    assert "_history" not in files
    assert bare_git(remote, "show", f"{branch}:unrelated.txt") == "远程原文件"
    assert git(repo, "branch", "--show-current") == "main"
    assert str(repo / ".worktrees") not in git(repo, "worktree", "list")


def test_validation_failure_never_pushes(local_remote, monkeypatch):
    repo, remote = local_remote

    def reject(worktree, root_rel):
        raise publish_course.PublishError("模拟课程校验失败")

    monkeypatch.setattr(publish_course, "validate_release", reject)
    (repo / "course" / "outline.txt").write_text("未通过的内容\n", encoding="utf-8")
    with pytest.raises(publish_course.PublishError, match="模拟课程校验失败"):
        publish_course.publish(repo, repo=repo, yes=True)
    refs = bare_git(remote, "for-each-ref", "--format=%(refname)", "refs/heads/publish")
    assert refs == ""
    assert bare_git(remote, "show", "main:course/outline.txt") == "旧大纲"


def test_unchanged_course_does_not_create_release_branch(local_remote, monkeypatch, capsys):
    repo, remote = local_remote
    monkeypatch.setattr(publish_course, "validate_release", lambda worktree, root_rel: None)
    assert publish_course.publish(repo, repo=repo, yes=True) == 0
    assert "无需创建新提交" in capsys.readouterr().out
    assert bare_git(remote, "for-each-ref", "--format=%(refname)", "refs/heads/publish") == ""


def test_independent_course_does_not_publish_main_course(local_remote, monkeypatch, capsys):
    repo, remote = local_remote
    demo = repo / "courses" / "demo"
    (demo / "course").mkdir(parents=True)
    (demo / "materials").mkdir()
    (demo / "course" / "outline.txt").write_text("独立课程 v1\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "add demo")
    git(repo, "push", "origin", "main")
    monkeypatch.setattr(publish_course, "validate_release", lambda worktree, root_rel: None)
    (demo / "course" / "outline.txt").write_text("独立课程 v2\n", encoding="utf-8")
    (repo / "course" / "outline.txt").write_text("主课程不应发布\n", encoding="utf-8")

    assert publish_course.publish(demo, repo=repo, yes=True) == 0
    branch = publish_branch(capsys.readouterr().out)
    assert bare_git(remote, "show", f"{branch}:courses/demo/course/outline.txt") == "独立课程 v2"
    assert bare_git(remote, "show", f"{branch}:course/outline.txt") == "旧大纲"


def test_github_pr_url_supports_ssh_443():
    url = publish_course.pull_request_url(
        "ssh://git@ssh.github.com:443/Zaciowocky/course-repo", "main", "publish/demo-1")
    assert url == "https://github.com/Zaciowocky/course-repo/compare/main...publish/demo-1?expand=1"
    assert publish_course.pull_request_url("C:/tmp/remote.git", "main", "publish/x") is None
