// Plus & Sponsors: premium subscriptions (Pet Parent Plus, Shelter Pro) + capped sponsor Boop Pools.
import { store } from "../store.js";
import { toast, esc, rm } from "../ui.js";
import { refreshChrome } from "../chrome.js";
import { openPlanModal, openSponsorModal } from "../checkout.js";

const PLANS = [
  {
    key: "parent",
    name: "Pet Parent Plus",
    price: 9.9,
    tagline: "For pet owners who want their best friend to look irresistible.",
    flag: "Most loved",
    features: [
      "Unlimited PawReports + multi-photo best-pick",
      "Before/after photo coaching history & weekly PawScore trends",
      "Premium PawCard styles and collectible badges",
      "Priority entry to the monthly Rescue Contest",
      "Monthly impact report: where your boops sent sponsor RM",
    ],
  },
  {
    key: "shelter",
    name: "Shelter Pro",
    price: 49,
    tagline: "For shelters and rescuers running many listings at once.",
    flag: "Best for shelters",
    features: [
      "Bulk photo scoring + adoption forecasts across every listing",
      "ML boost-priority queue and campaign analytics",
      "CSV export and an embeddable PetFinder.my widget",
      "Verified shelter badge and sponsor pool eligibility",
      "First 20 active listings free — Pro only above that",
    ],
  },
];

let sponsorForm = { name: "My Demo Sponsor Pool", budget: 250, rate: 0.1 };

function plansHtml() {
  const active = store.state.user.plan;
  return `
    <div class="section-head">
      <div>
        <span class="eyebrow">Premium features</span>
        <h2>Plans that keep the flywheel spinning</h2>
        <p>0% platform fee on donations. Premium and sponsor revenue keep PawPledge free for shelters and affordable to run.</p>
      </div>
      <span class="chip line">Sandbox billing · cancel anytime</span>
    </div>
    ${active ? `<div class="active-plan" style="margin-bottom:14px"><span>✅ Current sandbox plan: ${esc(active.name)} — ${rm(active.price)}/month</span><button class="btn btn-ghost btn-small" type="button" data-action="cancel-plan">Cancel sandbox plan</button></div>` : ""}
    <div class="plans">
      ${PLANS.map((p, i) => `
        <div class="card plan ${i === 1 ? "featured" : ""}">
          ${p.flag ? `<span class="chip ${i === 1 ? "gold" : "coral"} plan-flag">${esc(p.flag)}</span>` : ""}
          <div>
            <div class="card-title">${esc(p.name)}</div>
            <p class="small muted">${esc(p.tagline)}</p>
          </div>
          <div class="plan-price"><span class="amount">${rm(p.price)}</span><span class="per">/month</span></div>
          <ul>${p.features.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>
          <button class="btn ${active?.key === p.key ? "btn-ghost" : "btn-coral"}" type="button" data-action="subscribe" data-plan="${p.key}" ${active?.key === p.key ? "disabled" : ""}>
            ${active?.key === p.key ? "Active sandbox plan ✓" : `Start ${esc(p.name)} · ${rm(p.price)}/mo`}
          </button>
        </div>
      `).join("")}
      <div class="card plan">
        <div>
          <div class="card-title">💼 Sponsor a Boop Pool</div>
          <p class="small muted">Cause-marketing with a hard cap: you decide the budget and the cost per verified boop. Great for local brands that want visible community impact.</p>
        </div>
        <div class="field">
          <label for="sponsorName">Pool name</label>
          <input id="sponsorName" maxlength="48" value="${esc(sponsorForm.name)}" />
        </div>
        <div class="form-row">
          <div class="field">
            <label for="sponsorBudget">Budget (RM)</label>
            <input id="sponsorBudget" type="number" min="50" max="5000" step="50" value="${sponsorForm.budget}" />
          </div>
          <div class="field">
            <label for="sponsorRate">Cost per boop (RM)</label>
            <input id="sponsorRate" type="number" min="0.05" max="1" step="0.05" value="${sponsorForm.rate}" />
          </div>
        </div>
        <p class="tiny muted">Maximum verified boops: <strong id="sponsorMax">${Math.floor(sponsorForm.budget / sponsorForm.rate).toLocaleString()}</strong> · BoopGuard-screened · invoiced (no card fees).</p>
        <button class="btn btn-primary" type="button" data-action="sponsor">Fund sandbox pool →</button>
      </div>
    </div>

    <div class="grid grid-3" style="margin-top:24px">
      <div class="card">
        <div style="font-size:1.8rem">🐾</div>
        <h3 style="font-size:1.15rem;margin:6px 0 4px">Why pet lovers pay</h3>
        <p class="small muted">Identity and impact. A Plus badge, a polished PawCard and a monthly report that shows exactly where their boops sent sponsor money.</p>
      </div>
      <div class="card">
        <div style="font-size:1.8rem">🏠</div>
        <h3 style="font-size:1.15rem;margin:6px 0 4px">Why shelters pay</h3>
        <p class="small muted">One Pro subscription replaces scattered photo-editing and admin. Scores, forecasts, priority queues and exports in one place; 20 listings free keeps small rescuers included.</p>
      </div>
      <div class="card">
        <div style="font-size:1.8rem">🤝</div>
        <h3 style="font-size:1.15rem;margin:6px 0 4px">Why sponsors pay</h3>
        <p class="small muted">Local brands buy measurable, capped community goodwill: verified boops, a sponsor badge, an impact report — without warehouse or logistics overhead.</p>
      </div>
    </div>

    <div class="card card-dark" style="margin-top:24px">
      <div class="grid grid-2" style="align-items:center;gap:20px">
        <div>
          <span class="eyebrow" style="color:#ffd166">Transparent money flow</span>
          <h3 style="font-size:1.5rem;margin:6px 0 8px">From impulse to impact</h3>
          <p class="muted">Donations go through a hosted sandbox checkout (production: FPX/card via a licensed gateway) into PetFinder.my's trust account, then to verified shelters. Sponsor pools are invoiced and capped. Every movement is written to the ledger.</p>
        </div>
        <div class="card" style="background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);color:#fff">
          <div class="small" style="display:grid;gap:8px">
            <div>💳 <strong>Lover</strong> → sandbox checkout → shelter fund (100% minus fee)</div>
            <div>🏷️ <strong>Sponsor</strong> → capped pool → RM0.10–0.25 / verified boop</div>
            <div>⭐ <strong>Pet parent</strong> → Pet Parent Plus RM9.90/mo</div>
            <div>🏥 <strong>Shelter</strong> → Shelter Pro RM49/mo</div>
            <div>🧾 <strong>Platform</strong> → 0% of donations; premium + sponsor ops cover costs</div>
          </div>
        </div>
      </div>
    </div>
  `;
}

function paint(root) {
  const holder = root.querySelector("#plusBody");
  if (holder) holder.innerHTML = plansHtml();
}

export async function renderPlus(root) {
  root.innerHTML = `<div id="plusBody"></div>`;
  paint(root);

  root.addEventListener("click", (e) => {
    const t = e.target.closest("[data-action]");
    if (!t) return;
    if (t.dataset.action === "subscribe") {
      const plan = PLANS.find((p) => p.key === t.dataset.plan);
      if (!plan) return;
      openPlanModal(plan, () => {
        refreshChrome();
        paint(root);
      });
    } else if (t.dataset.action === "cancel-plan") {
      store.cancelPlan();
      toast("Sandbox plan cancelled. You keep any recorded invoices.");
      paint(root);
    } else if (t.dataset.action === "sponsor") {
      const name = document.getElementById("sponsorName")?.value || sponsorForm.name;
      const budget = Number(document.getElementById("sponsorBudget")?.value || sponsorForm.budget);
      const rate = Number(document.getElementById("sponsorRate")?.value || sponsorForm.rate);
      if (!(budget >= 50) || !(rate > 0)) { toast("Choose a budget of at least RM50 and a positive rate."); return; }
      sponsorForm = { name, budget, rate };
      openSponsorModal({ name, budget, rate }, () => paint(root));
    }
  });

  root.addEventListener("input", (e) => {
    if (e.target.id === "sponsorBudget" || e.target.id === "sponsorRate") {
      const budget = Number(document.getElementById("sponsorBudget")?.value || 0);
      const rate = Number(document.getElementById("sponsorRate")?.value || 0.1);
      const max = document.getElementById("sponsorMax");
      if (max) max.textContent = rate > 0 ? Math.floor(budget / rate).toLocaleString() : "—";
    }
  });
}
