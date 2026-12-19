"""Capture polished product screenshots for the Kaggle Writeup Media Gallery (run after final models/data)."""
import asyncio
import base64
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
OUT = ROOT / "docs" / "media" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
BASE = "http://127.0.0.1:8765"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 1000})
        page = await ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        # 1) Home
        await page.goto(f"{BASE}/#/boost", wait_until="domcontentloaded")
        await page.wait_for_selector("h1")
        await page.wait_for_timeout(1200)
        await page.screenshot(path=str(OUT / "01_home.png"))

        # 2) Analyze a sample pet
        await page.locator(".sample-btn").first.click()
        await page.wait_for_selector("#resultsBox .result-card", timeout=240000)
        await page.wait_for_timeout(900)
        await page.evaluate("document.querySelector('#resultsBox').scrollIntoView({block:'start'})")
        await page.wait_for_timeout(900)
        await page.screenshot(path=str(OUT / "02_pawreport.png"))

        # 3) PawCard
        await page.evaluate("document.querySelector('#pawCardCanvas').scrollIntoView({block:'center'})")
        await page.wait_for_timeout(1200)
        await page.screenshot(path=str(OUT / "03_pawcard.png"))
        try:
            data_url = await page.evaluate("document.querySelector('#pawCardCanvas').toDataURL('image/png')")
            (OUT / "pawcard.png").write_bytes(base64.b64decode(data_url.split(",", 1)[1]))
        except Exception as e:
            print("could not save pawcard png:", e)

        # 4) Adoption outlook
        await page.evaluate("document.querySelector('#adoptionForm').scrollIntoView({block:'center'})")
        await page.locator("#adoptionForm button[type=submit]").click()
        await page.wait_for_selector("#adoptionOut .forecast", timeout=120000)
        await page.wait_for_timeout(600)
        await page.evaluate("document.querySelector('#adoptionOut').scrollIntoView({block:'center'})")
        await page.wait_for_timeout(500)
        await page.screenshot(path=str(OUT / "04_adoption.png"))

        # 5) Spotlight
        await page.goto(f"{BASE}/#/spotlight", wait_until="domcontentloaded")
        await page.wait_for_selector("h2")
        await page.wait_for_timeout(1300)
        await page.screenshot(path=str(OUT / "05_spotlight.png"))

        # 6) Studio + BoopGuard
        await page.goto(f"{BASE}/#/studio", wait_until="domcontentloaded")
        await page.wait_for_selector("h2")
        await page.wait_for_timeout(1300)
        await page.screenshot(path=str(OUT / "06_studio.png"))
        await page.locator('[data-action="guard-preset"]').nth(2).click()
        await page.wait_for_timeout(1800)
        await page.evaluate("document.querySelector('.risk-panel').scrollIntoView({block:'center'})")
        await page.wait_for_timeout(600)
        await page.screenshot(path=str(OUT / "07_boopguard.png"))

        # 7) Plus
        await page.goto(f"{BASE}/#/plus", wait_until="domcontentloaded")
        await page.wait_for_selector("h2")
        await page.wait_for_timeout(1200)
        await page.screenshot(path=str(OUT / "08_plus.png"))

        # 8) Method
        await page.goto(f"{BASE}/#/method", wait_until="domcontentloaded")
        await page.wait_for_selector("h2")
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(OUT / "09_method_models.png"))
        await page.evaluate("document.querySelector('#economics').scrollIntoView({block:'start'})")
        await page.wait_for_timeout(900)
        await page.screenshot(path=str(OUT / "10_method_costs.png"))

        # 9) Mobile
        m = await ctx.new_page()
        await m.set_viewport_size({"width": 390, "height": 844})
        await m.goto(f"{BASE}/#/boost", wait_until="domcontentloaded")
        await m.wait_for_timeout(1000)
        await m.screenshot(path=str(OUT / "11_mobile_home.png"))
        await m.goto(f"{BASE}/#/spotlight", wait_until="domcontentloaded")
        await m.wait_for_timeout(900)
        await m.screenshot(path=str(OUT / "12_mobile_spotlight.png"))

        print("screenshots written to", OUT)
        print("errors:", errs[:10])
        await ctx.close()
        await b.close()


asyncio.run(main())
