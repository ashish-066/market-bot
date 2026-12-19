import sys

from langchain_core.messages import HumanMessage

from app.agent.graph import build_graph
from app.data.data_source import DataSource


def main():

    if len(sys.argv) != 2:

        print("Usage: python3 -m app.cli <client_id>")

        return

    client_id = sys.argv[1]

    source = DataSource(
        authorized_client_id=client_id
    )

    graph = build_graph(source)

    history = []

    print(f"Connected to client: {client_id}")

    print("Type 'exit' to quit.")

    while True:

        question = input("\nYou: ").strip()

        if question.lower() in ["exit", "quit"]:
            break

        if not question:
            continue

        result = graph.invoke(
            {
                "messages": history + [
                    HumanMessage(content=question)
                ],
                "rounds": 0
            },
            config={"recursion_limit": 25}
        )

        history = result["messages"]

        print("\nAgent:")

        print(history[-1].content)


if __name__ == "__main__":
    main()
