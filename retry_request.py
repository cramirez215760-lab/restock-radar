import asyncio
import httpx

async def retry_get(client, url, headers=None, max_retries=3, backoff=2):
    for attempt in range(max_retries):
        try:
            response = await client.get(url, headers=headers)
            if response.status_code < 500:
                return response
        except httpx.RequestError:
            pass
        await asyncio.sleep(backoff * (attempt + 1))
    return None