import json
import re
import sqlite3
from contextlib import closing
from datetime import date
from time import monotonic

from app.data.data_source import DataSource


MAX_INPUT_ROWS = 20000
MAX_OUTPUT_ROWS = 100
MAX_QUERY_LENGTH = 5000
MAX_OUTPUT_BYTES = 100000
QUERY_TIMEOUT = 2

ALLOWED_FUNCTIONS = {
    "sum", "avg", "count", "min", "max",
    "round", "abs", "total", "coalesce",
    "nullif", "lower", "upper", "length",
    "substr", "trim", "date", "strftime",
    "like"
}


def quote_identifier(name):

    return '"' + name.replace('"', '""') + '"'


def run_dynamic_analysis(
    source: DataSource,
    dataset: str,
    start_date: str,
    end_date: str,
    sql: str,
    traffic_scope="all",
    client_id=None
):

    datasets = {
        "campaigns": (
            source.get_campaign_data,
            "ads_campaign_daily.json"
        ),
        "keywords": (
            source.get_keyword_data,
            "ads_keyword_daily.json"
        ),
        "ga4_source_medium": (
            source.get_ga4_source_medium,
            "ga4_source_medium.json"
        ),
        "ga4_landing_pages": (
            source.get_ga4_landing_pages,
            "ga4_landing_page.json"
        )
    }

    if dataset not in datasets:
        raise ValueError("Invalid dataset.")

    loader, filename = datasets[dataset]

    # DataSource enforces client permissions.
    rows = loader(client_id=client_id)

    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    if start > end:
        raise ValueError("Invalid date range.")

    if traffic_scope not in {
        "all",
        "google_ads",
        "organic"
    }:
        raise ValueError("Invalid traffic scope.")

    if (
        not dataset.startswith("ga4_")
        and traffic_scope != "all"
    ):
        raise ValueError(
            "Traffic scope applies only to GA4 datasets."
        )

    sql = sql.strip()

    if len(sql) > MAX_QUERY_LENGTH:
        raise ValueError("SQL query is too long.")

    if not re.match(
        r"^(SELECT|WITH)\b",
        sql,
        re.IGNORECASE
    ):
        raise ValueError("Only read queries are allowed.")

    filtered_rows = []

    for row in rows:

        row_date = date.fromisoformat(row["date"])

        if not start <= row_date <= end:
            continue

        if traffic_scope == "google_ads":

            if (
                row["session_source"] != "google"
                or row["session_medium"] != "cpc"
            ):
                continue

        elif traffic_scope == "organic":

            if row["session_medium"] != "organic":
                continue

        filtered_rows.append(row)

    if len(filtered_rows) > MAX_INPUT_ROWS:
        raise ValueError("Too many input rows.")

    result = {
        "tool": "dynamic_analysis",
        "client_id": source.client_id,
        "dataset": filename,
        "currency": source.get_client_metadata()["currency"],

        "query": {
            "dataset": dataset,
            "start_date": start_date,
            "end_date": end_date,
            "traffic_scope": traffic_scope,
            "sql": sql
        },

        "calculation": sql,
        "has_data": bool(filtered_rows),
        "row_ids": [
            row["row_id"] for row in filtered_rows
        ],
        "input_row_count": len(filtered_rows),

        "note": (
            "Row IDs identify all authorized input records "
            "available to this query."
        ),

        "rows": []
    }

    if not filtered_rows:
        return result

    columns = sorted({
        key for row in filtered_rows for key in row
    })

    column_definitions = ", ".join(
        quote_identifier(column) for column in columns
    )

    placeholders = ", ".join(
        "?" for _ in columns
    )

    read_seen = False

    def authorize(action, arg1, arg2, database, trigger):

        nonlocal read_seen

        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK

        if action == sqlite3.SQLITE_READ:

            if arg1 == "records" and database == "main":
                read_seen = True
                return sqlite3.SQLITE_OK

        if action == sqlite3.SQLITE_FUNCTION:

            if (arg2 or "").lower() in ALLOWED_FUNCTIONS:
                return sqlite3.SQLITE_OK

        return sqlite3.SQLITE_DENY

    try:

        with closing(sqlite3.connect(":memory:")) as conn:

            conn.execute("PRAGMA temp_store = MEMORY")

            conn.execute(
                f"CREATE TABLE records ({column_definitions})"
            )

            conn.executemany(
                f"INSERT INTO records VALUES ({placeholders})",
                [
                    tuple(row.get(column) for column in columns)
                    for row in filtered_rows
                ]
            )

            conn.commit()

            conn.execute("PRAGMA query_only = ON")

            conn.setlimit(
                sqlite3.SQLITE_LIMIT_LENGTH,
                1000000
            )

            conn.set_authorizer(authorize)

            deadline = monotonic() + QUERY_TIMEOUT

            conn.set_progress_handler(
                lambda: int(monotonic() > deadline),
                1000
            )

            cursor = conn.execute(sql)

            if not read_seen:
                raise ValueError(
                    "Query must read authorized records."
                )

            output_columns = [
                column[0] for column in cursor.description
            ]

            if len(output_columns) != len(set(output_columns)):
                raise ValueError(
                    "Query must use unique output column names."
                )

            output_rows = cursor.fetchmany(
                MAX_OUTPUT_ROWS + 1
            )

            if len(output_rows) > MAX_OUTPUT_ROWS:
                raise ValueError(
                    "Query returned too many rows."
                )

            result["rows"] = [
                dict(zip(output_columns, row))
                for row in output_rows
            ]

            encoded = json.dumps(
                result["rows"],
                allow_nan=False
            )

            if len(encoded.encode()) > MAX_OUTPUT_BYTES:
                raise ValueError(
                    "Query result is too large."
                )

            result["columns"] = output_columns
            result["output_row_count"] = len(output_rows)

    except sqlite3.Error as error:

        raise ValueError(
            "Query rejected or execution limit exceeded."
        ) from error

    return result
