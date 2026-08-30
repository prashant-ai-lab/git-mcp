"""Minimal LangGraph client for project-mcp.

Spawns the MCP server over stdio and lets an LLM call its tools via LangGraph.

By default this talks to OpenRouter (any model); it also works with any
OpenAI-compatible /v1/chat/completions endpoint by setting MODEL_URL.

Config comes from `.env` (see `.env.example`) or these env vars:
    API_TOKEN   your OpenRouter API key (or bearer token for other endpoints)
    MODEL_URL   OpenAI-compatible base URL (default: https://openrouter.ai/api/v1)
    MODEL_NAME  model id, e.g. openrouter/free (default: openrouter/free)

Usage:
    uv run python examples/langgraph_client.py "What is the current git status?"
    # no arg -> prompts interactively
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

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


def get_user_input() -> str:
    question = " ".join(sys.argv[1:]).strip()
    if question:
        return question
    return input("Ask about the repo: ").strip()


async def main() -> None:
    client = MultiServerMCPClient(
        {
            "project-mcp": {
                "command": "uv",
                "args": ["run", "python", "-m", "project_mcp.server"],
                "transport": "stdio",
            }
        }
    )
    tools = await client.get_tools()

    agent = create_react_agent(model=make_model(), tools=tools)

    question = get_user_input()
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": question}]}
    )
    print(result["messages"][-1].content)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
