"""Look at Kaggle's projects page JS bundles for writeup-related API service names (read-only)."""
import asyncio
import re
from playwright.async_api import async_playwright

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        page = await b.new_page()
        scripts = []
        page.on("response", lambda r: scripts.append(r.url) if r.url.endswith(".js") else None)
        await page.goto("https://www.kaggle.com/competitions/petfinder-ai-fur-good/projects",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(4000)
        print("script count:", len(scripts))
        for s in scripts[:10]:
            print(s)
        # search page HTML for hints
        html = await page.content()
        for m in set(re.findall(r"[A-Za-z.]*Write[Uu]p[A-Za-z.]*", html)):
            print("html hint:", m)
        await b.close()


try:
    asyncio.run(main())
except Exception as e:
    print("failed:", type(e).__name__, str(e)[:200])
