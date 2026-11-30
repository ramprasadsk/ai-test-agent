import asyncio
import sys
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from langgraph.prebuilt import ToolNode
from langchain_core.messages import ToolMessage

from typing import Annotated, TypedDict

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import tools_condition

from langchain_core.tools import tool
from tools import get_failed_tests

from langgraph.types import interrupt
from tools import search_jira, create_jira

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command

@tool
def fetch_failed_tests() -> list:
    """Return the simulated failed FX test cases."""
    return get_failed_tests()

@tool
def create_jira_safely(test_id: str) -> dict:
    """Create a Jira defect for a failed FX test after human approval."""

    existing = search_jira(test_id)

    if existing["exists"]:
        return {
            "status": "ALREADY_EXISTS",
            "test_id": test_id,
            "jira_id": existing["jira_id"]
        }

    decision = interrupt({
        "action": "create_jira",
        "test_id": test_id,
        "question": f"Approve Jira creation for {test_id}?"
    })

    if decision != "yes":
        return {
            "status": "REJECTED_BY_HUMAN",
            "test_id": test_id
        }

    # Recheck before creating to avoid duplicate Jira defects.
    existing = search_jira(test_id)

    if existing["exists"]:
        return {
            "status": "ALREADY_EXISTS",
            "test_id": test_id,
            "jira_id": existing["jira_id"]
        }

    return create_jira(test_id)

async def main():
    server_path = Path(__file__).resolve().parent / "mcp_server.py"

    client = MultiServerMCPClient(
        {
            "jira": {
                "transport": "stdio",
                "command": sys.executable,
                "args": [str(server_path)]
            }
        }
    )

    mcp_tools = await client.get_tools()

    TOOLS = [
        fetch_failed_tests,
        *mcp_tools,
        create_jira_safely
    ]
    print("\n[MCP TOOL DETAILS]")

    for tool in mcp_tools:
        print("Name:", tool.name)
        print("Description:", tool.description)
        print("Arguments:", tool.args)
        print("Type:", type(tool))

    print("\n[MCP TOOLS DISCOVERED]")

    for tool in mcp_tools:
        print(f"Tool name: {tool.name}")
        print(f"Tool description: {tool.description}")

    # Step 3: Call a tool through MCP
    load_dotenv(override=True)

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        max_retries=1
    )

    llm_with_tools = llm.bind_tools(TOOLS)

    response = await llm_with_tools.ainvoke([
        HumanMessage(
            content="Check whether FX-103 has an existing Jira defect. Use the available tool."
        )
    ])

    print("\n[GEMINI TOOL DECISION]")
    print(response.tool_calls)
    if response.tool_calls:
        for tool_call in response.tool_calls:
            selected_tool = next(
                tool for tool in mcp_tools
                if tool.name == tool_call["name"]
            )

            result = await selected_tool.ainvoke(
                tool_call["args"]
            )

            print("\n[MCP TOOL EXECUTION RESULT]")
            print(result)

            tool_message = ToolMessage(
            content=str(result),
                tool_call_id=tool_call["id"],
                name=tool_call["name"]
            )

            final_response = await llm_with_tools.ainvoke([
                HumanMessage(
                    content="Check whether FX-103 has an existing Jira defect. Use the available tool."
                ),
                response,
                tool_message
            ])

            print("\n[GEMINI FINAL RESPONSE]")
            print(final_response.content)
    # Step 6: Build the LangGraph automatic loop
    class AgentState(TypedDict):
        messages: Annotated[list, add_messages]

    async def agent_node(state: AgentState):
        print("\n[LANGGRAPH AGENT] Asking Gemini...")

        response = await llm_with_tools.ainvoke(
            state["messages"]
        )

        return {"messages": [response]}

    graph = StateGraph(AgentState)

    graph.add_node("agent", agent_node)
    graph.add_node("tools", ToolNode(TOOLS))

    graph.add_edge(START, "agent")

    graph.add_conditional_edges(
        "agent",
        tools_condition,
        {
            "tools": "tools",
            END: END
        }
    )

    graph.add_edge("tools", "agent")

    config = {
        "configurable": {
            "thread_id": "fx-mcp-agent-001"
        },
        "recursion_limit": 30
    }

    async with AsyncSqliteSaver.from_conn_string(
        "mcp_checkpoints.db"
    ) as checkpointer:

        app = graph.compile(checkpointer=checkpointer)

        snapshot = await app.aget_state(config)

        if snapshot.next:
            print("\n[RECOVERED WORKFLOW]")

            result = {
                "__interrupt__": snapshot.interrupts
            }

        else:
            print("\n[STARTING NEW WORKFLOW]")

            result = await app.ainvoke(
                {
                    "messages": [
                        HumanMessage(
                            content=(
                                "Fetch all failed FX tests. "
                                "Check existing Jira defects using tools. "
                                "For tests without a Jira defect, "
                                "request create_jira_safely. "
                                "Never claim a Jira was created "
                                "unless the tool confirms it."
                            )
                        )
                    ]
                },
                config=config
            )

        while "__interrupt__" in result and result["__interrupt__"]:

            for item in result["__interrupt__"]:
                print("\n[APPROVAL REQUIRED]")
                print(item.value)

            approval = input(
                "\nApprove? (yes/no): "
            ).strip().lower()

            while approval not in ("yes", "no"):
                approval = input(
                    "Please enter yes or no: "
                ).strip().lower()

            result = await app.ainvoke(
                Command(resume=approval),
                config=config
            )

        print("\n[LANGGRAPH FINAL RESPONSE]")
        print(result["messages"][-1].content)

if __name__ == "__main__":
    asyncio.run(main())