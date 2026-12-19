from datetime import date, timedelta

from langchain_core.tools import tool

from app.data.data_source import DataSource
from app.tools import ads_tools
from app.tools import ga4_tools
from app.tools import change_history_tools
from app.tools import analysis_tools
from app.security.sandbox import run_dynamic_analysis


def build_tools(source: DataSource):

    @tool
    def client_metadata(client_id: str | None = None) -> dict:
        """Get authorized client metadata and reference reporting periods."""

        metadata = source.get_client_metadata(client_id=client_id)

        data_end = date.fromisoformat(metadata["data_end"])

        last_sunday = data_end - timedelta(
            days=(data_end.weekday() + 1) % 7
        )

        last_monday = last_sunday - timedelta(days=6)

        return {
            "metadata": metadata,

            "last_week": {
                "start": last_monday.isoformat(),
                "end": last_sunday.isoformat()
            },

            "week_before": {
                "start": (
                    last_monday - timedelta(days=7)
                ).isoformat(),

                "end": (
                    last_sunday - timedelta(days=7)
                ).isoformat()
            }
        }


    @tool
    def campaign_metrics(
        start_date: str,
        end_date: str,
        campaign_type: str | None = None,
        campaign_name: str | None = None,
        device: str | None = None,
        group_by: str | None = None,
        client_id: str | None = None
    ) -> dict:
        """Get Google Ads spend, conversions, CPA, clicks and impressions.
        Group by campaign_name, campaign_id, campaign_type, device or date.
        Dates must use YYYY-MM-DD.
        """

        return ads_tools.get_campaign_metrics(
            source=source,
            start_date=start_date,
            end_date=end_date,
            campaign_type=campaign_type,
            campaign_name=campaign_name,
            device=device,
            group_by=group_by,
            client_id=client_id
        )


    @tool
    def keyword_metrics(
        start_date: str,
        end_date: str,
        campaign_name: str | None = None,
        keyword: str | None = None,
        match_type: str | None = None,
        device: str | None = None,
        group_by: str | None = None,
        client_id: str | None = None
    ) -> dict:
        """Investigate keyword performance.
        Group by keyword, campaign_name, match_type, device or date.
        """

        return ads_tools.get_keyword_metrics(
            source=source,
            start_date=start_date,
            end_date=end_date,
            campaign_name=campaign_name,
            keyword=keyword,
            match_type=match_type,
            device=device,
            group_by=group_by,
            client_id=client_id
        )


    @tool
    def account_change_history(
        start_date: str,
        end_date: str,
        change_type: str | None = None,
        client_id: str | None = None
    ) -> dict:
        """Retrieve account modifications within a date range using
        the client's local timezone. Includes timestamps and event IDs.
        """

        return change_history_tools.get_change_history(
            source=source,
            start_date=start_date,
            end_date=end_date,
            change_type=change_type,
            client_id=client_id
        )


    @tool
    def ga4_metrics(
        start_date: str,
        end_date: str,
        dataset: str = "source_medium",
        traffic_source: str | None = None,
        medium: str | None = None,
        landing_page: str | None = None,
        traffic_scope: str = "all",
        group_by: str | None = None,
        client_id: str | None = None
    ) -> dict:
        """Get GA4 sessions, key event conversions and revenue.
        Dataset: source_medium or landing_page.
        Traffic scope: all, google_ads or organic.
        """

        return ga4_tools.get_ga4_metrics(
            source=source,
            start_date=start_date,
            end_date=end_date,
            dataset=dataset,
            traffic_source=traffic_source,
            medium=medium,
            landing_page=landing_page,
            traffic_scope=traffic_scope,
            group_by=group_by,
            client_id=client_id
        )


    @tool
    def compare_performance(
        previous_start: str,
        previous_end: str,
        current_start: str,
        current_end: str,
        campaign_type: str | None = None,
        campaign_name: str | None = None,
        group_by: str = "campaign_name",
        client_id: str | None = None
    ) -> dict:
        """Compare CPA between periods and quantify spend and conversion
        contributions by campaign_name, campaign_id, device or campaign_type.
        Contributions are mathematical, not causal evidence.
        """

        return analysis_tools.compare_campaign_performance(
            source=source,
            previous_start=previous_start,
            previous_end=previous_end,
            current_start=current_start,
            current_end=current_end,
            campaign_type=campaign_type,
            campaign_name=campaign_name,
            group_by=group_by,
            client_id=client_id
        )


    @tool
    def ads_ga4_comparison(
        start_date: str,
        end_date: str,
        client_id: str | None = None
    ) -> dict:
        """Compare Google Ads conversions with GA4 Google/CPC conversions
        and report discrepancies with source evidence.
        """

        return analysis_tools.compare_ads_ga4(
            source=source,
            start_date=start_date,
            end_date=end_date,
            client_id=client_id
        )


    @tool
    def dynamic_analysis(
        dataset: str,
        start_date: str,
        end_date: str,
        sql: str,
        traffic_scope: str = "all",
        client_id: str | None = None
    ) -> dict:
        """
        Execute read-only SQL against authorized marketing data.

        Use this tool for analytical questions that cannot be answered
        using existing predefined tools.

        Available datasets:
        campaigns, keywords, ga4_source_medium, ga4_landing_pages.

        The SQL table is always named records.

        Campaign and keyword fields include date, campaign_name,
        impressions, clicks, cost, conversions and device.
        Campaign fields also include campaign_type.
        Search campaign_type is SEARCH.

        GA4 fields include date, session_source, session_medium,
        sessions, key_event_conversions and purchase_revenue.

        GA4 traffic scopes: all, google_ads, organic.

        Only read-only SQL queries are permitted.
        Use unique aliases for calculated columns.
        """

        return run_dynamic_analysis(
            source=source,
            dataset=dataset,
            start_date=start_date,
            end_date=end_date,
            sql=sql,
            traffic_scope=traffic_scope,
            client_id=client_id
        )


    return [
        client_metadata,
        campaign_metrics,
        keyword_metrics,
        account_change_history,
        ga4_metrics,
        compare_performance,
        ads_ga4_comparison,
        dynamic_analysis
    ]
