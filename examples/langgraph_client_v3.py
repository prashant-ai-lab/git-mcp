"""v3 guarded LangGraph agent: LLM intent classifier + permission/safety gate.

Every tool call the agent wants to make runs through the gate before it can
reach the MCP server:

    Intent -> Permission/Safety Gate
      read          -> automatic
      modify file   -> approval (interactive y/N, or --yes)
      git add       -> approval (interactive y/N, or --yes)
      commit        -> approval (interactive y/N, or --yes)
      push          -> BLOCKED (only --allow-push unlocks it)

Config comes from `.env` (see `.env.example`) or these env vars:
    API_TOKEN      your OpenRouter API key (or bearer token for other endpoints)
    MODEL_URL      OpenAI-compatible base URL (default: https://openrouter.ai/api/v1)
    MODEL_NAME     model id (default: openrouter/free)
    OPIK_API_KEY   Comet Opik observability (tracing: main-llm + security tags)
    OPIK_URL       optional self-hosted Opik server; default is Comet cloud

Usage:
    uv run python examples/langgraph_client_v3.py "What is the current git status?"
    uv run python examples/langgraph_client_v3.py "Add file.txt and commit it" --yes
    uv run python examples/langgraph_client_v3.py "Push to origin" --allow-push
    # tracing: set OPIK_API_KEY in .env (auto-on); --no-trace disables it
    # no arg -> prompts interactively
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_core.messages import ToolMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from project_mcp import observability
from project_mcp.safety import IntentClassifier, PermissionGate

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

OPENROUTER_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openrouter/free"


def make_model() -> ChatOpenAI:
    return ChatOpenAI(
        base_url=os.environ.get("MODEL_URL", OPENROUTER_URL),
        api_key=os.environ["API_TOKEN"],
        model=os.environ.get("MODEL_NAME", DEFAULT_MODEL),
        temperature=0,
    )


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


async def build_agent(gate: PermissionGate):
    project_root = Path(__file__).resolve().parent.parent
    client = MultiServerMCPClient(
        {
            "project-mcp": {
                "command": sys.executable,
                "args": ["-m", "project_mcp.server"],
                "transport": "stdio",
                "cwd": str(Path.cwd()),
                "env": {
                    "PYTHONPATH": str(project_root / "src")
                    + os.pathsep
                    + os.environ.get("PYTHONPATH", ""),
                },
            }
        }
    )
    tools = await client.get_tools()
    tool_by_name = {t.name: t for t in tools}
    llm = make_model().bind_tools(tools)

    async def agent_node(state: AgentState) -> AgentState:
        response = await llm.ainvoke(state["messages"])
        return {"messages": [response]}

    async def guard_node(state: AgentState) -> AgentState:
        last = state["messages"][-1]
        outputs = []
        for call in getattr(last, "tool_calls", []) or []:
            name = call["name"]
            args = call.get("args") or {}
            call_id = call["id"]

            # Security-tagged guardrail span captures the gate verdict per call.
            with observability.guardrail(
                "permission_gate", input={"tool": name, "args": args}
            ):
                decision = gate.check(name, args)
                observability.update_current_span(
                    output={
                        "intent": decision.intent.value,
                        "permission": decision.permission.value,
                        "allowed": decision.allowed,
                        "reason": decision.reason,
                    }
                )

            if not decision.allowed:
                outputs.append(
                    ToolMessage(
                        content=f"PERMISSION DENIED: {decision.reason}",
                        tool_call_id=call_id,
                    )
                )
                continue

            tool = tool_by_name.get(name)
            if tool is None:
                outputs.append(
                    ToolMessage(
                        content=f"unknown tool: {name}",
                        tool_call_id=call_id,
                    )
                )
                continue
            try:
                result = await tool.ainvoke(args)
            except Exception as exc:  # surface tool errors back to the agent
                result = f"ERROR: {exc}"
            outputs.append(ToolMessage(content=str(result), tool_call_id=call_id))
        return {"messages": outputs}

    def route(state: AgentState) -> str:
        last = state["messages"][-1]
        if getattr(last, "tool_calls", None):
            return "guard"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("guard", guard_node)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route, {"guard": "guard", END: END})
    graph.add_edge("guard", "agent")
    return graph.compile()


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="v3 guarded git-mcp agent")
    parser.add_argument("--no-trace", action="store_true", help="disable Opik tracing even if OPIK_API_KEY is set")
    parser.add_argument("question", nargs="?", help="ask about the repo (omit to prompt)")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="auto-approve modify file / git add / commit (skips y/N prompts)",
    )
    parser.add_argument(
        "--allow-push",
        action="store_true",
        help="explicitly unlock git push (blocked otherwise)",
    )
    return parser.parse_args(argv)


async def main() -> None:
    args = parse_args(sys.argv[1:])
    tracing = observability.is_enabled() and not args.no_trace

    classifier = IntentClassifier(model=make_model())
    gate = PermissionGate(
        classifier=classifier,
        allow_write=args.yes,
        allow_push=args.allow_push,
    )

    question = " ".join([args.question] if args.question else []).strip()
    if not question:
        question = input("Ask about the repo: ").strip()

    tracer = observability.main_llm_tracer() if tracing else None
    callbacks = [tracer] if tracer else []
    config = {"callbacks": callbacks} if callbacks else {}

    app = await build_agent(gate)
    result = await app.ainvoke(
        {"messages": [{"role": "user", "content": question}]}, config=config
    )
    final = result["messages"][-1]
    print(getattr(final, "content", final))

    if callbacks:
        observability.flush()


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())