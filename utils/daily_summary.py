import csv
from collections import defaultdict
from datetime import datetime
from discord_webhook import DiscordWebhook
import os
from dotenv import load_dotenv

load_dotenv()
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK")

def summarize_log(log_path="walmart_log.csv"):
    total_checks = 0
    errors = 0
    latency_sum = 0
    restocks = 0
    hourly_hits = defaultdict(int)

    with open(log_path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_checks += 1
            status = row["status"].upper()
            http_status = int(row["http_status"])
            latency = int(row["latency_ms"])
            ts = row["ts_local"]
            hour = ts.split(" ")[1].split(":")[0]

            latency_sum += latency
            if http_status >= 400:
                errors += 1
            if status in {"AVAILABLE", "IN_STOCK"}:
                restocks += 1
                hourly_hits[hour] += 1

    avg_latency = latency_sum // total_checks if total_checks else 0
    top_hours = sorted(hourly_hits.items(), key=lambda x: x[1], reverse=True)[:3]

    message = (
        f"📊 **Daily Walmart Summary**\n"
        f"Total checks: {total_checks}\n"
        f"Errors: {errors}\n"
        f"Restocks: {restocks}\n"
        f"Avg latency: {avg_latency} ms\n"
        f"Top restock hours: {', '.join([f'{h}:00' for h, _ in top_hours])}"
    )

    webhook = DiscordWebhook(url=DISCORD_WEBHOOK, content=message)
    webhook.execute()
    print("✅ Summary posted to Discord.")

if __name__ == "__main__":
    summarize_log()