print("LOADED walmart_checker from:", __file__)
import os, json, csv, time, asyncio, random
from pathlib import Path
from datetime import datetime, timedelta

import httpx
from dotenv import load_dotenv
from discord_webhook import DiscordWebhook

# Optional helper you referenced
from retry_request import retry_get  # must return an httpx.Response or None

# ----------------- config / env -----------------
load_dotenv()
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK", "")
DISCORD_ROLE_ID = os.getenv("DISCORD_ROLE_ID", "")

# Roles map (optional)
ROLE_MAP = {}
if Path("roles.json").exists():
    try:
        ROLE_MAP = json.loads(Path("roles.json").read_text(encoding="utf-8"))
    except Exception:
        ROLE_MAP = {}

# Walmart session (headers + cookies bootstrapped from a real browser)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.walmart.com",
    "Referer": "https://www.walmart.com/",
    "Accept-Language": "en-US,en;q=0.9",
}
COOKIES = {}

if Path("walmart_session.json").exists():
    try:
        session = json.loads(Path("walmart_session.json").read_text(encoding="utf-8"))
        if "headers" in session:
            HEADERS.update(session["headers"])
        if "cookies" in session:
            COOKIES = {c["name"]: c["value"] for c in session["cookies"]}
    except Exception:
        pass

# Store list (optional here; your runner usually provides store ids)
STORE_LIST = []
if Path("stores.json").exists():
    try:
        STORE_LIST = json.loads(Path("stores.json").read_text(encoding="utf-8"))
    except Exception:
        STORE_LIST = []
# Codes key
def get_status_message(code: int) -> str:
    """Interpret HTTP status codes"""
    messages = {
        200: "✅ Success",
        403: "🚫 Blocked - Refresh session",
        404: "❓ Not found",
        410: "⚠️  Product discontinued",
        412: "❌ Out of stock",
        429: "⚠️  Rate limited",
        500: "⚠️  Server error"
    }
    return messages.get(code, f"HTTP {code}")

# Then your existing code continues...
_last_alert = {}

# ----------------- alert TTL -----------------
_last_alert = {}
def should_alert(store_id: str, item_id: str, ttl_minutes: int = 4) -> bool:
    key = f"{store_id}:{item_id}"
    now = datetime.utcnow()
    if key in _last_alert and (now - _last_alert[key]) < timedelta(minutes=ttl_minutes):
        return False
    _last_alert[key] = now
    return True

# ----------------- discord -----------------
def send_discord_alert(store_id: str, item_id: str, product_name: str, tags=None):
    if not DISCORD_WEBHOOK:
        print("⚠️  Missing DISCORD_WEBHOOK")
        return
    role_id = None
    if tags:
        for t in tags:
            if t in ROLE_MAP:
                role_id = ROLE_MAP[t]; break
    if not role_id:
        role_id = DISCORD_ROLE_ID

    link = f"https://www.walmart.com/ip/{item_id}?storeId={store_id}"
    content = (f"<@&{role_id}> " if role_id else "") + (
        f"🔔 Walmart restock!\n"
        f"**Store:** {store_id}\n"
        f"**Product:** {product_name}\n"
        f"{link}"
    )
    try:
        DiscordWebhook(url=DISCORD_WEBHOOK, content=content).execute()
    except Exception as e:
        print(f"⚠️  Discord error: {e}")

# ----------------- CSV logger -----------------
LOG_PATH = Path("walmart_log.csv")
def log_result(ts, store_id, item_id, product_name, status, source, http_status, latency_ms):
    write_header = not LOG_PATH.exists()
    with LOG_PATH.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if write_header:
            w.writerow(["ts_local","store_id","item_id","product_name","status","source","http_status","latency_ms"])
        w.writerow([ts, store_id, item_id, product_name, status, source, http_status, latency_ms])

# ----------------- core check -----------------
async def check_inventory(store_id: str, item_id: str, product_name: str = "", tags=None):
    """
    item_id must be a Walmart usItemId (the number in /ip/<usItemId>).
    """
    # Add random delay to avoid rate limiting (0.5-1.5 seconds)
    await asyncio.sleep(random.uniform(0.5, 1.5))
    
    url = f"https://www.walmart.com/api/product-page/v3/fulfillment?storeId={store_id}&usItemId={item_id}"

    async with httpx.AsyncClient(http2=True, timeout=30.0, headers=HEADERS, cookies=COOKIES) as client:
        try:
            start = time.time()
            # <-- this line must be indented inside try
            response = await retry_get(client, url)  # your helper should use headers/cookies already
            if response is None:
                print(f"❌ Retry failed: {product_name} (store {store_id})")
                return

            latency = int((time.time() - start) * 1000)
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"📡 Walmart {response.status_code} {url} - {get_status_message(response.status_code)}")

            if response.status_code == 200:
                data = response.json()
                # Be tolerant to shape differences
                status = (data.get("availabilityStatus") or "").upper()
                pickup = (data.get("pickupMethod") or data.get("fulfillmentType") or "")
                is_available = (status in {"IN_STOCK", "AVAILABLE"}) or ("PICKUP" in pickup.upper())
                source = "store_json"

                log_result(ts, store_id, item_id, product_name, status or "UNKNOWN", source, response.status_code, latency)

                if is_available and should_alert(store_id, item_id):
                    # mini debounce confirmation
                    await asyncio.sleep(6)
                    confirm_start = time.time()
                    confirm = await client.get(url)
                    confirm_latency = int((time.time() - confirm_start) * 1000)
                    if confirm.status_code == 200:
                        cdata = confirm.json()
                        cstatus = (cdata.get("availabilityStatus") or "").upper()
                        cpickup = (cdata.get("pickupMethod") or cdata.get("fulfillmentType") or "")
                        cavail = (cstatus in {"IN_STOCK", "AVAILABLE"}) or ("PICKUP" in cpickup.upper())
                        log_result(ts, store_id, item_id, product_name, cstatus or "UNKNOWN", source, confirm.status_code, confirm_latency)
                        if cavail:
                            print(f"🔔 Confirmed restock: {product_name} (store {store_id})")
                            send_discord_alert(store_id, item_id, product_name, tags=tags)
                        else:
                            print(f"⚠️  False positive suppressed: {product_name} (store {store_id})")
                    else:
                        print(f"⚠️  Confirm check failed {confirm.status_code}: {product_name} (store {store_id})")
                else:
                    print(f"❌ Out of stock: {product_name} (store {store_id})")
            else:
                print(f"⚠️  Failed: {response.status_code} {product_name} (store {store_id})")

        except Exception as e:
            print(f"❌ Error: {e}")

# ----------------- exported API (what your runner imports) -----------------
async def check_walmart(store_id: str, item_id: str, product_name: str, tags=None):
    """Public entrypoint used by runner.py"""
    await check_inventory(store_id, item_id, product_name, tags=tags)

# ----------------- optional local test -----------------
if __name__ == "__main__":
    # simple smoke test if you run this file directly
    async def _smoke():
        if not STORE_LIST:
            print("Add stores to stores.json or call from your runner.")
            return
        # put a real usItemId here to test quickly
        test_item = os.getenv("WM_TEST_USITEMID", "").strip()
        if not test_item:
            print("Set WM_TEST_USITEMID in .env to run a direct test.")
            return
        await check_walmart(STORE_LIST[0]["store_id"], test_item, "Test Item")
    asyncio.run(_smoke())
