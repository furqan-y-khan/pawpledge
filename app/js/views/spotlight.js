// Rescue Spotlight: ML-prioritised rescue pets, daily boops, Boop Battle and leaderboards.
import { store } from "../store.js";
import { toast, esc, rm, dayOfYearKey, localDayKey } from "../ui.js";
import { demo } from "../data.js";
import { refreshChrome } from "../chrome.js";
import { openDonateModal } from "../checkout.js";

const BOOPERS = [
  ["mochi.mom", 57], ["kopi_lover", 49], ["MEOWtaineer", 44], ["shelterhopper", 38],
  ["boopqueen", 33], ["catdad_my", 29], ["rescue.runner", 25], ["pawprints", 21],
];

function hashStr(s) {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
  return h;
}

function adoptionRisk(pet) {
  const p = pet.adoptionProbs || [];
  return (p[3] || 0) + (p[4] || 0);
}

function sortedPets() {
  return [...demo.pets].sort((a, b) => (b.priority || 0) - (a.priority || 0));
}

function battleForToday() {
  const day = dayOfYearKey();
  const pool = sortedPets().slice(0, 8);
  if (pool.length < 2) return null;
  const h = hashStr(day);
  const i = h % pool.length;
  const j = (i + 1 + (h % (pool.length - 1))) % pool.length;
  const a = pool[i];
  const b = pool[j === i ? (i + 1) % pool.length : j];
  const battleId = `battle-${day}`;
  const seed = hashStr(day + a.id + b.id);
  const votesA = 37 + (seed % 43);
  const votesB = 31 + ((seed >> 3) % 47);
  const mine = store.state.battleVotes[battleId] || null;
  return { a, b, battleId, votesA, votesB, mine };
}

function petCard(pet, opts = {}) {
  const can = store.canBoopPet(pet.id);
  const total = (pet.boopsBase || 0) + (store.state.petBoopsTotal[pet.id] || 0);
  const risk = adoptionRisk(pet);
  return `
    <article class="card pet-card">
      <img class="pet-img" src="${esc(pet.photo)}" alt="${esc(pet.name)}, a ${esc(pet.species)} looking for a home" loading="lazy" />
      <div class="pet-body">
        <div class="pet-head">
          <span class="pet-name">${esc(pet.name)}</span>
          <span class="pet-score">${Math.round(pet.pawScore)} <span class="tiny muted">PawScore</span></span>
        </div>
        <div class="pet-facts">${esc(pet.species)} · ${esc(pet.ageLabel || "")} · ${esc(pet.shelter || "")}</div>
        <div class="pet-tags">
          <span class="priority ${pet.priorityLabel === "High" ? "high" : pet.priorityLabel === "Medium" ? "med" : "low"}">${pet.priorityLabel === "High" ? "🔥" : "•"} ${esc(pet.priorityLabel || "Medium")} boost priority</span>
          <span class="chip line">🏠 ${Math.round(risk * 100)}% slow-adoption risk</span>
        </div>
        <p class="small muted">${esc(pet.blurb || "")}</p>
        <div class="flex between" style="margin-top:2px">
          <span class="small muted">👆 ${total.toLocaleString()} boops · ${rm(pet.raisedBase || 0, 0)} raised</span>
        </div>
        <div class="flex">
          <button class="btn btn-coral btn-small" type="button" data-action="boop" data-pet-id="${esc(pet.id)}" data-pet-name="${esc(pet.name)}" ${can ? "" : "disabled"}>${can ? "👆 Boop" : "Booped today ✓"}</button>
          <button class="btn btn-ghost btn-small" type="button" data-action="donate" data-amount="10" data-target="Shelter fund — ${esc(pet.name)} (demo)">🧡 Donate RM10</button>
        </div>
      </div>
    </article>
  `;
}

function spotBodyHtml() {
  const ranked = sortedPets();
  if (!ranked.length) return `<div class="card"><p class="muted">Demo rescue pets are loading…</p></div>`;
  const featured = ranked[0];
  const rest = ranked.slice(1, 7);
  const battle = battleForToday();
  const pools = store.pools;
  const boopers = [
    ...BOOPERS.map(([name, boops]) => ({ name, boops })),
    { name: "You", boops: store.state.user.totalBoops, me: true },
  ].sort((x, y) => y.boops - x.boops);
  const shelters = {};
  for (const p of demo.pets) {
    const key = p.shelter || "Rescue partners";
    shelters[key] = shelters[key] || { name: key, raised: 0, boops: 0, pets: 0 };
    shelters[key].raised += (p.raisedBase || 0);
    shelters[key].boops += (p.boopsBase || 0);
    shelters[key].pets += 1;
  }
  const shelterRows = Object.values(shelters).sort((a, b) => b.raised - a.raised).slice(0, 5);
  const risk = adoptionRisk(featured);
  const can = store.canBoopPet(featured.id);

  return `
    <div class="section-head">
      <div>
        <span class="eyebrow">ML-picked daily</span>
        <h2>Today's Rescue Spotlight</h2>
        <p>The Spotlight Picker combines photo appeal, predicted slow-adoption risk and model uncertainty so cute-but-overlooked pets get the first boost.</p>
      </div>
      <span class="chip line">Refreshes daily · demo roster</span>
    </div>

    <div class="card card-mint" style="padding:0;overflow:hidden">
      <div class="grid grid-2" style="gap:0;align-items:stretch">
        <div style="position:relative;min-height:280px">
          <img src="${esc(featured.photo)}" alt="${esc(featured.name)} the rescue ${esc(featured.species)}" style="width:100%;height:100%;min-height:280px;object-fit:cover" />
          <span class="hero-score" style="right:14px;top:14px"><small>PawScore</small>${Math.round(featured.pawScore)}</span>
        </div>
        <div style="padding:24px">
          <div class="flex between" style="margin-bottom:8px">
            <span class="priority high">🔥 High boost priority</span>
            <span class="tiny muted">${esc(featured.shelter || "")}</span>
          </div>
          <h3 style="font-size:1.9rem;margin-bottom:2px">${esc(featured.name)}</h3>
          <p class="small muted" style="margin-bottom:10px">${esc(featured.species)} · ${esc(featured.ageLabel || "")} · ${esc(featured.breed || "")}</p>
          <p style="margin-bottom:14px">${esc(featured.blurb || "")}</p>
          <div class="grid grid-3" style="gap:8px;margin-bottom:14px">
            <div class="chip" style="display:block;border-radius:12px;padding:8px 10px">🎯 Appeal <b>${Math.round(featured.pawScore)}</b>/100</div>
            <div class="chip coral" style="display:block;border-radius:12px;padding:8px 10px">⏳ Slow risk <b>${Math.round(risk * 100)}%</b></div>
            <div class="chip gold" style="display:block;border-radius:12px;padding:8px 10px">📸 Tips <b>${(featured.tips || []).length}</b></div>
          </div>
          <div class="small" style="font-weight:700;margin-bottom:6px">Why ${esc(featured.name)} was picked</div>
          <p class="small muted" style="margin-bottom:14px">
            Strong photo appeal (PawScore ${Math.round(featured.pawScore)}) combined with a high predicted chance of a long stay
            (${Math.round(risk * 100)}% chance of 31+ days). Fixing ${(featured.tips || []).length || "a few"} photo issues could make the listing more competitive.
          </p>
          <div class="flex">
            <button class="btn btn-coral" type="button" data-action="boop" data-pet-id="${esc(featured.id)}" data-pet-name="${esc(featured.name)}" ${can ? "" : "disabled"}>${can ? `👆 Boop ${esc(featured.name)}` : "Booped today ✓"}</button>
            <button class="btn btn-ghost" type="button" data-action="donate" data-amount="10" data-target="Shelter fund — ${esc(featured.name)} (demo)">🧡 Donate RM10</button>
          </div>
        </div>
      </div>
    </div>

    <section class="section">
      <div class="section-head">
        <div>
          <span class="eyebrow">More pets to love</span>
          <h2>Who else needs a boost?</h2>
        </div>
        <span class="small muted">Boops are free · one per pet per day</span>
      </div>
      <div class="grid grid-3">${rest.map((p) => petCard(p)).join("")}</div>
    </section>

    <div class="grid grid-2" style="margin-top:26px;align-items:start">
      <section class="card">
        <div class="card-head">
          <div class="card-title">⚔️ Boop Battle</div>
          <span class="chip line">Sponsored by ${esc((pools.find((p) => p.kind === "battle") || {}).sponsor || "demo sponsor")}</span>
        </div>
        <p class="small muted" style="margin-bottom:12px">Vote for the rescue pet you'd boop first. Each verified vote unlocks RM0.10 from a capped sponsor pool — and gives our team a preference signal for future photo ranking.</p>
        ${battle ? `
        <div class="battle">
          <div class="battle-side ${battle.mine?.choice === battle.a.id ? "chosen" : ""}">
            <img src="${esc(battle.a.photo)}" alt="${esc(battle.a.name)}" loading="lazy" />
            <h4>${esc(battle.a.name)}</h4>
            <span class="small muted">${esc(battle.a.species)} · ${esc(battle.a.shelter || "")}</span>
            <span class="chip line">${(battle.votesA + (battle.mine?.choice === battle.a.id ? 1 : 0)).toLocaleString()} votes</span>
            <button class="btn btn-coral btn-small vote-btn" type="button" data-action="vote" data-choice="${esc(battle.a.id)}" ${battle.mine ? "disabled" : ""}>${battle.mine?.choice === battle.a.id ? "Your pick ✓" : "Vote for " + esc(battle.a.name)}</button>
          </div>
          <div class="vs">VS</div>
          <div class="battle-side ${battle.mine?.choice === battle.b.id ? "chosen" : ""}">
            <img src="${esc(battle.b.photo)}" alt="${esc(battle.b.name)}" loading="lazy" />
            <h4>${esc(battle.b.name)}</h4>
            <span class="small muted">${esc(battle.b.species)} · ${esc(battle.b.shelter || "")}</span>
            <span class="chip line">${(battle.votesB + (battle.mine?.choice === battle.b.id ? 1 : 0)).toLocaleString()} votes</span>
            <button class="btn btn-coral btn-small vote-btn" type="button" data-action="vote" data-choice="${esc(battle.b.id)}" ${battle.mine ? "disabled" : ""}>${battle.mine?.choice === battle.b.id ? "Your pick ✓" : "Vote for " + esc(battle.b.name)}</button>
          </div>
        </div>
        ${battle.mine ? `<p class="small" style="margin-top:10px;color:var(--green-2);font-weight:600">✅ You voted for ${esc(battle.mine.petName)} today${battle.mine.amount ? ` — ${rm(battle.mine.amount)} unlocked` : ""}. Come back tomorrow for a new battle.</p>` : ""}
        ` : ""}
      </section>

      <section class="card">
        <div class="card-head">
          <div class="card-title">🏆 Leaderboards</div>
          <span class="chip line">This week · demo</span>
        </div>
        <div class="small" style="font-weight:700;margin-bottom:6px">Top boopers</div>
        <div class="leaderboard" style="margin-bottom:14px">
          ${boopers.slice(0, 7).map((b, i) => `
            <div class="lb-row ${b.me ? "me" : ""}">
              <span class="lb-rank">${i + 1}</span>
              <span>${esc(b.name)} ${b.me ? "· you" : ""}</span>
              <span class="lb-val">${b.boops} boops</span>
            </div>`).join("")}
        </div>
        <div class="small" style="font-weight:700;margin-bottom:6px">Top shelters (demo)</div>
        <div class="leaderboard">
          ${shelterRows.map((s, i) => `
            <div class="lb-row">
              <span class="lb-rank">${i + 1}</span>
              <span>${esc(s.name)} <span class="tiny muted">· ${s.pets} pets</span></span>
              <span class="lb-val">${rm(s.raised, 0)}</span>
            </div>`).join("")}
        </div>
      </section>
    </div>

    <section class="section">
      <div class="section-head">
        <div>
          <span class="eyebrow">Your everyday moments</span>
          <h2>How boops become funding</h2>
        </div>
      </div>
      <div class="grid grid-2" style="align-items:start">
        <div class="card">
          <div class="card-head"><div class="card-title">💸 Sponsor Boop Pools</div><span class="chip">Capped & verified</span></div>
          <div class="stack" style="gap:14px">
            ${pools.slice(0, 4).map((p) => {
              const pct = Math.min(100, (p.spent / p.budget) * 100);
              return `
                <div>
                  <div class="pool-stats"><span>${esc(p.name)}</span><span>${rm(p.spent)} / ${rm(p.budget)}</span></div>
                  <div class="meter" style="margin-top:6px"><div class="meter-fill" style="width:${pct}%"></div></div>
                  <p class="tiny muted" style="margin-top:5px">${esc(p.sponsor)} · ${esc(p.blurb)}</p>
                </div>`;
            }).join("")}
          </div>
          <div class="divider"></div>
          <p class="tiny muted">🔒 BoopGuard checks velocity, device/IP sharing, account age and captcha behaviour before sponsor funds are credited. Payouts to verified shelters are held briefly and audited.</p>
        </div>
        <div class="card">
          <div class="card-head"><div class="card-title">🔥 Your impact today</div><span class="chip coral">${esc(localDayKey())}</span></div>
          <div class="metric-row" style="grid-template-columns:repeat(3,minmax(0,1fr))">
            <div class="metric"><div class="m-label">Boop streak</div><div class="m-value">${store.state.user.streak}</div><div class="m-sub">days in a row</div></div>
            <div class="metric"><div class="m-label">Your boops</div><div class="m-value">${store.state.user.totalBoops}</div><div class="m-sub">free daily actions</div></div>
            <div class="metric"><div class="m-label">Unlocked</div><div class="m-value">${rm(store.sumLedger("boop") + store.sumLedger("battle"), 0)}</div><div class="m-sub">via sponsor pools</div></div>
          </div>
          <p class="small muted" style="margin-top:12px">Keep your streak alive — daily boops make fundraising predictable for shelters. <strong>Community Engagement Award</strong> energy: streaks, battles, share cards and leaderboards.</p>
          <a class="btn btn-primary btn-small" href="#/boost" style="margin-top:10px">📸 Score a photo and start a streak</a>
        </div>
      </div>
    </section>
  `;
}

function paint(root) {
  const holder = root.querySelector("#spotlightBody");
  if (holder) holder.innerHTML = spotBodyHtml();
}

export async function renderSpotlight(root) {
  root.innerHTML = `<div id="spotlightBody"></div>`;
  paint(root);

  root.addEventListener("click", (e) => {
    const t = e.target.closest("[data-action]");
    if (!t) return;
    if (t.dataset.action === "boop") {
      const res = store.addBoop(t.dataset.petId, t.dataset.petName);
      refreshChrome();
      if (!res.ok) { toast("Already booped this pet today — try another!"); return; }
      if (res.exhausted) toast("Boop counted! That sponsor pool just reached its cap.");
      else if (res.converted > 0) toast(`Boop ${t.dataset.petName} 🎉 ${rm(res.converted)} unlocked from ${res.pool?.sponsor || "a sponsor"}.`);
      else toast("Boop counted 🎉");
      paint(root);
    } else if (t.dataset.action === "donate") {
      openDonateModal(Number(t.dataset.amount || 10), t.dataset.target || "PetFinder.my rescue fund (demo)", () => {
        toast("Thank you — sandbox receipt saved.");
      });
    } else if (t.dataset.action === "vote") {
      const battle = battleForToday();
      if (!battle) return;
      const pet = demo.pets.find((p) => p.id === t.dataset.choice);
      const res = store.voteBattle(battle.battleId, t.dataset.choice, pet?.name || "rescue pet");
      if (!res.ok) { toast("You already voted in today's battle."); return; }
      toast(res.converted > 0 ? `Vote verified 🎉 ${rm(res.converted)} unlocked from ${res.pool?.sponsor || "the battle sponsor"}.` : "Vote counted 🎉");
      paint(root);
    }
  });
}
