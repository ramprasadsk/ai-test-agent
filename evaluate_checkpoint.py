import asyncio
import os
import tempfile
import uuid

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver


async def approval_node(state):
    decision = interrupt({
        "question": "Approve Jira creation for FX-999?"
    })

    return {"decision": decision}


async def run_test():
    # Temporary SQLite file, separate from your real agent
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = os.path.join(temp_dir, "checkpoint_test.db")

        graph = StateGraph(dict)
        graph.add_node("approval", approval_node)
        graph.add_edge(START, "approval")
        graph.add_edge("approval", END)

        config = {
            "configurable": {
                "thread_id": f"recovery-{uuid.uuid4()}"
            }
        }

        # First application instance
        async with AsyncSqliteSaver.from_conn_string(db_path) as checkpointer:
            app = graph.compile(checkpointer=checkpointer)

            result = await app.ainvoke(
                {"request": "Create Jira for FX-999"},
                config=config
            )

            print("\n=== BEFORE RESTART ===")
            print("Interrupted:", bool(result.get("__interrupt__")))

        # First checkpointer connection is now closed.
        # A new connection simulates application restart.
        async with AsyncSqliteSaver.from_conn_string(db_path) as checkpointer:
            app = graph.compile(checkpointer=checkpointer)

            snapshot = await app.aget_state(config)

            print("\n=== AFTER RESTART ===")
            print("Pending nodes:", snapshot.next)
            print("Recovered interrupt:", bool(snapshot.interrupts))

            result = await app.ainvoke(
                Command(resume="yes"),
                config=config
            )

            print("\n=== AFTER RESUME ===")
            print("Decision:", result.get("decision"))
            print("Still interrupted:", bool(result.get("__interrupt__")))


if __name__ == "__main__":
    asyncio.run(run_test())