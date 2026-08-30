"""Local filesystem tools for the project workspace."""

from pathlib import Path
from typing import Any


def base_path() -> Path:
    return Path.cwd()


def list_dir(path: str = ".") -> dict[str, Any]:
    target = (base_path() / path).resolve()
    entries = []
    for item in sorted(target.iterdir()):
        entries.append({"name": item.name, "is_dir": item.is_dir()})
    return {"path": str(target), "entries": entries}


def read_file(path: str, max_chars: int | None = None) -> dict[str, Any]:
    target = (base_path() / path).resolve()
    if not target.is_file():
        raise ValueError(f"{target} is not a file")
    content = target.read_text(encoding="utf-8", errors="replace")
    if max_chars and len(content) > max_chars:
        content = content[:max_chars] + "\n...[truncated]"
    return {"path": str(target), "content": content}


def write_file(path: str, content: str) -> dict[str, Any]:
    target = (base_path() / path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return {"path": str(target), "written": True}


def file_info(path: str) -> dict[str, Any]:
    target = (base_path() / path).resolve()
    if not target.exists():
        raise ValueError(f"{target} does not exist")
    stat = target.stat()
    return {
        "path": str(target),
        "is_dir": target.is_dir(),
        "size": stat.st_size,
        "modified": target.stat().st_mtime,
    }
