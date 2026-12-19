from collections import defaultdict
from datetime import date
from math import fsum

from app.data.data_source import DataSource
from app.tools.data_quality import check_date_coverage


def calculate_ga4_metrics(rows):

    sessions = sum(row["sessions"] for row in rows)

    conversions = fsum(
        row["key_event_conversions"] for row in rows
    )

    revenue = fsum(
        row["purchase_revenue"] for row in rows
    )

    return {
        "sessions": sessions,
        "conversions": round(conversions, 2),
        "revenue": round(revenue, 2),

        "conversion_rate": (
            round(conversions / sessions * 100, 2)
            if sessions > 0 else None
        ),

        "row_count": len(rows),

        "row_ids": [
            row["row_id"] for row in rows
        ]
    }


def get_ga4_metrics(
    source: DataSource,
    start_date: str,
    end_date: str,
    dataset="source_medium",
    traffic_source=None,
    medium=None,
    landing_page=None,
    traffic_scope="all",
    group_by=None,
    client_id=None
):

    if dataset == "source_medium":

        rows = source.get_ga4_source_medium(
            client_id=client_id
        )

        filename = "ga4_source_medium.json"

    elif dataset == "landing_page":

        rows = source.get_ga4_landing_pages(
            client_id=client_id
        )

        filename = "ga4_landing_page.json"

    else:
        raise ValueError("Invalid GA4 dataset.")

    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    if start > end:
        raise ValueError("Invalid date range.")

    allowed_scopes = {
        "all",
        "google_ads",
        "organic"
    }

    if traffic_scope not in allowed_scopes:
        raise ValueError("Invalid traffic scope.")

    allowed_groups = {
        "session_source",
        "session_medium",
        "source_medium",
        "date"
    }

    if dataset == "landing_page":
        allowed_groups.add("landing_page")

    if group_by is not None and group_by not in allowed_groups:
        raise ValueError("Invalid grouping field.")

    if landing_page is not None and dataset != "landing_page":
        raise ValueError(
            "Landing page filter requires landing page dataset."
        )

    filtered_rows = []

    for row in rows:

        row_date = date.fromisoformat(row["date"])

        if not start <= row_date <= end:
            continue

        if traffic_source and row["session_source"] != traffic_source:
            continue

        if medium and row["session_medium"] != medium:
            continue

        if landing_page and row["landing_page"] != landing_page:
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

    result = {
        "tool": "get_ga4_metrics",
        "client_id": source.client_id,
        "currency": source.get_client_metadata()["currency"],
        "dataset": filename,

        "query": {
            "start_date": start_date,
            "end_date": end_date,
            "traffic_source": traffic_source,
            "medium": medium,
            "landing_page": landing_page,
            "traffic_scope": traffic_scope,
            "group_by": group_by
        },

        "scope_definition": {
            "all": "All traffic",
            "google_ads": "session_source=google AND session_medium=cpc",
            "organic": "session_medium=organic"
        }[traffic_scope],

        "calculation": {
            "sessions": "sum(sessions)",
            "conversions": "sum(key_event_conversions)",
            "revenue": "sum(purchase_revenue)",
            "conversion_rate": (
                "sum(key_event_conversions) / sum(sessions) * 100"
            )
        },

        "has_data": bool(filtered_rows),
        "date_coverage": check_date_coverage(
            filtered_rows,
            start_date,
            end_date
        ),

        "totals": calculate_ga4_metrics(filtered_rows)
    }

    if group_by:

        groups = defaultdict(list)

        for row in filtered_rows:

            if group_by == "source_medium":

                key = (
                    row["session_source"],
                    row["session_medium"]
                )

            else:
                key = row[group_by]

            groups[key].append(row)

        result["groups"] = []

        for key, records in groups.items():

            if group_by == "source_medium":

                dimension = {
                    "session_source": key[0],
                    "session_medium": key[1]
                }

            else:
                dimension = {group_by: key}

            result["groups"].append({
                "dimension": dimension,
                "metrics": calculate_ga4_metrics(records)
            })

    return result
