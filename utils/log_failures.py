import json
from datetime import datetime

LOG_PATH = "restock_failures.json"

def log_failure(store_id, item_id, product_name, reason):
    try:
        with open(LOG_PATH, "r") as f:
            failures = json.load(f)
    except FileNotFoundError:
        failures = []

    failures.append({
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "store_id": store_id,
        "item_id": item_id,
        "product_name": product_name,
        "reason": reason
    })

    with open(LOG_PATH, "w") as f:
        json.dump(failures, f, indent=2)