import csv
import json
from collections import defaultdict
from datetime import datetime

def export_insights(log_path="restock_log.csv", output_path="restock_insights.json"):
    hourly = defaultdict(int)
    store_hits = defaultdict(int)
    sku_hits = defaultdict(int)
    latency_sum = 0
    total_checks = 0

    with open(log_path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_checks += 1
            latency_sum += int(row["latency_ms"])
            status = row["status"].upper()
            if status not in {"AVAILABLE", "IN_STOCK"}:
                continue

            ts = row["ts_local"]
            hour = ts.split(" ")[1].split(":")[0]
            store_id = row["store_id"]
            product_name = row["product_name"]

            hourly[hour] += 1
            store_hits[store_id] += 1
            sku_hits[product_name] += 1

    avg_latency = latency_sum // total_checks if total_checks else 0

    insights = {
        "timestamp": datetime.now().isoformat(),
        "total_checks": total_checks,
        "average_latency_ms": avg_latency,
        "restocks_by_hour": dict(hourly),
        "restocks_by_store": dict(store_hits),
        "restocks_by_product": dict(sku_hits)
    }

    with open(output_path, "w") as f:
        json.dump(insights, f, indent=2)

    print(f"✅ Exported insights to {output_path}")

if __name__ == "__main__":
    export_insights()