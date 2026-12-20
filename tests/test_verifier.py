import pytest

from langchain_core.messages import ToolMessage

from app.services.verifier import (
    verify_and_render,
    VerificationError
)


def evidence():

    return [
        ToolMessage(
            content="""
            {
                "tool": "campaign_metrics",
                "dataset": "ads_campaign_daily.json",
                "totals": {
                    "cost_per_conversion": 17.79,
                    "row_ids": ["row-001"]
                }
            }
            """,
            tool_call_id="test-call"
        )
    ]


def test_correct_reference():

    draft = (
        "The CPA was "
        "$[[test-call|/totals/cost_per_conversion]]."
    )

    answer = verify_and_render(
        draft,
        evidence()
    )

    assert "$17.79" in answer
    assert "row-001" in answer


def test_invented_number():

    with pytest.raises(VerificationError):

        verify_and_render(
            "The CPA was $99.99.",
            evidence()
        )


def test_invalid_evidence_id():

    with pytest.raises(VerificationError):

        verify_and_render(
            "CPA was [[fake-call|/totals/cost_per_conversion]].",
            evidence()
        )


def test_invalid_evidence_path():

    with pytest.raises(VerificationError):

        verify_and_render(
            "CPA was [[test-call|/unknown_field]].",
            evidence()
        )
