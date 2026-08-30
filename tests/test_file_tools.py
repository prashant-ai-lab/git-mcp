import os

import pytest

from project_mcp import file_tools


def test_list_dir(tmp_path):
    (tmp_path / "a.txt").write_text("")
    (tmp_path / "sub").mkdir()
    os.chdir(tmp_path)
    result = file_tools.list_dir(".")
    names = {e["name"] for e in result["entries"]}
    assert "a.txt" in names
    assert "sub" in names


def test_read_file(tmp_path):
    (tmp_path / "f.txt").write_text("hello world")
    os.chdir(tmp_path)
    result = file_tools.read_file("f.txt")
    assert result["content"] == "hello world"


def test_read_file_truncate(tmp_path):
    (tmp_path / "f.txt").write_text("hello world")
    os.chdir(tmp_path)
    result = file_tools.read_file("f.txt", max_chars=5)
    assert result["content"].startswith("hello")


def test_write_file(tmp_path):
    os.chdir(tmp_path)
    result = file_tools.write_file("dir/f.txt", "content")
    assert (tmp_path / "dir" / "f.txt").read_text() == "content"
    assert result["written"]


def test_file_info(tmp_path):
    (tmp_path / "f.txt").write_text("hi")
    os.chdir(tmp_path)
    info = file_tools.file_info("f.txt")
    assert info["size"] == 2
    assert info["is_dir"] is False


def test_read_missing_file(tmp_path):
    os.chdir(tmp_path)
    with pytest.raises(ValueError):
        file_tools.read_file("nope.txt")
