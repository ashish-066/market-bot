import sqlite3

from pathlib import Path
from uuid import uuid4
from contextlib import closing

from app.config import SESSIONS_DB
from app.data.data_source import ClientAccessError


class SessionStore:

    def __init__(self, db_path=SESSIONS_DB):

        self.db_path = Path(db_path)

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.initialize()

    def initialize(self):

        with closing(sqlite3.connect(self.db_path)) as conn:

            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    client_id TEXT NOT NULL,
                    thread_id TEXT NOT NULL UNIQUE,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()

    def get_or_create(self, session_id, client_id):

        if not session_id or not client_id:
            raise ValueError("Session ID and client ID required.")

        with closing(sqlite3.connect(self.db_path)) as conn:

            with conn:

                conn.execute("BEGIN IMMEDIATE")

                conn.execute("""
                    INSERT INTO sessions (
                        session_id,
                        client_id,
                        thread_id
                    )
                    VALUES (?, ?, ?)
                    ON CONFLICT(session_id) DO NOTHING
                """, (
                    session_id,
                    client_id,
                    str(uuid4())
                ))

                session = conn.execute("""
                    SELECT session_id, client_id, thread_id
                    FROM sessions
                    WHERE session_id = ?
                """, (session_id,)).fetchone()

                if session[1] != client_id:

                    raise ClientAccessError(
                        "Session belongs to another client."
                    )

                return {
                    "session_id": session[0],
                    "client_id": session[1],
                    "thread_id": session[2]
                }
