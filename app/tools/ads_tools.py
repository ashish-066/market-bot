from collections import defaultdict
from datetime import date
from math import fsum

from app.data.data_source import DataSource


def calculate_metrics(rows):

    spend = fsum(row["cost"] for row in rows)
    conversions = fsum(row["conversions"] for row in rows)

    return {
        "spend": round(spend, 2),
        "impressions": sum(row["impressions"] for row in rows),
        "clicks": sum(row["clicks"] for row in rows),
        "conversions": round(conversions, 2),
        "cost_per_conversion": (
            round(spend / conversions, 2)
            if conversions > 0 else None
        ),
        "row_count": len(rows),
        "row_ids": [row["row_id"] for row in rows]
    }


def get_campaign_metrics(
    source: DataSource,
    start_date: str,
    end_date: str,
    campaign_type=None,
    campaign_name=None,
    device=None,
    group_by=None,
    client_id=None
):

    rows = source.get_campaign_data(client_id=client_id)

    if date.fromisoformat(start_date) > date.fromisoformat(end_date):
        raise ValueError("Start date cannot be after end date.")

    allowed_groups = {
        "campaign_name",
        "campaign_id",
        "campaign_type",
        "device",
        "date"
    }

    if group_by is not None and group_by not in allowed_groups:
        raise ValueError("Invalid grouping field.")

    filtered_rows = []

    for row in rows:

        if not start_date <= row["date"] <= end_date:
            continue

        if campaign_type and row["campaign_type"] != campaign_type:
            continue

        if campaign_name and row["campaign_name"] != campaign_name:
            continue

        if device and row["device"] != device:
            continue

        filtered_rows.append(row)

    result = {
        "tool": "get_campaign_metrics",
        "client_id": source.client_id,
        "currency": source.get_client_metadata()["currency"],
        "dataset": "ads_campaign_daily.json",

        "query": {
            "start_date": start_date,
            "end_date": end_date,
            "campaign_type": campaign_type,
            "campaign_name": campaign_name,
            "device": device,
            "group_by": group_by
        },

        "calculation": {
            "spend": "sum(cost)",
            "conversions": "sum(conversions)",
            "cost_per_conversion": "sum(cost) / sum(conversions)",
            "clicks": "sum(clicks)",
            "impressions": "sum(impressions)"
        },

        "has_data": bool(filtered_rows),
        "totals": calculate_metrics(filtered_rows)
    }

    if group_by:

        groups = defaultdict(list)

        for row in filtered_rows:
            groups[row[group_by]].append(row)

        result["groups"] = {
            key: calculate_metrics(records)
            for key, records in groups.items()
        }

    return result

def get_keyword_metrics(
    source: DataSource,
    start_date: str,
    end_date: str,
    campaign_name=None,
    keyword=None,
    match_type=None,
    device=None,
    group_by=None,
    client_id=None
):

    rows = source.get_keyword_data(client_id=client_id)

    if date.fromisoformat(start_date) > date.fromisoformat(end_date):
        raise ValueError("Invalid date range.")

    allowed_groups = {
        "keyword",
        "campaign_name",
        "match_type",
        "device",
        "date"
    }

    if group_by is not None and group_by not in allowed_groups:
        raise ValueError("Invalid grouping field.")

    keyword_field = "keyword"

    if rows and "keyword" not in rows[0]:
        if "keyword_text" in rows[0]:
            keyword_field = "keyword_text"
        else:
            raise ValueError("Keyword field not found.")

    filtered_rows = []

    for row in rows:

        if not start_date <= row["date"] <= end_date:
            continue

        if campaign_name and row["campaign_name"] != campaign_name:
            continue

        if keyword and row[keyword_field] != keyword:
            continue

        if match_type and row["match_type"] != match_type:
            continue

        if device and row["device"] != device:
            continue

        filtered_rows.append(row)

    result = {
        "tool": "get_keyword_metrics",
        "client_id": source.client_id,
        "currency": source.get_client_metadata()["currency"],
        "dataset": "ads_keyword_daily.json",

        "query": {
            "start_date": start_date,
            "end_date": end_date,
            "campaign_name": campaign_name,
            "keyword": keyword,
            "match_type": match_type,
            "device": device,
            "group_by": group_by
        },

        "calculation": {
            "spend": "sum(cost)",
            "conversions": "sum(conversions)",
            "cost_per_conversion": "sum(cost) / sum(conversions)",
            "clicks": "sum(clicks)",
            "impressions": "sum(impressions)"
        },

        "has_data": bool(filtered_rows),
        "totals": calculate_metrics(filtered_rows)
    }

    if group_by:

        groups = defaultdict(list)

        field = keyword_field if group_by == "keyword" else group_by

        for row in filtered_rows:
            groups[row[field]].append(row)

        result["groups"] = {
            key: calculate_metrics(records)
            for key, records in groups.items()
        }

    return result