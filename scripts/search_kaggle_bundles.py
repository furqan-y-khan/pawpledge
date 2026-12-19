import re
import urllib.request
import asyncio
from playwright.async_api import async_playwright

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PAT = re.compile(r"(writeups?\.[A-Za-z0-9_.]+|[A-Za-z0-9_.]*WriteUp[A-Za-z0-9_.]*|Hackathon[A-Za-z0-9_.]*Api[A-Za-z0-9_.]*)", re.I)


async def get_scripts():
    urls = set()
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, headless=True, args=["--no-sandbox"])
        page = await b.new_page()
        page.on("response", lambda r: urls.add(r.url) if ".js" in r.url else None)
        await page.goto("https://www.kaggle.com/competitions/petfinder-ai-fur-good/projects",
                        wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(5000)
        await b.close()
    return [u for u in urls if u.startswith("https://www.kaggle.com/static/")]


async def main():
    scripts = await get_scripts()
    print("kaggle scripts:", len(scripts))
    found = {}
    for u in scripts:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            txt = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
        except Exception:
            continue
        for m in PAT.finditer(txt):
            s = m.group(0)
            ctx = txt[max(0, m.start() - 80): m.end() + 120].replace("\n", " ")
            found.setdefault(s, (u.split("/")[-1], ctx[:260]))
    print("hits:", len(found))
    for k, v in list(found.items())[:60]:
        print("HIT", k, "|", v[0], "|", v[1])


asyncio.run(main())
