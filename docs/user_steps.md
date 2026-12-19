# Final manual steps (YouTube + Kaggle Writeup)

The engineering, models, demo, notebook, writeup text, cover, screenshots and video are prepared. Two steps
require your logged-in accounts (the API token can't create a Kaggle Writeup or upload to YouTube):

## 1) Upload the demo video to YouTube (≤ 3 minutes)

1. Go to https://studio.youtube.com and upload `docs/media/pawpledge_demo_3min.mp4`.
2. Title suggestion: **PawPledge — Turn boops into bowls (PetFinder.my AI Fur Good demo)**.
3. Visibility: **Unlisted** is fine if the judges can open the link; **Public** is even simpler.
4. Add the link here so the Writeup and app can link it: `docs/video_url.txt`
5. (If you want me to do this for you: log into YouTube in Chrome, close Chrome, and tell me which profile to
   use — I can drive the upload with Playwright.)

## 2) Create and submit the Kaggle Writeup

1. Open https://www.kaggle.com/competitions/petfinder-ai-fur-good and click the Writeup / Projects area.
2. Create one Writeup; choose **Main Track** if a track is requested.
3. **Title:** PawPledge — Turn boops into bowls
4. **Subtitle:** On-device AI that turns everyday pet-lover moments into steady funding for shelters and rescuers.
5. **Body:** paste `docs/writeup_final.md` (keep it under 1,500 words; the filled version is ~1,3xx words).
6. **Media Gallery:** upload:
   - `docs/media/cover.png` (cover)
   - `docs/media/screenshots/01_home.png` … `10_method_costs.png` (product screenshots)
   - the YouTube video link from step 1
7. **Project Files:** attach the public Notebook
   `https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models`
   (or "Add Notebook" → search `pawpledge-ai-fur-good-models`).
8. **Links inside the body/fields:**
   - Live demo: https://furqan-y-khan.github.io/pawpledge/
   - GitHub: https://github.com/furqan-y-khan/pawpledge
9. Click **Submit** (not just save draft). You can edit/resubmit until 2027-02-28 23:59 UTC.

## What is already live

- GitHub repo (public): https://github.com/furqan-y-khan/pawpledge
- Live demo (public, GitHub Pages): https://furqan-y-khan.github.io/pawpledge/
- Kaggle Notebook (public): https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models
- Video (local): `docs/media/pawpledge_demo_3min.mp4` (141 s, 1280×720, narration)
- Cover: `docs/media/cover.png`
- Writeup body: `docs/writeup_final.md` (tokens filled from the Notebook metrics)
