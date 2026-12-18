// Sandbox checkout flows shared by the Boost, Spotlight and Plus views.
import { store } from "./store.js";
import { openModal, closeModal, rm, esc, niceDate, toast } from "./ui.js";

export function openDonateModal(amount, target = "PetFinder.my rescue fund (demo)", onDone) {
  const entry = store.donate(amount, target);
  openModal(`
    <span class="eyebrow">Sandbox checkout</span>
    <h2 id="modalTitle">Donate ${rm(amount, 0)}</h2>
    <p class="small muted">This is a simulated payment. No card is charged and no real money moves.</p>
    <div class="sandbox-note">🔒 <span><strong>Demo mode.</strong> In production this opens a hosted FPX/card checkout (e.g. Stripe or Billplz) with receipts emailed to the donor and shelter.</span></div>
    <div class="price-line"><span>Donation to verified shelter fund</span><strong>${rm(amount)}</strong></div>
    <div class="price-line"><span>Estimated payment fee (2.9% + RM1)</span><span>${rm(entry.fee)}</span></div>
    <div class="price-line" style="border-bottom:none"><span>Net to rescue fund</span><strong>${rm(entry.net)}</strong></div>
    <button class="btn btn-coral btn-block" type="button" id="confirmDonate" style="margin-top:14px">Simulate payment ${rm(amount, 0)} →</button>
    <button class="btn btn-ghost btn-block" type="button" id="cancelDonate" style="margin-top:8px">Cancel</button>
  `);
  document.getElementById("confirmDonate")?.addEventListener("click", () => {
    openModal(`
      <span class="eyebrow">Sandbox receipt</span>
      <h2 id="modalTitle">Thank you! 🧡</h2>
      <div class="receipt">
        <div class="receipt-check">✅</div>
        <strong>${rm(entry.amount, 0)} to ${esc(entry.target)}</strong>
        <span class="small muted">Sandbox receipt · ${niceDate(entry.ts)}</span>
        <span class="tiny muted">Ref: ${esc(entry.id)} · Net ${rm(entry.net)} · Fee ${rm(entry.fee)}</span>
      </div>
      <p class="small muted" style="margin-top:10px">In production, receipts and payout statements would be recorded in a transparent ledger shared with PetFinder.my and the receiving shelter.</p>
      <button class="btn btn-primary btn-block" type="button" id="doneDonate" style="margin-top:12px">Done</button>
    `);
    document.getElementById("doneDonate")?.addEventListener("click", () => {
      closeModal();
      if (typeof onDone === "function") onDone(entry);
    });
    toast("Sandbox donation recorded 🧡");
  });
  document.getElementById("cancelDonate")?.addEventListener("click", () => {
    store.state.ledger = store.state.ledger.filter((e) => e.id !== entry.id);
    store.state.user.totalDonated = Math.max(0, Math.round((store.state.user.totalDonated - amount) * 100) / 100);
    store.save();
    closeModal();
  });
}

export function openPlanModal(plan, onDone) {
  openModal(`
    <span class="eyebrow">Sandbox subscription</span>
    <h2 id="modalTitle">${esc(plan.name)}</h2>
    <p class="small muted">${esc(plan.tagline || "")}</p>
    <div class="sandbox-note">🧪 <span><strong>Demo mode.</strong> This activates the plan locally. No payment details are collected and nothing is charged. Production would use the same hosted checkout plus an invoice/receipt email.</span></div>
    <div class="price-line"><span>${esc(plan.name)} · monthly</span><strong>${rm(plan.price)}</strong></div>
    <div class="price-line"><span>Billing cycle</span><span>Renews monthly · cancel anytime</span></div>
    <div class="price-line" style="border-bottom:none"><span>Demo invoice reference</span><span class="mono">INV-DEMO-${Date.now().toString().slice(-6)}</span></div>
    <button class="btn btn-coral btn-block" type="button" id="confirmPlan" style="margin-top:14px">Activate sandbox plan ${rm(plan.price)}/mo →</button>
    <button class="btn btn-ghost btn-block" type="button" id="cancelPlanModal" style="margin-top:8px">Cancel</button>
  `);
  document.getElementById("confirmPlan")?.addEventListener("click", () => {
    const entry = store.subscribe(plan.key, plan.name, plan.price);
    openModal(`
      <span class="eyebrow">Sandbox receipt</span>
      <h2 id="modalTitle">${esc(plan.name)} activated 🎉</h2>
      <div class="receipt">
        <div class="receipt-check">✅</div>
        <strong>${esc(plan.name)}</strong>
        <span class="small muted">${rm(entry.amount)}/month · sandbox subscription</span>
        <span class="tiny muted">Ref: ${esc(entry.id)} · ${niceDate(entry.ts)}</span>
      </div>
      <p class="small muted" style="margin-top:10px">In the real product this unlocks the premium features listed on your plan and creates an invoice in your account.</p>
      <button class="btn btn-primary btn-block" type="button" id="donePlan" style="margin-top:12px">Done</button>
    `);
    document.getElementById("donePlan")?.addEventListener("click", () => {
      closeModal();
      if (typeof onDone === "function") onDone(entry);
    });
    toast("Sandbox plan activated 🎉");
  });
  document.getElementById("cancelPlanModal")?.addEventListener("click", closeModal);
}

export function openSponsorModal({ name, budget, rate }, onDone) {
  const pool = store.addBoopPool({ name, budget, rate });
  openModal(`
    <span class="eyebrow">Sandbox sponsor invoice</span>
    <h2 id="modalTitle">Fund a Boop Pool</h2>
    <p class="small muted">${esc(pool.name)} — “${esc(pool.sponsor)}”. In production this is an invoiced cause-marketing package with a signed insertion order.</p>
    <div class="sandbox-note">🧾 <span><strong>Demo mode.</strong> No invoice is sent and no money moves. The pool below is added locally so you can test the flow.</span></div>
    <div class="price-line"><span>Pool budget (hard cap)</span><strong>${rm(pool.budget)}</strong></div>
    <div class="price-line"><span>Conversion rate</span><span>${rm(pool.rate)} per verified boop / vote</span></div>
    <div class="price-line"><span>Maximum verified actions</span><span>${Math.floor(pool.budget / pool.rate).toLocaleString()}</span></div>
    <div class="price-line" style="border-bottom:none"><span>Fraud protection</span><span>BoopGuard scoring + caps</span></div>
    <button class="btn btn-coral btn-block" type="button" id="confirmSponsor" style="margin-top:14px">Fund sandbox pool ${rm(pool.budget, 0)} →</button>
    <button class="btn btn-ghost btn-block" type="button" id="cancelSponsor" style="margin-top:8px">Cancel</button>
  `);
  document.getElementById("confirmSponsor")?.addEventListener("click", () => {
    store.state.invoices.unshift({
      id: pool.id, type: "sponsor", amount: pool.budget, name: pool.name, ts: Date.now(),
    });
    store.save();
    closeModal();
    toast(`Sandbox Boop Pool funded: ${rm(pool.budget, 0)} 🎉`);
    if (typeof onDone === "function") onDone(pool);
  });
  document.getElementById("cancelSponsor")?.addEventListener("click", () => {
    store.state.pools = store.state.pools.filter((p) => p.id !== pool.id);
    store.save();
    closeModal();
  });
}
