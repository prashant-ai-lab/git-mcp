# git-mcp

An MCP server that lets an AI agent inspect and interact with a local Git repository.

## Features

- **Git tools**: status, log, branches, create commits (via GitPython)
- **File tools**: list, read, write, inspect files in the workspace
- **Agent-ready**: exposes everything as MCP tools that an LLM agent (LangGraph) can call

## Install

```bash
uv sync
```

Installs the server plus its LangGraph client dependencies.

## Run the server

```bash
uv run project-mcp
```

Or as a stdio MCP server (what MCP clients spawn):

```bash
uv run python -m project_mcp.server
```

You can attach any MCP client — e.g. **MCP Inspector** (`npx @modelcontextprotocol/inspector`) with command `uv run python -m project_mcp.server`.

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

## Example: LangGraph agent with an LLM (v2)

`examples/langgraph_client.py` is a **LangGraph agent** that spawns the MCP server over stdio, exposes its tools to a model, and answers your questions by calling them.

It talks to **OpenRouter** by default (no OpenAI key needed) and works with any OpenAI-compatible `/v1/chat/completions` endpoint.

### Configure

```bash
cp .env.example .env
# edit .env -> set API_TOKEN (required)
```

`.env` is loaded from the project root (gitignored). Settings:

- `API_TOKEN` — your OpenRouter API key (`https://openrouter.ai/keys`), or a bearer token for another endpoint.
- `MODEL_URL` — OpenAI-compatible base URL. Defaults to `https://openrouter.ai/api/v1`; override for HF endpoints, llama.cpp (`http://localhost:8080/v1`), vLLM (`http://localhost:8000/v1`), LiteLLM, etc.
- `MODEL_NAME` — model id. Default `openrouter/free` (route to a free model). Others: `openai/gpt-4o-mini`, `z-ai/glm-5.2:free`, etc.

### Run

Ask via CLI arg:

```bash
uv run python examples/langgraph_client.py "What is the current git status?"
uv run python examples/langgraph_client.py "Show me the last 3 commits"
```

Or interactively (no arg → prompts you):

```bash
uv run python examples/langgraph_client.py
Ask about the repo:
```

The client uses `langchain-mcp-adapters`, which pins the MCP SDK to v1 (`mcp<2`).

## Development

```bash
uv run pytest
```

Layout:

```
src/project_mcp/       package source (server, git_tools, file_tools)
tests/                 pytest tests (unit + stdio MCP integration)
examples/              LangGraph agent client
.env.example           model endpoint config template
```

---

## Summary: v1 vs v2

This project shows both ways to consume the same MCP server.

**v1 — MCP Inspector**
- A lightweight GUI/debugging client that inspects a server interactively.
- Lets you browse tools, see schemas, and fire individual calls by hand.
- Good for validating a server's surface before wiring an agent.
- Connection: stdio spawn of `project_mcp.server` via inspector config.

**v2 — LangGraph + OpenRouter**
- A programmatic **agent** that connects to the server, grabs its tools, and lets an LLM decide which to call to answer a user question.
- Adds an actual model (OpenRouter `openrouter/free` by default) on top of the MCP tool surface.
- Reusable pattern: MCP server → LangChain tools → LangGraph ReAct agent with any open-source/OpenAI-compatible model.
- Uses `langchain-mcp-adapters`, hence `mcp<2`.

> Note: `langchain-mcp-adapters` currently only supports MCP SDK v1, which is why the project stays on `mcp<2`. If you need the newer MCP SDK v2 (`MCPServer` API), the LangChain adapter has no stable release for it yet.
