"""Probe whether Kaggle web API endpoints accept our API token, and log web API calls on a public page."""
import asyncio
import json
from playwright.async_api import async_playwright

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        page = await b.new_page()
        calls = []
        def on_req(req):
            if "/api/i/" in req.url or "/api/v1/" in req.url:
                calls.append((req.method, req.url, (req.post_data or "")[:300]))
        page.on("request", on_req)
        await page.goto("https://www.kaggle.com/", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(4000)
        print("observed calls:")
        for c in calls[:20]:
            print(c)
        await b.close()

try:
    asyncio.run(main())
except Exception as e:
    print("probe failed:", e)
