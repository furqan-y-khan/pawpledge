# PawPledge — Turn boops into bowls 🐾

**Submission for [PetFinder.my – AI Fur Good](https://www.kaggle.com/competitions/petfinder-ai-fur-good) ($50,000 hackathon).**

PawPledge is a working digital fundraising system for PetFinder.my, shelters and rescuers. Pet lovers upload a
pet photo, an **on-device AI** scores its photo appeal (PawPularity), coaches a better photo and turns the moment
into a shareable card; friends boop, capped **sponsor Boop Pools** convert verified boops into ringgit, an
**adoption-forecast model** decides which rescue pets need the boost most, and a **BoopGuard** abuse-risk model
protects the pools. Pet owners and shelters can upgrade to premium plans.

- **Live demo:** https://furqan-y-khan.github.io/pawpledge/
- **Demo video (2:22):** https://www.youtube.com/watch?v=EuZjSfZgT0s
- **Kaggle Notebook (models + validation):** https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models
- **Competition Writeup (submitted 2026-12-19, Main Track):** https://www.kaggle.com/competitions/petfinder-ai-fur-good/writeups/pawpledge-turn-boops-into-bowls
- **All payments / sponsor pools in the demo are simulated (sandbox). No real money moves.**

![PawPledge home screen](docs/media/screenshots/01_home.png)

## Why it wins against the rubric

| Category (weight) | How PawPledge scores |
|---|---|
| Data Science & Modeling (30%) | Three validated models with baselines, ablations and error analysis: PawPularity Vision (EfficientNet-B0 multi-task, 5-fold CV RMSE), Adoption Forecaster (LightGBM QWK + ablation ladder + compact MLP), BoopGuard (held-out-account ROC-AUC/PR-AUC). Every ONNX model used by the app is exported and parity-checked in the Notebook. |
| Impact & Viability (30%) | Several independent payers: pet lovers (micro-donations), pet owners (Pet Parent Plus RM9.90/mo), shelters (Shelter Pro RM49/mo), local brands (capped Boop Pools). 0% platform fee on donations. Transparent money flow + safeguards (rate limits, one boop/pet/day, BoopGuard, 24h credit holds, sponsor hard caps, verified-shelter payouts). |
| Functionality & UX (20%) | A live, responsive web app with fresh-input inference in the browser, sample images, clear edge-case handling (non-pet uploads, missing fields, already-booped-today, capped pools), shareable PawCard and client-side ONNX models cached after first load. |
| Operating Cost & Margin (10%) | ONNX Runtime Web = **RM0 server inference**. Static hosting; the model is cached by the browser. A built-in calculator compares hosting + payment fees per 1,000 active users with expected funds raised; defaults are deliberately conservative. |
| Writeup & Demo Video (10%) | ≤1,500-word Writeup + 3-minute walkthrough video, cost table, validation numbers and an honest limitations section. |
| Bonus: Budget Deployment | Zero-server architecture and a cost calculator; self-host instructions (static assets + CDN). |
| Bonus: Community Engagement | Daily boop streaks, Boop Battles, leaderboards, share cards and an ML-picked daily Spotlight. |
| Bonus: Premium Feature | Pet Parent Plus and Shelter Pro subscriptions, plus sponsor Boop Pools — all testable in the sandbox. |

## Repository map

```
app/                     Live static web app (HTML/CSS/JS + ONNX Runtime Web + exported models)
  js/ml.js               On-device inference (PawPularity Vision, pet check, Adoption, BoopGuard)
  js/views/              Boost, Spotlight, Studio, Plus, Method pages
  models/                Exported ONNX models used in the browser
  data/                  Demo pets (starter-dataset samples), metrics.json, model contracts
modeling/                Local training / baseline scripts + BoopGuard synthetic generator
kaggle/notebook/         Public reproducible Notebook (pawpledge-kaggle.ipynb) + kernel metadata
scripts/                 Dataset download, GitHub/Pages deploy, Playwright screenshots, notebook builder
competition_info/        Official competition pages (Description, Evaluation, Rules, …)
docs/                    Concept, plan, submission checklist, screenshots
```

## Models (all run client-side in the browser)

| Model | Architecture | Validation | Size |
|---|---|---|---|
| **PawPularity Vision** | EfficientNet-B0, 13 heads (score + 12 flags), 5-fold CV | **OOF RMSE 19.74**, MAE 14.56, R² 0.081, flag mAP 0.696 (mean baseline 20.59); best-fold ONNX RMSE 19.14 | ~17 MB |
| **Adoption Forecaster** | Full: LightGBM on tabular + description TF-IDF/SVD + photo features. App: compact 21-feature MLP | Full **QWK 0.420**; browser MLP **QWK 0.296**; ablations + baselines in `metrics.json` | <0.1 MB |
| **BoopGuard** | LightGBM + deployable MLP on 25 account-behaviour features | Held-out-account **ROC-AUC 0.876 / PR-AUC 0.729** on **synthetic** logs (bot rate 4.8%) | <0.1 MB |
| **PetCheck** | ImageNet MobileNetV3-Small | Cat vs dog vs not-a-pet check (client-side) | ~10 MB |

## Run the app locally

```powershell
# Serve the static app at http://127.0.0.1:8765 (a custom server is needed on Windows so .mjs is served as JS)
python scripts/serve_app.py
```

Everything in the demo runs in your browser. Payments, subscriptions and sponsor pools are sandbox simulations.

## Reproduce the models

The public Notebook `kaggle/notebook/pawpledge-kaggle.ipynb` is the source of truth. To run it you need:

- Competition data: `petfinder-ai-fur-good` (attached via `competition_sources`)
- PawPularity dataset: `schulta/petfinder-pawpularity-score-clean` (attached via `dataset_sources`)
- GPU + internet enabled

It trains all three models, saves OOF predictions / figures / ONNX exports / `metrics.json` under
`/kaggle/working/pawpledge`, and runs parity checks with ONNX Runtime.

## Data and honesty notes

- Starter data only: PetFinder.my Adoption Prediction (14,993 profiles) and the competition's Pawpularity
  starter data (9,912 labelled photos) from Kaggle; no live PetFinder.my pages are scraped or queried.
- BoopGuard is trained on **documented synthetic** engagement logs (the competition explicitly allows synthetic
  transaction logs for testing flows). Production would retrain on production event logs.
- Photo flags and adoption labels are **correlational**; PawPularity is derived from historical page views.
- Demo pets are starter-dataset samples, clearly labelled; community counts are seeded synthetic values.
- All sandbox payments are simulated; live gateway adapters are documented but disabled in the demo.

## License / attribution

Code in this repository is provided for the PetFinder.my – AI Fur Good hackathon. Datasets remain under their
original PetFinder.my / Kaggle terms. Fonts: Baloo 2 & Inter (SIL Open Font License).

Built with ❤️ for shelter pets — **turn boops into bowls.**
