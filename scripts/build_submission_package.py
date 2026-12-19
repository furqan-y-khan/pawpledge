"""Assemble the final human-submission package (text assets, media, links) for the YouTube/Kaggle steps."""
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
PKG = ROOT / "submission_package"
MEDIA = ROOT / "docs" / "media"
if PKG.exists():
    shutil.rmtree(PKG)
PKG.mkdir(parents=True)
(PKG / "media").mkdir()

copies = [
    (ROOT / "docs" / "writeup_final.md", PKG / "writeup_final.md"),
    (ROOT / "docs" / "writeup_body.md", PKG / "writeup_body.md"),
    (ROOT / "docs" / "user_steps.md", PKG / "user_steps.md"),
    (MEDIA / "youtube_metadata.md", PKG / "youtube_metadata.md"),
    (ROOT / "app" / "data" / "metrics.json", PKG / "metrics.json"),
    (MEDIA / "cover.png", PKG / "media" / "cover.png"),
    (MEDIA / "pawpledge_demo_3min.mp4", PKG / "media" / "pawpledge_demo_3min.mp4"),
    (MEDIA / "youtube_thumbnail.png", PKG / "media" / "youtube_thumbnail.png"),
]
for src, dst in copies:
    if src.exists():
        shutil.copyfile(src, dst)
    else:
        print("MISSING:", src)
shots = MEDIA / "screenshots"
if shots.exists():
    for p in sorted(shots.glob("*.png")):
        shutil.copyfile(p, PKG / "media" / p.name)
    if (shots / "captions.md").exists():
        shutil.copyfile(shots / "captions.md", PKG / "media" / "captions.md")

video_url = ""
if (ROOT / "docs" / "video_url.txt").exists():
    video_url = (ROOT / "docs" / "video_url.txt").read_text(encoding="utf-8").strip()

(PKG / "links.txt").write_text(
    "Live demo: https://furqan-y-khan.github.io/pawpledge/\n"
    "GitHub repo: https://github.com/furqan-y-khan/pawpledge\n"
    "Kaggle Notebook: https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models\n"
    "Competition: https://www.kaggle.com/competitions/petfinder-ai-fur-good\n"
    f"YouTube video: {video_url or '(upload docs/media/pawpledge_demo_3min.mp4 and paste here)'}\n",
    encoding="utf-8",
)

zip_path = ROOT / "docs" / "pawpledge_submission_assets.zip"
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(PKG.rglob("*")):
        if p.is_file():
            z.write(p, p.relative_to(PKG))
print("package:", PKG, "zip:", zip_path, f"{zip_path.stat().st_size / 1e6:.1f} MB")
