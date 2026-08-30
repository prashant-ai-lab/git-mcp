# git-mcp

An MCP server that lets an AI agent inspect and interact with a local Git repository.

## Features

- **Git tools**: status, log, branches, create commits (via GitPython)
- **File tools**: list, read, write, inspect files in the workspace

## Install

```bash
uv sync
```

This installs both the server and its LangGraph client dependencies.

## Run the server

```bash
uv run project-mcp
```

Or as a stdio MCP server (what MCP clients spawn):

```bash
uv run python -m project_mcp.server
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

## Example: LangGraph client with a small open-source model

`examples/langgraph_client.py` is a LangGraph agent that spawns this MCP server over stdio and lets a model call its tools.

It defaults to **OpenRouter** (no OpenAI key needed) and also works with any OpenAI-compatible `/v1/chat/completions` endpoint (Hugging Face Inference Endpoints, llama.cpp, vLLM, LiteLLM).

### Configure

Copy the template and set your key:

```bash
cp .env.example .env
# edit .env -> set API_TOKEN (required)
```

`.env` is loaded from the project root (it is gitignored). Settings (see `.env.example`):

- `API_TOKEN` — your OpenRouter API key (`https://openrouter.ai/keys`), or the bearer token for another endpoint.
- `MODEL_URL` — OpenAI-compatible base URL. Defaults to `https://openrouter.ai/api/v1`; override for HF endpoints, llama.cpp (`http://localhost:8080/v1`), vLLM (`http://localhost:8000/v1`), LiteLLM, etc.
- `MODEL_NAME` — model id, e.g. `openai/gpt-4o-mini`.

Then run:

```bash
uv run python examples/langgraph_client.py
```

or override per-run:

```bash
API_TOKEN=sk-or-... MODEL_NAME=openai/gpt-4o-mini uv run python examples/langgraph_client.py
```

The client uses `langchain-mcp-adapters` to connect, so it stays on MCP SDK v1 (`mcp<2`).

## Development

```bash
uv run pytest
```

Layout:

```
src/project_mcp/       package source (server, git_tools, file_tools)
tests/                 pytest tests
examples/              sample LangGraph client
.env.example           model endpoint config template
```
