// Shelter Studio: priority queue, unit economics snapshot, BoopGuard risk console, embed snippet.
import { store } from "../store.js";
import { toast, esc, rm, niceDate } from "../ui.js";
import { demo, loadDemo } from "../data.js";
import { refreshChrome } from "../chrome.js";
import { boopRisk, getConfig, ensureModel } from "../ml.js";
import { openDonateModal } from "../checkout.js";

let presets = null;
let guardState = { preset: null, values: null, risk: null, busy: false };

function slowRisk(pet) {
  const p = pet.adoptionProbs || [];
  return (p[3] || 0) + (p[4] || 0);
}

function raisedTotal() {
  const seeded = demo.pets.reduce((a, p) => a + (p.raisedBase || 0), 0);
  const local = store.state.ledger
    .filter((e) => ["donation", "boop", "battle"].includes(e.type))
    .reduce((a, e) => a + (Number(e.amount) || 0), 0);
  return seeded + local;
}

function petRow(p) {
  const can = store.canBoopPet(p.id);
  return `
    <tr>
      <td>
        <div class="pet-cell">
          <img src="${esc(p.photo)}" alt="" loading="lazy" />
          <div><strong>${esc(p.name)}</strong><br><span class="tiny muted">${esc(p.species)} · ${esc(p.ageLabel || "")}</span></div>
        </div>
      </td>
      <td><strong>${Math.round(p.pawScore)}</strong></td>
      <td>${esc(p.adoptionLabel || "—")}</td>
      <td>${Math.round(slowRisk(p) * 100)}%</td>
      <td><span class="priority ${p.priorityLabel === "High" ? "high" : p.priorityLabel === "Medium" ? "med" : "low"}">${esc(p.priorityLabel || "Medium")}</span></td>
      <td>${Math.round(p.priority * 100)}</td>
      <td>${((p.boopsBase || 0) + (store.state.petBoopsTotal[p.id] || 0)).toLocaleString()}</td>
      <td>${rm(p.raisedBase || 0, 0)}</td>
      <td><button class="btn ${can ? "btn-coral" : "btn-ghost"} btn-small" type="button" data-action="boop-row" data-pet-id="${esc(p.id)}" data-pet-name="${esc(p.name)}" ${can ? "" : "disabled"}>${can ? "Boost" : "Done ✓"}</button></td>
    </tr>
  `;
}

function guardHtml() {
  const m = demo.metrics?.boopguard || {};
  const cfgRisk = demo.metrics ? "" : "";
  const preset = guardState.preset;
  const risk = guardState.risk;
  const cls = risk == null ? "" : risk >= 0.5 ? "high" : risk >= 0.25 ? "mid" : "low";
  const decision = risk == null ? "—" : risk >= 0.5 ? "Block action · hold sponsor credit" : risk >= 0.25 ? "Queue for review · delay credit" : "Allow · credit after hold window";
  return `
    <div class="card-head">
      <div class="card-title">🛡️ BoopGuard risk console</div>
      <span class="chip line">ONNX · in-browser</span>
    </div>
    <p class="small muted" style="margin-bottom:12px">
      A behavioural account-level model trained on <strong>documented synthetic event logs</strong> (overlapping human/bot patterns, held-out accounts).
      ${m.roc_auc ? `Held-out ROC-AUC <strong>${m.roc_auc.toFixed(3)}</strong>, PR-AUC <strong>${(m.pr_auc || 0).toFixed(3)}</strong>, bot rate ${((m.bot_rate || 0) * 100).toFixed(1)}%.` : ""}
      Use the scenario switches to see how a normal fan and a coordinated burst score.
    </p>
    <div class="flex" style="margin-bottom:12px">
      ${(presets?.presets || []).map((p) => `
        <button class="btn ${guardState.preset?.key === p.key ? "btn-primary" : "btn-ghost"} btn-small" type="button" data-action="guard-preset" data-key="${esc(p.key)}">${esc(p.name)}</button>
      `).join("")}
    </div>
    <div class="risk-panel">
      <div class="risk-sliders" id="riskSliders">
        ${preset ? ["max_events_1h", "max_events_10m", "device_accounts", "ip_accounts", "captcha_fail_rate", "account_age_days"].map((f) => {
          const v = guardState.values?.[f] ?? preset.features?.[f] ?? 0;
          const label = f.replaceAll("_", " ");
          const max = f === "captcha_fail_rate" ? 1 : f === "max_events_1h" ? 80 : f === "account_age_days" ? 2000 : f === "max_events_10m" ? 30 : 12;
          const step = f === "captcha_fail_rate" ? 0.01 : 1;
          return `<div>
            <label for="risk-${f}"><span>${esc(label)}</span><span id="risk-val-${f}">${f === "captcha_fail_rate" ? Number(v).toFixed(2) : Math.round(v)}</span></label>
            <input id="risk-${f}" type="range" data-guard-feature="${esc(f)}" min="0" max="${max}" step="${step}" value="${v}" />
          </div>`;
        }).join("") : `<p class="small muted">Pick a scenario above to start.</p>`}
      </div>
      <div class="risk-result">
        <span class="tiny muted" style="text-transform:uppercase;letter-spacing:.08em;font-weight:700">BoopGuard risk</span>
        <div class="risk-badge ${cls}">${risk == null ? "—" : `${Math.round(risk * 100)}% risk`}</div>
        <div class="small"><strong>${esc(decision)}</strong></div>
        <p class="tiny muted">${preset ? esc(preset.blurb || "") : "Scenarios are synthetic feature snapshots; the score comes from the exported ONNX model, not a lookup table."}</p>
        <div class="divider" style="margin:6px 0"></div>
        <p class="tiny muted">Automatic guards always apply: 1 boop/pet/day, per-account rate limits, sponsor hard caps, a 24-hour credit hold, and verified-shelter-only payouts. BoopGuard adds a second, learned layer on top.</p>
      </div>
    </div>
  `;
}

function bodyHtml() {
  const pets = [...demo.pets].sort((a, b) => (b.priority || 0) - (a.priority || 0));
  const avgScore = pets.length ? pets.reduce((a, p) => a + (p.pawScore || 0), 0) / pets.length : 0;
  const high = pets.filter((p) => p.priorityLabel === "High").length;
  return `
    <div class="section-head">
      <div>
        <span class="eyebrow">For shelters & rescuers</span>
        <h2>Shelter Studio</h2>
        <p>A demo dashboard showing how pet profiles become a prioritised boost queue. Try the BoopGuard console to see the abuse-risk model decide in the browser.</p>
      </div>
      <div class="flex">
        <button class="btn btn-ghost btn-small" type="button" data-action="export-csv">⬇ Export priority CSV</button>
        <a class="btn btn-primary btn-small" href="#/plus">Shelter Pro · RM49/mo</a>
      </div>
    </div>

    <div class="metric-row">
      <div class="metric"><div class="m-label">Pets assessed</div><div class="m-value">${pets.length}</div><div class="m-sub">starter-dataset demo roster</div></div>
      <div class="metric"><div class="m-label">Avg PawScore</div><div class="m-value">${Math.round(avgScore)}</div><div class="m-sub">photo appeal · 0–100</div></div>
      <div class="metric"><div class="m-label">High-priority alerts</div><div class="m-value">${high}</div><div class="m-sub">cute + slow-adoption risk</div></div>
      <div class="metric"><div class="m-label">Funds raised (demo)</div><div class="m-value">${rm(raisedTotal(), 0)}</div><div class="m-sub">seeded + your sandbox actions</div></div>
    </div>

    <section class="section">
      <div class="section-head">
        <div>
          <span class="eyebrow">Boost priority queue</span>
          <h2>Where a boost helps most</h2>
        </div>
        <span class="small muted">Priority = appeal × slow-adoption risk × uncertainty (demo)</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr>
            <th>Pet</th><th>PawScore</th><th>Predicted pace</th><th>Slow risk</th><th>Priority</th><th>Score</th><th>Boops</th><th>Raised</th><th></th>
          </tr></thead>
          <tbody>${pets.map(petRow).join("")}</tbody>
        </table>
      </div>
    </section>

    <section class="section">
      <div class="card">${guardHtml()}</div>
    </section>

    <section class="section">
      <div class="card">
        <div class="card-head">
          <div class="card-title">🧾 Sandbox ledger</div>
          <span class="chip line">local device · simulated</span>
        </div>
        <p class="small muted" style="margin-bottom:10px">Every sandbox donation, boop conversion, battle vote and subscription on this device is written here. In production the same ledger would record payment-gateway webhooks, payout statements and sponsor invoices.</p>
        ${store.state.ledger.length ? `
          <div class="table-wrap">
            <table>
              <thead><tr><th>When</th><th>Type</th><th>Amount</th><th>Note</th></tr></thead>
              <tbody>
                ${store.state.ledger.slice(0, 12).map((e) => `
                  <tr>
                    <td>${esc(niceDate(e.ts))}</td>
                    <td>${esc(e.type)}</td>
                    <td><strong>${rm(e.amount, 2)}</strong></td>
                    <td>${esc(e.note || e.target || e.planName || "")}</td>
                  </tr>`).join("")}
              </tbody>
            </table>
          </div>
        ` : `<p class="small muted" style="background:#fbf6ee;border-radius:12px;padding:12px">No sandbox activity yet. Boop a pet, donate, subscribe or fund a pool and your ledger will appear here.</p>`}
        <div class="flex" style="margin-top:12px;gap:18px">
          <span class="small"><strong>${rm(store.sumLedger("donation"), 0)}</strong> donations</span>
          <span class="small"><strong>${rm(store.sumLedger("boop") + store.sumLedger("battle"), 0)}</strong> sponsor unlocks</span>
          <span class="small"><strong>${rm(store.sumLedger("subscription"), 0)}</strong> subscriptions</span>
          ${store.state.user.plan ? `<span class="chip">${esc(store.state.user.plan.name)} active</span>` : ""}
        </div>
      </div>
    </section>

    <section class="section">
      <div class="grid grid-2" style="align-items:start">
        <div class="card">
          <div class="card-head">
            <div class="card-title">🔌 Embed on PetFinder.my</div>
            <span class="chip line">2 lines of HTML</span>
          </div>
          <p class="small muted" style="margin-bottom:10px">PawPledge is built to sit beside a listing as a self-contained widget. The model and scoring code live in a static bundle; PetFinder.my can self-host it on its own CDN.</p>
          <div class="code-block" id="embedSnippet">&lt;div data-pawpledge-pet="PET_ID"&gt;&lt;/div&gt;
&lt;script src="https://furqan-y-khan.github.io/pawpledge/embed.js" defer&gt;&lt;/script&gt;</div>
          <div class="flex" style="margin-top:10px">
            <button class="btn btn-ghost btn-small" type="button" data-action="copy-embed">Copy snippet</button>
            <a class="btn btn-ghost btn-small" href="embed_demo.html" target="_blank" rel="noopener">Preview a demo listing ↗</a>
            <span class="tiny muted">The demo stand-in is this site + the source on GitHub.</span>
          </div>
        </div>
        <div class="card card-dark">
          <span class="eyebrow" style="color:#ffd166">For shelters</span>
          <h3 style="font-size:1.5rem;margin:6px 0 8px">Shelter Pro — RM49/month</h3>
          <ul class="bullets" style="color:rgba(255,255,255,.82)">
            <li>Bulk photo scoring + adoption forecasts for every listing</li>
            <li>ML boost-priority queue &amp; campaign analytics</li>
            <li>CSV export and an embeddable widget</li>
            <li>Free for verified shelters under 20 active listings</li>
          </ul>
          <a class="btn btn-white btn-small" href="#/plus" style="margin-top:14px">See plans →</a>
        </div>
      </div>
    </section>
  `;
}

function paint(root) {
  const holder = root.querySelector("#studioBody");
  if (holder) holder.innerHTML = bodyHtml();
}

async function loadPresets() {
  if (presets) return presets;
  try {
    const res = await fetch("data/boopguard_presets.json", { cache: "no-cache" });
    presets = await res.json();
  } catch (e) {
    presets = { presets: [] };
  }
  return presets;
}

async function runGuard() {
  if (!guardState.preset) return;
  try {
    const cfg = await getConfig();
    const features = {};
    for (const f of cfg.boopguard.features) {
      features[f] = guardState.values?.[f] ?? guardState.preset.features[f] ?? 0;
    }
    guardState.busy = true;
    guardState.risk = await boopRisk(features);
  } catch (e) {
    console.error(e);
    toast("BoopGuard model isn't ready yet.");
  } finally {
    guardState.busy = false;
  }
}

export async function renderStudio(root) {
  await loadPresets();
  root.innerHTML = `<div id="studioBody"></div>`;
  paint(root);

  root.addEventListener("click", async (e) => {
    const t = e.target.closest("[data-action]");
    if (!t) return;
    if (t.dataset.action === "boop-row") {
      const res = store.addBoop(t.dataset.petId, t.dataset.petName);
      refreshChrome();
      if (!res.ok) { toast("Already boosted this pet today."); return; }
      toast(res.converted > 0 ? `Boost verified — ${rm(res.converted)} unlocked from ${res.pool?.sponsor || "a sponsor"}.` : "Boost counted 🎉");
      paint(root);
    } else if (t.dataset.action === "export-csv") {
      const rows = [["id", "name", "species", "paw_score", "predicted_pace", "slow_risk", "priority", "priority_label", "boops", "raised_rm"]];
      for (const p of [...demo.pets].sort((a, b) => (b.priority || 0) - (a.priority || 0))) {
        rows.push([p.id, p.name, p.species, Math.round(p.pawScore), p.adoptionLabel, slowRisk(p).toFixed(3), p.priority.toFixed(3), p.priorityLabel, (p.boopsBase || 0) + (store.state.petBoopsTotal[p.id] || 0), p.raisedBase || 0]);
      }
      const csv = rows.map((r) => r.map((v) => `"${String(v).replaceAll('"', '""')}"`).join(",")).join("\n");
      const blob = new Blob([csv], { type: "text/csv" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "pawpledge-priority-queue.csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
      toast("Priority queue exported as CSV.");
    } else if (t.dataset.action === "copy-embed") {
      const text = document.getElementById("embedSnippet")?.innerText || "";
      try { await navigator.clipboard.writeText(text); toast("Embed snippet copied."); }
      catch { toast("Copy isn't available — select the snippet manually."); }
    } else if (t.dataset.action === "guard-preset") {
      const p = (presets?.presets || []).find((x) => x.key === t.dataset.key);
      if (!p) return;
      guardState.preset = p;
      guardState.values = { ...p.features };
      guardState.risk = null;
      paint(root);
      await runGuard();
      paint(root);
    }
  });

  root.addEventListener("input", async (e) => {
    const f = e.target.dataset?.guardFeature;
    if (!f) return;
    guardState.values = guardState.values || { ...(guardState.preset?.features || {}) };
    guardState.values[f] = Number(e.target.value);
    const lab = document.getElementById(`risk-val-${f}`);
    if (lab) lab.textContent = f === "captcha_fail_rate" ? Number(e.target.value).toFixed(2) : Math.round(Number(e.target.value));
    await runGuard();
    const result = root.querySelector(".risk-result");
    if (result && guardState.risk != null) {
      const risk = guardState.risk;
      const cls = risk >= 0.5 ? "high" : risk >= 0.25 ? "mid" : "low";
      const decision = risk >= 0.5 ? "Block action · hold sponsor credit" : risk >= 0.25 ? "Queue for review · delay credit" : "Allow · credit after hold window";
      result.innerHTML = `
        <span class="tiny muted" style="text-transform:uppercase;letter-spacing:.08em;font-weight:700">BoopGuard risk</span>
        <div class="risk-badge ${cls}">${Math.round(risk * 100)}% risk</div>
        <div class="small"><strong>${esc(decision)}</strong></div>
        <p class="tiny muted">${esc(guardState.preset?.blurb || "")}</p>
        <div class="divider" style="margin:6px 0"></div>
        <p class="tiny muted">Automatic guards always apply: 1 boop/pet/day, per-account rate limits, sponsor hard caps, a 24-hour credit hold, and verified-shelter-only payouts. BoopGuard adds a second, learned layer on top.</p>
      `;
    }
  });
}
