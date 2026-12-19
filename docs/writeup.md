# PawPledge — Turn boops into bowls

**Subtitle:** On-device AI that turns everyday pet-lover moments into steady funding for shelters and rescuers.

**Live demo:** https://furqan-y-khan.github.io/pawpledge/ · **Code:** https://github.com/furqan-y-khan/pawpledge ·
**Notebook:** https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models · **Video:** {{VIDEO_URL}}

## The problem

A lonely "Donate Now" button rarely sparks giving. PetFinder.my — Malaysia's leading animal-welfare platform with
230,000+ animals listed and 89,000 adoptions — sees shelters and individual rescuers stretched thin; they have
neither time for supply drives nor budget for AI tools that cost more to run than they raise. Meanwhile pet
lovers share photos, vote on cuteness and boop animals every day — moments that currently fund nothing.

## The product (testable in two minutes)

**PawPledge** turns those moments into steady funding. It is a standalone web app and an embeddable widget for
PetFinder.my pet pages (two lines of HTML).

1. **Boost a pet.** Upload any photo (or pick a starter-dataset demo pet). Three models run in the browser via
   ONNX Runtime Web: PawPularity Vision returns a 0–100 **PawScore**, 12 composition flags and plain-language
   coaching tips; a lightweight pet check confirms cat/dog/non-pet; the Adoption Forecaster turns a few listing
   fields into an **adoption outlook**. The moment becomes a shareable **PawCard** (PNG / Web Share).
2. **Boop it.** One free boop per pet per day builds a streak and unlocks sponsor ringgit from a hard-capped
   **Boop Pool** (e.g. RM0.10 per verified boop, RM500 cap). Direct donations of RM5/10/20 use a simulated
   checkout with a sandbox receipt.
3. **Rescue Spotlight & Boop Battles.** The ML **Spotlight Picker** ranks pets by
   `0.5 × (PawScore/100) + 0.5 × P(predicted stay ≥31 days) + 0.15 × uncertainty`, favouring cute pets predicted
   to wait longest. Daily battles add a second capped sponsor conversion; leaderboards and streaks reward repeat
   activity.
4. **Shelter Studio.** A demo dashboard with the boost-priority queue, predicted pace, slow-adoption risk, CSV
   export, embed snippet and a **BoopGuard** console where judges switch between a devoted fan and a bot burst
   and watch the exported ONNX model score each account.
5. **Premium.** Pet Parent Plus (RM9.90/mo: unlimited reports, **multi-photo best-pick**,
   premium cards/badges, early access to new coaching features) and Shelter Pro (RM49/mo: bulk scoring, forecasts, priority queue,
   analytics, export, widget; first 20 listings free).

The same build covers all three category-award angles: **Budget Deployment** (RM0 server inference, static CDN,
browser-cached models), **Community Engagement** (daily boops, streaks, Boop Battles, leaderboards, share cards) and
**Premium Features** (testable Pet Parent Plus / Shelter Pro plans).

## Who pays, and how the money moves

| Payer | Why they pay | Flow |
|---|---|---|
| Pet lovers | Impulse micro-donations after a cute moment; streaks | Hosted checkout (FPX/card in production) → PetFinder.my trust account → verified shelter/rescuer. **100% of donations minus payment fees**; 0% platform fee on donations. |
| Sponsors (local brands) | Measurable cause-marketing with a hard cap and report | Invoiced Boop Pool (no card fee) → verified shelters; BoopGuard and caps protect the pool. |
| Pet owners | Better photos → faster adoption; identity/badges; impact report | Pet Parent Plus subscription; revenue funds platform operations so donations stay fee-free. |
| Shelters | Save time on photo editing, prioritisation and reporting | Shelter Pro subscription; free for small rescuers (<20 listings). |

**Simulated vs production hooks.** Every payment, subscription and sponsor pool in the demo is simulated and
labelled "Sandbox" — no card fields are collected and no money moves. In production a hosted FPX/card checkout
creates a payment intent; a signed webhook writes a ledger entry; donations settle into PetFinder.my's trust
account and verified shelters receive scheduled payouts with statements. Sponsor pools are invoiced with a signed
insertion order and a monthly impact report; premium plans use recurring billing. Sandbox receipts carry amounts,
estimated fees, net-to-shelter and reference IDs so judges can test the flow end to end.

## The models, validation and error analysis

All model metrics come from the public Notebook's 5-fold cross-validation, saved in `metrics.json`.

**PawPularity Vision** — EfficientNet-B0, one head for the score (MSE) and one for the 12 flags (BCE), trained
multi-task on **9,912** labelled PawPularity photos with a 5-fold stratified split. Out-of-fold
**RMSE {{PAW_RMSE}}**, MAE {{PAW_MAE}}, R² {{PAW_R2}}, mean flag average precision {{PAW_MAP}}. Baselines: mean
predictor RMSE {{PAW_MEAN_RMSE}}; handcrafted colour/sharpness/edge features with ridge RMSE {{PAW_RIDGE_RMSE}}
and HistGradientBoosting RMSE {{PAW_HGB_RMSE}} (3,000-image subset); a composition-flag oracle RMSE
{{PAW_ORACLE_RMSE}} — showing the raw image, not just metadata, carries the signal. Error analysis covers
score-decile residuals, worst cases and per-flag AP. The Notebook exports the best-fold ONNX; a PyTorch re-check
of that export gives **max |Δscore| = {{PAW_PARITY}}**, and the cell also produces an int8 variant for size
comparison. Honest limits:
PawPularity is page-view-derived and historical; the 12 flags are descriptive annotations that are only weakly
correlated with the score in this starter data (|r| ≤ 0.03), so the coaching tips are expert-informed heuristics,
not causal claims.

**Adoption Forecaster** — LightGBM on 14,993 profiles with 5-fold CV, quadratic weighted kappa (QWK): full model
(tabular + handcrafted text + TF-IDF/SVD + first-photo features from the PawPularity ensemble) **QWK
{{ADOPT_FULL_QWK}}**; ablations: tabular only {{ADOPT_TAB_QWK}}, + photo features {{ADOPT_TAB_PHOTO_QWK}},
+ description text {{ADOPT_TAB_TEXT_QWK}}. Baselines: majority {{ADOPT_MAJ_QWK}}; logistic regression on one-hot
tabular {{ADOPT_LOG_QWK}}. The browser ships a 21-feature MLP (profile fields + photo score/flags) with OOF
**QWK {{ADOPT_COMPACT_QWK}}**, exported to ONNX and parity-checked (**max |Δ| = {{ADOPT_PARITY}}**). The Notebook reports both
so the trade-off is visible; we use these predictions correlationally, not causally.

**BoopGuard** — account-level LightGBM + deployable MLP on 25 behavioural features (velocity, device/IP sharing,
account age, captcha behaviour, pet concentration, action mix). Data is a **documented synthetic** event log
(6,000 accounts, 21 days, overlapping human/bot patterns; accounts split 80/20, no account in both sides):
ROC-AUC {{BOOP_AUC}}, PR-AUC {{BOOP_AP}}, best F1 {{BOOP_F1}} at bot rate {{BOOP_RATE}}; the exported MLP scores
the Studio console live. This validates the pipeline and decision economics; production would retrain on real logs.

## Safeguards against bots and abuse

- One boop per pet per day; per-account rate limits; captcha triggers; device/IP checks.
- **BoopGuard** risk score (block/hold/allow) plus **24-hour credit holds** before sponsor conversion.
- Sponsor pools have a **hard cap** and signed budget; conversions stop automatically when exhausted.
- Only **verified shelters** receive payouts; transparent ledger with receipts and statements; refund/idempotency
  hooks for payments.
- **No scraping** of live PetFinder.my; demo pets are starter-dataset samples; on-device inference means uploaded
  photos never leave the visitor's browser.

## Operating cost & margin (per 1,000 monthly active users)

Defaults in the app's calculator: 3% of MAU donate once a month, average RM12; 2.9% + RM1 payment fee per
donation; one sponsor Boop Pool of RM500 per month; 2% of MAU on Pet Parent Plus at RM9.90/month; static CDN
hosting + monitoring RM60/month; trust & safety/support RM100/month; **inference RM0** — models run in the
browser (~16 MB cached once).

| Line | Per month at 1,000 MAU |
|---|---|
| Donations gross / payment fees / net to shelters | {{COST_DON_GROSS}} / {{COST_FEES}} / {{COST_DON_NET}} |
| Sponsor Boop Pools (invoiced) | {{COST_SPONSOR}} |
| **Expected funds to shelters** | **{{COST_FUNDS}}** |
| Premium MRR (covers platform ops) | {{COST_PREMIUM}} |
| Operating cost (hosting + support + fees) | {{COST_TOTAL}} |
| **Cost per 1,000 active users** | **{{COST_PER1000}}** vs **{{FUNDS_PER1000}}** funds raised |
| Cost as % of funds raised | {{COST_PCT}} |

Fixed hosting/support is shared as scale grows and inference stays at zero, so the margin improves. This is a
hackathon model, not a financial forecast.

## Limitations and what we would do next

- Historical datasets (2019 Malaysian profiles; page-view-derived PawPularity) mean distribution shift;
  recalibrate and fine-tune on current PetFinder.my data with the hosts' permission.
- Photo-composition flags are descriptive, not causal; validate coaching tips with an A/B test on listing outcomes.
- BoopGuard's synthetic logs are a test harness; deploy on real event logs with drift monitoring and human review.
- The sandbox checkout would be replaced by an FPX/card gateway with receipts and payout reconciliation; sponsor
  pools via invoicing.
- Pet Parent Plus and Shelter Pro need a real account/billing backend, image moderation and fraud checks (the pet
  check model already warns on non-pet images).
- Boop Battles, leaderboards and streaks run locally; production needs a small serverless backend and moderation.

## Reproducibility and links

- **Live demo (public, no login):** https://furqan-y-khan.github.io/pawpledge/
- **Public Kaggle Notebook** (runs end-to-end, attached under Project Files):
  https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models
- **Public GitHub repo** (app, models, training scripts, notebook builder):
  https://github.com/furqan-y-khan/pawpledge
- **Data:** PetFinder.my Adoption Prediction & Pawpularity Contest starter datasets; synthetic logs with fixed
  seeds; no live PetFinder.my content is scraped.
- **Demo video:** {{VIDEO_URL}} (3 minutes, covers the full journey above).
