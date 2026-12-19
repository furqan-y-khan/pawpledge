"""Record the 3-minute PawPledge demo video (screen walkthrough + TTS voiceover).

Steps: 1) synthesize narration with Windows SAPI, 2) record the app with Playwright while pacing scenes to
the narration, 3) pad/concat audio to the scene timeline, 4) mux into an MP4 with ffmpeg.
Run after final models/data are deployed locally (`python scripts/serve_app.py`).
"""
import asyncio
import json
import shutil
import subprocess
import time
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
MEDIA = ROOT / "docs" / "media"
MEDIA.mkdir(parents=True, exist_ok=True)
TTS_DIR = MEDIA / "tts"
BASE = "http://127.0.0.1:8765"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

NARRATION = [
    ("hook", "Every day, pet lovers share photos, vote on cuteness, and cheer for animals online. "
             "PetFinder dot my has over two hundred thousand animals waiting for a home. "
             "But a lonely donate button rarely turns that love into funding. So we built PawPledge."),
    ("upload", "Upload any pet photo. Nothing leaves your browser. Our PawPularity model scores photo appeal "
               "from zero to one hundred, flags twelve composition details, and gives coaching tips. "
               "A lightweight model also checks that it's really a cat or dog."),
    ("card", "One click makes a shareable PawCard. Then enter a few listing details, and the Adoption Forecaster "
             "predicts how fast this pet will be adopted, trained on nearly fifteen thousand PetFinder profiles."),
    ("boop", "When the moment feels good, boop the pet. One free boop per day unlocks ringgit from a capped "
             "sponsor pool. Direct micro-donations are one click away, with sandbox receipts."),
    ("spotlight", "The Rescue Spotlight isn't random. Our ML picker balances photo appeal, slow-adoption risk, "
                  "and uncertainty, so pets who might wait longest get attention first. Boop Battles and "
                  "leaderboards turn a cute moment into a daily habit."),
    ("studio", "Shelter Studio gives rescuers a boost-priority queue, forecasts, and CSV export. And BoopGuard "
               "protects sponsors. Switch to a coordinated bot burst, and the on-device risk model blocks it "
               "before money moves. Caps, rate limits, and credit holds add defense in depth."),
    ("plus", "Pet owners can upgrade to Pet Parent Plus for unlimited photo reports, multi-photo best-pick, "
             "and premium cards. Shelters choose Shelter Pro. Local brands fund capped Boop Pools. Every "
             "payment here is a sandbox, and the production flow is documented."),
    ("method", "All three models are validated in a public Kaggle Notebook: five-fold validation, baselines, "
               "ablations, error analysis, and ONNX parity checks. Because inference runs in the browser, server "
               "cost is zero. At one thousand active users, projected funds to shelters are about eight hundred "
               "and twenty ringgit a month, against roughly two hundred ringgit in costs."),
    ("close", "PawPledge turns everyday pet-lover moments into steady, transparent funding, with AI that "
              "respects privacy, protects sponsors, and helps the right pets get seen. Turn boops into bowls."),
]


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        print(p.stdout[-1500:])
        print(p.stderr[-1500:])
        raise RuntimeError(f"command failed: {cmd}")
    return p.stdout.strip()


def synth_tts():
    if TTS_DIR.exists():
        shutil.rmtree(TTS_DIR)
    TTS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {"segments": []}
    for i, (key, text) in enumerate(NARRATION):
        wav = TTS_DIR / f"{i:02d}_{key}.wav"
        manifest["segments"].append({"wav": str(wav), "text": text})
    mpath = TTS_DIR / "manifest.json"
    mpath.write_text(json.dumps(manifest), encoding="utf-8")
    ps1 = TTS_DIR / "tts.ps1"
    ps1.write_text(r"""
param([string]$ManifestPath)
$manifest = Get-Content $ManifestPath -Raw | ConvertFrom-Json
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
try { $s.SelectVoice('Microsoft Zira Desktop') } catch {}
$s.Rate = 1
foreach ($seg in $manifest.segments) {
  $s.SetOutputToWaveFile($seg.wav)
  $s.Speak($seg.text)
}
$s.Dispose()
Write-Output "tts done"
""", encoding="utf-8")
    out = run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1), "-ManifestPath", str(mpath)])
    print(out)
    durations = {}
    for i, (key, text) in enumerate(NARRATION):
        wav = TTS_DIR / f"{i:02d}_{key}.wav"
        d = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)]))
        durations[key] = d
        print(f"{key:10s} audio {d:5.1f}s")
    return durations


async def record(durations):
    targets = {key: d + 0.9 for key, d in durations.items()}
    print("total target:", round(sum(targets.values()), 1), "s")

    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=CHROME, headless=True,
                                          args=["--no-sandbox", "--disable-dev-shm-usage"])
        context = await browser.new_context(viewport={"width": 1280, "height": 720},
                                            record_video_dir=str(MEDIA / "raw_video"),
                                            record_video_size={"width": 1280, "height": 720})
        page = await context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

        async def scene(key, action):
            t0 = time.monotonic()
            await action()
            remain = targets[key] - (time.monotonic() - t0)
            if remain > 0:
                await page.wait_for_timeout(int(remain * 1000))

        async def scroll_to(sel, block="start", extra_ms=400):
            await page.evaluate("([s,b]) => { const el=document.querySelector(s); if(el) el.scrollIntoView({behavior:'smooth', block:b}); }", [sel, block])
            await page.wait_for_timeout(extra_ms)

        async def hook():
            await page.goto(BASE + "/#/boost", wait_until="domcontentloaded")
            await page.wait_for_selector("h1")
            await page.wait_for_timeout(700)
            await page.mouse.wheel(0, 140)

        async def upload():
            await page.locator(".sample-btn").nth(0).click()
            await page.wait_for_selector("#resultsBox .result-card", timeout=300000)
            await page.wait_for_timeout(900)
            await scroll_to("#resultsBox .result-card", "start", 1500)
            await page.mouse.wheel(0, 260)
            await page.wait_for_timeout(1200)

        async def card():
            await scroll_to("#pawCardCanvas", "center", 1600)
            await page.wait_for_timeout(900)
            await scroll_to("#adoptionForm", "center", 900)
            await page.locator("#adoptionForm button[type=submit]").click()
            await page.wait_for_selector("#adoptionOut .forecast", timeout=120000)
            await page.wait_for_timeout(700)
            await scroll_to("#adoptionOut", "center", 900)

        async def boop():
            await scroll_to(".card-dark", "center", 900)
            await page.locator('.card-dark [data-action="boop"]').click()
            await page.wait_for_timeout(900)
            await page.locator('.card-dark [data-action="donate"]').nth(1).click()
            await page.wait_for_timeout(800)
            await page.locator("#confirmDonate").click()
            await page.wait_for_timeout(1000)
            await page.locator("#doneDonate").click()
            await page.wait_for_timeout(700)

        async def spotlight():
            await page.goto(BASE + "/#/spotlight", wait_until="domcontentloaded")
            await page.wait_for_selector("h2")
            await page.wait_for_timeout(900)
            await page.mouse.wheel(0, 480)
            await page.wait_for_timeout(1600)
            await scroll_to(".battle", "center", 1000)
            await page.locator('.battle .vote-btn').first.click()
            await page.wait_for_timeout(900)
            await page.mouse.wheel(0, 620)
            await page.wait_for_timeout(1200)

        async def studio():
            await page.goto(BASE + "/#/studio", wait_until="domcontentloaded")
            await page.wait_for_selector("h2")
            await page.wait_for_timeout(800)
            await page.mouse.wheel(0, 420)
            await page.wait_for_timeout(1400)
            await scroll_to(".risk-panel", "center", 1100)
            presets = page.locator('[data-action="guard-preset"]')
            await presets.nth(0).click()
            await page.wait_for_timeout(1400)
            await presets.nth(2).click()
            await page.wait_for_timeout(1600)

        async def plus():
            await page.goto(BASE + "/#/plus", wait_until="domcontentloaded")
            await page.wait_for_selector("h2")
            await page.wait_for_timeout(900)
            await page.mouse.wheel(0, 280)
            await page.wait_for_timeout(900)
            await page.locator('[data-action="subscribe"]').first.click()
            await page.wait_for_timeout(700)
            await page.locator("#confirmPlan").click()
            await page.wait_for_timeout(700)
            await page.locator("#donePlan").click()
            await page.wait_for_timeout(800)
            await page.mouse.wheel(0, 650)
            await page.wait_for_timeout(1400)

        async def method():
            await page.goto(BASE + "/#/method", wait_until="domcontentloaded")
            await page.wait_for_selector("h2")
            await page.wait_for_timeout(800)
            await page.mouse.wheel(0, 420)
            await page.wait_for_timeout(1600)
            await scroll_to("#economics", "start", 1200)
            await page.locator("#calc-mau").evaluate(
                "el => { el.value = 3000; el.dispatchEvent(new Event('input', {bubbles:true})); }")
            await page.wait_for_timeout(1400)
            await page.locator("#calc-donorPct").evaluate(
                "el => { el.value = 4; el.dispatchEvent(new Event('input', {bubbles:true})); }")
            await page.wait_for_timeout(1200)

        async def close():
            await page.goto(BASE + "/#/boost", wait_until="domcontentloaded")
            await page.wait_for_selector("h1")
            await page.evaluate("window.scrollTo(0,0)")
            await page.wait_for_timeout(900)

        actions = {"hook": hook, "upload": upload, "card": card, "boop": boop, "spotlight": spotlight,
                   "studio": studio, "plus": plus, "method": method, "close": close}
        scenes = []
        for key, text in NARRATION:
            await scene(key, actions[key])
            scenes.append((key, targets[key]))
        await context.close()
        await browser.close()
        vids = sorted((MEDIA / "raw_video").glob("*.webm"), key=lambda p: p.stat().st_mtime)
        print("video files:", [v.name for v in vids], "errors:", errors[:5])
        return vids[-1], scenes, errors


def build_audio(durations, scenes):
    """Pad each narration clip to its scene length, then concat to a single voice.wav."""
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    names = [key for key, _ in NARRATION]
    for i, (key, _) in enumerate(NARRATION):
        cmd += ["-i", str(TTS_DIR / f"{i:02d}_{key}.wav")]
    # skip full build: use per-scene padded files then concat via concat demuxer
    parts = []
    for i, (key, text) in enumerate(NARRATION):
        src = TTS_DIR / f"{i:02d}_{key}.wav"
        dst = TTS_DIR / f"padded_{i:02d}_{key}.wav"
        target = dict(scenes)[key]
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
             "-af", f"apad=whole_dur={target:.2f}", "-ar", "44100", "-ac", "2", str(dst)])
        parts.append(dst)
    lst = TTS_DIR / "concat.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    voice = MEDIA / "voiceover.wav"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(lst), "-c", "copy", str(voice)])
    return voice


def mux(video, voice):
    out = MEDIA / "pawpledge_demo_3min.mp4"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-i", str(voice),
         "-filter_complex", "[1:a]loudnorm=I=-16:LRA=11:TP=-1.5,apad[a]", "-map", "0:v", "-map", "[a]", "-shortest",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])
    dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)]))
    print("final video:", out, "duration", round(dur, 1), "s", "size MB", round(out.stat().st_size / 1e6, 1))
    return out, dur


async def main():
    durations = synth_tts()
    video, scenes, errors = await record(durations)
    voice = build_audio(durations, scenes)
    out, dur = mux(video, voice)
    print("done:", out, "duration", dur, "errors", errors[:3])


if __name__ == "__main__":
    asyncio.run(main())
