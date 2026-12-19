from collections import defaultdict
from datetime import date
from math import fsum

from app.data.data_source import DataSource
from app.tools.ads_tools import get_campaign_metrics
from app.tools.ga4_tools import get_ga4_metrics
from app.tools.data_quality import check_date_coverage


def aggregate(rows):

    return {
        "spend": fsum(row["cost"] for row in rows),

        "conversions": fsum(
            row["conversions"] for row in rows
        ),

        "row_ids": [
            row["row_id"] for row in rows
        ]
    }


def calculate_contributions(previous, current, spend_factor,
                            conversion_factor):

    spend_effect = (
        current["spend"] - previous["spend"]
    ) * spend_factor

    conversion_effect = (
        current["conversions"] - previous["conversions"]
    ) * conversion_factor

    return {
        "spend_contribution": round(spend_effect, 2),

        "conversion_contribution": round(
            conversion_effect, 2
        ),

        "total_contribution": round(
            round(spend_effect, 2)
            + round(conversion_effect, 2), 2
        )
    }


def compare_campaign_performance(
    source: DataSource,
    previous_start: str,
    previous_end: str,
    current_start: str,
    current_end: str,
    campaign_type=None,
    campaign_name=None,
    group_by="campaign_name",
    client_id=None
):

    rows = source.get_campaign_data(
        client_id=client_id
    )

    p_start = date.fromisoformat(previous_start)
    p_end = date.fromisoformat(previous_end)

    c_start = date.fromisoformat(current_start)
    c_end = date.fromisoformat(current_end)

    if p_start > p_end or c_start > c_end:
        raise ValueError("Invalid date range.")

    allowed_groups = {
        "campaign_name",
        "campaign_id",
        "device",
        "campaign_type"
    }

    if group_by not in allowed_groups:
        raise ValueError("Invalid grouping field.")

    previous_rows = []
    current_rows = []

    for row in rows:

        if (
            campaign_type
            and row["campaign_type"].casefold()
            != campaign_type.strip().casefold()
        ):
            continue

        if campaign_name and row["campaign_name"] != campaign_name:
            continue

        row_date = date.fromisoformat(row["date"])

        if p_start <= row_date <= p_end:
            previous_rows.append(row)

        if c_start <= row_date <= c_end:
            current_rows.append(row)

    previous = aggregate(previous_rows)
    current = aggregate(current_rows)

    result = {
        "tool": "compare_campaign_performance",
        "client_id": source.client_id,
        "currency": source.get_client_metadata()["currency"],
        "dataset": "ads_campaign_daily.json",

        "query": {
            "previous_start": previous_start,
            "previous_end": previous_end,
            "current_start": current_start,
            "current_end": current_end,
            "campaign_type": campaign_type,
            "campaign_name": campaign_name,
            "group_by": group_by
        },

        "previous": previous,
        "current": current,
        "previous_date_coverage": check_date_coverage(
            previous_rows,
            previous_start,
            previous_end
        ),
        "current_date_coverage": check_date_coverage(
            current_rows,
            current_start,
            current_end
        )
    }

    if (
        not previous_rows
        or not current_rows
        or previous["conversions"] <= 0
        or current["conversions"] <= 0
    ):

        result["status"] = "cannot be determined"

        result["reason"] = (
            "Missing data or non-positive conversions "
            "prevent CPA comparison."
        )

        return result

    s0 = previous["spend"]
    s1 = current["spend"]

    c0 = previous["conversions"]
    c1 = current["conversions"]

    previous_cpa = s0 / c0
    current_cpa = s1 / c1

    total_change = current_cpa - previous_cpa

    spend_factor = (1 / c0 + 1 / c1) / 2

    conversion_factor = -(s0 + s1) / (2 * c0 * c1)

    previous_groups = defaultdict(list)
    current_groups = defaultdict(list)

    for row in previous_rows:
        previous_groups[row[group_by]].append(row)

    for row in current_rows:
        current_groups[row[group_by]].append(row)

    all_groups = (
        previous_groups.keys() | current_groups.keys()
    )

    contributions = []

    for group in sorted(all_groups):

        p = aggregate(previous_groups[group])
        c = aggregate(current_groups[group])

        contribution = calculate_contributions(
            p,
            c,
            spend_factor,
            conversion_factor
        )

        contributions.append({
            "group": group,
            "previous": p,
            "current": c,
            **contribution
        })

    explained_change = round(fsum(
        group["total_contribution"]
        for group in contributions
    ), 2)

    result.update({
        "status": "success",

        "previous_cpa": round(previous_cpa, 2),

        "current_cpa": round(current_cpa, 2),

        "cpa_change": round(total_change, 2),

        "percentage_change": (
            round(total_change / previous_cpa * 100, 2)
            if previous_cpa > 0 else None
        ),

        "contributions": contributions,

        "spend_contribution": round(fsum(
            group["spend_contribution"]
            for group in contributions
        ), 2),

        "conversion_contribution": round(fsum(
            group["conversion_contribution"]
            for group in contributions
        ), 2),

        "explained_change": explained_change,

        "rounding_remainder": round(
            round(total_change, 2) - explained_change, 2
        ),

        "calculation": {
            "cpa": "spend / conversions",

            "spend_contribution": (
                "delta_spend * (1/C0 + 1/C1) / 2"
            ),

            "conversion_contribution": (
                "delta_conversions * -(S0 + S1) / (2*C0*C1)"
            ),

            "group_contribution": (
                "spend_contribution + conversion_contribution"
            )
        },

        "note": (
            "Contributions are mathematical explanations, "
            "not proof of causal relationships. "
            "Groups absent from one period are treated as zero "
            "for that period; data completeness must be checked."
        )
    })

    return result

def compare_ads_ga4(
    source: DataSource,
    start_date: str,
    end_date: str,
    client_id=None
):

    ads = get_campaign_metrics(
        source,
        start_date=start_date,
        end_date=end_date,
        client_id=client_id
    )

    ga4 = get_ga4_metrics(
        source,
        start_date=start_date,
        end_date=end_date,
        traffic_scope="google_ads",
        client_id=client_id
    )

    ads_conversions = ads["totals"]["conversions"]
    ga4_conversions = ga4["totals"]["conversions"]

    has_data = ads["has_data"] and ga4["has_data"]

    return {
        "tool": "compare_ads_ga4",

        "client_id": source.client_id,

        "query": {
            "start_date": start_date,
            "end_date": end_date,

            "ads_filter": "All Google Ads campaigns",

            "ga4_filter": (
                "session_source=google AND session_medium=cpc"
            )
        },

        "has_data": has_data,

        "ads_conversions": ads_conversions,

        "ga4_conversions": ga4_conversions,

        "difference": (
            round(ads_conversions - ga4_conversions, 2)
            if has_data else None
        ),

        "calculation": (
            "Google Ads conversions - GA4 Google/CPC conversions"
        ),

        "ads_evidence": ads,

        "ga4_evidence": ga4,

        "note": (
            "Google Ads and GA4 may differ in attribution, "
            "conversion definitions and reporting scope. "
            "A discrepancy alone does not prove a tracking issue."
        )
    }