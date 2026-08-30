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

It works with **any OpenAI-compatible `/v1/chat/completions` endpoint** — no OpenAI API key required. Great for small open-source models served locally or via Hugging Face Inference Endpoints (endpoint provider: OpenAI).

Set these env vars, then run:

```bash
MODEL_URL=https://<your-endpoint>/v1 \
MODEL_NAME=my-model              \ # optional
API_TOKEN=hf_xxx                 \ # optional; HF_TOKEN for HF endpoints
uv run python examples/langgraph_client.py
```

Examples that work with `MODEL_URL`:
- **Hugging Face Inference Endpoint** — create an endpoint with provider *OpenAI*; use its `.../v1` URL and your `HF_TOKEN`.
- **llama.cpp server** — run with `-–api` for OpenAI-compat, use `http://localhost:8080/v1`.
- **vLLM** — `http://localhost:8000/v1`.
- **LiteLLM proxy** — point at your local proxy URL.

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
```
