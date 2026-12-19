"""One-command post-Notebook pipeline: integrate a Kaggle version output, regenerate demo assets,
screenshots, cover, video, writeup, and the submission package. Requires the local app server on :8765."""
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
PY = sys.executable
VERSION = sys.argv[1] if len(sys.argv) > 1 else "5"
STEPS = [
    ("Integrate Kaggle outputs", ["scripts/integrate_kaggle_outputs.py", VERSION]),
    ("Regenerate demo pets with final models", ["scripts/build_demo_assets.py"]),
    ("Final screenshots", ["scripts/make_final_screenshots.py"]),
    ("Cover image", ["scripts/make_cover.py"]),
    ("Demo video (records ~2.5 min + TTS)", ["scripts/make_demo_video.py"]),
    ("Fill Writeup tokens", ["scripts/fill_writeup.py"]),
    ("Count Writeup words", ["scripts/count_words.py", "docs/writeup_final.md"]),
    ("Submission package", ["scripts/build_submission_package.py"]),
]


def server_ok():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8765/", timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def main():
    if not server_ok():
        print("ERROR: local server not reachable on http://127.0.0.1:8765 (run scripts/serve_app.py first)")
        sys.exit(2)
    for label, args in STEPS:
        t0 = time.time()
        print(f"=== {label} ===", flush=True)
        cmd = [PY, str(ROOT / args[0]), *args[1:]]
        r = subprocess.run(cmd, cwd=str(ROOT))
        print(f"--- {label}: exit {r.returncode} in {time.time() - t0:.1f}s ---", flush=True)
        if r.returncode != 0:
            print(f"STOPPED at: {label}")
            sys.exit(r.returncode)
    print("ALL FINAL ASSETS REGENERATED")


if __name__ == "__main__":
    main()
