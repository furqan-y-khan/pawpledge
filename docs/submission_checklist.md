# Submission checklist — PetFinder.my – AI Fur Good

Deadline: **2027-02-28 23:59 UTC** · Winners ~2027-04-30 · One Writeup per team.
Live demo must stay online through judging.

## Required (from official Evaluation + Submission Requirements)

- [ ] **Kaggle Writeup** (≤1,500 words) created and **submitted** (not draft) on the competition
- [ ] **Live project link** accessible to judges without credentials; working on fresh inputs
- [ ] **Public Kaggle Notebook** attached under `Project Files`, runs end-to-end
- [ ] **Public GitHub repository** linked (app code outside the Notebook)
- [ ] **Media Gallery:** cover image, product screenshots, **YouTube walkthrough video ≤ 3 min**
- [ ] Writeup explains: who pays; how money reaches PetFinder.my/shelters/rescuers; which payment/sponsor
      hooks are simulated; model validation in the Notebook; monthly hosting + inference cost per 1,000 active
      users vs expected funds raised
- [ ] No API keys / passwords in public Writeup or attached Notebooks
- [ ] Purely digital fundraising (no merch/logistics); **no scraping/querying live PetFinder.my**
- [ ] Demo payments simulated and clearly labelled

## Product readiness

- [ ] Fresh photo upload works on the live site (ONNX loads from GitHub Pages, no console errors)
- [ ] Non-pet image warning and invalid-file error handling
- [ ] Adoption outlook works with the final compact model
- [ ] Boop once/pet/day, sponsor caps, streak updates
- [ ] Sandbox donation receipt, subscription sandbox flow, sponsor pool funding
- [ ] Multi-photo best-pick gated by Pet Parent Plus (premium award)
- [ ] BoopGuard console presets show risk differences (Studio)
- [ ] Sandbox ledger visible in Studio
- [ ] Mobile layout checked (no horizontal overflow)
- [ ] `reset demo data` works
- [ ] All external links correct (GitHub, Notebook, competition)

## Model / Notebook readiness

- [ ] Final Notebook v4+ runs end-to-end on Kaggle GPU with no errors
- [ ] `metrics.json`, ONNX models, OOF predictions, figures saved in `/kaggle/working/pawpledge`
- [ ] Best-fold PawPularity ONNX parity-checked; int8 size measured
- [ ] Adoption compact ONNX parity-checked; full LightGBM QWK + ablations recorded
- [ ] BoopGuard metrics + ONNX included; synthetic data clearly labelled
- [ ] Notebook is **public** and attached to the Writeup
- [ ] App `data/metrics.json` matches the Notebook metrics (no hard-coded stale numbers)

## Assets

- [ ] Final cover image (`docs/media/cover.png`)
- [ ] Final screenshots: Boost result, PawCard, Spotlight, Studio/BoopGuard, Plus, Method
- [ ] Final 3-minute video (`docs/media/pawpledge_demo_3min.mp4`) uploaded to YouTube (≤3:00)
- [ ] YouTube link added to Writeup, Media Gallery, README, Method page
- [ ] Final Writeup text (`docs/writeup.md`) ≤1,500 words with real numbers and links

## Final verification (after submit)

- [ ] Writeup status = Submitted, visible to public
- [ ] Open the Writeup in a logged-out browser: all links work, video plays, notebook opens publicly
- [ ] Live site still loads and inference works
- [ ] Sponsor pools / premium plans do not require login
- [ ] Keep GitHub Pages + Kaggle Notebook online until judging ends
