"""MCP server wiring for project-mcp."""

from mcp.server.fastmcp import FastMCP

from project_mcp import file_tools, git_tools

mcp = FastMCP("project-mcp")

# --- Git tools ---
mcp.tool()(git_tools.get_status)
mcp.tool()(git_tools.get_log)
mcp.tool()(git_tools.get_branches)
mcp.tool()(git_tools.git_diff)
mcp.tool()(git_tools.git_add)
mcp.tool()(git_tools.git_commit)
mcp.tool()(git_tools.git_push)
mcp.tool()(git_tools.create_commit)

# --- File tools ---
mcp.tool()(file_tools.list_dir)
mcp.tool()(file_tools.read_file)
mcp.tool()(file_tools.write_file)
mcp.tool()(file_tools.file_info)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
