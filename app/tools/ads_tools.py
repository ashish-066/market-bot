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
