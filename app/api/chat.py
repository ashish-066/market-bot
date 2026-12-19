import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.sqlite import SqliteSaver

from app.api.schemas import ChatRequest
from app.agent.graph import build_graph
from app.services.sessions import SessionStore
from app.data.data_source import DataSource, ClientAccessError


router = APIRouter()


def sse(event, data):

    return (
        f"event: {event}\n"
        f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    )


@router.post("/chat")
def chat(body: ChatRequest, request: Request):

    app_state = request.app.state

    try:

        source = DataSource(
            authorized_client_id=body.client_id,
            fixtures_dir=app_state.fixtures_dir
        )

        store = SessionStore(app_state.sessions_db)

        session = store.get_or_create(
            body.session_id,
            body.client_id
        )

    except ClientAccessError:

        raise HTTPException(
            status_code=403,
            detail="Access denied: client or session mismatch."
        )

    except FileNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Client or required data not found."
        )

    except ValueError:

        raise HTTPException(
            status_code=400,
            detail="Invalid session or client."
        )

    thread_id = session["thread_id"]

    config = {
        "configurable": {
            "thread_id": thread_id
        },
        "recursion_limit": 50
    }


    def get_redirects():

        with app_state.session_lock:

            return app_state.pending_redirects.pop(
                thread_id,
                []
            )


    def generate():

        owns_session = False

        with app_state.session_lock:

            is_active = (
                thread_id in app_state.active_sessions
            )

            if is_active:

                if body.message.lower() == "resume":

                    accepted = False

                else:

                    queue = app_state.pending_redirects.setdefault(
                        thread_id,
                        []
                    )

                    accepted = len(queue) < 10

                    if accepted:
                        queue.append(body.message)

            else:

                app_state.active_sessions.add(thread_id)
                owns_session = True

        if is_active:

            if accepted:

                yield sse("redirect_accepted", {
                    "message": (
                        "Your instruction has been added "
                        "to the ongoing investigation."
                    ),
                    "session_id": body.session_id
                })

            else:

                yield sse("error", {
                    "message": "Cannot accept additional instructions."
                })

            return

        try:

            yield sse("started", {
                "session_id": body.session_id,
                "client_id": body.client_id
            })

            app_state.checkpoints_db.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            with SqliteSaver.from_conn_string(
                str(app_state.checkpoints_db)
            ) as checkpointer:

                graph = build_graph(
                    source,
                    model=app_state.model,
                    checkpointer=checkpointer,
                    get_redirects=get_redirects
                )

                pending = graph.get_state(config).next

                if pending:

                    if body.message.lower() != "resume":

                        yield sse("error", {
                            "message": (
                                "An unfinished investigation exists. "
                                "Send 'resume' to continue."
                            )
                        })

                        return

                    graph_input = None

                else:

                    graph_input = {
                        "messages": [
                            HumanMessage(content=body.message)
                        ],
                        "rounds": 0
                    }

                while True:

                    final_answer = None

                    for update in graph.stream(
                        graph_input,
                        config=config,
                        stream_mode="updates"
                    ):

                        for node, output in update.items():

                            if not isinstance(output, dict):
                                continue

                            if node == "apply_redirect":

                                if output.get("messages"):

                                    yield sse("redirected", {
                                        "message": (
                                            "New user instructions applied."
                                        )
                                    })

                            elif node == "investigator":

                                for message in output.get("messages", []):

                                    if message.tool_calls:

                                        yield sse("progress", {
                                            "message": "Investigating data.",
                                            "tools": [
                                                call["name"]
                                                for call in message.tool_calls
                                            ]
                                        })

                            elif node == "execute_tools":

                                yield sse("progress", {
                                    "message": (
                                        "Tool execution completed."
                                    )
                                })

                            elif node == "verify_answer":

                                for message in output.get("messages", []):

                                    final_answer = message.content

                    # Check whether a redirect arrived
                    # during the final model call.

                    with app_state.session_lock:

                        redirects = app_state.pending_redirects.pop(
                            thread_id,
                            []
                        )

                        if not redirects:

                            app_state.active_sessions.discard(
                                thread_id
                            )

                            owns_session = False

                    if redirects:

                        yield sse("redirected", {
                            "message": (
                                "Continuing with new instructions."
                            )
                        })

                        graph_input = {
                            "messages": [
                                HumanMessage(content=message)
                                for message in redirects
                            ],
                            "rounds": 0
                        }

                        continue

                    break

                if final_answer is None:

                    yield sse("error", {
                        "message": "No final answer was produced."
                    })

                else:

                    yield sse("answer", {
                        "message": final_answer
                    })

                    yield sse("done", {
                        "session_id": body.session_id
                    })

        except Exception:

            yield sse("error", {
                "message": (
                    "Investigation failed. "
                    "Resend any pending instructions if necessary."
                )
            })

        finally:

            if owns_session:

                with app_state.session_lock:

                    app_state.active_sessions.discard(
                        thread_id
                    )

                    app_state.pending_redirects.pop(
                        thread_id,
                        None
                    )

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )