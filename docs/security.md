# Security Model

This document describes the threat model, the permission/safety gate, and the
known limitations of the v3 agent.

## Threat model

The tool attacks against **what an LLM agent can be tricked into doing**, not an
adversary with shell access to the machine running the server:

- A prompt-injected agent deciding to write, commit, or push without the user
  noticing.
- A malicious/incomplete instruction causing a destructive or unintended action.
- A model that hallucinates tool arguments (wrong path, wrong branch, wrong
  remote).
- Automated pipelines that would otherwise run mutating commands with no
  checkpoint.

We do **not** defend against: a user who rights a client to auto-approve
everything (`--yes --allow-push`), or code that bypasses the client entirely and
talks to the MCP server directly.

## Defense-in-depth layers

```mermaid
flowchart TD
    TC["tool call<br/>(name, args)"] --> CL{"IntentClassifier"}
    CL --> POL{"permission in<br/>DEFAULT_POLICY"}
    POL -->|"ALLOW (read)"| OK1["execute ✔<br/>automatic"]
    POL -->|"BLOCK (push)"| P1{"--allow-push?"}
    P1 -->|"yes"| OKP["execute ✔<br/>explicit override"]
    P1 -->|"no"| DENYP["DENIED ✘<br/>BLOCKED: push not allowed"]
    POL -->|"APPROVAL (modify/add/commit/unknown)"| W1{"--yes?"}
    W1 -->|"yes"| OKW["execute ✔<br/>auto-approved"]
    W1 -->|"no"| W2{"interactive TTY?"}
    W2 -->|"no"| DENYN["DENIED ✘<br/>non-interactive: pass --yes"]
    W2 -->|"yes"| W3{"user replies y?"}
    W3 -->|"yes"| OKU["execute ✔<br/>approved by user"]
    W3 -->|"no"| DENYU["DENIED ✘<br/>denied by user"]
```

Defense-in-depth layers:

1. **LLM intent classifier** — labels every call
2. **Permission gate** — denies by default except read
3. **Interactive approval** — human checkpoint for writes
4. **Push hard block** — highest-impact action is blocked outright
5. **"PERMISSION DENIED"** — the LLM is told why, so it can self-correct

### 1. Intent classification

`safety.IntentClassifier` labels a tool call before any execution. It uses an LLM
pass with a constrained vocabulary (`read | modify_file | git_add | commit |
push`) and falls back to a deterministic rule table. Two properties matter for
security:

- The LLM answer must be **validated against the vocabulary**; any other answer
  is discarded and the rule table is used.
- The rule table is the authoritative baseline for known tools, so the gate still
  works with no model configured (offline / CI).

### 2. Gate policy

`safety.DEFAULT_POLICY` is deny-by-default except for reads:

| Intent | Decision |
|--------|----------|
| `read` | `ALLOW` — no data changed |
| `modify_file` / `git_add` / `commit` | `APPROVAL` — human `y/N` |
| `push` | `BLOCK` — highest blast radius |
| `unknown` | `APPROVAL` — fail closed |

Unknown tools fail closed (they require approval) rather than being allowed
through.

### 3. Interactive approval

In a TTY the gate prompts `Allow <intent>? <tool>(<args>) [y/N]`. The prompt is
the human checkpoint; default is **deny** (`N`).

### 4. Push hard block

Pushing is `BLOCK` and does **not** fall back to the interactive prompt. Lifting
it requires an explicit, caller-supplied override: `--allow-push`. This makes an
unintentional push a two-step deliberate act (run with the flag, plus the tool
call).

### 5. Feedback to the LLM

A denied call produces a `PERMISSION DENIED: <reason>` tool message so the agent
reasons about *why* it cannot act and can ask the user for the right flag or a
different action — instead of silently doing nothing or retrying blindly.

## Configuration knobs

| Flag | Effect |
|------|--------|
| `--yes` | Auto-approve `modify_file` / `git_add` / `commit`. Does **not** unlock push. |
| `--allow-push` | Explicitly unlock `push`. The only way push executes. |
| (none) | Interactive `y/N` prompts; non-interactive writes denied. |

Escalation, never default: both flags must be passed by the caller per run. In
non-interactive (CI) runs the defaults are deny for writes and block for push.

## Non-goals and limitations

These are deliberate and documented:

- **No server-side enforcement.** The gate lives in the client. Any process that
  speaks MCP to `project_mcp.server` directly bypasses it. If you need
  server-side enforcement, restrict access to the server binary/token at the OS
  level (see Recommendations).
- **Trusted working directory.** File tools are rooted at the server cwd and
  `read_file`/`write_file` resolve paths, including `..` traversal, relative to
  that root. The model must already be trusted (or gated) — this gate is about
  *intent*, not sandboxing arbitrary file access. `read` calls are not gated; a
  compromised agent could still read files in the repo tree.
- **Model output is guidance, not authority.** The intent classifier is best
  effort. Classification errors move a call to the wrong policy tier; the rules
  table and auto-approve settings determine the worst case. That worst case for a
  write is `--yes` runs with no prompt.
- **Prompt injection.** A hostile file's *content* passed back to the model can
  bias the agent (and the classifier). The classifier only sees tool name + args,
  not file contents, which limits (but does not eliminate) this surface.
- **No auth on the stdio transport.** MCP over stdio is a trusted local pipe.
  There is no token or TLS; securing the host is out of scope.

## Recommendations

- Keep the API key on the host; never commit `.env`.
- For untrusted repos, run the client in a container or a dedicated git identity
  so a single bad run cannot push to your normal remote.
- For CI, drop `--yes` and run non-interactive so mutating steps **fail** rather
  than silently proceeding; use `--allow-push` only in a separate, reviewed job.
- If you expose the MCP server over a network transport, bolt on auth and
  per-tool ACLs — the v3 gate does not and is not designed to replace that.