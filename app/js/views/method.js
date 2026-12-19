// Method & costs: model cards backed by Notebook metrics, unit-economics calculator, safeguards.
import { demo } from "../data.js";
import { esc, rm } from "../ui.js";

const CALC = {
  mau: 1000, donorPct: 3, donation: 12, premiumPct: 2, sponsors: 1, pool: 500,
};

function num(v, digits = 3) {
  if (v == null || Number.isNaN(Number(v))) return "—";
  return Number(v).toFixed(digits);
}

function modelHtml() {
  const m = demo.metrics || {};
  const paw = m.pawpularity || {};
  const adopt = m.adoption || {};
  const guard = m.boopguard || {};
  const baselines = paw.baselines || {};
  const ablation = adopt.ablations || {};
  return `
    <section class="section">
      <div class="section-head">
        <div>
          <span class="eyebrow">Data science &amp; modeling</span>
          <h2>Three models, one fundraising loop</h2>
          <p>Every score shown in the product comes from a model validated in the public Notebook. Numbers below are read live from the Notebook metrics file.</p>
        </div>
        <span class="chip line">Notebook: pawpledge-kaggle.ipynb</span>
      </div>
      <div class="grid grid-3">
        <div class="card model-card">
          <div class="model-top">
            <div class="card-title">🎯 PawPularity Vision</div>
            <span class="chip">on-device</span>
          </div>
          <p class="small muted">EfficientNet-B0 multi-task model: one head predicts the Pawpularity score (0–100), a 12-way head predicts photo composition flags. Trained on 9,885 labelled photos with a 5-fold stratified split.</p>
          <div class="model-kpi">
            <div class="kpi"><div class="k-label">OOF RMSE</div><div class="k-value">${num(paw.oof_rmse, 2)}</div></div>
            <div class="kpi"><div class="k-label">OOF R²</div><div class="k-value">${num(paw.oof_r2, 2)}</div></div>
            <div class="kpi"><div class="k-label">Flag mAP</div><div class="k-value">${num(paw.flag_mean_ap, 2)}</div></div>
          </div>
          <table style="font-size:.8rem">
            <tbody>
              <tr><td>Mean predictor</td><td style="text-align:right">${num(baselines.mean?.rmse, 2)}</td></tr>
              <tr><td>Handcrafted features (HGB)</td><td style="text-align:right">${num(baselines.hgb_handcrafted?.rmse, 2)}</td></tr>
              <tr><td>Composition-flag oracle</td><td style="text-align:right">${num(baselines.ridge_flags_oracle?.rmse, 2)}</td></tr>
              <tr><td><strong>PawPularity Vision</strong></td><td style="text-align:right"><strong>${num(paw.oof_rmse, 2)}</strong></td></tr>
            </tbody>
          </table>
          <p class="tiny muted">Error analysis, per-flag AP/AUC and worst cases are in the Notebook §3.</p>
        </div>
        <div class="card model-card">
          <div class="model-top">
            <div class="card-title">🏠 Adoption Forecaster</div>
            <span class="chip">on-device compact</span>
          </div>
          <p class="small muted">Five-class adoption-speed prediction on 14,993 profiles. The Notebook trains a full LightGBM with tabular + text + photo features; the app ships a compact MLP that uses profile fields + our photo outputs.</p>
          <div class="model-kpi">
            <div class="kpi"><div class="k-label">Full model QWK</div><div class="k-value">${num(adopt.full?.qwk, 3)}</div></div>
            <div class="kpi"><div class="k-label">Compact QWK</div><div class="k-value">${num(adopt.compact?.qwk, 3)}</div></div>
            <div class="kpi"><div class="k-label">Majority QWK</div><div class="k-value">${num(adopt.baseline?.majority_qwk, 3)}</div></div>
          </div>
          <table style="font-size:.8rem">
            <tbody>
              <tr><td>Tabular only</td><td style="text-align:right">${num(ablation.tabular_only, 3)}</td></tr>
              <tr><td>+ photo features</td><td style="text-align:right">${num(ablation.tabular_photo, 3)}</td></tr>
              <tr><td>+ description text</td><td style="text-align:right">${num(ablation.tabular_text, 3)}</td></tr>
              <tr><td><strong>Full model</strong></td><td style="text-align:right"><strong>${num(adopt.full?.qwk, 3)}</strong></td></tr>
            </tbody>
          </table>
          <p class="tiny muted">QWk = quadratic weighted kappa. Ablations quantify what each data source adds.</p>
        </div>
        <div class="card model-card">
          <div class="model-top">
            <div class="card-title">🛡️ BoopGuard</div>
            <span class="chip gold">synthetic</span>
          </div>
          <p class="small muted">Account-level abuse-risk model trained on documented synthetic event logs with overlapping human/bot behaviour (40% of bots behave like normal fans). Evaluated on held-out accounts.</p>
          <div class="model-kpi">
            <div class="kpi"><div class="k-label">ROC-AUC</div><div class="k-value">${num(guard.roc_auc, 3)}</div></div>
            <div class="kpi"><div class="k-label">PR-AUC</div><div class="k-value">${num(guard.pr_auc, 3)}</div></div>
            <div class="kpi"><div class="k-label">Best F1</div><div class="k-value">${num(guard.best_f1, 3)}</div></div>
          </div>
          <table style="font-size:.8rem">
            <tbody>
              <tr><td>Accounts (train / test)</td><td style="text-align:right">${guard.n_train || "—"} / ${guard.n_test || "—"}</td></tr>
              <tr><td>Bot rate</td><td style="text-align:right">${guard.bot_rate != null ? (guard.bot_rate * 100).toFixed(1) + "%" : "—"}</td></tr>
              <tr><td>Precision @ best F1</td><td style="text-align:right">${num(guard.precision_at_best, 3)}</td></tr>
              <tr><td>Recall @ best F1</td><td style="text-align:right">${num(guard.recall_at_best, 3)}</td></tr>
            </tbody>
          </table>
          <p class="tiny muted">Synthetic data is clearly labelled; real deployment would retrain on production event logs.</p>
        </div>
      </div>

      <div class="card" style="margin-top:16px">
        <div class="grid grid-2" style="align-items:start">
          <div>
            <div class="card-title" style="margin-bottom:8px">🔦 Spotlight Picker</div>
            <p class="small muted">The daily spotlight is not random. For every rescue pet we compute:</p>
            <div class="code-block" style="margin-top:8px">priority = clip(
  0.50 × (PawScore / 100)
+ 0.50 × P(slow adoption: 31+ days)
+ 0.15 × (1 − max class probability),
  0, 1 )</div>
            <p class="small muted" style="margin-top:8px">Appeal × need plus a bonus for uncertainty, where a boost is most likely to teach us something. This routes community attention to pets that are cute but predicted to wait longest.</p>
          </div>
          <div>
            <div class="card-title" style="margin-bottom:8px">🔍 Honest limitations</div>
            <ul class="bullets">
              <li><strong>Distribution shift:</strong> the Adoption Prediction dataset is from 2019 Malaysia; PawPularity is derived from historical page views. Scores are relative signals, not guarantees.</li>
              <li><strong>Correlation ≠ causation:</strong> these are predictive associations in historical starter data; we do not claim that changing a photo flag causes a faster adoption.</li>
              <li><strong>Coaching flags are descriptive:</strong> in the PawPularity starter data the 12 composition flags are only weakly correlated with the score (|r| &lt; 0.03), so we treat tips as expert-informed heuristics rather than learned causal effects.</li>
              <li><strong>Synthetic fraud data:</strong> BoopGuard validates the pipeline; real logs would need retraining and monitoring.</li>
              <li><strong>Compact app model vs Notebook model:</strong> the app ships a smaller deployable adoption model; the Notebook reports both so the tradeoff is visible.</li>
              <li><strong>Demo data:</strong> payments, sponsor pools and community counts are simulated; sample pets are from the PetFinder starter datasets.</li>
            </ul>
          </div>
        </div>
      </div>
    </section>
  `;
}

function calcHtml() {
  const c = CALC;
  return `
    <section class="section" id="economics">
      <div class="section-head">
        <div>
          <span class="eyebrow">Operating cost &amp; margin</span>
          <h2>Unit economics calculator</h2>
          <p>Move the levers. Defaults are deliberately conservative: 3% of monthly active users donate once, 2% pay for Pet Parent Plus, one sponsor runs one pool.</p>
        </div>
        <span class="chip">client-side AI = RM0 inference</span>
      </div>
      <div class="card">
        <div class="calc">
          <div class="calc-controls">
            ${[
              ["mau", "Monthly active users", 100, 10000, 100, "users"],
              ["donorPct", "Donors who give per month", 0.5, 10, 0.5, "%"],
              ["donation", "Average donation", 5, 50, 1, "RM"],
              ["premiumPct", "Pet Parent Plus conversion", 0, 10, 0.5, "%"],
              ["sponsors", "Sponsor Boop Pools per month", 0, 10, 1, "pools"],
              ["pool", "Average sponsor pool", 100, 2000, 100, "RM"],
            ].map(([key, label, min, max, step, unit]) => `
              <div>
                <label for="calc-${key}"><span>${label}</span><strong id="calc-v-${key}">${key === "donorPct" || key === "premiumPct" ? c[key] + "%" : key === "mau" ? c[key].toLocaleString() : key === "donation" || key === "pool" ? "RM " + c[key] : c[key]}</strong></label>
                <input id="calc-${key}" type="range" data-calc-key="${key}" min="${min}" max="${max}" step="${step}" value="${c[key]}" />
              </div>`).join("")}
            <p class="tiny muted">Assumptions: static CDN hosting + monitoring RM60/month; trust &amp; safety/ops support RM100/month; payment fee 2.9% + RM1 per donation; model inference runs on the visitor's device; sponsor pools are invoiced, so no card fee. Support costs are a demo proxy estimate.</p>
          </div>
          <div class="calc-out" id="calcOut">${calcOutHtml()}</div>
        </div>
      </div>
    </section>
  `;
}

function calcOutHtml() {
  const c = CALC;
  const donors = c.mau * (c.donorPct / 100);
  const donationGross = donors * c.donation;
  const fees = donors * (c.donation * 0.029 + 1.0);
  const donationNet = Math.max(0, donationGross - fees);
  const sponsorFunds = c.sponsors * c.pool;
  const premiumMrr = c.mau * (c.premiumPct / 100) * 9.9;
  const fixed = 160;
  const totalCost = fixed + fees;
  const funds = donationNet + sponsorFunds;
  const per1000 = c.mau > 0 ? c.mau / 1000 : 1;
  const fundsPer1000 = funds / per1000;
  const costPer1000 = totalCost / per1000;
  const cover = premiumMrr / Math.max(totalCost, 1);
  return `
    <div class="calc-big"><span class="small muted">Expected funds to shelters / month</span></div>
    <div class="calc-big"><b>${rm(funds, 0)}</b><span class="small muted">at ${c.mau.toLocaleString()} active users</span></div>
    <div class="calc-line"><span>Donations (net of payment fees)</span><strong>${rm(donationNet, 0)}</strong></div>
    <div class="calc-line"><span>Sponsor Boop Pools</span><strong>${rm(sponsorFunds, 0)}</strong></div>
    <div class="calc-line"><span>Funds raised per 1,000 active users</span><strong>${rm(fundsPer1000, 0)}</strong></div>
    <div class="calc-line"><span>Total monthly operating cost (hosting + ops + fees)</span><strong>${rm(totalCost, 0)}</strong></div>
    <div class="calc-line"><span>Cost per 1,000 active users</span><strong>${rm(costPer1000, 2)}</strong></div>
    <div class="calc-line"><span>Premium MRR (funds platform ops)</span><strong>${rm(premiumMrr, 0)}</strong></div>
    <div class="calc-line total"><span>Cost as % of funds raised</span><strong>${funds > 0 ? ((totalCost / funds) * 100).toFixed(1) + "%" : "—"}</strong></div>
    <p class="tiny muted">Premium MRR covers ${cover >= 1 ? "all" : Math.round(cover * 100) + "% of"} monthly operating costs at these settings. The $50k hackathon budget is not part of these unit economics; the model is meant for PetFinder.my to self-host at low cost. All figures are estimates for the demo.</p>
  `;
}

function paintCalc() {
  const out = document.getElementById("calcOut");
  if (out) out.innerHTML = calcOutHtml();
  for (const key of Object.keys(CALC)) {
    const lab = document.getElementById(`calc-v-${key}`);
    if (!lab) continue;
    lab.textContent = key === "donorPct" || key === "premiumPct" ? CALC[key] + "%" : key === "mau" ? CALC[key].toLocaleString() : key === "donation" || key === "pool" ? "RM " + CALC[key] : CALC[key];
  }
}

export async function renderMethod(root) {
  root.innerHTML = `
    <div class="section-head" style="margin-top:8px">
      <div>
        <span class="eyebrow">Method &amp; costs</span>
        <h2>What is under the hood — and what it costs</h2>
        <p>PawPledge is designed around three validated models and a zero-server inference budget. Everything here is reproducible from the public Kaggle Notebook.</p>
      </div>
      <span class="chip line">demo · sandbox payments</span>
    </div>
    ${modelHtml()}
    ${calcHtml()}

    <section class="section">
      <div class="grid grid-2" style="align-items:start">
        <div class="card">
          <div class="card-title" style="margin-bottom:8px">🔐 Privacy &amp; safeguards</div>
          <ul class="bullets">
            <li><strong>On-device inference:</strong> uploaded photos are read in the browser and never uploaded to a server.</li>
            <li><strong>One boop per pet per day,</strong> per-account rate limits and captcha on suspicious activity.</li>
            <li><strong>BoopGuard risk scoring:</strong> velocity, device/IP sharing, account age, captcha failures and pet concentration feed a learned risk score; risky actions are blocked or held.</li>
            <li><strong>Sponsor hard caps:</strong> pools stop converting when the budget is reached; no runaway spend.</li>
            <li><strong>Payout controls:</strong> verified-shelter-only payouts, 24-hour credit holds, transparent ledger and receipts.</li>
            <li><strong>No scraping:</strong> PawPledge never calls or copies live PetFinder.my content; demo pets are starter-dataset samples.</li>
          </ul>
        </div>
        <div class="card">
          <div class="card-title" style="margin-bottom:8px">💳 How production payments plug in</div>
          <ul class="bullets">
            <li>Hosted checkout (FPX/card) creates a payment intent; our server receives a signed webhook and writes a ledger entry.</li>
            <li>Donations settle into PetFinder.my's trust account; verified shelters receive scheduled payouts with statements.</li>
            <li>Sponsor pools are invoiced with a hard cap and an agreed cost per verified action; an impact report is generated monthly.</li>
            <li>Pet Parent Plus and Shelter Pro use recurring billing with upgrade/cancel and invoice history.</li>
            <li>The demo simulates all of this locally — no card fields are collected and no real charge is made.</li>
          </ul>
        </div>
      </div>
    </section>

    <section class="section">
      <div class="card card-mint">
        <div class="card-head">
          <div class="card-title">🔗 Reproducible submission links</div>
          <span class="chip line">open source</span>
        </div>
        <div class="flex">
          <a class="btn btn-primary btn-small" href="https://github.com/furqan-y-khan/pawpledge" target="_blank" rel="noopener">GitHub repository</a>
          <a class="btn btn-ghost btn-small" href="https://www.kaggle.com/code/furkaan309/pawpledge-ai-fur-good-models" target="_blank" rel="noopener">Kaggle Notebook</a>
          <a class="btn btn-ghost btn-small" href="https://www.kaggle.com/competitions/petfinder-ai-fur-good" target="_blank" rel="noopener">PetFinder.my – AI Fur Good</a>
        </div>
        <p class="small muted" style="margin-top:10px">Data: PetFinder.my Adoption Prediction (14,993 profiles) and Pawpularity Contest (9,885 photos) starter datasets; synthetic engagement and account logs generated with documented seeds.</p>
      </div>
    </section>
  `;

  root.addEventListener("input", (e) => {
    const key = e.target?.dataset?.calcKey;
    if (!key) return;
    CALC[key] = Number(e.target.value);
    paintCalc();
  });
}
