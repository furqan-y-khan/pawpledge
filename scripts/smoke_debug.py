import asyncio
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8765"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 1366, "height": 900})
        page.on("response", lambda r: print("RESP", r.status, r.url) if r.status >= 400 else None)
        page.on("requestfailed", lambda r: print("FAILED", r.url, r.failure))
        page.on("console", lambda m: print("CONSOLE", m.type, m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: print("PAGEERROR", e))
        await page.goto(f"{BASE}/#/boost", wait_until="networkidle")
        await page.wait_for_timeout(2500)
        print("title:", await page.title())
        await browser.close()


asyncio.run(main())
