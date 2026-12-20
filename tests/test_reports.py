import pytest
from langchain_core.messages import HumanMessage

from app.services.reports import (
    report_requested,
    save_report
)


def test_report_requested():

    messages = [
        HumanMessage(
            content="Draft a report about Search performance."
        )
    ]

    assert report_requested(messages) is True


def test_normal_question():

    messages = [
        HumanMessage(
            content="Why did Search CPA increase?"
        )
    ]

    assert report_requested(messages) is False


def test_latest_message():

    messages = [
        HumanMessage(content="Generate a report."),
        HumanMessage(content="What was the campaign spend?")
    ]

    assert report_requested(messages) is False


def test_save_report(tmp_path):

    answer = (
        "## Executive Summary\n\n"
        "Search CPA increased.\n\n"
        "### Sources\n"
        "- Google Ads campaign metrics [E1]"
    )

    path = save_report(
        client_id="acme",
        answer=answer,
        report_dir=tmp_path
    )

    assert path.exists()
    assert path.suffix == ".md"

    content = path.read_text()

    assert "acme" in content
    assert "Executive Summary" in content
    assert "Sources" in content
    assert "human review required" in content


def test_report_without_sources(tmp_path):

    with pytest.raises(ValueError):

        save_report(
            client_id="acme",
            answer="Unverified performance report.",
            report_dir=tmp_path
        )


def test_unique_report_names(tmp_path):

    answer = (
        "Performance summary\n\n"
        "### Sources\n"
        "- Google Ads"
    )

    first = save_report("acme", answer, tmp_path)
    second = save_report("acme", answer, tmp_path)

    assert first != second
