"""MCP server wiring for project-mcp."""

from mcp.server.mcpserver import MCPServer

from project_mcp import file_tools, git_tools

mcp = MCPServer("project-mcp", version="0.1.0")

# --- Git tools ---
mcp.tool()(git_tools.get_status)
mcp.tool()(git_tools.get_log)
mcp.tool()(git_tools.get_branches)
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
