import csv
from collections import defaultdict
from datetime import datetime

def analyze_log(log_path="restock_log.csv"):
    hourly = defaultdict(int)
    store_hits = defaultdict(int)
    sku_hits = defaultdict(int)

    with open(log_path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            status = row["status"].upper()
            if status not in {"AVAILABLE", "IN_STOCK"}:
                continue

            ts = row["ts_local"]
            hour = ts.split(" ")[1].split(":")[0]
            store_id = row["store_id"]
            item_id = row["item_id"]
            product_name = row["product_name"]

            hourly[hour] += 1
            store_hits[store_id] += 1
            sku_hits[product_name] += 1

    print("🕒 Restocks by Hour:")
    for h in sorted(hourly):
        print(f"{h}:00 → {hourly[h]}")

    print("\n🏪 Restocks by Store:")
    for store, count in sorted(store_hits.items(), key=lambda x: x[1], reverse=True):
        print(f"Store {store}: {count}")

    print("\n📦 Restocks by Product:")
    for sku, count in sorted(sku_hits.items(), key=lambda x: x[1], reverse=True):
        print(f"{sku}: {count}")

if __name__ == "__main__":
    analyze_log()