from pathlib import Path
from threading import Lock

from fastapi import FastAPI

from app.config import (
    FIXTURES_DIR,
    SESSIONS_DB,
    CHECKPOINTS_DB
)

from app.api.chat import router


def create_app(
    fixtures_dir=FIXTURES_DIR,
    sessions_db=SESSIONS_DB,
    checkpoints_db=CHECKPOINTS_DB,
    model=None
):

    app = FastAPI(
        title="Marketing Investigation Agent",
        version="1.0.0"
    )

    app.state.fixtures_dir = Path(fixtures_dir)
    app.state.sessions_db = Path(sessions_db)
    app.state.checkpoints_db = Path(checkpoints_db)

    app.state.model = model
    app.state.pending_redirects = {}
    app.state.active_sessions = set()
    app.state.session_lock = Lock()

    app.include_router(router)

    @app.get("/health")
    def health():

        return {
            "status": "healthy"
        }

    return app


app = create_app()
