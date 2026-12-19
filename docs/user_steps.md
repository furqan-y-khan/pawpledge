# Final manual steps (YouTube + Kaggle Writeup)

## Current status — 2026-12-19

The Writeup is **PUBLISHED** on Kaggle (Main Track, writeup id `134195` / hackathon writeup id `98735`):
https://www.kaggle.com/competitions/petfinder-ai-fur-good/writeups/pawpledge-turn-boops-into-bowls

Verified through the official public Hackathon API:

- YouTube video in the Media Gallery: https://www.youtube.com/watch?v=EuZjSfZgT0s
- Cover image saved; 11 Media Gallery images
- Additional links: live demo, GitHub repository, Kaggle Notebook
- Attachments: `pawpledge-ai-fur-good-models.ipynb` and `pawpledge_submission_assets.zip`

**One fix is still needed:** the published body was pasted before the video URL was inserted and lost its
Markdown formatting. It currently contains `YOUR_VIDEO_ID` twice and has no headings/bold/table markup.
The final, corrected body (with the real YouTube link) is in `docs/writeup_body.md`.

1. Open the published Writeup editor.
2. Replace the whole description/body with the **raw text** of `docs/writeup_body.md` (open the file in Notepad or
   VS Code → select all → copy → paste; do not copy from a rendered chat/preview).
3. Keep the title/subtitle as they are, then **Save/Publish** again.
4. Re-run `python scripts/audit_submitted_writeup.py` — it should print `VERDICT: OK`.

The remaining steps below are kept for reference and for any future edits.

The engineering, models, demo, notebook, writeup text, cover, screenshots and video are ready.
Two steps need your logged-in accounts (the Kaggle API token cannot create a Writeup, and YouTube needs a Google login).

## 1) Upload the demo video to YouTube (≤ 3 minutes)

1. Open https://studio.youtube.com and upload `docs/media/pawpledge_demo_3min.mp4` (142 s, 1280×720, voiceover).
2. Use the ready-made title/description/tags in `docs/media/youtube_metadata.md`.
3. Visibility: **Public** (recommended; Unlisted also works if the link is accessible).
4. Paste the final URL into `docs/video_url.txt`, then run:
   `python scripts/fill_writeup.py`
   (this updates the video link inside the Writeup + `writeup_body.md`).
5. If you'd like me to automate the upload: sign in to YouTube in Chrome, close Chrome, and tell me — I can drive the upload with Playwright.

## 2) Create and submit the Kaggle Writeup

1. Open https://www.kaggle.com/competitions/petfinder-ai-fur-good → Writeups → create one Writeup.
2. Choose **Main Track** if a track is requested (it is the only track; Category Awards are separate).
3. **Title:** `PawPledge — Turn boops into bowls`
4. **Subtitle:** `On-device AI that turns everyday pet-lover moments into steady funding for shelters and rescuers.`
5. **Body:** paste the content of `docs/writeup_body.md` (starts with `**Live demo:**`; ≈1,420 words, under 1,500).
   Note: `writeup_body.md` still contains `YOUR_VIDEO_ID` until the YouTube link is filled — send me the link
   (or put it in `docs/video_url.txt` and run `python scripts/fill_writeup.py`) before pasting.
6. **Media Gallery:**
   - `docs/media/cover.png` (cover)
   - `docs/media/screenshots/01_home.png` … `12_mobile_spotlight.png`
   - YouTube link from step 1
7. **Project Files:** attach the public Notebook
   `https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models`
   (or search `pawpledge-ai-fur-good-models` via "Add Notebook").
8. If the form has a **Project Link / live demo** field, put
   `https://furqan-y-khan.github.io/pawpledge/` (it is also linked inside the body).
9. Links already inside the body:
   - Live demo: https://furqan-y-khan.github.io/pawpledge/
   - GitHub: https://github.com/furqan-y-khan/pawpledge
   - Notebook: https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models
10. Click **Submit** (not just save draft). You can edit/resubmit until **2027-02-28 23:59 UTC**
    (the competition allows one Writeup; drafts are not judged).

## Already live / verified

- GitHub repo (public): https://github.com/furqan-y-khan/pawpledge
- Live demo (public, GitHub Pages): https://furqan-y-khan.github.io/pawpledge/
- Public Kaggle Notebook: https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models
- Embeddable-widget demo page: https://furqan-y-khan.github.io/pawpledge/embed_demo.html
- Video (local, final asset): `docs/media/pawpledge_demo_3min.mp4`
- Cover: `docs/media/cover.png`
- Screenshots: `docs/media/screenshots/`
- Writeup body: `docs/writeup_body.md` (tokens filled from the Notebook's `metrics.json`)
- Packaged assets + links: `submission_package/` and `docs/pawpledge_submission_assets.zip`
