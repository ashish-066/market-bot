import json
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "fixtures")
only_client = sys.argv[2] if len(sys.argv) > 2 else None


def get_rows(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list):
                return value
    return []


for client in sorted(p for p in root.iterdir() if p.is_dir()):
    if only_client and client.name != only_client:
        continue
    print(f"\n{'=' * 10} {client.name} {'=' * 10}")

    for f in sorted(client.glob("*.json")):
        data = json.loads(f.read_text())
        print(f"\n--- {f.name} ---")

        if f.name == "meta.json":
            print(json.dumps(data, indent=2))
            continue

        rows = get_rows(data)
        print("rows:", len(rows))
        if not rows:
            continue

        print("fields:", list(rows[0].keys()))
        print("sample:", json.dumps(rows[0]))

        dates = [r["date"] for r in rows if r.get("date")]
        if dates:
            print("date range:", min(dates), "to", max(dates))

        ids = [r.get("row_id") or r.get("change_event_id") for r in rows]
        print("ids unique:", len(ids) == len(set(ids)))

        for key in rows[0].keys():
            if key in ("row_id", "change_event_id", "date", "timestamp_utc"):
                continue
            values = {r.get(key) for r in rows}
            if all(isinstance(v, str) or v is None for v in values) and len(values) <= 25:
                print(f"distinct {key}:", sorted(v for v in values if v is not None))
