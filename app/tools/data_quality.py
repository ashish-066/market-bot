from datetime import date, timedelta


def check_date_coverage(rows, start_date, end_date):

    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)

    if start > end:
        raise ValueError("Invalid date range.")

    expected_days = (end - start).days + 1

    available_dates = {
        date.fromisoformat(row["date"])
        for row in rows
        if start <= date.fromisoformat(row["date"]) <= end
    }

    missing_count = expected_days - len(available_dates)

    return {
        "expected_days": expected_days,
        "observed_days": len(available_dates),
        "missing_days": missing_count,
        "all_dates_present": missing_count == 0,

        "note": (
            "Absent dates may indicate missing data or "
            "no recorded activity. Date coverage alone "
            "does not prove every campaign record is complete."
        )
    }
