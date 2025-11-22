import httpx
import json
from bs4 import BeautifulSoup

KEYWORDS = ["pokemon tcg", "one piece cards", "league battle deck"]
BASE_URL = "https://www.walmart.com/search?q="

def extract_skus(html, keyword):
    soup = BeautifulSoup(html, "html.parser")
    items = []
    for tag in soup.select("a[href*='/ip/']"):
        href = tag.get("href", "")
        if "/ip/" in href:
            try:
                item_id = href.split("/ip/")[1].split("?")[0].split("/")[0]
                name = tag.get_text(strip=True)
                url = f"https://www.walmart.com{href}"
                items.append({
                    "item_id": item_id,
                    "product_name": name,
                    "tags": [keyword.replace(" ", "_")],
                    "url": url
                })
            except Exception:
                continue
    return items

def crawl():
    all_items = []
    with httpx.Client(http2=True, timeout=20.0) as client:
        for keyword in KEYWORDS:
            print(f"🔍 Crawling: {keyword}")
            url = BASE_URL + keyword.replace(" ", "+")
            resp = client.get(url)
            if resp.status_code == 200:
                items = extract_skus(resp.text, keyword)
                all_items.extend(items)
            else:
                print(f"⚠️ Failed: {resp.status_code} for {keyword}")
    with open("sku_registry.json", "w") as f:
        json.dump(all_items, f, indent=2)
    print(f"✅ Saved {len(all_items)} SKUs to sku_registry.json")

if __name__ == "__main__":
    crawl()