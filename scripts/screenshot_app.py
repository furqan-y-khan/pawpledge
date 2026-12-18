"""Playwright smoke test: load each route, capture console errors and screenshots."""
import asyncio
import sys
from pathlib import Path
from playwright.async_api import async_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
OUT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\docs\screenshots")
OUT.mkdir(parents=True, exist_ok=True)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

ROUTES = ["boost", "spotlight", "studio", "plus", "method"]


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        page = await browser.new_page(viewport={"width": 1366, "height": 900})
        errors = []
        page.on("console", lambda msg: errors.append(f"[{msg.type}] {msg.text}") if msg.type in ("error", "warning") else None)
        page.on("pageerror", lambda err: errors.append(f"[pageerror] {err}"))
        for r in ROUTES:
            await page.goto(f"{BASE}/#/{r}", wait_until="networkidle")
            await page.wait_for_timeout(1200)
            await page.screenshot(path=str(OUT / f"{r}.png"), full_page=False)
            print("route", r, "title:", await page.title(), "h1/h2:", await page.locator("h1, h2").first.inner_text())
        print("\nCONSOLE ISSUES:")
        for e in errors[:40]:
            print(e)
        await browser.close()


asyncio.run(main())
