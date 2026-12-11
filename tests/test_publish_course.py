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


def test_prepare_reports_changes_without_pushing(local_remote, monkeypatch):
    repo, remote = local_remote
    monkeypatch.setattr(publish_course, "validate_release", lambda worktree, root_rel: None)
    (repo / "materials" / "S01" / "page.html").write_text("教师审核后的页面\n", encoding="utf-8")

    result = publish_course.prepare(repo, repo=repo)
    assert result["changed_count"] == 1
    assert result["changed"][0].startswith("M\tmaterials/S01/page.html")
    assert "materials/S01/page.html" in result["diff_stat"]
    refs = bare_git(remote, "for-each-ref", "--format=%(refname)", "refs/heads/publish")
    assert refs == ""
    assert git(repo, "branch", "--show-current") == "main"


def test_prepare_failure_does_not_push(local_remote, monkeypatch):
    repo, remote = local_remote

    def reject(worktree, root_rel):
        raise publish_course.PublishError("准备阶段校验失败")

    monkeypatch.setattr(publish_course, "validate_release", reject)
    with pytest.raises(publish_course.PublishError, match="准备阶段校验失败"):
        publish_course.prepare(repo, repo=repo)
    assert bare_git(remote, "for-each-ref", "--format=%(refname)", "refs/heads/publish") == ""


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


def _course_version(repo: Path, version: str) -> None:
    (repo / "course" / "syllabus.yaml").write_text(
        f"course:\n  id: RAG\n  title: 演示\n  version: {version}\n", encoding="utf-8")


def test_publish_registers_hub_version_after_push(local_remote, monkeypatch, capsys):
    repo, remote = local_remote
    monkeypatch.setattr(publish_course, "validate_release", lambda worktree, root_rel: None)
    _course_version(repo, "0.2.1")
    (repo / "course" / "outline.txt").write_text("审核后的新大纲\n", encoding="utf-8")
    calls = {}

    class FakeHub:
        def __init__(self, url):
            calls["url"] = url

        def publish_version(self, **kwargs):
            calls["kwargs"] = kwargs
            return {"latest_tag": kwargs["tag"]}

    monkeypatch.setattr(publish_course, "Hub", FakeHub)
    assert publish_course.publish(repo, repo=repo, yes=True, hub_url="http://hub:8000",
                                  publish_version=True) == 0
    out = capsys.readouterr().out
    assert "HUB_VERSION=v0.2.1" in out
    assert calls["url"] == "http://hub:8000"
    assert calls["kwargs"]["tag"] == "v0.2.1"
    assert calls["kwargs"]["course_id"] == "RAG"
    assert calls["kwargs"]["announce"] is True
    assert bare_git(remote, "for-each-ref", "--format=%(refname)", "refs/heads/publish").startswith(
        "refs/heads/publish/")


def test_explicit_tag_and_no_announce_reach_hub(local_remote, monkeypatch):
    repo, _ = local_remote
    monkeypatch.setattr(publish_course, "validate_release", lambda worktree, root_rel: None)
    (repo / "course" / "outline.txt").write_text("改过了\n", encoding="utf-8")
    calls = {}

    class FakeHub:
        def __init__(self, url):
            pass

        def publish_version(self, **kwargs):
            calls.update(kwargs)
            return {"latest_tag": kwargs["tag"]}

    monkeypatch.setattr(publish_course, "Hub", FakeHub)
    assert publish_course.publish(repo, repo=repo, yes=True, hub_url="http://hub:8000",
                                  publish_version=True, tag="v9.9.9",
                                  migration_required=True, announce=False) == 0
    assert calls["tag"] == "v9.9.9"
    assert calls["migration_required"] is True
    assert calls["announce"] is False


def test_hub_failure_does_not_roll_back_publish(local_remote, monkeypatch, capsys):
    repo, remote = local_remote
    monkeypatch.setattr(publish_course, "validate_release", lambda worktree, root_rel: None)
    (repo / "course" / "outline.txt").write_text("已推上去的内容\n", encoding="utf-8")

    class DownHub:
        def __init__(self, url):
            pass

        def publish_version(self, **kwargs):
            raise publish_course.HubError(0, "中枢不可达：connection refused")

    monkeypatch.setattr(publish_course, "Hub", DownHub)
    assert publish_course.publish(repo, repo=repo, yes=True, hub_url="http://hub:8000",
                                  publish_version=True) == 0
    captured = capsys.readouterr()
    assert "中枢版本登记失败" in captured.err
    assert bare_git(remote, "for-each-ref", "--format=%(refname)", "refs/heads/publish")


def test_publish_version_without_hub_is_skipped(local_remote, monkeypatch, capsys):
    repo, _ = local_remote
    monkeypatch.setattr(publish_course, "validate_release", lambda worktree, root_rel: None)
    (repo / "course" / "outline.txt").write_text("仍然发布\n", encoding="utf-8")
    assert publish_course.publish(repo, repo=repo, yes=True, publish_version=True) == 0
    assert "没有 --hub" in capsys.readouterr().err
