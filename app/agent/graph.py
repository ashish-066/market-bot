import json

from langchain_core.messages import (
    SystemMessage,
    ToolMessage,
    AIMessage,
    HumanMessage
)

from langgraph.graph import StateGraph, START, END
from langchain_core.messages import HumanMessage

from app.agent.prompts import CORRECTION_PROMPT
from app.agent.state import AgentState
from app.agent.llm import create_model
from app.agent.tools import build_tools
from app.agent.prompts import SYSTEM_PROMPT

from app.data.data_source import ClientAccessError
from app.services.verifier import (
    verify_and_render,
    VerificationError,
    REFERENCE_PATTERN
)
from app.services.reports import (
    report_requested,
    save_report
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
        draft_content = draft.content

        verification_error = None
        answer = None

        # First verification attempt
        try:

            answer = verify_and_render(
                draft_content,
                state["messages"]
            )

        except VerificationError as error:

            verification_error = str(error)

        # Allow one correction attempt
        if verification_error is not None:

            print(
                "Initial verification failed:",
                verification_error
            )

            print("Attempting answer correction...")

            correction_messages = [
                SystemMessage(content=SYSTEM_PROMPT),

                *state["messages"],

                HumanMessage(
                    content=(
                        CORRECTION_PROMPT
                        + "\nVerification error: "
                        + verification_error
                    )
                )
            ]

            try:

                corrected = model.invoke(
                    correction_messages
                )

                draft_content = corrected.content

                answer = verify_and_render(
                    draft_content,
                    state["messages"]
                )

                verification_error = None

                print("Corrected answer passed verification.")

            except VerificationError as error:

                verification_error = str(error)

            except Exception:

                verification_error = (
                    "The answer correction could not be completed."
                )

        # Reject the answer if both attempts fail
        if verification_error is not None:

            return {
                "messages": [
                    AIMessage(
                        id=draft.id,
                        content=(
                            "The investigation produced an answer "
                            "that could not be verified against "
                            "the available evidence. "
                            f"Verification issue: {verification_error}"
                        )
                    )
                ]
            }

        # Save a report only after successful verification
        if report_requested(state["messages"]):

            if not REFERENCE_PATTERN.search(draft_content):

                answer += (
                    "\n\nReport not saved because "
                    "verified evidence references are missing."
                )

            else:

                try:

                    path = save_report(
                        client_id=source.client_id,
                        answer=answer
                    )

                    answer += (
                        "\n\n**Report saved:** "
                        f"`storage/reports/{path.name}`"
                    )

                    answer += (
                        "\nStatus: Draft — human review required."
                    )

                except (OSError, ValueError):

                    answer += (
                        "\n\nThe investigation was verified, "
                        "but the report could not be saved."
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