import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

from evaluate_agent import evaluate_tool_calls


async def main():
    load_dotenv()

    server_path = Path(__file__).resolve().parent / "mcp_server.py"

    client = MultiServerMCPClient({
        "jira": {
            "transport": "stdio",
            "command": sys.executable,
            "args": [str(server_path)]
        }
    })

    mcp_tools = await client.get_tools()

    # Read-only tool access
    tools = [t for t in mcp_tools if t.name == "find_jira"]

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        max_retries=1
    ).bind_tools(tools)

    response = await llm.ainvoke([
        HumanMessage(
            content="Check whether FX-101 has an existing Jira defect. Use the tool. Do not create anything."
        )
    ])

    actual_calls = [
        {"name": call["name"], "args": call["args"]}
        for call in response.tool_calls
    ]

    expected_calls = [
        {"name": "find_jira", "args": {"test_id": "FX-101"}}
    ]

    print("\nActual calls:", actual_calls)
    print("\nEvaluation:", evaluate_tool_calls(actual_calls, expected_calls))


if __name__ == "__main__":
    asyncio.run(main())