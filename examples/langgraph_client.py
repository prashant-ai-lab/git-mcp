"""Minimal LangGraph client for project-mcp.

Spawns the MCP server via stdio and lets an agent call its tools.
Requires: pip install mcp langchain-mcp-adapters langgraph
"""

import asyncio

from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent


async def main() -> None:
    client = MultiServerMCPClient(
        {
            "project-mcp": {
                "command": "project-mcp",
                "transport": "stdio",
            }
        }
    )

    async with client:
        tools = client.get_tools()
        agent = create_react_agent(model="openai:gpt-4o", tools=tools)
        result = await agent.ainvoke(
            {"messages": [{"role": "user", "content": "What is the current git status?"}]}
        )
        print(result["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(main())
