# Architecture

## Overview

git-mcp exposes a local Git repository as an [MCP](https://modelcontextprotocol.io) server. Three generations of clients consume the same server:

| Version | What it adds |
|---------|--------------|
| v1 | Raw MCP tool surface, driven by MCP Inspector |
| v2 | LangGraph ReAct agent — an LLM decides which tools to call |
| v3 | Guard layer — LLM intent classifier + permission/safety gate between model and tools |

The server and the gate (v3) are deliberately separate: the server answers MCP tool calls, the gate decides whether a given call is allowed to reach the server.

## Components

```mermaid
flowchart TD
    subgraph CLIENT["v3 client · examples/langgraph_client_v3.py"]
        direction TB
        A["LLM agent<br/>(LangGraph ReAct loop)"]
        B["IntentClassifier<br/>name + args → IntentKind"]
        C["PermissionGate<br/>policy check"]
        D["execute MCP tool call<br/>(stdio)"]
        E["PERMISSION DENIED<br/><reason> ToolMessage"]
        A -->|"tool call"| B
        B -->|"intent"| C
        C -->|"allowed"| D
        C -->|"denied"| E
        E -->|"denial fed back"| A
    end
    subgraph SERVER["project_mcp.server · FastMCP (stdio)"]
        F["git_tools<br/>status · log · branches · diff · add · commit · push"]
        G["file_tools<br/>list · read · write · info"]
    end
    D --> F
    D --> G
    F -->|"tool result"| A
    G -->|"tool result"| A
```

(Same flow in ASCII):

```
┌─────────────────────────────────────────────────────────────┐
│  v3 client (examples/langgraph_client_v3.py)                 │
│                                                              │
│   LLM agent (LangGraph)                                      │
│        │                                                     │
│        │ tool call (name + args)                            │
│        ▼                                                     │
│   IntentClassifier ──► IntentKind (read/modify_file/          │
│        │                    git_add/commit/push/unknown)     │
│        ▼                                                     │
│   PermissionGate ──► allow | deny + reason                   │
│        │                                                     │
│   allowed? yes ──────────────┐  no ──► "PERMISSION DENIED"   │
│        ▼                     │         ToolMessage back to LLM│
│   MCP tool call (stdio)      │                                │
└──────────────┬───────────────┘                                │
               ▼                                               │
┌─────────────────────────────────────────────┐                 │
│  project_mcp.server (FastMCP, stdio)         │                 │
│   git_tools: status/log/branches/diff/add/   │                 │
│              commit/push/create_commit       │                 │
│   file_tools: list/read/write/info           │                 │
└─────────────────────────────────────────────┘                 │
                                                               │
   approved / denied tool results feed back to the LLM for the │
   next reasoning loop                                         │
└───────────────────────────────────────────────────────────────┘
```

## Module map

| Module | Responsibility |
|--------|----------------|
| `src/project_mcp/server.py` | FastMCP wiring; registers git + file tools |
| `src/project_mcp/git_tools.py` | GitPython wrappers: status, log, branches, diff, add, commit, push |
| `src/project_mcp/file_tools.py` | Filesystem tools, rooted at the process working directory |
| `src/project_mcp/safety.py` | `IntentClassifier`, `PermissionGate`, `Decision`, policy tables |
| `src/project_mcp/observability.py` | Optional Opik wiring: `main-llm` trace tag, `security` guardrail spans |
| `examples/langgraph_client_v2.py` | Plain unguarded LangGraph agent (read-only baseline) |
| `examples/langgraph_client_v3.py` | Guarded agent: classifier + gate in the loop |
| `tests/` | Unit tests (safety, git, file tools) + stdio MCP integration |

## Tool intent classification

`safety.IntentClassifier.classify(tool_name, arguments)` returns an `IntentKind`:

```mermaid
flowchart TD
    P["tool call<br/>(name, arguments)"] --> L{"LLM configured?"}
    L -->|"yes"| M["LLM classify with<br/>constrained vocabulary"]
    M --> V{"answer ∈<br/>{read, modify_file, git_add, commit, push}?"}
    V -->|"yes"| K["IntentKind"]
    V -->|"no / error"| R
    L -->|"no"| R["TOOL_INTENT rule table<br/>(tool name → kind)"]
    R --> K
    K --> C["cached by (tool, args)"]
```

(Same flow in ASCII):

```
LLM (configured model) ──valid answer──► IntentKind
        │
        │ no model / unparseable / error        ┌──────────────┐
        ▼                                        │ TOOL_INTENT  │
   rule map (name → kind) ─────────────────────►│ rule table    │
                                                 └──────────────┘
```

- The LLM is prompted with the exact tool call and asked to return one intent word.
- A deterministic `TOOL_INTENT` table maps known tool names to kinds; it is the
  fallback whenever the model is unavailable or disagrees with the vocabulary.
- Results are cached per `(tool, canonicalized args)` pair, so an agent that
  retries the same call does not pay a second classification pass.

## Permission policy

`safety.DEFAULT_POLICY` maps intent → permission level:

```mermaid
flowchart TB
    I["Intent"] --> G["Permission/Safety Gate"]
    G -->|"read"| R["automatic ✔"]
    G -->|"modify file"| A["approval · y/N or --yes"]
    G -->|"git add"| A2["approval · y/N or --yes"]
    G -->|"commit"| A3["approval · y/N or --yes"]
    G -->|"push"| B["BLOCKED · only --allow-push"]
    G -->|"unknown"| U["approval · fail closed"]
```

| Intent | Permission | Default behavior |
|--------|-----------|------------------|
| `read` | `ALLOW` | runs automatically |
| `modify_file` | `APPROVAL` | interactive `y/N`, or `--yes` |
| `git_add` | `APPROVAL` | interactive `y/N`, or `--yes` |
| `commit` | `APPROVAL` | interactive `y/N`, or `--yes` |
| `push` | `BLOCK` | denied; only `--allow-push` lifts it |
| `unknown` | `APPROVAL` | treated like a write (deny by default) |

`PermissionGate.check()` is a pure decision function: same input → same verdict
(for a given configuration), which keeps it unit-testable. Prompting, when
required, is injected via `prompt=` so tests never block on stdin.

## Process model

- The server runs as a **stdio** child process spawned by the client
  (`sys.executable -m project_mcp.server`).
- `PYTHONPATH` is set to `src/` so the package resolves regardless of the client's
  current directory.
- Tool paths are resolved **relative to the client process cwd** — the server
  inherits `cwd` from the spawning client. This is an intentional, documented
  contract: "the repo you point the client at is the repo you gate."

## Concurrency

LangGraph executes the guard node's tool calls sequentially per step. Each tool
call is classified and gated before execution; a denied call never reaches the
server.

## Observability

When `OPIK_API_KEY` / `OPIK_URL` is set, the v3 client reports to **Opik**:

| What | How | Tags |
|------|-----|------|
| Full agent run | `OpikTracer` attached to `ainvoke` callbacks | `main-llm` |
| Each gate decision | `start_as_current_span(type="guardrail")` around `PermissionGate.check` | `security` |

Gate spans carry `{tool, args}` as input and `{intent, permission, allowed,
reason}` as output, so block/deny events are searchable in one tag. All wrappers
are no-ops when tracing is disabled (`tests/test_observability.py`).

## Testing

- `tests/test_safety.py` — classifier (LLM + rules + fallbacks + cache) and gate
  policy (auto / approval / block / explicit overrides).
- `tests/test_git_tools.py` — git operations against `tmp_path` repos.
- `tests/test_file_tools.py` — filesystem operations.
- `tests/test_mcp_server.py` — spawns the real stdio server and asserts tool
  surface + a `get_status` round-trip.