import json

from langchain_core.messages import (
    SystemMessage,
    ToolMessage,
    AIMessage,
    HumanMessage
)

from langgraph.graph import StateGraph, START, END

from app.agent.state import AgentState
from app.agent.llm import create_model
from app.agent.tools import build_tools
from app.agent.prompts import SYSTEM_PROMPT

from app.data.data_source import ClientAccessError
from app.services.verifier import (
    verify_and_render,
    VerificationError
)


MAX_ROUNDS = 8


def build_graph(
    source,
    model=None,
    checkpointer=None,
    get_redirects=None
): 
    tools = build_tools(source)

    tools_by_name = {
        item.name: item for item in tools
    }

    if model is None:
        model = create_model()

    model_with_tools = model.bind_tools(tools)

    def apply_redirect(state: AgentState):

        if get_redirects is None:
            return {}

        redirects = get_redirects()

        if not redirects:
            return {}

        return {
        "messages": [
            HumanMessage(content=message)
            for message in redirects
        ],
        "rounds": 0
    }
    def investigator(state: AgentState):

        rounds = state.get("rounds", 0)                                     

        if rounds >= MAX_ROUNDS:

            return {
                "messages": [
                    AIMessage(
                        content=(
                            "The investigation limit was reached. "
                            "Please narrow the question or continue "
                            "with a follow-up."
                        )
                    )
                ]
            }

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            *state["messages"]
        ]

        response = model_with_tools.invoke(messages)

        return {
            "messages": [response],
            "rounds": rounds + 1
        }


    def execute_tools(state: AgentState):

        last_message = state["messages"][-1]

        results = []

        for call in last_message.tool_calls:

            name = call["name"]
            arguments = call["args"]

            try:

                if name not in tools_by_name:
                    raise ValueError("Unknown tool.")

                requested_client = arguments.get("client_id")

                if (
                    requested_client is not None
                    and requested_client != source.client_id
                ):
                    raise ClientAccessError(
                        "Cross-client access denied."
                    )

                result = tools_by_name[name].invoke(arguments)

            except ClientAccessError:

                result = {
                    "error": "Access denied: cross-client request."
                }

            except Exception:

                result = {
                    "error": (
                        "Tool execution failed. "
                        "Check the requested parameters."
                    )
                }

            result["evidence_id"] = call["id"]

            results.append(
                ToolMessage(
                    content=json.dumps(result),
                    tool_call_id=call["id"],
                    name=name
                )
            )

        return {
            "messages": results
        }


    def verify_answer(state: AgentState):

        draft = state["messages"][-1]

        try:

            answer = verify_and_render(
                draft.content,
                state["messages"]
            )

        except VerificationError as error:

            answer = (
                "The investigation produced an answer that "
                "could not be verified against the available evidence. "
                f"Verification issue: {error}"
            )

        return {
            "messages": [
                AIMessage(
                    id=draft.id,
                    content=answer
                )
            ]
        }


    def route(state: AgentState):

        last_message = state["messages"][-1]

        if last_message.tool_calls:
            return "execute_tools"

        return "verify_answer"


    graph = StateGraph(AgentState)

    graph.add_node(
        "investigator",
        investigator
    )

    graph.add_node(
        "execute_tools",
        execute_tools
    )

    graph.add_node(
        "apply_redirect",
        apply_redirect
    )

    graph.add_node(
        "verify_answer",
        verify_answer
    )

    graph.add_edge(
        START,
        "apply_redirect"
    )

    graph.add_edge(
        "apply_redirect",
        "investigator"
    )

    graph.add_conditional_edges(
        "investigator",
        route,
        {
            "execute_tools": "execute_tools",
            "verify_answer": "verify_answer"
        }
    )

    graph.add_edge(
        "execute_tools",
        "apply_redirect"
    )

    graph.add_edge(
        "verify_answer",
        END
    )

    return graph.compile(
        checkpointer=checkpointer
    )