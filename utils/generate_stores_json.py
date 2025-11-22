import httpx
import json

async def fetch_stores(zip_code="78249", radius=25):
    url = (
        f"https://www.walmart.com/store/finder/api/stores?zip={zip_code}&distance={radius}"
    )
    async with httpx.AsyncClient(http2=True) as client:
        response = await client.get(url)
        stores = response.json().get("stores", [])
        store_map = [
            {
                "store_id": str(store["id"]),
                "store_name": store["displayName"],
                "zip": zip_code,
                "address": store["address"]["addressLineOne"],
                "city": store["address"]["city"],
                "state": store["address"]["state"],
            }
            for store in stores
        ]
        with open("stores.json", "w") as f:
            json.dump(store_map, f, indent=2)
        print(f"✅ Saved {len(store_map)} stores for ZIP {zip_code}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(fetch_stores())