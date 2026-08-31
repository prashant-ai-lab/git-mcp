import os
from pathlib import Path

import pytest
from git import Repo

from project_mcp import git_tools


@pytest.fixture()
def repo(tmp_path: Path) -> Repo:
    r = Repo.init(tmp_path)
    (tmp_path / "file.txt").write_text("hello")
    r.index.add(["file.txt"])
    r.index.commit("initial")
    return r


def test_get_status(repo: Repo, tmp_path: Path):
    (tmp_path / "new.txt").write_text("x")
    status = git_tools.get_status(str(tmp_path))
    assert status["branch"] == "main"
    assert any(c["path"] == "new.txt" and c["change_type"] == "untracked" for c in status["changes"])


def test_get_log(repo: Repo, tmp_path: Path):
    log = git_tools.get_log(str(tmp_path), count=5)
    assert len(log) == 1
    assert log[0]["message"] == "initial"


def test_get_branches(repo: Repo, tmp_path: Path):
    branches = git_tools.get_branches(str(tmp_path))
    assert branches["current"] == "main"
    assert "main" in branches["local"]


def test_git_diff_unstaged(repo: Repo, tmp_path: Path):
    (tmp_path / "file.txt").write_text("hello world")
    result = git_tools.git_diff(str(tmp_path))
    assert "hello world" in result["diff"]
    assert result["staged"] is False


def test_git_diff_staged(repo: Repo, tmp_path: Path):
    (tmp_path / "file.txt").write_text("hello world")
    result = git_tools.git_diff(str(tmp_path), staged=True)
    assert result["diff"] == ""  # nothing staged yet
    repo.index.add(["file.txt"])
    result = git_tools.git_diff(str(tmp_path), staged=True)
    assert "hello world" in result["diff"]


def test_git_diff_stat(repo: Repo, tmp_path: Path):
    (tmp_path / "file.txt").write_text("hello world")
    result = git_tools.git_diff(str(tmp_path), stat=True)
    assert "file.txt" in result["diff"]


def test_git_diff_between_commits(repo: Repo, tmp_path: Path):
    head = repo.head.commit.hexsha
    (tmp_path / "file.txt").write_text("hello world")
    repo.index.add(["file.txt"])
    repo.index.commit("second")
    result = git_tools.git_diff(str(tmp_path), commit_a=head)
    assert "hello world" in result["diff"]


def test_git_diff_paths_filter(repo: Repo, tmp_path: Path):
    (tmp_path / "b.txt").write_text("bbb")
    repo.index.add(["file.txt", "b.txt"])
    repo.index.commit("second")
    (tmp_path / "file.txt").write_text("hello v2")
    (tmp_path / "b.txt").write_text("bbb v2")
    result = git_tools.git_diff(str(tmp_path), paths=["b.txt"])
    assert "bbb v2" in result["diff"]
    assert "hello v2" not in result["diff"]


def test_create_commit(repo: Repo, tmp_path: Path):
    (tmp_path / "file.txt").write_text("hello world")
    result = git_tools.create_commit(str(tmp_path), message="update")
    assert result["message"] == "update"
    assert repo.head.commit.message.strip() == "update"


def test_git_add_stages_paths(repo: Repo, tmp_path: Path):
    (tmp_path / "b.txt").write_text("b")
    result = git_tools.git_add(str(tmp_path), paths=["b.txt"])
    assert result["added"] == ["b.txt"]
    assert ("b.txt", 0) in repo.index.entries


def test_git_add_all(repo: Repo, tmp_path: Path):
    (tmp_path / "c.txt").write_text("c")
    git_tools.git_add(str(tmp_path), add_all=True)
    assert ("c.txt", 0) in repo.index.entries


def test_git_commit(repo: Repo, tmp_path: Path):
    (tmp_path / "d.txt").write_text("d")
    repo.index.add(["d.txt"])
    result = git_tools.git_commit(str(tmp_path), message="staged only")
    assert repo.head.commit.message.strip() == "staged only"
    assert result["short_hash"]


def test_resolve_repo_non_repo(tmp_path: Path):
    os.chdir(tmp_path)
    with pytest.raises(ValueError):
        git_tools.resolve_repo()
