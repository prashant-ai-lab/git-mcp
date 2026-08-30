# git-mcp

An MCP server that lets an AI agent inspect and interact with a local Git repository.

## Features

- **Git tools**: status, log, branches, create commits (via GitPython)
- **File tools**: list, read, write, inspect files in the workspace

## Install

```bash
uv sync
```

## Run

```bash
uv run project-mcp
```

Or with stdio transport for an MCP client:

```bash
uv run project-mcp
```

## Tools

### Git
- `get_status` — current branch and working-tree changes
- `get_log` — recent commit history
- `get_branches` — local and remote branches
- `create_commit` — stage and commit changes

### Files
- `list_dir` — list directory entries
- `read_file` — read file content (optional truncation)
- `write_file` — write content to a file
- `file_info` — size, type, and modification metadata

## Example client

See `examples/langgraph_client.py` for a LangGraph agent that calls this MCP server over stdio:

```bash
uv run --with "langchain-mcp-adapters langgraph langchain-openai" python examples/langgraph_client.py
```

## Development

```bash
uv run pytest
```

Layout:

```
src/project_mcp/       package source (server, git_tools, file_tools)
tests/                 pytest tests
examples/              sample MCP client
```
