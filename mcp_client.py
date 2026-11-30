import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).resolve().parent / "mcp_server.py")]
    )

    async with stdio_client(server_params) as (read, write):

        async with ClientSession(read, write) as session:

            # Step 1: Connect to the MCP server
            await session.initialize()
            print("\n[MCP CLIENT] Connected to MCP server")

            # Step 2: Discover available tools
            tools = await session.list_tools()

            print("\n[AVAILABLE MCP TOOLS]")

            for tool in tools.tools:
                print(f"- {tool.name}: {tool.description}")

            # Step 3: Call a tool through MCP
            print("\n[CALLING MCP TOOL] find_jira('FX-103')")

            result = await session.call_tool(
                "find_jira",
                arguments={"test_id": "FX-103"}
            )

            # Step 4: Display the result
            print("\n[MCP TOOL RESULT]")
            print(result)


if __name__ == "__main__":
    asyncio.run(main())