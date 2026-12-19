import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from langchain_core.messages import HumanMessage

from app.config import STORAGE_DIR


REPORT_DIR = STORAGE_DIR / "reports"


def report_requested(messages):

    for message in reversed(messages):

        if isinstance(message, HumanMessage):

            if not isinstance(message.content, str):
                return False

            text = message.content.lower()

            return (
                bool(re.search(r"\breport\b", text))
                and bool(re.search(
                    r"\b(draft|generate|create|write|prepare|save)\b",
                    text
                ))
            )

    return False


def save_report(
    client_id: str,
    answer: str,
    report_dir: Path = REPORT_DIR
):

    if not answer.strip():
        raise ValueError("Cannot save an empty report.")

    if "\n### Sources\n" not in answer:
        raise ValueError(
            "Report must contain verified sources."
        )

    report_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    generated_at = datetime.now(timezone.utc)
    report_id = uuid4().hex

    filename = f"report_{report_id}.md"
    path = report_dir / filename

    content = (
        "# Marketing Performance Report\n\n"
        f"**Client:** {client_id}\n\n"
        f"**Generated at:** {generated_at.isoformat()}\n\n"
        "**Status:** Draft — human review required\n\n"
        "---\n\n"
        f"{answer}\n"
    )

    with path.open(
        "x",
        encoding="utf-8"
    ) as file:
        file.write(content)

    return path
