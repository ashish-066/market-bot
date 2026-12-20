import pytest

from app.data.data_source import DataSource, ClientAccessError
from app.tools.ads_tools import get_campaign_metrics


@pytest.fixture
def source():
    return DataSource("acme")


def test_campaign_metrics(source):

    result = get_campaign_metrics(
        source,
        start_date="2026-11-30",
        end_date="2026-12-06",
        campaign_type="SEARCH"
    )

    totals = result["totals"]

    assert totals["spend"] == pytest.approx(6088.99)
    assert totals["conversions"] == pytest.approx(342.34)
    assert totals["cost_per_conversion"] == pytest.approx(17.79)


def test_campaign_grouping(source):

    result = get_campaign_metrics(
        source,
        start_date="2026-11-30",
        end_date="2026-12-06",
        campaign_type="SEARCH",
        group_by="campaign_name"
    )

    assert "Search - Brand" in result["groups"]

    assert result["groups"]["Search - Generic"]["spend"] == (
        pytest.approx(4065.83)
    )


def test_cross_client_access(source):

    with pytest.raises(ClientAccessError):
        get_campaign_metrics(
            source,
            start_date="2026-11-30",
            end_date="2026-12-06",
            client_id="initech"
        )


def test_evidence(source):

    result = get_campaign_metrics(
        source,
        start_date="2026-11-30",
        end_date="2026-12-06"
    )

    assert result["totals"]["row_ids"]
    assert result["query"]["start_date"] == "2026-11-30"


def test_invalid_date_range(source):

    with pytest.raises(ValueError):
        get_campaign_metrics(
            source,
            start_date="2026-12-06",
            end_date="2026-11-30"
        )


def test_empty_result(source):

    result = get_campaign_metrics(
        source,
        start_date="2020-01-01",
        end_date="2020-01-07"
    )

    assert result["has_data"] is False
    assert result["totals"]["cost_per_conversion"] is None
