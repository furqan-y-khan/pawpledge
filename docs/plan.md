# Execution Plan — PawPledge (PetFinder.my AI Fur Good)

Working dir: `C:\Users\furka\Desktop\Kaggle\selfchoosekaggle`
Kaggle user: `furkaan309` · GitHub: `furqan-y-khan` · Deadline: 2027-02-28 23:59 UTC
All payments in the demo are simulated (labelled "sandbox").

## Environment facts (verified)

- Python 3.13 (`C:\Users\furka\AppData\Local\Programs\Python\Python313\python.exe`), kaggle 2.2.5,
  streamlit, fastapi, torch 2.12, torchvision 0.27, lightgbm, xgboost, catboost, onnx, optuna, transformers.
- Local GPU: GTX 1050 4 GB (small models OK; final training on Kaggle GPU).
- Kaggle GPU quota: 30 h/week (verified via `kaggle quota`).
- Network: Python requests/urllib reach GitHub, HF, PyPI, Google Storage. `curl.exe` is blocked. Use Python for HTTP.
- GitHub token exists in git credential helper for user `furqan-y-khan` (works via `git credential fill`).
  No Hugging Face token, no gh CLI.
- Dataset downloads: CLI stalled → using `scripts/download_kaggle.py` (resumable streaming).
  - Competition bundle `petfinder-ai-fur-good` = 3,124,678,208 bytes.
  - Pawpularity mirror `schulta/petfinder-pawpularity-score-clean` = 1,027,798,073 bytes
    (contains train.csv, train/*.jpg, test.csv, test/*.jpg).

## Directory layout

```
competition_info/     official pages (Description, Evaluation, rules, ...)
data/raw/             downloaded datasets (competition + pawpularity mirror)
docs/                 concept.md, plan.md, submission_checklist.md
modeling/             feature engineering + training scripts (local CPU/smoke tests)
kaggle/notebook/      kernel-metadata.json + pawpledge-kaggle.ipynb (final GPU notebook)
app/                  static web app (Vite/vanilla or plain, ONNX Runtime Web)
scripts/              helper scripts (downloads, kaggle, github, screenshots, video)
```

## Milestones

### M0 — Setup & data (in progress)
- [x] Understand rules, rubric, prizes, timeline, judge feedback.
- [x] Configure token, check GitHub/Kaggle access, quota.
- [ ] Download + unzip both datasets; inspect schemas / image counts.
- [ ] EDA summary JSON (class balance, duplicates, image sizes, flags correlation).

### M1 — Models (local iteration, then Kaggle GPU)
- [ ] PawPularity Vision: 5-fold EfficientNet-B0 (or ConvNeXt-Tiny) @ 224, multi-task (score + 12 flags).
  Baselines: mean predictor, handcrafted image-feature Ridge. Metrics JSON: RMSE, MAE, R², per-flag AP.
- [ ] Adoption Forecaster: features = tabular + text TF-IDF + our photo features.
  Compare baselines (majority, logistic) vs LightGBM/CatBoost; ablations; QWK.
  Also train the compact deployable model (tabular + photo features only) for the app.
- [ ] PetCheck/Species: ImageNet MobileNetV3-small (torchvision pretrained) → ONNX; verify cats/dogs
  and "not a pet" behavior.
- [ ] BoopGuard: synthetic event generator + LightGBM; ROC-AUC/PR-AUC; save model ONNX or rules+model.
- [ ] Export ONNX (pawpularity, adoption deployable, petcheck, boopguard) with parity checks
  (ONNXRuntime vs PyTorch) and quantization/size tradeoff.

### M2 — Kaggle GPU final notebook
- [ ] Build `pawpledge-kaggle.ipynb` (self-contained, runs end-to-end on Kaggle GPU, internet on):
  EDA → PawPularity (CV + baselines + error analysis) → adoption (QWK + ablations) → BoopGuard →
  ONNX export + parity → cost simulation → conclusions/limitations.
- [ ] Push via `kaggle kernels push`, run on GPU, collect metrics + ONNX outputs (download output files).
- [ ] Verify notebook is public and attached later to the Writeup.

### M3 — Web app (static, client-side ONNX)
- [ ] UI/UX: landing, upload/camera, PawCard, flags/tips, adoption forecast form, boop/streak/badges,
  Rescue Spotlight + Boop Battle + leaderboards, Studio dashboard, Plus/Pro sandbox checkout,
  sponsor pool dashboard, BoopGuard panel, cost calculator, about/method page.
- [ ] Wire ONNX Runtime Web (vendored), matching preprocessing, image validation, error handling,
  localStorage persistence, seeded synthetic community data, sample images.
- [ ] Embeddable widget (`embed.js` snippet) + integration docs for PetFinder.my.
- [ ] Test with Playwright (screenshots) + fresh images not in training data.

### M4 — Deploy & verify
- [ ] Create public GitHub repo `pawpledge` (API), push code/models/app; enable GitHub Pages; verify URL.
- [ ] Verify fresh-input inference from deployed URL (Playwright), mobile viewport, no console errors.

### M5 — Submission assets
- [ ] Cover image, product screenshots, media gallery assets.
- [ ] 3-minute demo video (Playwright recording + captions/voiceover, ≤3:00, ≤100MB for YouTube).
- [ ] Writeup ≤1,500 words with cost/funds estimate per 1,000 users, validation results, limitations,
  links (demo, GitHub, notebook, video).
- [ ] Complete `docs/submission_checklist.md`; submit Writeup on Kaggle (user/API), attach notebook,
  add media, verify "Submitted" status and links alive.

### M6 — Post-submit (until judging ends)
- [ ] Keep demo online; monitor links; respond to discussion; update if rules change.

## Working agreements / reminders

- Never paste tokens into outputs; read GitHub token via `git credential fill` in memory only.
- Never scrape/query live PetFinder.my.
- All demo payments are simulated; label clearly.
- Keep every reported number traceable to a metrics JSON file produced by code.
- Use `kaggle quota` before launching GPU runs; prefer ≤2 h per notebook run.
