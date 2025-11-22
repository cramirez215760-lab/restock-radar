# target_checker.py
import os, json, csv, time, asyncio
from pathlib import Path
from datetime import datetime, timedelta

import httpx
from dotenv import load_dotenv
from discord_webhook import DiscordWebhook

# ------------ env / config ------------
load_dotenv(".env")
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK", "")
DISCORD_ROLE_ID = os.getenv("DISCORD_ROLE_ID", "")
REDSKY_KEY = os.getenv("REDSKY_KEY", "")

# A captured RedSky base is best. Keep ALL params; only swap tcin/store_id.
# If you don't set REDSKY_BASE, we'll use a safe default template below.
REDSKY_BASE = os.getenv(
    "REDSKY_BASE",
    "https://redsky.target.com/redsky_aggregations/v1/fulfillment_v2"
    "?tcin={tcin}&store_id={store_id}&pricing_store_id={store_id}"
    "&key={key}&channel=web&scheduled_delivery=false"
)

# Optional role mapping (tags -> role id)
ROLE_MAP = {}
if Path("roles.json").exists():
    try:
        ROLE_MAP = json.loads(Path("roles.json").read_text(encoding="utf-8"))
    except Exception:
        ROLE_MAP = {}

# Optional session bootstrap (cookies / headers saved from Playwright)
HEADERS_BASE = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://www.target.com",
    "Accept-Language": "en-US,en;q=0.9",
}
COOKIES_BASE = {}

if Path("target_session.json").exists():
    try:
        sess = json.loads(Path("target_session.json").read_text(encoding="utf-8"))
        if "headers" in sess:
            HEADERS_BASE.update(sess["headers"])
        if "cookies" in sess:
            COOKIES_BASE = {c["name"]: c["value"] for c in sess["cookies"]}
    except Exception:
        pass
# Add this RIGHT AFTER the COOKIES_BASE section:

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

# ------------ TTL (dedupe) ------------
_last_alert = {}
def should_alert(store_id: str, tcin: str, ttl_minutes: int = 4) -> bool:
    key = f"{store_id}:{tcin}"
    now = datetime.utcnow()
    if key in _last_alert and (now - _last_alert[key]) < timedelta(minutes=ttl_minutes):
        return False
    _last_alert[key] = now
    return True

# ------------ Discord ------------
def send_discord_alert(store_id: str, tcin: str, product_name: str, tags=None):
    if not DISCORD_WEBHOOK:
        print("⚠️ Missing DISCORD_WEBHOOK")
        return

    role_id = None
    if tags:
        for t in tags:
            if t in ROLE_MAP:
                role_id = ROLE_MAP[t]; break
    if not role_id:
        role_id = DISCORD_ROLE_ID

    pdp = f"https://www.target.com/p/-/A-{tcin}"
    content = (f"<@&{role_id}> " if role_id else "") + (
        f"🟢 **Target IN STOCK**\n"
        f"**Store:** {store_id}\n"
        f"**Product:** {product_name}\n"
        f"{pdp}"
    )
    try:
        DiscordWebhook(url=DISCORD_WEBHOOK, content=content).execute()
    except Exception as e:
        print(f"⚠️ Discord error: {e}")

# ------------ CSV log ------------
LOG_PATH = Path("target_log.csv")
def log_result(ts, store_id, tcin, product_name, status, source, http_status, latency_ms):
    write_header = not LOG_PATH.exists()
    with LOG_PATH.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if write_header:
            w.writerow(["ts_local","store_id","tcin","product_name","status","source","http_status","latency_ms"])
        w.writerow([ts, store_id, tcin, product_name, status, source, http_status, latency_ms])

# ------------ small helpers ------------
async def _retry_get(client: httpx.AsyncClient, url: str, tries=3):
    last_err = None
    for i in range(tries):
        try:
            return await client.get(url)
        except Exception as e:
            last_err = e
            await asyncio.sleep(0.5 * (2 ** i))
    raise last_err

def _is_available(data: dict) -> bool:
    # Robust availability check across RedSky shapes
    # 1) numeric available_to_promise_quantity
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k, v
                yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)

    qty = None
    for k, v in walk(data):
        if k.lower() == "available_to_promise_quantity" and isinstance(v, (int, float)):
            qty = v
            break
    if qty is not None and qty > 0:
        return True

    # 2) any boolean "available"/"in_stock" true, anywhere
    for k, v in walk(data):
        if k.lower() in ("available", "in_stock") and isinstance(v, bool) and v:
            return True

    # 3) last resort: text search (cheap but effective)
    try:
        txt = json.dumps(data).lower()
        if '"available":true' in txt or '"in_stock":true' in txt:
            return True
    except Exception:
        pass
    return False

# ------------ core inventory check ------------
async def check_inventory(store_id: str, tcin: str, product_name: str = "", tags=None):
    """
    tcin must be the Target item ID used in /p/-/A-{tcin}
    """
    if not REDSKY_KEY:
    	print(f"⚠️ Missing REDSKY_KEY in .env (found: {bool(REDSKY_KEY)})")
    # Build full URL (keep all params from your captured base)
    url = REDSKY_BASE.format(tcin=tcin, store_id=store_id, key=REDSKY_KEY)

    headers = dict(HEADERS_BASE)
    headers.setdefault("Referer", f"https://www.target.com/p/-/A-{tcin}")

    async with httpx.AsyncClient(http2=True, timeout=30.0, headers=headers, cookies=COOKIES_BASE) as client:
        try:
            start = time.time()
            response = await _retry_get(client, url, tries=3)
            latency = int((time.time() - start) * 1000)
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"📡 Target {response.status_code} {url} - {get_status_message(response.status_code)}")

            if response.status_code == 200:
                data = response.json()
                source = "store_json"
                available = _is_available(data)
                status = "IN" if available else "OOS"
                log_result(ts, store_id, tcin, product_name, status, source, response.status_code, latency)

                if available and should_alert(store_id, tcin):
                    # mini debounce confirmation
                    await asyncio.sleep(6)
                    confirm = await client.get(url)
                    if confirm.status_code == 200 and _is_available(confirm.json()):
                        print(f"🔔 Confirmed Target restock: {product_name} (store {store_id})")
                        send_discord_alert(store_id, tcin, product_name, tags=tags)
                    else:
                        print(f"⚠️ False positive suppressed: {product_name} (store {store_id})")
                else:
                    print(f"❌ Out of stock: {product_name} (store {store_id})")

            elif response.status_code in (403, 410, 429):
                # Soft failure: log and let caller decide to refresh bootstrap
                log_result(ts, store_id, tcin, product_name, f"ERR{response.status_code}", "store_json", response.status_code, latency)
                print(f"⚠️ RedSky {response.status_code} for {product_name} (store {store_id})")

            else:
                log_result(ts, store_id, tcin, product_name, "ERR", "store_json", response.status_code, latency)
                print(f"⚠️ Failed {response.status_code}: {product_name} (store {store_id})")

        except Exception as e:
            print(f"❌ Error: {e}")

# ------------ exported API (used by runner) ------------
async def check_target(store_id: str, item_id: str, product_name: str, tags=None):
    """
    Public entrypoint. `item_id` here is the TCIN.
    """
    await check_inventory(store_id, item_id, product_name, tags=tags)

# ------------ optional local smoke test ------------
if __name__ == "__main__":
    async def _smoke():
        test_store = os.getenv("TG_TEST_STORE", "").strip()
        test_tcin  = os.getenv("TG_TEST_TCIN", "").strip()
        if not (test_store and test_tcin and REDSKY_KEY):
            print("Set TG_TEST_STORE, TG_TEST_TCIN, and REDSKY_KEY in .env to run a smoke test.")
            return
        await check_target(test_store, test_tcin, "Test Item")
    asyncio.run(_smoke())
