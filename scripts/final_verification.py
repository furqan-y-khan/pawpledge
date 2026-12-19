"""Final live-submission verification: public links + end-to-end flows on the deployed demo."""
import asyncio
import json
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
URL = "https://furqan-y-khan.github.io/pawpledge/"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
LINKS = {
    "live": URL,
    "repo": "https://github.com/furqan-y-khan/pawpledge",
    "notebook": "https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models",
    "competition": "https://www.kaggle.com/competitions/petfinder-ai-fur-good",
}


def status(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status
    except Exception as e:
        return f"ERR {type(e).__name__}"


async def main():
    print("== link status ==")
    for name, u in LINKS.items():
        print(name, status(u))
    if (ROOT / "docs" / "video_url.txt").exists():
        print("video", status((ROOT / "docs" / "video_url.txt").read_text(encoding="utf-8").strip()))

    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        page = await b.new_page(viewport={"width": 1366, "height": 900})
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        print("== live end-to-end ==")
        await page.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await page.wait_for_timeout(1200)
        await page.locator(".sample-btn").first.click()
        await page.wait_for_selector("#resultsBox .result-card", timeout=240000)
        print("sample score:", await page.locator(".score-value").inner_text(),
              "| grade:", await page.locator(".score-meta h3").inner_text())
        await page.locator("#adoptionForm button[type=submit]").click()
        await page.wait_for_selector("#adoptionOut .forecast", timeout=90000)
        print("adoption forecast shown")
        # boop + sandbox donate
        await page.locator('.boop-btn[data-action="boop"]').click()
        await page.wait_for_timeout(700)
        print("boop clicked; toast:", (await page.locator("#toast").inner_text())[:100])
        # studio guard presets
        await page.goto(URL + "#/studio", wait_until="domcontentloaded")
        await page.wait_for_timeout(900)
        presets = page.locator('[data-action="guard-preset"]')
        print("studio presets:", await presets.count())
        if await presets.count() >= 2:
            await presets.nth(0).click()
            await page.wait_for_timeout(800)
            r0 = await page.locator(".risk-result .risk-badge").inner_text()
            await presets.nth(2).click()
            await page.wait_for_timeout(800)
            r2 = await page.locator(".risk-result .risk-badge").inner_text()
            print("guard decent vs bot:", r0.replace("\n", " | ")[:70], " vs ", r2.replace("\n", " | ")[:70])
        # plus subscribe flow
        await page.goto(URL + "#/plus", wait_until="domcontentloaded")
        await page.wait_for_timeout(900)
        await page.locator('[data-action="subscribe"][data-plan="parent"]').click()
        await page.wait_for_selector("#confirmPlan", timeout=10000)
        await page.locator("#confirmPlan").click()
        await page.wait_for_timeout(700)
        print("plus subscribed:", "active" in (await page.locator("#plusBody").inner_text()).lower())
        # method metrics
        await page.goto(URL + "#/method", wait_until="domcontentloaded")
        await page.wait_for_timeout(900)
        mt = await page.locator("#view").inner_text()
        print("method has metrics:", "OOF RMSE" in mt and "RMSE" in mt, "| 0.876:", "0.876" in mt)
        # embed demo
        await page.goto(URL + "embed_demo.html", wait_until="domcontentloaded")
        await page.wait_for_timeout(1500)
        print("embed demo widget:", (await page.locator(".pawpledge-widget").inner_text())[:60].replace("\n", " | "))
        # mobile overflow
        m = await b.new_page(viewport={"width": 390, "height": 844})
        await m.goto(URL, wait_until="domcontentloaded")
        await m.wait_for_timeout(1000)
        overflow = await m.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        print("mobile horizontal overflow px:", overflow)
        print("console/page errors:", errs[:8])
        await b.close()


asyncio.run(main())
