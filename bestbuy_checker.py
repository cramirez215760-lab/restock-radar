# bestbuy_checker.py
import os
import csv
import time
import json
import asyncio
from pathlib import Path
from datetime import datetime, timedelta

import httpx
from dotenv import load_dotenv
from discord_webhook import DiscordWebhook

# Your async retry helper should return an httpx.Response or None
from retry_request import retry_get

# -------------------- env / config --------------------
load_dotenv()
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK", "")
DISCORD_ROLE_ID = os.getenv("DISCORD_ROLE_ID", "")

# Role map is optional; handle missing file gracefully
ROLE_MAP = {}
roles_path = Path("roles.json")
if roles_path.exists():
    try:
        ROLE_MAP = json.loads(roles_path.read_text(encoding="utf-8"))
    except Exception:
        ROLE_MAP = {}

# Simple TTL cache to dedupe alerts
_last_alerts: dict[str, datetime] = {}

LOG_PATH = Path("bestbuy_log.csv")

# Browser-like headers; adjust Referer per SKU at runtime
def _headers_for(item_id: str) -> dict:
    return {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/126.0 Safari/537.36"),
        "Accept": "application/json, text/plain, */*",
        "Origin": "https://www.bestbuy.com",
        "Referer": f"https://www.bestbuy.com/site/{item_id}.p",
        "Accept-Language": "en-US,en;q=0.9",
    }

# -------------------- helpers --------------------
def should_alert(store_id: str, item_id: str, ttl_minutes: int = 4) -> bool:
    key = f"{store_id}:{item_id}"
    now = datetime.utcnow()
    prev = _last_alerts.get(key)
    if prev and (now - prev) < timedelta(minutes=ttl_minutes):
        return False
    _last_alerts[key] = now
    return True

def send_discord_alert(store_id: str, item_id: str, product_name: str, tags=None) -> None:
    if not DISCORD_WEBHOOK:
        print("⚠️  Missing DISCORD_WEBHOOK in .env")
        return

    role_id = None
    if tags:
        for tag in tags:
            if tag in ROLE_MAP:
                role_id = ROLE_MAP[tag]
                break
    if not role_id:
        role_id = DISCORD_ROLE_ID

    link = f"https://www.bestbuy.com/site/{item_id}.p"
    content = (f"<@&{role_id}> " if role_id else "") + (
        "🛒 **Best Buy restock**\n"
        f"**Store:** {store_id}\n"
        f"**Product:** {product_name}\n"
        f"{link}"
    )
    try:
        DiscordWebhook(url=DISCORD_WEBHOOK, content=content).execute()
    except Exception as e:
        print(f"⚠️  Discord error: {e}")

def log_result(ts, store_id, item_id, product_name, status, source, http_status, latency_ms) -> None:
    write_header = not LOG_PATH.exists()
    with LOG_PATH.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if write_header:
            w.writerow([
                "ts_local", "store_id", "item_id", "product_name",
                "status", "source", "http_status", "latency_ms"
            ])
        w.writerow([
            ts, store_id, item_id, product_name,
            status, source, http_status, latency_ms
        ])

def _is_in_stock(data: dict) -> bool:
    """
    Try a few common shapes from Best Buy APIs.
    """
    # pickup.status path: {"availability":{"pickup":{"status":"IN_STOCK"}}}
    try:
        status = (data.get("availability", {})
                      .get("pickup", {})
                      .get("status", "")).upper()
        if status in {"IN_STOCK", "AVAILABLE"}:
            return True
    except Exception:
        pass

    # Sometimes there is a direct availabilityStatus
    try:
        alt = str(data.get("availabilityStatus", "")).upper()
        if alt in {"IN_STOCK", "AVAILABLE"}:
            return True
    except Exception:
        pass

    return False

# -------------------- main checker --------------------
async def check_bestbuy(store_id: str, item_id: str, product_name: str, tags=None) -> None:
    """
    item_id: Best Buy SKU (the numeric ID used in /site/{sku}.p)
    store_id: Best Buy store ID
    """
    url = f"https://www.bestbuy.com/api/product/v2/{item_id}?storeId={store_id}"
    HEADERS = _headers_for(item_id)

    async with httpx.AsyncClient(http2=True, timeout=30.0, headers=HEADERS) as client:
        try:
            start = time.time()

            # try the shared retry helper; support both signatures
            try:
                response = await retry_get(client, url, headers=HEADERS)
            except TypeError:
                response = await retry_get(client, url)

            if response is None:
                print(f"❌ Retry failed: {product_name} (store {store_id})")
                return

            latency = int((time.time() - start) * 1000)
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"📡 BestBuy {response.status_code} {url}")

            source = "bestbuy_api"

            if response.status_code == 200:
                data = response.json()
                in_stock = _is_in_stock(data)
                status_str = "IN_STOCK" if in_stock else "OUT_OF_STOCK"

                log_result(ts, store_id, item_id, product_name, status_str, source, response.status_code, latency)

                if in_stock and should_alert(store_id, item_id):
                    # mini debounce confirmation
                    await asyncio.sleep(6)
                    confirm = await client.get(url, headers=HEADERS)
                    cdata = confirm.json() if confirm.status_code == 200 else {}
                    c_in_stock = (confirm.status_code == 200) and _is_in_stock(cdata)
                    confirm_latency = int((time.time() - start) * 1000)
                    log_result(ts, store_id, item_id, product_name,
                               "IN_STOCK" if c_in_stock else "OUT_OF_STOCK",
                               source, confirm.status_code, confirm_latency)

                    if c_in_stock:
                        print(f"🛒 Confirmed restock: {product_name} (store {store_id})")
                        send_discord_alert(store_id, item_id, product_name, tags)
                    else:
                        print(f"⚠️  False positive suppressed: {product_name} (store {store_id})")
                else:
                    print(f"❌ Out of stock: {product_name} (store {store_id})")

            else:
                print(f"⚠️  Failed: HTTP {response.status_code} for {product_name} (store {store_id})")

        except Exception as e:
            print(f"❌ Error: {e}")
