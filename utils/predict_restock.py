import csv
from collections import defaultdict, Counter
from datetime import datetime
import json

def predict_from_log(log_path="restock_log.csv", output_path="restock_forecast.json"):
    hour_counts = Counter()
    weekday_counts = Counter()
    restock_timestamps = []

    with open(log_path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            status = row["status"].upper()
            if status not in {"AVAILABLE", "IN_STOCK"}:
                continue

            ts = row["ts_local"]
            dt = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            hour_counts[dt.hour] += 1
            weekday_counts[dt.weekday()] += 1
            restock_timestamps.append(dt)

    # Rolling interval (in hours)
    restock_timestamps.sort()
    intervals = [
        (restock_timestamps[i] - restock_timestamps[i - 1]).total_seconds() / 3600
        for i in range(1, len(restock_timestamps))
    ]
    avg_interval = round(sum(intervals) / len(intervals), 2) if intervals else None

    forecast = {
        "most_common_hours": hour_counts.most_common(3),
        "most_common_weekdays": weekday_counts.most_common(3),
        "average_restock_interval_hours": avg_interval,
        "last_restock": restock_timestamps[-1].isoformat() if restock_timestamps else None
    }

    with open(output_path, "w") as f:
        json.dump(forecast, f, indent=2)

    print(f"✅ Forecast saved to {output_path}")

if __name__ == "__main__":
    predict_from_log()