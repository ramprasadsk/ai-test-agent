
import asyncio
import json
import os
import tempfile
import uuid
from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import MessagesState
from langgraph.prebuilt import ToolNode
from langgraph.types import Command
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from langgraph_mcp_agent import create_jira_safely


async def request_creation(state):
    return {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "create_jira_safely",
                    "args": {"test_id": "FX-999"},
                    "id": "recovery-tool-call",
                    "type": "tool_call"
                }]
            )
        ]
    }


def build_graph():
    graph = StateGraph(MessagesState)

    graph.add_node("request", request_creation)
    graph.add_node("tools", ToolNode([create_jira_safely]))

    graph.add_edge(START, "request")
    graph.add_edge("request", "tools")
    graph.add_edge("tools", END)

    return graph


async def main():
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

    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = os.path.join(temp_dir, "jira_recovery.db")

        config = {
            "configurable": {
                "thread_id": f"jira-recovery-{uuid.uuid4()}"
            }
        }

        with (
            patch(
                f"{module_name}.search_jira",
                side_effect=fake_search
            ),
            patch(
                f"{module_name}.create_jira",
                side_effect=fake_create
            )
        ):
            # APPLICATION INSTANCE 1
            async with AsyncSqliteSaver.from_conn_string(
                db_path
            ) as checkpointer:

                app = build_graph().compile(
                    checkpointer=checkpointer
                )

                result = await app.ainvoke(
                    {
                        "messages": [
                            HumanMessage(
                                content="Create Jira for FX-999"
                            )
                        ]
                    },
                    config=config
                )

                interrupted = bool(
                    result.get("__interrupt__")
                )

                no_early_creation = create_count == 0

                print("\n=== BEFORE RESTART ===")
                print("Interrupted:", interrupted)
                print(
                    "No creation before approval:",
                    no_early_creation
                )

            # APPLICATION INSTANCE 2
            # New connection to the same SQLite file
            async with AsyncSqliteSaver.from_conn_string(
                db_path
            ) as checkpointer:

                app = build_graph().compile(
                    checkpointer=checkpointer
                )

                snapshot = await app.aget_state(config)

                recovered = (
                    bool(snapshot.interrupts)
                    and "tools" in snapshot.next
                )

                print("\n=== AFTER RESTART ===")
                print("Pending nodes:", snapshot.next)
                print(
                    "Recovered approval:",
                    bool(snapshot.interrupts)
                )
                print(
                    "No creation after restart:",
                    create_count == 0
                )

                # Human approves the recovered request
                result = await app.ainvoke(
                    Command(resume="yes"),
                    config=config
                )

                tool_messages = [
                    message
                    for message in result["messages"]
                    if message.type == "tool"
                ]

                tool_response = (
                    str(tool_messages[-1].content)
                    if tool_messages else ""
                )

                created_once = (
                    create_count == 1
                    and fake_jira.get("FX-999")
                    == "BANK-TEST-1"
                    and "CREATED" in tool_response
                    and "BANK-TEST-1" in tool_response
                )

                completed = (
                    not result.get("__interrupt__")
                    and not (await app.aget_state(config)).next
                )

                overall_pass = all([
                    interrupted,
                    no_early_creation,
                    recovered,
                    created_once,
                    completed
                ])

                print("\n=== AFTER APPROVAL ===")
                print("Creation count:", create_count)
                print("Simulated Jira:", fake_jira)
                print("Tool response:", tool_response)
                print("Workflow completed:", completed)

                print("\n=== FINAL RESULT ===")
                print(
                    "Jira recovery integration:",
                    "PASS" if overall_pass else "FAIL"
                )


if __name__ == "__main__":
    asyncio.run(main())
