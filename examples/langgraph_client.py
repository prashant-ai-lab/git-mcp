"""Minimal LangGraph client for project-mcp using a local/small open-source model.

Requires an LLM endpoint that speaks the OpenAI-compatible /v1/chat/completions
API (e.g. a Hugging Face Inference Endpoint with provider "OpenAI", llama.cpp
server, vLLM, or litellm).

Env vars:
    MODEL_URL   e.g. https://<your-endpoint>.us-east-1.aws.endpoints.huggingface.cloud/v1
    MODEL_NAME  model id to request (optional; some endpoints ignore it)
    API_TOKEN   bearer token (HF_TOKEN for HF endpoints). Optional for local servers.

Example:
    MODEL_URL=https://.../v1 API_TOKEN=hf_xxx uv run python examples/langgraph_client.py
"""

import os

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent


def make_model() -> ChatOpenAI:
    url = os.environ["MODEL_URL"]
    return ChatOpenAI(
        base_url=url,
        api_key=os.environ.get("API_TOKEN", "not-needed"),
        model=os.environ.get("MODEL_NAME", ""),
        temperature=0,
    )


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

    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "What is the current git status?"}]}
    )
    print(result["messages"][-1].content)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
