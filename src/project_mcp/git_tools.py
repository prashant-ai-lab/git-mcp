"""Git inspection and interaction tools using GitPython."""

from pathlib import Path
from typing import Any

from git import Repo


def resolve_repo(path: str | None = None) -> Repo:
    """Resolve a git repository. Defaults to the current working directory."""
    base = Path(path).resolve() if path else Path.cwd()
    if not (base / ".git").exists():
        raise ValueError(f"{base} is not a git repository")
    return Repo(base)


def get_status(repo_path: str | None = None) -> dict[str, Any]:
    repo = resolve_repo(repo_path)
    status = {"branch": repo.active_branch.name, "changes": []}
    for item in repo.index.diff(None):
        status["changes"].append(
            {
                "path": item.a_path,
                "change_type": item.change_type,
            }
        )
    for item in repo.untracked_files:
        status["changes"].append({"path": item, "change_type": "untracked"})
    return status


def get_log(repo_path: str | None = None, count: int = 10) -> list[dict[str, Any]]:
    repo = resolve_repo(repo_path)
    commits = []
    for commit in repo.iter_commits(max_count=count):
        commits.append(
            {
                "hash": commit.hexsha,
                "short_hash": commit.hexsha[:8],
                "message": commit.message.strip(),
                "author": str(commit.author),
                "date": commit.committed_datetime.isoformat(),
            }
        )
    return commits


def get_branches(repo_path: str | None = None) -> dict[str, Any]:
    repo = resolve_repo(repo_path)
    return {
        "current": repo.active_branch.name,
        "local": [b.name for b in repo.branches],
        "remote": [b.name for b in repo.remotes],
    }


def git_diff(
    repo_path: str | None = None,
    commit_a: str | None = None,
    commit_b: str | None = None,
    staged: bool = False,
    stat: bool = False,
    paths: list[str] | None = None,
) -> dict[str, Any]:
    """Show diffs: working tree vs index, staged (--cached), or between commits.

    With no commits given it is `git diff` (unstaged changes). With
    staged=True it is `git diff --cached`. With one commit it diffs that
    commit against the working tree; with two it diffs between them.
    """
    repo = resolve_repo(repo_path)
    args: list[str] = []
    if stat:
        args.append("--stat")
    if staged:
        args.append("--cached")
    if commit_a and commit_b:
        args += [commit_a, commit_b]
    elif commit_a:
        args.append(commit_a)
    if paths:
        args += ["--", *paths]
    diff = repo.git.diff(*args) or ""
    return {
        "staged": staged,
        "commit_a": commit_a,
        "commit_b": commit_b,
        "paths": paths or [],
        "diff": diff,
    }


def create_commit(
    repo_path: str | None = None,
    message: str = "",
    add_all: bool = True,
    paths: list[str] | None = None,
) -> dict[str, Any]:
    repo = resolve_repo(repo_path)
    if add_all:
        repo.git.add(A=True)
    elif paths:
        repo.index.add(paths)
    if not message:
        raise ValueError("commit message is required")
    commit = repo.index.commit(message)
    return {"hash": commit.hexsha, "short_hash": commit.hexsha[:8], "message": message}


def git_add(
    repo_path: str | None = None,
    paths: list[str] | None = None,
    add_all: bool = False,
) -> dict[str, Any]:
    """Stage changes. Either explicit paths or add_all=True for everything."""
    repo = resolve_repo(repo_path)
    root = Path(repo.working_dir)
    if add_all:
        repo.git.add(A=True)
        return {"added": "all", "repo": str(root)}
    if paths:
        repo.index.add(paths)
        return {"added": paths, "repo": str(root)}
    raise ValueError("provide paths or set add_all=True")


def git_commit(repo_path: str | None = None, message: str = "") -> dict[str, Any]:
    """Create a commit from currently staged changes."""
    repo = resolve_repo(repo_path)
    if not message:
        raise ValueError("commit message is required")
    commit = repo.index.commit(message)
    return {"hash": commit.hexsha, "short_hash": commit.hexsha[:8], "message": message}


def git_push(
    repo_path: str | None = None,
    remote: str = "origin",
    branch: str | None = None,
) -> dict[str, Any]:
    """Push the current branch to a remote."""
    repo = resolve_repo(repo_path)
    if branch is None:
        branch = repo.active_branch.name
    info = repo.remote(remote).push(branch)
    return {
        "remote": remote,
        "branch": branch,
        "pushed": bool(info),
        "summary": str(info[-1]) if info else "no-op",
    }
