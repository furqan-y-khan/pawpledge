"""Render a 1200x630 media-gallery cover for the PawPledge Writeup."""
import asyncio
import json
import shutil
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
OUT = ROOT / "docs" / "media"
OUT.mkdir(parents=True, exist_ok=True)
APP = ROOT / "app"
DEMO = json.loads((APP / "data" / "demo_pets.json").read_text(encoding="utf-8"))
PET = DEMO["pets"][0]
PET_SCORE = round(PET["pawScore"])
PET_PHOTO = APP / PET["photo"]

HTML = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:'Baloo 2';font-weight:800;src:url('file:///{APP.as_posix()}/assets/fonts/Baloo2-800.woff2') format('woff2');}}
@font-face{{font-family:'Inter';font-weight:600;src:url('file:///{APP.as_posix()}/assets/fonts/Inter-600.woff2') format('woff2');}}
@font-face{{font-family:'Inter';font-weight:400;src:url('file:///{APP.as_posix()}/assets/fonts/Inter-400.woff2') format('woff2');}}
*{{box-sizing:border-box;margin:0}}
body{{width:1200px;height:630px;overflow:hidden;font-family:'Inter',sans-serif;color:#16261f;
 background:radial-gradient(900px 500px at 85% 10%,#ffe0cf 0%,transparent 60%),radial-gradient(700px 500px at 0% 100%,#d4f1e2 0%,transparent 60%),#fff8f1;}}
.wrap{{position:relative;width:1200px;height:630px;padding:54px 64px;display:flex;gap:36px}}
.left{{flex:1.05;display:flex;flex-direction:column;justify-content:center}}
.brand{{display:flex;align-items:center;gap:10px;margin-bottom:20px}}
.mark{{width:44px;height:44px;border-radius:50%;background:#156b4a;color:#fff8f1;display:grid;place-items:center;font-size:24px}}
.brandname{{font-family:'Baloo 2';font-weight:800;font-size:34px;letter-spacing:-.5px}}
.brandname em{{font-style:normal;color:#ff6b4a}}
h1{{font-family:'Baloo 2';font-weight:800;font-size:88px;line-height:.95;letter-spacing:-2px;margin-bottom:16px}}
h1 .acc{{color:#ff6b4a;position:relative}}
p.sub{{font-size:22px;line-height:1.45;color:#3f5549;max-width:590px;margin-bottom:22px}}
.chips{{display:flex;flex-wrap:wrap;gap:9px}}
.chip{{background:#156b4a;color:#fff;border-radius:999px;padding:8px 15px;font-weight:600;font-size:15px}}
.chip.alt{{background:#fff;color:#156b4a;border:1.5px solid rgba(21,107,74,.25)}}
.chip.coral{{background:#ff6b4a}}
.event{{margin-top:20px;font-size:14px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#71837a}}
.right{{position:relative;width:430px;display:flex;align-items:center}}
.photo{{width:100%;height:470px;border-radius:30px;border:8px solid #fff;object-fit:cover;box-shadow:0 30px 60px -30px rgba(15,60,44,.55);transform:rotate(2deg)}}
.score{{position:absolute;top:20px;right:-6px;background:#ff6b4a;color:#fff;border-radius:20px;padding:10px 16px;font-family:'Baloo 2';font-weight:800;font-size:34px;box-shadow:0 16px 30px -16px rgba(230,83,47,.9);transform:rotate(3deg)}}
.score small{{display:block;font-family:'Inter';font-size:10px;letter-spacing:.1em;font-weight:600;text-transform:uppercase}}
.badge{{position:absolute;left:-20px;bottom:16px;background:#fff;border-radius:18px;padding:12px 16px;box-shadow:0 18px 40px -24px rgba(15,60,44,.6);font-weight:600;font-size:14px;display:flex;gap:10px;align-items:center}}
.badge b{{font-family:'Baloo 2';font-size:26px;color:#156b4a}}
</style></head><body>
<div class="wrap">
  <div class="left">
    <div class="brand"><div class="mark">🐾</div><div class="brandname">Paw<em>Pledge</em></div></div>
    <h1>Turn <span class="acc">boops</span> into bowls.</h1>
    <p class="sub">Upload a pet photo. On-device AI scores its PawPularity, coaches a better shot, turns boops into capped sponsor funding — and sends the boost to the pets who need it most.</p>
    <div class="chips">
      <span class="chip">3 validated models</span>
      <span class="chip alt">RM0 server inference</span>
      <span class="chip alt">on-device ONNX</span>
      <span class="chip coral">sandbox demo</span>
    </div>
    <div class="event">PetFinder.my × Kaggle · AI Fur Good 2027</div>
  </div>
  <div class="right">
    <img class="photo" src="file:///{PET_PHOTO.as_posix()}" />
    <div class="score"><small>PawScore</small>{PET_SCORE}</div>
    <div class="badge">👆 <span><b>+RM0.25</b><br><span style="color:#71837a;font-weight:400">unlocked by one verified boop</span></span></div>
  </div>
</div>
</body></html>"""


async def main():
    html_path = OUT / "cover.html"
    html_path.write_text(HTML, encoding="utf-8")
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                                    headless=True, args=["--no-sandbox", "--allow-file-access-from-files"])
        page = await b.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        await page.goto(html_path.as_uri(), wait_until="load")
        await page.wait_for_timeout(1000)
        await page.screenshot(path=str(OUT / "cover.png"))
        shutil.copyfile(OUT / "cover.png", APP / "og-image.png")
        print("cover:", OUT / "cover.png")
        await b.close()


asyncio.run(main())
