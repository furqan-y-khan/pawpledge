"""Launch a temporary copy of the user's Chrome profile with Playwright and check login state
on Kaggle and YouTube (read-only: just loads pages and looks for sign-in/avatar markers)."""
import asyncio
import shutil
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

SRC = Path(r"C:\Users\furka\AppData\Local\Google\Chrome\User Data")
PROFILE = "Default"
DST = Path(tempfile.gettempdir()) / "chrome-profile-pawpledge"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
IGNORE = shutil.ignore_patterns("Cache", "Code Cache", "GPUCache", "ShaderCache", "Service Worker",
                                "DawnGraphiteCache", "DawnWebGPUCache", "GrShaderCache", "GraphiteDawnCache",
                                "component_crx_cache", "extensions_crx_cache", "Crashpad", "BrowserMetrics",
                                "OptimizationHints", "Safe Browsing", "CertificateRevocation")


def prepare():
    if DST.exists():
        shutil.rmtree(DST)
    DST.mkdir(parents=True)
    for name in ["Local State", "First Run"]:
        p = SRC / name
        if p.exists():
            shutil.copyfile(p, DST / name)
    shutil.copytree(SRC / PROFILE, DST / PROFILE, ignore=IGNORE)
    print("profile copied to", DST, flush=True)


async def main():
    prepare()
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(
            user_data_dir=str(DST), executable_path=CHROME, headless=True,
            args=["--no-sandbox", "--profile-directory=" + PROFILE],
            viewport={"width": 1280, "height": 900},
        )
        page = ctx.pages[0] if ctx.pages else await ctx.new_page()
        await page.goto("https://www.kaggle.com/competitions/petfinder-ai-fur-good/projects",
                        wait_until="domcontentloaded", timeout=90000)
        await page.wait_for_timeout(4000)
        txt = await page.locator("body").inner_text()
        print("KAGGLE TITLE:", await page.title())
        print("KAGGLE has Sign in:", "Sign in" in txt or "Register" in txt, "| has user clue:", "furkaan" in txt.lower() or "Writeup" in txt)
        print("KAGGLE text sample:", txt[:400].replace("\n", " | "))
        await page.screenshot(path=r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\docs\screenshots\kaggle_projects_loggedout_or_in.png")
        await page.goto("https://www.youtube.com/", wait_until="domcontentloaded", timeout=90000)
        await page.wait_for_timeout(3000)
        print("YOUTUBE TITLE:", await page.title())
        ytxt = await page.locator("body").inner_text()
        print("YOUTUBE has Sign in:", "Sign in" in ytxt, "| has account clue:", "Account" in ytxt or "Your videos" in ytxt)
        await ctx.close()


if __name__ == "__main__":
    asyncio.run(main())
