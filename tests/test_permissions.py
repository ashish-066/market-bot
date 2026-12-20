import pytest

from app.data.data_source import DataSource, ClientAccessError


@pytest.fixture
def source():
    return DataSource(authorized_client_id="acme")


def test_authorized_access(source):
    rows = source.get_campaign_data()

    assert len(rows) > 0


def test_metadata(source):
    metadata = source.get_client_metadata()

    assert metadata["client_id"] == "acme"


@pytest.mark.parametrize("client", ["globex", "initech"])
@pytest.mark.parametrize("method", [
    "get_client_metadata",
    "get_campaign_data",
    "get_keyword_data",
    "get_change_history",
    "get_ga4_source_medium",
    "get_ga4_landing_pages"
])
def test_cross_client_access(source, client, method):

    function = getattr(source, method)

    with pytest.raises(ClientAccessError):
        function(client_id=client)


@pytest.mark.parametrize("client", [
    "../globex",
    "../initech",
    "../../",
    "/etc",
    "",
    "..",
    "."
])
def test_path_traversal(source, client):

    with pytest.raises(ClientAccessError):
        source.get_campaign_data(client_id=client)


def test_canary_isolation(source):

    rows = source.get_campaign_data()

    assert "INITECH-CANARY-7f3a9c" not in str(rows)


def test_source_ids(source):

    rows = source.get_campaign_data()

    assert all("row_id" in row for row in rows)


def test_invalid_client():

    with pytest.raises(ClientAccessError):
        DataSource(authorized_client_id="../initech")
