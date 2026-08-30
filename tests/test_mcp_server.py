import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.fixture()
def repo(tmp_path):
    from git import Repo

    r = Repo.init(tmp_path)
    (tmp_path / "file.txt").write_text("hello")
    r.index.add(["file.txt"])
    r.index.commit("initial")
    return tmp_path


async def _connect(project_path):
    # Spawn the server with the venv python (this test runs inside .venv), so
    # the installed `project_mcp` package is importable. cwd = the temp repo,
    # which is where the server's git/file tools operate.
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "project_mcp.server"],
        cwd=str(project_path),
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


@pytest.mark.asyncio
async def test_server_list_tools(repo):
    async for session in _connect(repo):
        tools = await session.list_tools()
        names = {t.name for t in tools.tools}
        assert {
            "get_status",
            "get_log",
            "get_branches",
            "create_commit",
            "list_dir",
            "read_file",
            "write_file",
            "file_info",
        } <= names


@pytest.mark.asyncio
async def test_server_call_get_status(repo):
    async for session in _connect(repo):
        result = await session.call_tool("get_status", {})
        text = result.content[0].text
        assert '"branch": "main"' in text
        assert '"change_type": "untracked"' not in text  # clean tree at commit
