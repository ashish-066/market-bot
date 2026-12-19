import pytest

from app.data.data_source import (
    DataSource,
    ClientAccessError
)
from app.security.sandbox import run_dynamic_analysis


def execute(sql, client_id=None):

    return run_dynamic_analysis(
        source=DataSource("acme"),
        dataset="campaigns",
        start_date="2026-11-30",
        end_date="2026-12-06",
        sql=sql,
        client_id=client_id
    )


def test_valid_query():

    result = execute("""
        SELECT ROUND(
            SUM(cost) / NULLIF(SUM(conversions), 0),
            2
        ) AS cpa
        FROM records
        WHERE campaign_type = 'SEARCH'
    """)

    assert result["rows"][0]["cpa"] == 17.79
    assert result["has_data"] is True
    assert result["row_ids"]


@pytest.mark.parametrize("sql", [
    "DROP TABLE records",
    "DELETE FROM records",
    "UPDATE records SET cost = 0",
    "ATTACH DATABASE 'other.db' AS other",
    "SELECT * FROM sqlite_master",
    "SELECT load_extension('test')",
    "SELECT readfile('/etc/passwd')",
    "SELECT * FROM records; DROP TABLE records",
    "WITH x AS (SELECT 1) DELETE FROM records"
])
def test_unsafe_queries(sql):

    with pytest.raises(ValueError):
        execute(sql)


def test_cross_client_access():

    with pytest.raises(ClientAccessError):
        execute(
            "SELECT * FROM records",
            client_id="initech"
        )


def test_query_without_dataset():

    with pytest.raises(ValueError):
        execute("SELECT 999 AS fabricated_metric")


def test_output_limit():

    source = DataSource("acme")

    with pytest.raises(ValueError):
        run_dynamic_analysis(
            source=source,
            dataset="campaigns",
            start_date="2026-10-12",
            end_date="2026-12-06",
            sql="SELECT * FROM records"
        )
