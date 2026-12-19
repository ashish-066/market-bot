from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.data.data_source import DataSource


def get_change_history(
    source: DataSource,
    start_date: str,
    end_date: str,
    change_type=None,
    client_id=None
):

    rows = source.get_change_history(client_id=client_id)

    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    if start > end:
        raise ValueError("Invalid date range.")

    metadata = source.get_client_metadata()
    timezone = ZoneInfo(metadata["timezone"])

    events = []

    for row in rows:

        utc_time = datetime.fromisoformat(
            row["timestamp_utc"].replace("Z", "+00:00")
        )

        if utc_time.tzinfo is None:
            raise ValueError("Change event has no timezone.")

        local_time = utc_time.astimezone(timezone)

        if not start <= local_time.date() <= end:
            continue

        if change_type and row["change_type"] != change_type:
            continue

        event = {
            **row,
            "timestamp_local": local_time.isoformat(),
            "local_date": local_time.date().isoformat()
        }

        events.append(event)

    events.sort(
        key=lambda event: datetime.fromisoformat(
            event["timestamp_utc"].replace("Z", "+00:00")
        )
    )

    return {
        "tool": "get_change_history",
        "client_id": source.client_id,
        "dataset": "ads_change_history.json",
        "timezone": metadata["timezone"],

        "query": {
            "start_date": start_date,
            "end_date": end_date,
            "change_type": change_type
        },

        "has_data": bool(events),
        "event_count": len(events),
        "events": events,

        "change_event_ids": [
            event["change_event_id"]
            for event in events
        ]
    }
