import sys

from uuid import uuid4

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from app.config import CHECKPOINTS_DB
from app.agent.graph import build_graph
from app.services.sessions import SessionStore
from app.data.data_source import DataSource, ClientAccessError


def main():

    if len(sys.argv) not in (2, 3):

        print("Usage: python3 -m app.cli <client_id> [session_id]")
        return

    client_id = sys.argv[1]

    session_id = (
        sys.argv[2]
        if len(sys.argv) == 3
        else str(uuid4())
    )

    try:

        source = DataSource(client_id)

        store = SessionStore()

        session = store.get_or_create(
            session_id,
            client_id
        )

    except ClientAccessError:

        print("Access denied: session belongs to another client.")
        return

    except FileNotFoundError:

        print("Client does not exist.")
        return

    config = {
        "configurable": {
            "thread_id": session["thread_id"]
        },
        "recursion_limit": 25
    }

    CHECKPOINTS_DB.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with SqliteSaver.from_conn_string(
        str(CHECKPOINTS_DB)
    ) as checkpointer:

        graph = build_graph(
            source,
            checkpointer=checkpointer
        )

        print(f"Connected to client: {client_id}")
        print(f"Session ID: {session_id}")
        print("Type 'exit' to quit.")

        while True:

            question = input("\nYou: ").strip()

            if question.lower() in ["exit", "quit"]:
                break

            if not question:
                continue

            pending = graph.get_state(config).next

            if pending:

                if question.lower() != "resume":

                    print("An unfinished investigation exists.")
                    print("Type 'resume' to continue it.")
                    continue

                graph_input = None

            else:

                graph_input = {
                    "messages": [
                        HumanMessage(content=question)
                    ],
                    "rounds": 0
                }

            try:

                result = graph.invoke(
                    graph_input,
                    config=config
                )

            except Exception as error:

                print(
                    "Investigation failed:",
                    type(error).__name__
                )

                continue

            print("\nAgent:")
            print(result["messages"][-1].content)


if __name__ == "__main__":
    main()