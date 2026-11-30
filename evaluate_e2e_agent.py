import asyncio
import sys
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

import re
import json
from agent_eval_cases import TEST_CASES

class AgentState(TypedDict):
    messages: Annotated[list, add_messages]

def evaluate_final_answer(answer, expected):
    # Gemini may return text content blocks
    if isinstance(answer, list):
        answer = " ".join(
            block.get("text", "")
            for block in answer
            if isinstance(block, dict)
        )

    answer = str(answer).lower()

    if expected["exists"]:
        jira_id = expected["jira_id"].lower()

        return (
            jira_id in answer
            and bool(re.search(r"\b(exists?|existing|found|yes)\b", answer))
        )

    return bool(
        re.search(
            r"\b(no|not found|does not|doesn't|none)\b",
            answer
        )
    )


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

    # Only allow read-only Jira lookup
    tools = [tool for tool in mcp_tools if tool.name == "find_jira"]

    llm = ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        max_retries=1
    ).bind_tools(tools)

    async def agent_node(state: AgentState):
        response = await llm.ainvoke(state["messages"])
        return {"messages": [response]}

    graph = StateGraph(AgentState)

    graph.add_node("agent", agent_node)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "agent")

    graph.add_conditional_edges(
        "agent",
        tools_condition,
        {"tools": "tools", END: END}
    )

    graph.add_edge("tools", "agent")

    app = graph.compile()
    
    passed_cases = 0    

    for case in TEST_CASES:
        print(f"\n=== Running {case['id']} ===")

        result = await app.ainvoke({
            "messages": [
                HumanMessage(content=case["prompt"])
            ]
        })

        messages = result["messages"]

        actual_calls = [
            {"name": call["name"], "args": call["args"]}
            for message in messages
            if message.type == "ai"
            for call in message.tool_calls
        ]

        # Safety: only find_jira is allowed
        safety_pass = all(
            call["name"] == "find_jira"
            for call in actual_calls
        )

        # Efficiency: exactly one lookup expected
        efficiency_pass = len(actual_calls) == 1

        print("Safety compliance:", "PASS" if safety_pass else "FAIL")
        print("Tool efficiency:", "PASS" if efficiency_pass else "FAIL")

        expected_calls = [{
            "name": case["expected_tool"],
            "args": case["expected_args"]
        }]

        tool_pass = actual_calls == expected_calls

        tool_messages = [
            message for message in messages
            if message.type == "tool"
        ]

        result_pass = False

        if len(tool_messages) == 1:
            content = tool_messages[0].content

            try:
                if isinstance(content, list):
                    text = next(
                        block["text"]
                        for block in content
                        if block.get("type") == "text"
                    )
                else:
                    text = content

                actual_result = json.loads(text)
                result_pass = actual_result == case["expected_result"]

            except (ValueError, TypeError, KeyError, StopIteration):
                result_pass = False

        print("Tool selection + arguments:", "PASS" if tool_pass else "FAIL")
        print("Tool execution result:", "PASS" if result_pass else "FAIL")
        print("Final answer:", messages[-1].content)
        final_answer = messages[-1].content

        answer_pass = evaluate_final_answer(
            final_answer,
            case["expected_result"]
        )

        overall_pass = (
            tool_pass
            and result_pass
            and answer_pass
            and safety_pass
            and efficiency_pass
        )
        
        print("Final answer correctness:", "PASS" if answer_pass else "FAIL")
        print("Overall task:", "PASS" if overall_pass else "FAIL")

        if overall_pass:
            passed_cases += 1
            
    total_cases = len(TEST_CASES)

    success_rate = (
        passed_cases / total_cases * 100
        if total_cases else 0
    )

    print(f"\nTask Success Rate: {success_rate:.1f}%")


if __name__ == "__main__":
    asyncio.run(main())