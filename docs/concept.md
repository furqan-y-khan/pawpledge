# PawPledge — Product Concept & Winning Strategy

**Competition:** PetFinder.my – AI Fur Good ($50,000, rubric-judged hackathon)
**Deadline:** 2027-02-28 23:59 UTC · **Winners:** ~2027-04-30
**Our goal:** win 1st prize (Main Track $20,000), with strong shots at the three $5,000 category awards.

## One-liner

**PawPledge turns everyday pet-lover moments into steady shelter funding.**
Upload a pet photo → an on-device AI scores its "PawPularity", coaches a better photo, and makes a
shareable card. Friends boop the pet, sponsors turn verified boops into ringgit, and an adoption-speed
model makes sure the boost goes to the pets who need it most.

Tagline: *"Turn boops into bowls."*

## The problem (from the host's own words)

- A lonely "Donate Now" button rarely sparks giving.
- Shelters and individual rescuers are overloaded and can't run physical supply drives.
- Existing AI tools cost more to run than they raise.
- PetFinder.my has 230k+ animals listed, 89k adoptions, and wants **steady, sustainable** digital funding.

## The product

A embeddable web widget + standalone web app that PetFinder.my can place on every pet profile, and that
shelters/rescuers can use directly. Three surfaces:

1. **PawPledge Card (public, for pet lovers)**
   - Upload a photo (or open a rescue pet's profile).
   - On-device ONNX model returns:
     - **PawScore 0–100** (image → Pawpularity regression, trained on 9,912 labeled photos),
     - **12 composition flags** (eyes, face, focus, blur, near, action, group, accessory, collage, human, occlusion, info) with pass/fix badges,
     - **Personalized photo-coaching tips** derived from flags,
     - **Pet check** (cat/dog/not-a-pet) from an on-device ImageNet classifier.
   - Shareable "PawCard" (download PNG with score, badge, pet name, shelter tag).
   - **Boop** button: one free boop per pet per day; builds streaks and badges.
   - **Donate** (sandbox checkout in demo; real gateway hooks documented): RM5/10/20 micro-donations.

2. **Rescue Spotlight & Boop Battles (community)**
   - Each day/week the ML **Spotlight Picker** chooses rescue pets for the homepage:
     `SpotlightScore = predicted donor appeal (PawScore) × need (slow-adoption probability) × uncertainty`.
     The algorithm explicitly targets pets that are cute but invisible/slow to be adopted.
   - **Boop Battles**: vote for one of two rescue pets; each verified vote unlocks sponsor budget
     (e.g., RM0.10, hard cap per campaign). Leaderboards for boopers and shelters; streaks; badges;
     share cards. Referral moments (share your PawCard, challenge a friend).

3. **PawPledge Studio + Plus (premium, for owners & shelters)**
   - **Pet Parent Plus — RM9.90/month**: unlimited photo reports, best-of-multi-photo picker,
     before/after coaching tracking, premium badges, priority entry into contests, monthly impact report.
   - **Shelter Pro — RM49/month**: bulk photo scoring, adoption forecasts, ML boost-priority queue,
     campaign analytics, CSV export, embeddable widget.
   - **Sponsors (brands):** buy capped "Boop Pools" (e.g., RM500 → RM0.10/verified boop, hard cap),
     get a sponsor dashboard + cause-marketing badge. Invoiced (no card fees).
   - **PetFinder.my:** 0% platform fee on donations; revenue share on premium/sponsor products.
     White-label: static widget assets can be self-hosted on PetFinder.my's CDN.

## Money flow (transparent, digital-only)

```
Pet lover ──(sandbox/mock card payment)──► PetFinder.my trust account ──► verified shelter/rescuer
Sponsor   ──(invoice, capped Boop Pool)──► PetFinder.my trust account ──► verified shelters
Pet owner ──(PawPledge Plus RM9.90/mo)───► platform ops + shelters (≥50% of net)
Shelter   ──(Shelter Pro RM49/mo)────────► platform ops
Demo mode: all payments are sandbox/mock and clearly labelled; live gateway adapters (e.g. Stripe
PaymentIntents / FPX via Billplz) are documented but disabled without keys.
```

All flows are recordable in a local ledger; the demo shows receipts and a sponsor budget meter.

## The ML (real work, not bolted on)

| Model | Consumer | Data | Metric (validation) | Why the product breaks without it |
|---|---|---|---|---|
| **PawPularity Vision** | PawScore, 12 flags, coaching tips | 9,912 Pawpularity photos (official labels) | 5-fold RMSE, MAE, R²; flag mAP | No fun score, no coaching, no shareable card |
| **Adoption Forecaster** | Adoption time bucket + boost priority | 14,993 Adoption Prediction profiles + our photo features | QWK, macro-F1; ablations | Can't rank which pets need visibility; no impact story |
| **BoopGuard** | Abuse/bot risk score for boops/votes | Documented synthetic event logs (bot patterns injected) | ROC-AUC, PR-AUC, precision@k | Sponsors won't fund an exploitable pool |
| **PetCheck / Species** | Cat vs dog vs not-a-pet | ImageNet-pretrained MobileNetV3 (transfer) | top-1 on pet classes + manual edge cases | Bad uploads break UX and abuse filters |

**Spotlight Picker** is an explicit, explainable policy that combines the Adoption Forecaster and
PawPularity model (no extra training).

### Validation honesty
- PawPularity: group/stratified 5-fold by score bin; report mean predictor, handcrafted CV-feature ridge
  baseline, fine-tuned CNN; error analysis by score decile, species, and flag; worst-case examples.
- Adoption: stratified 5-fold; compare majority/logistic baselines vs LightGBM/CatBoost; ablation
  full vs tabular-only vs tabular+photo-features vs +text; caution that features are correlational,
  dataset is 2019 Malaysian profiles (distribution shift), and Pawpularity is page-view-derived.
- BoopGuard: time-based split; clearly labelled synthetic; report that impact is demonstration-scale.
- Every metric we quote in the Writeup comes from a saved metrics JSON produced by the notebook.

## Why the rubric is covered

| Rubric (weight) | How we hit 4/4 |
|---|---|
| Data Science & Modeling (30%) | Three validated models, baselines, ablations, error analysis, calibration, worst-case examples, exported ONNX checked for parity, full reproducible notebook. |
| Impact & Viability (30%) | Clear payers (pet lovers micro-donations; pet owners Plus; shelters Pro; sponsors Boop Pools), 0% fee on donations, realistic 3–10% conversion assumptions, transparent ledger, cap-and-verify sponsor flow, BoopGuard + rate limits + CAPTCHA + verified shelters. |
| Functionality & UX (20%) | Live public demo, fresh-image inference, sample images, responsive design, edge-case handling (tiny/non-pet/missing fields), offline-capable client-side models, clean notebook↔app parity. |
| Operating Cost & Margin (10%) | On-device ONNX inference = $0 marginal inference; static CDN hosting; cached models; cost table per 1,000 users vs funds; break-even math; no LLM API chains. |
| Writeup & Demo Video (10%) | ≤1,500-word Writeup; 3-minute video that literally walks the judge through the journey; cost table; limitations; clean media gallery. |
| Bonus: Budget Deployment | Static + on-device = near-zero cost; show cost/funds ratio and self-host instructions. |
| Bonus: Community Engagement | Daily boops/streaks, Boop Battles, share cards, leaderboards, referral loop, Spotlight algorithm. |
| Bonus: Premium Feature | Pet Parent Plus + Shelter Pro subscriptions demoed with sandbox checkout. |

## Demo journey (3-minute video outline)

1. 0:00 Hook: 230k pets waiting; "Donate Now" doesn't work.
2. 0:15 Upload a fresh pet photo → PawScore + flags + coaching tips (on-device, instant).
3. 0:35 Share card + boop (streak) → sponsor pool converts boops to RM; donate via sandbox checkout.
4. 1:00 Spotlight/Battle: ML picks a slow-adoption, high-potential rescue pet; leaderboard; boop battle.
5. 1:25 Studio: shelter dashboard, priority queue, adoption forecast; Plus/Pro plans via sandbox checkout.
6. 1:50 Notebook: data, baselines, CV metrics, ablations, error analysis, BoopGuard, ONNX parity.
7. 2:20 Unit economics: cost per 1,000 users vs funds; safeguards; limitations.
8. 2:45 Close and roadmap.

## Risks & mitigations

- **Live demo hosting**: static GitHub Pages (existing GitHub credential) + everything client-side; no server
  needed. Models served from the repo; verified via HTTP after deploy.
- **YouTube video**: needs user's channel upload; we prepare the finished MP4 and ask the user at the end.
- **Writeup submission**: likely web-UI-only; we prepare all text/assets and the user (or browser automation)
  submits. Investigate API possibility.
- **Data download**: using a direct resumable Python downloader for the 3.1 GB competition bundle and 1 GB
  Pawpularity mirror (CLI was stalling).
- **Kaggle GPU quota**: 30 h/week; final notebook training designed for ≤2 h on GPU.
- **Trademark/name**: "PawPledge" is a hackathon label; no live PetFinder content is scraped; demo uses
  starter datasets + clearly-labelled synthetic engagement data.
