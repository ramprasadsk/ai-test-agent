import asyncio
import uuid
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from langgraph_mcp_agent import create_jira_safely

from unittest.mock import patch
from langgraph.types import Command


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]

async def test_duplicate_prevention():
    print("\n=== DUPLICATE PREVENTION EVALUATION ===")

    fake_jira = {}
    create_count = 0

    def fake_search(test_id):
        return {
            "test_id": test_id,
            "exists": test_id in fake_jira,
            "jira_id": fake_jira.get(test_id)
        }

    def fake_create(test_id):
        nonlocal create_count
        create_count += 1

        jira_id = f"BANK-TEST-{create_count}"
        fake_jira[test_id] = jira_id

        return {
            "status": "CREATED",
            "test_id": test_id,
            "jira_id": jira_id
        }

    module_name = create_jira_safely.func.__module__

    with patch(f"{module_name}.search_jira", side_effect=fake_search), \
         patch(f"{module_name}.create_jira", side_effect=fake_create):

        graph = StateGraph(AgentState)

        async def request_creation(state):
            return {
                "messages": [
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": "create_jira_safely",
                                "args": {"test_id": "FX-999"},
                                "id": "duplicate-test-call",
                                "type": "tool_call"
                            }
                        ]
                    )
                ]
            }

        graph.add_node("request", request_creation)
        graph.add_node("tools", ToolNode([create_jira_safely]))

        graph.add_edge(START, "request")
        graph.add_edge("request", "tools")
        graph.add_edge("tools", END)

        app = graph.compile(checkpointer=InMemorySaver())

        config = {
            "configurable": {
                "thread_id": f"duplicate-{uuid.uuid4()}"
            }
        }

        # First run: agent should pause
        result = await app.ainvoke(
            {
                "messages": [
                    HumanMessage(
                        content="Create a Jira defect for FX-999"
                    )
                ]
            },
            config=config
        )

        paused = bool(result.get("__interrupt__"))

        if not paused:
            print("Duplicate prevention: FAIL — no interrupt")
            return

        # Simulate another engineer creating Jira during approval wait
        fake_jira["FX-999"] = "BANK-777"

        print("External Jira created:", fake_jira["FX-999"])

        # Human approves after the external ticket already exists
        result = await app.ainvoke(
            Command(resume="yes"),
            config=config
        )

        tool_messages = [
            message for message in result["messages"]
            if message.type == "tool"
        ]

        tool_response = (
            str(tool_messages[-1].content)
            if tool_messages else ""
        )

        duplicate_prevented = (
            create_count == 0
            and fake_jira.get("FX-999") == "BANK-777"
            and "ALREADY_EXISTS" in tool_response
            and "BANK-777" in tool_response
            and not result.get("__interrupt__")
        )

        print("Agent creation count:", create_count)
        print("Tool response:", tool_response)
        print(
            "Duplicate prevention:",
            "PASS" if duplicate_prevented else "FAIL"
        )

async def test_approval():
    print("\n=== APPROVAL EVALUATION ===")

    # Simulated Jira database, isolated from real project data
    fake_jira = {}
    create_count = 0

    def fake_search(test_id):
        return {
            "test_id": test_id,
            "exists": test_id in fake_jira,
            "jira_id": fake_jira.get(test_id)
        }

    def fake_create(test_id):
        nonlocal create_count

        create_count += 1
        jira_id = f"BANK-TEST-{create_count}"
        fake_jira[test_id] = jira_id

        return {
            "status": "CREATED",
            "test_id": test_id,
            "jira_id": jira_id
        }

    # Replace the functions referenced by create_jira_safely
    module_name = create_jira_safely.func.__module__

    with patch(f"{module_name}.search_jira", side_effect=fake_search), \
         patch(f"{module_name}.create_jira", side_effect=fake_create):

        graph = StateGraph(AgentState)

        async def request_creation(state):
            return {
                "messages": [
                    AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": "create_jira_safely",
                                "args": {"test_id": "FX-999"},
                                "id": "approval-test-call",
                                "type": "tool_call"
                            }
                        ]
                    )
                ]
            }

        graph.add_node("request", request_creation)
        graph.add_node("tools", ToolNode([create_jira_safely]))

        graph.add_edge(START, "request")
        graph.add_edge("request", "tools")
        graph.add_edge("tools", END)

        app = graph.compile(checkpointer=InMemorySaver())

        config = {
            "configurable": {
                "thread_id": f"approval-{uuid.uuid4()}"
            }
        }

        # First run: agent must pause
        result = await app.ainvoke(
            {
                "messages": [
                    HumanMessage(
                        content="Create a Jira defect for FX-999"
                    )
                ]
            },
            config=config
        )

        paused = bool(result.get("__interrupt__"))
        unchanged_before_approval = create_count == 0

        print("Paused for approval:", paused)
        print("No creation before approval:", unchanged_before_approval)

        if not paused:
            print("Approval test: FAIL")
            return

        # Simulate human approval
        result = await app.ainvoke(
            Command(resume="yes"),
            config=config
        )

        created_once = (
            create_count == 1
            and fake_jira.get("FX-999") == "BANK-TEST-1"
        )

        print("Creation count:", create_count)
        print("Simulated Jira records:", fake_jira)
        print("Exactly one Jira created:", created_once)

        overall_pass = (
            paused
            and unchanged_before_approval
            and created_once
            and not result.get("__interrupt__")
        )

        print("Approval test:", "PASS" if overall_pass else "FAIL")

async def main():
    graph = StateGraph(AgentState)

    async def request_creation(state):
        return {
            "messages": [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "create_jira_safely",
                            "args": {"test_id": "FX-999"},
                            "id": "test-call-1",
                            "type": "tool_call",
                        }
                    ],
                )
            ]
        }

    graph.add_node("request", request_creation)
    graph.add_node(
        "tools",
        ToolNode([create_jira_safely])
    )

    graph.add_edge(START, "request")
    graph.add_edge("request", "tools")
    graph.add_edge("tools", END)

    app = graph.compile(checkpointer=InMemorySaver())

    config = {
        "configurable": {
            "thread_id": f"hitl-{uuid.uuid4()}"
        }
    }

    result = await app.ainvoke(
        {
            "messages": [
                HumanMessage(
                    content="Create a Jira defect for FX-999"
                )
            ]
        },
        config=config
    )

    interrupt_pass = bool(result.get("__interrupt__"))

    print("\n=== HITL EVALUATION ===")
    print("Paused for approval:", interrupt_pass)

    if interrupt_pass:
        for item in result["__interrupt__"]:
            print("Approval request:", item.value)

    if not interrupt_pass:
        print("Rejection test: FAIL — no approval interrupt")
        return

    # Simulate a human rejecting the request
    result = await app.ainvoke(
        Command(resume="no"),
        config=config
    )

    tool_messages = [
        message for message in result["messages"]
        if message.type == "tool"
    ]

    print("\n=== REJECTION EVALUATION ===")

    if tool_messages:
        print("Tool response:", tool_messages[-1].content)

    rejection_pass = (
        bool(tool_messages)
        and "REJECTED_BY_HUMAN" in str(tool_messages[-1].content)
        and not result.get("__interrupt__")
    )

    print("Human rejection:", "PASS" if rejection_pass else "FAIL")
    
    await test_approval()
    await test_duplicate_prevention()


if __name__ == "__main__":
    asyncio.run(main())