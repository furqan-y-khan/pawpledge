// Boost view: upload -> PawPularity analysis -> PawCard -> adoption outlook -> boop/donate.
import { store } from "../store.js";
import { toast, esc, rm, randomId } from "../ui.js";
import { openDonateModal as showDonateModal } from "../checkout.js";
import { loadDemo, demo } from "../data.js";
import { refreshChrome } from "../chrome.js";
import {
  analyzePhoto, loadImageFromFile, loadImage, predictAdoption, drawPawCard,
  downloadCanvas, preloadModels,
} from "../ml.js";
import { gradeFor, interpretFlags, ADOPTION_LABELS, FLAG_META } from "../insights.js";

const state = {
  img: null, url: null, filename: "", petId: null, analysis: null,
  petName: "", adoption: null, adoptionInput: null, status: "idle", error: "",
  source: "", compare: { results: [], busy: false },
};

const SAMPLE_LIMIT = 4;

function samplePets() {
  return demo.pets.filter((p) => p.photo).slice(0, SAMPLE_LIMIT);
}

function heroPet() {
  return demo.pets.find((p) => p.photo) || null;
}

export async function renderBoost(root) {
  await loadDemo();
  const hero = heroPet();
  const samples = samplePets();

  root.innerHTML = `
    <section class="hero">
      <div class="hero-copy">
        <span class="eyebrow">PetFinder.my × Kaggle · AI Fur Good</span>
        <h1>Turn <span class="squiggle">boops</span> into bowls.</h1>
        <p class="lede">Upload a pet photo. Our on-device AI scores its <strong>PawPularity</strong>, coaches a better photo, and turns everyday boops into steady funding for shelters and rescuers.</p>
        <div class="hero-cta">
          <button class="btn btn-coral" type="button" data-action="scroll-analyzer">📸 Score my pet's photo</button>
          <a class="btn btn-ghost" href="#/spotlight">Meet today's rescue →</a>
        </div>
        <div class="hero-trust">
          <span class="chip line">🔒 Inference runs on your device</span>
          <span class="chip line">⚡ Zero server inference cost</span>
          <span class="chip line">🐾 Verified boops → capped sponsor pools</span>
        </div>
      </div>
      <div class="hero-visual">
        ${hero ? `
        <div class="hero-pet-card">
          <img src="${esc(hero.photo)}" alt="${esc(hero.name)} the rescue ${esc(hero.species)}" width="640" height="480" />
          <div class="hero-pet-overlay">
            <div>
              <div class="eyebrow" style="font-size:.68rem">Rescue Spotlight</div>
              <div style="font-family:var(--font-display);font-weight:800;font-size:1.35rem">${esc(hero.name)}</div>
              <div class="tiny muted">${esc(hero.species)} · ${esc(hero.ageLabel || "")} · ${esc(hero.shelter || "")}</div>
            </div>
            <span class="chip coral">Needs a boost</span>
          </div>
        </div>
        <div class="hero-score"><small>PawScore</small>${Math.round(hero.pawScore)}</div>
        <div class="hero-spark">🏠 <span><b>${esc(hero.adoptionLabel || "Slow")}</b><br><span class="tiny muted">predicted adoption pace</span></span></div>
        ` : `<div class="hero-pet-card" style="padding:30px;text-align:center"><div style="font-size:3rem">🐾</div><p class="muted">Demo pets loading…</p></div>`}
      </div>
    </section>

    <section class="section" id="analyzerSection">
      <div class="section-head">
        <div>
          <span class="eyebrow">Step 1</span>
          <h2>Score any pet photo</h2>
          <p>Upload a fresh photo and watch the PawPularity Vision model run entirely in your browser. No account, no upload, no API bill.</p>
        </div>
        <span class="chip line">Model: PawPularity Vision · on-device</span>
      </div>
      <div id="analyzerBox"></div>
      <input type="file" id="fileInput" class="js-file" accept="image/*" hidden />
      <div id="uploadError"></div>
    </section>

    <section id="resultsBox" aria-live="polite"></section>

    <section class="section">
      <div class="section-head">
        <div>
          <span class="eyebrow">Why it works</span>
          <h2>From everyday pet-lover moments to steady funding</h2>
        </div>
      </div>
      <div class="grid grid-3">
        <div class="card">
          <div style="font-size:2rem">📸</div>
          <h3 style="margin:8px 0 4px;font-size:1.2rem">1 · A photo becomes a moment</h3>
          <p class="small muted">AI scores appeal and coaches better photos. Owners and rescuers get a free, private PawReport; lovers get a shareable PawCard.</p>
        </div>
        <div class="card">
          <div style="font-size:2rem">👆</div>
          <h3 style="margin:8px 0 4px;font-size:1.2rem">2 · A boop becomes ringgit</h3>
          <p class="small muted">Capped sponsor Boop Pools convert verified daily boops and battle votes into donations — screened by BoopGuard fraud scoring.</p>
        </div>
        <div class="card">
          <div style="font-size:2rem">🏠</div>
          <h3 style="margin:8px 0 4px;font-size:1.2rem">3 · AI sends help where it matters</h3>
          <p class="small muted">The Adoption Forecaster powers a Spotlight Picker: cute pets predicted to wait longest get the boost first.</p>
        </div>
      </div>
    </section>
  `;

  paintAnalyzer();
  if (state.analysis) paintResults();

  // Best-effort model preload while the visitor reads.
  setTimeout(() => { preloadModels().catch(() => {}); }, 700);

  // Delegated events (survive re-renders of the analyzer/results HTML).
  root.addEventListener("click", (e) => {
    const t = e.target.closest("[data-action]");
    if (!t) return;
    const action = t.dataset.action;
    if (action === "scroll-analyzer") {
      document.getElementById("analyzerSection")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else if (action === "pick-file") {
      document.getElementById("fileInput")?.click();
    } else if (action === "sample") {
      const src = t.dataset.src;
      const pet = demo.pets.find((p) => p.photo === src);
      pickImageFromUrl(src, pet);
    } else if (action === "reset-photo") {
      resetPhoto();
    } else if (action === "download-card") {
      downloadCard();
    } else if (action === "share-card") {
      shareCard();
    } else if (action === "boop") {
      doBoop();
    } else if (action === "donate") {
      openDonateModal(Number(t.dataset.amount || 10));
    } else if (action === "dropzone-click") {
      document.getElementById("fileInput")?.click();
    }
  });

  root.addEventListener("change", async (e) => {
    if (e.target && e.target.id === "fileInput") {
      const file = e.target.files && e.target.files[0];
      if (file) await pickImageFromFile(file);
      e.target.value = "";
    } else if (e.target && e.target.id === "petNameInput") {
      state.petName = e.target.value;
      redrawCard();
    } else if (e.target && e.target.id === "compareInput") {
      const files = Array.from(e.target.files || []).slice(0, 3);
      e.target.value = "";
      if (files.length) await runCompare(files);
    } else if (e.target && e.target.id === "adoptionSpecies" && state.adoption) {
      // species change without re-submitting: just leave; next submit uses new value
    }
  });

  root.addEventListener("input", (e) => {
    if (e.target && e.target.id === "petNameInput") {
      state.petName = e.target.value;
      redrawCard();
    }
  });

  root.addEventListener("submit", async (e) => {
    if (e.target && e.target.id === "adoptionForm") {
      e.preventDefault();
      await runForecast(e.target);
    }
  });

  root.addEventListener("dragover", (e) => {
    const dz = e.target.closest && e.target.closest(".dropzone");
    if (dz) {
      e.preventDefault();
      dz.classList.add("dragging");
    }
  });
  root.addEventListener("dragleave", (e) => {
    const dz = e.target.closest && e.target.closest(".dropzone");
    if (dz) dz.classList.remove("dragging");
  });
  root.addEventListener("drop", async (e) => {
    const dz = e.target.closest && e.target.closest(".dropzone");
    if (!dz) return;
    e.preventDefault();
    dz.classList.remove("dragging");
    const file = e.dataTransfer?.files?.[0];
    if (file) await pickImageFromFile(file);
  });
}

function paintAnalyzer() {
  const box = document.getElementById("analyzerBox");
  if (!box) return;
  const samples = samplePets();
  const status = state.status;

  let left;
  if (state.img && (status === "loading" || status === "done" || status === "error")) {
    left = `
      <div class="preview-wrap">
        <img src="${esc(state.url)}" alt="Selected pet photo" />
        <span class="preview-tag chip ${status === "done" ? "" : "gold"}">${status === "done" ? "Analysed on-device" : status === "loading" ? "Analysing…" : "Try another"}</span>
      </div>
      <div style="margin-top:12px">
        ${status === "loading" ? `<div class="analyzing" style="margin-bottom:10px"><span class="spinner"></span> Loading the model and reading your photo…</div>` : ""}
        ${status === "error" ? `<div class="analyzing" style="background:var(--coral-soft);color:#8c2f17;margin-bottom:10px"><span>⚠️</span><span>${esc(state.error)}</span></div>` : ""}
        <div class="flex between">
          <span class="small muted">${esc(state.source === "sample" ? `Demo pet · ${state.petName || "rescue pet"}` : "Your photo never leaves this browser tab.")}</span>
          <div class="flex">
            <button class="btn btn-ghost btn-small" type="button" data-action="sample" data-src="${esc(samples[0]?.photo || "")}" ${status === "loading" ? "disabled" : ""}>Try a sample</button>
            <button class="btn btn-soft btn-small" type="button" data-action="pick-file" ${status === "loading" ? "disabled" : ""}>Change photo</button>
          </div>
        </div>
      </div>
    `;
  } else {
    left = `
      <div class="dropzone" data-action="dropzone-click" role="button" tabindex="0" aria-label="Upload a pet photo">
        <div class="dz-icon" aria-hidden="true">📸</div>
        <h3>Drop a pet photo here</h3>
        <p>JPG, PNG or WebP · up to 15 MB · nothing leaves your browser</p>
        <div class="dropzone-actions">
          <button class="btn btn-primary btn-small" type="button" data-action="pick-file">Choose a photo</button>
        </div>
        <div class="sample-row">
          ${samples.map((p) => `
            <button class="sample-btn" type="button" data-action="sample" data-src="${esc(p.photo)}" title="${esc(p.name)} (starter-dataset demo pet)">
              <img src="${esc(p.photo)}" alt="${esc(p.name)}" loading="lazy" />
            </button>`).join("")}
        </div>
        <p class="tiny muted" style="margin-top:10px">Or try a demo pet from the PetFinder.my starter dataset.</p>
      </div>
    `;
  }

  box.innerHTML = `
    <div class="uploader-wrap">
      <div class="card">${left}</div>
      <div class="card card-mint">
        <div class="card-head">
          <div class="card-title">🧠 What you get, instantly</div>
          <span class="chip line">~6 MB model, cached</span>
        </div>
        <div class="stack" style="gap:12px">
          <div class="flex" style="align-items:flex-start"><span class="inline-icon">🎯</span><div><strong>PawScore 0–100</strong><br><span class="small muted">A photo-appeal estimate trained on 9,912 labelled PetFinder photos. A typical photo scores about 38.</span></div></div>
          <div class="flex" style="align-items:flex-start"><span class="inline-icon">🔍</span><div><strong>12 composition flags</strong><br><span class="small muted">Focus, eyes, face, blur, clutter and more — each with a fix tip.</span></div></div>
          <div class="flex" style="align-items:flex-start"><span class="inline-icon">🏠</span><div><strong>Adoption outlook</strong><br><span class="small muted">Trained on 14,993 starter profiles; see expected adoption pace after the photo scan.</span></div></div>
          <div class="flex" style="align-items:flex-start"><span class="inline-icon">🐶</span><div><strong>Pet check</strong><br><span class="small muted">A lightweight ImageNet model spots cats, dogs and non-pet uploads.</span></div></div>
        </div>
        <div class="divider"></div>
        <p class="tiny muted">All three models run client-side with ONNX Runtime Web. The only network request is the one-time model download from this site.</p>
      </div>
    </div>
  `;
  const errEl = document.getElementById("uploadError");
  if (errEl && state.status !== "error") errEl.textContent = "";
}

async function pickImageFromFile(file) {
  try {
    const { img, url, name } = await loadImageFromFile(file);
    beginAnalysis({ img, url, filename: name, petName: "", petId: `upload-${randomId("p")}`, source: "upload" });
  } catch (e) {
    state.status = "error";
    state.error = e.message || "Could not read that image.";
    state.img = null;
    paintAnalyzer();
    const err = document.getElementById("uploadError");
    if (err) err.textContent = state.error;
  }
}

async function pickImageFromUrl(src, pet) {
  if (!src) return;
  try {
    const img = await loadImage(src);
    beginAnalysis({
      img, url: src, filename: pet ? `${pet.id}.jpg` : "sample.jpg",
      petName: pet ? pet.name : "", petId: pet ? pet.id : `sample-${randomId("p")}`, source: "sample",
      samplePet: pet || null,
    });
  } catch (e) {
    toast("Could not load that sample image.");
  }
}

async function beginAnalysis({ img, url, filename, petName, petId, source }) {
  if (!store.canAnalyze()) {
    toast("Free plan: 25 photo reports per day. Pet Parent Plus unlocks unlimited reports and best-pick.", 4200);
    state.status = "idle";
    paintAnalyzer();
    return;
  }
  state.img = img;
  state.url = url;
  state.filename = filename;
  state.petName = petName || "";
  state.petId = petId;
  state.source = source;
  state.status = "loading";
  state.analysis = null;
  state.adoption = null;
  state.compare = { results: [], busy: false };
  state.error = "";
  paintAnalyzer();
  paintResults();
  try {
    const analysis = await analyzePhoto(img);
    state.analysis = analysis;
    state.status = "done";
    state.petName = petName || "";
    store.recordAnalysis(state.petName || "uploaded pet");
    refreshChrome();
    paintAnalyzer();
    paintResults();
    setTimeout(() => document.getElementById("resultsBox")?.scrollIntoView({ behavior: "smooth", block: "start" }), 80);
  } catch (e) {
    console.error(e);
    state.status = "error";
    state.error = e.message || "The model could not analyse this image.";
    paintAnalyzer();
    toast(state.error, 4200);
  }
}

function resetPhoto() {
  state.img = null;
  state.url = null;
  state.analysis = null;
  state.status = "idle";
  state.error = "";
  state.adoption = null;
  state.compare = { results: [], busy: false };
  paintAnalyzer();
  paintResults();
}

function poolForDisplay() {
  const boopPools = store.pools.filter((p) => p.kind === "boop");
  return boopPools.find((p) => p.spent < p.budget) || boopPools[boopPools.length - 1] || null;
}

function boopSectionHtml() {
  const petId = state.petId || "uploaded-pet";
  const can = store.canBoopPet(petId);
  const pool = poolForDisplay();
  const pctSpent = pool ? Math.min(100, (pool.spent / pool.budget) * 100) : 100;
  return `
    <div class="boop-panel">
      <div>
        <button class="boop-btn" type="button" data-action="boop" ${can ? "" : "disabled"}>
          <span aria-hidden="true">👆</span> ${can ? `Boop ${esc(state.petName || "this pet")}` : "Booped today ✓"}
        </button>
        <p class="tiny muted" style="margin-top:8px">One free boop per pet per day. Each verified boop unlocks sponsor ringgit for verified shelters.</p>
        <div class="doctor-note small" style="margin-top:12px">
          <div class="pool-stats"><span>${pool ? esc(pool.name) : "Boop pool"}</span><span>${pool ? `${rm(pool.spent)} / ${rm(pool.budget)}` : "—"}</span></div>
          <div class="meter" style="margin-top:6px"><div class="meter-fill" style="width:${pctSpent}%"></div></div>
          <p class="tiny muted" style="margin-top:6px">${pool ? `${esc(pool.sponsor)} · ${esc(pool.blurb)}` : "No active pool right now."}</p>
        </div>
      </div>
      <div>
        <div class="small" style="font-weight:700;margin-bottom:8px">Prefer to give directly? (sandbox)</div>
        <div class="donate-row">
          <button class="amount-btn" type="button" data-action="donate" data-amount="5">RM 5</button>
          <button class="amount-btn" type="button" data-action="donate" data-amount="10">RM 10</button>
          <button class="amount-btn" type="button" data-action="donate" data-amount="20">RM 20</button>
        </div>
        <p class="tiny muted" style="margin-top:9px">Demo checkout only — no real charge. Production hooks for FPX/cards and receipts are documented on the Method page.</p>
      </div>
    </div>
  `;
}

function adoptionOutHtml() {
  if (!state.adoption) return "";
  const { probs } = state.adoption;
  const best = probs.indexOf(Math.max(...probs));
  return `
    <div class="forecast" style="margin-top:12px">
      <div class="forecast-verdict">
        <div class="big">${esc(ADOPTION_LABELS[best].label)}</div>
        <div class="small">most likely adoption pace</div>
      </div>
      <div class="bars" style="margin-top:10px">
        ${probs.map((p, i) => `
          <div class="bar-row">
            <span class="bar-label">${esc(ADOPTION_LABELS[i].label)}</span>
            <div class="bar"><div class="bar-fill ${i === best ? "green" : ""}" style="width:${Math.round(p * 100)}%"></div></div>
            <span class="bar-val">${Math.round(p * 100)}%</span>
          </div>`).join("")}
      </div>
      <p class="tiny muted" style="margin-top:9px">Compact on-device model (profile + photo features). Indicative only — the Notebook reports full-model QWK, baselines and ablations.</p>
    </div>
  `;
}

function paintResults() {
  const box = document.getElementById("resultsBox");
  if (!box) return;
  if (!state.analysis) {
    box.innerHTML = "";
    return;
  }
  const { score, flags, pet } = state.analysis;
  const { statuses, tips } = interpretFlags(flags);
  const grade = gradeFor(score);
  const fixes = statuses.filter((s) => s.status === "fix").length;
  const species = pet?.species && pet.species !== "Not sure" ? pet.species : "";
  const petLine = pet
    ? (pet.isPet
        ? `Looks like a ${species || "pet"}${pet.topClass ? ` (closest ImageNet match: ${pet.topClass}, ${Math.round(pet.topProb * 100)}%)` : ""}.`
        : "We couldn't clearly spot a dog or cat here — the score may be less reliable.")
    : "";
  const ring = score >= 70 ? "#2fa36b" : score >= 50 ? "#ffb703" : "#ff6b4a";

  box.innerHTML = `
    <div class="section-head" style="margin-top:30px">
      <div>
        <span class="eyebrow">Step 2</span>
        <h2>Your PawReport</h2>
        <p>${petLine ? esc(petLine) : "A photo-appeal estimate and coaching tips from the on-device model."}</p>
      </div>
      <span class="chip line">${score >= 70 ? "Strong photo" : fixes ? `${fixes} quick ${fixes === 1 ? "win" : "wins"} found` : "Solid photo"}</span>
    </div>
    <div class="card result-card">
      <div class="score-row">
        <div class="gauge" style="--val:${score.toFixed(1)};--size:152px;--ring:${ring}">
          <div class="gauge-inner">
            <div class="score-value">${Math.round(score)}<small>/100</small></div>
            <div class="score-label">PawScore</div>
          </div>
        </div>
        <div class="score-meta">
          <h3>${esc(grade.label)}</h3>
          <p>${esc(grade.blurb)}</p>
          <div class="pet-tags" style="margin-top:9px">
            <span class="chip">${species ? `${esc(species)} detected` : "Photo analysed"}</span>
            ${pet && pet.topClass ? `<span class="chip line">🧬 ${esc(pet.topClass)}</span>` : ""}
            <span class="chip line">On-device · 5-fold vision model</span>
            <span class="chip line">PawPularity mean ≈ 38</span>
          </div>
          ${pet && !pet.isPet ? `<p class="tiny" style="color:#a33a20;margin-top:8px">⚠️ Pet check: ${Math.round((pet.petProb || 0) * 100)}% chance this is a cat or dog. You can still continue with the analysis.</p>` : ""}
        </div>
      </div>
      <div class="divider"></div>
      <div>
        <div class="card-head">
          <div class="card-title">📋 12 composition flags</div>
          <span class="tiny muted">Hover for what each flag means</span>
        </div>
        <div class="flags-grid">
          ${statuses.map((f) => {
            const cls = f.status === "fix" ? "fix" : f.status === "info" ? "info" : "pass";
            const tip = f.status === "fix" ? f.badTip : f.status === "info" ? (f.goodTip || "Informational flag") : (f.goodTip || "Looks good");
            const label = f.status === "info"
              ? `${f.label} · ${f.prob >= 0.5 ? "likely" : "not detected"}`
              : f.label;
            return `<span class="flag ${cls}" title="${esc(f.key)} — ${Math.round(f.prob * 100)}% likely. ${esc(tip)}">
              <span class="dot"></span>${esc(label)}
            </span>`;
          }).join("")}
        </div>
      </div>
      <div>
        <div class="card-title" style="margin-bottom:8px">💡 Coaching tips</div>
        ${tips.length
          ? `<ul class="tips">${tips.slice(0, 5).map((t) => `<li><span class="t-ico">✨</span><span>${esc(t)}</span></li>`).join("")}</ul>`
          : `<p class="small" style="color:var(--green-2);font-weight:600">✅ No major photo red flags — lead with this photo on your listing!</p>`}
      </div>
    </div>

    <div class="grid grid-2" style="margin-top:16px">
      <div class="card">
        <div class="card-head">
          <div class="card-title">🎴 Shareable PawCard</div>
          <span class="chip line">Generated locally</span>
        </div>
        <div class="field" style="margin-bottom:10px">
          <label for="petNameInput">Name on the card</label>
          <input id="petNameInput" maxlength="22" placeholder="e.g. Mochi" value="${esc(state.petName || "")}" />
        </div>
        <div class="pawcard-stage">
          <canvas class="pawcard-canvas" id="pawCardCanvas" width="1080" height="1350" aria-label="Shareable PawCard preview"></canvas>
        </div>
        <div class="flex" style="margin-top:12px">
          <button class="btn btn-primary btn-small" type="button" data-action="download-card">⬇ Download PawCard</button>
          <button class="btn btn-ghost btn-small" type="button" data-action="share-card">🔗 Share</button>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div class="card-title">🏠 Adoption outlook</div>
          <span class="chip line">Adoption Forecaster</span>
        </div>
        <p class="small muted">A compact on-device model trained on the 14,993-profile PetFinder starter dataset plus our photo features. Enter listing details to see the predicted adoption pace.</p>
        <form id="adoptionForm" class="stack" style="margin-top:10px">
          <div class="form-row">
            <div class="field">
              <label for="adoptionSpecies">Species</label>
              <select id="adoptionSpecies" name="type">
                <option value="1" ${pet?.species === "Dog" ? "selected" : ""}>Dog</option>
                <option value="2" ${pet?.species === "Cat" ? "selected" : ""}>Cat</option>
              </select>
            </div>
            <div class="field">
              <label for="adoptionAge">Age (months)</label>
              <input id="adoptionAge" name="age_months" type="number" min="0" max="255" value="12" />
            </div>
          </div>
          <div class="form-row three">
            <div class="field">
              <label for="adoptionFee">Fee (RM)</label>
              <input id="adoptionFee" name="fee" type="number" min="0" max="1000" value="50" />
            </div>
            <div class="field">
              <label for="adoptionSterilized">Sterilised</label>
              <select id="adoptionSterilized" name="sterilized">
                <option value="1">Yes</option><option value="2">No</option><option value="3">Not sure</option>
              </select>
            </div>
            <div class="field">
              <label for="adoptionVaccinated">Vaccinated</label>
              <select id="adoptionVaccinated" name="vaccinated">
                <option value="1">Yes</option><option value="2">No</option><option value="3">Not sure</option>
              </select>
            </div>
          </div>
          <div class="form-row three">
            <div class="field">
              <label for="adoptionDewormed">Dewormed</label>
              <select id="adoptionDewormed" name="dewormed">
                <option value="1">Yes</option><option value="2">No</option><option value="3">Not sure</option>
              </select>
            </div>
            <div class="field">
              <label for="adoptionHealth">Health</label>
              <select id="adoptionHealth" name="health">
                <option value="1">Healthy</option>
                <option value="2">Minor injury</option>
                <option value="3">Serious injury</option>
                <option value="4">Not sure</option>
              </select>
            </div>
            <div class="field">
              <label for="adoptionPhotos">Photos on listing</label>
              <input id="adoptionPhotos" name="photo_amt" type="number" min="1" max="30" value="3" />
            </div>
          </div>
          <button class="btn btn-primary btn-block" type="submit">Check adoption outlook</button>
        </form>
        <div id="adoptionOut">${adoptionOutHtml()}</div>
      </div>
    </div>

    <div class="card" style="margin-top:16px" id="compareCard">${compareHtml()}</div>

    <div class="card card-dark" style="margin-top:16px">
      <div class="grid grid-2" style="gap:22px;align-items:center">
        <div>
          <span class="eyebrow" style="color:#ffd166">Step 3</span>
          <h2 style="font-size:1.7rem;margin:6px 0 8px">Boop it. Fund a rescue.</h2>
          <p class="muted">Turn this cute moment into real support. Your daily boop unlocks sponsor ringgit from a capped Boop Pool; direct donations are sandboxed in this demo.</p>
        </div>
        <div>${boopSectionHtml()}</div>
      </div>
    </div>
  `;

  redrawCard();
}

function compareHtml() {
  const parentPlan = store.state.user.plan?.key === "parent";
  const results = state.compare.results || [];
  const bestScore = results.length ? Math.max(...results.map((r) => r.score)) : null;
  return `
    <div class="card-head">
      <div class="card-title">⭐ Multi-photo best-pick</div>
      <span class="chip ${parentPlan ? "" : "line"}">${parentPlan ? "Pet Parent Plus · active" : "Pet Parent Plus feature"}</span>
    </div>
    <p class="small muted" style="margin-bottom:10px">Pet lovers often have five almost-identical photos. Plus members can score up to three at once and let PawPularity pick the strongest photo for the listing.</p>
    ${parentPlan ? `
      <div class="flex" style="margin-bottom:10px">
        <label class="btn btn-soft btn-small" for="compareInput">＋ Choose up to 3 photos</label>
        <input type="file" id="compareInput" accept="image/*" multiple hidden />
        ${state.compare.busy ? `<span class="analyzing" style="padding:7px 12px"><span class="spinner"></span> Scoring photos…</span>` : ""}
      </div>
      ${results.length ? `
        <div class="grid grid-3">
          ${results.map((r) => `
            <div class="card" style="padding:10px;border-color:${r.score === bestScore ? "var(--green)" : "var(--line)"}">
              <img src="${esc(r.url)}" alt="${esc(r.name)}" style="border-radius:12px;aspect-ratio:4/3;object-fit:cover;width:100%" />
              <div class="flex between" style="margin-top:7px">
                <strong>${esc(r.name)}</strong>
                <span class="pet-score">${Math.round(r.score)}</span>
              </div>
              ${r.score === bestScore ? `<span class="chip" style="margin-top:5px">✓ Best pick</span>` : ""}
            </div>`).join("")}
        </div>
        <p class="tiny muted" style="margin-top:8px">Best pick: <strong>${esc(results.reduce((a, b) => (b.score > a.score ? b : a)).name)}</strong> — lead with that photo. Scores are model estimates, not guarantees.</p>
      ` : `<p class="tiny muted">Pick two or three photos of the same pet to see which scores highest.</p>`}
    ` : `
      <div class="flex between" style="background:var(--bg-2);border:1px dashed var(--line-strong);border-radius:14px;padding:12px 14px">
        <span class="small">🔒 Unlock unlimited reports, best-pick and premium cards with <strong>Pet Parent Plus (RM9.90/mo)</strong>.</span>
        <a class="btn btn-coral btn-small" href="#/plus">Unlock Plus →</a>
      </div>
    `}
  `;
}

async function runCompare(files) {
  state.compare.busy = true;
  state.compare.results = [];
  let box = document.getElementById("compareCard");
  if (box) box.innerHTML = compareHtml();
  const results = [];
  for (const file of files) {
    try {
      const { img, url, name } = await loadImageFromFile(file);
      const analysis = await analyzePhoto(img);
      results.push({ img, url, name, score: analysis.score });
      state.compare.results = results.slice();
      box = document.getElementById("compareCard");
      if (box) box.innerHTML = compareHtml();
    } catch (e) {
      toast(e.message || "One of the photos could not be read.");
    }
  }
  state.compare.busy = false;
  box = document.getElementById("compareCard");
  if (box) box.innerHTML = compareHtml();
}

let redrawTimer = null;
function redrawCard() {
  clearTimeout(redrawTimer);
  redrawTimer = setTimeout(drawCardNow, 60);
}

async function drawCardNow() {
  const canvas = document.getElementById("pawCardCanvas");
  if (!canvas || !state.img || !state.analysis) return;
  try {
    const { statuses } = interpretFlags(state.analysis.flags);
    await drawPawCard(canvas, state.img, {
      name: state.petName || "My pet",
      score: state.analysis.score,
      grade: gradeFor(state.analysis.score).label,
      species: state.analysis.pet?.species || "",
      flagStatuses: statuses,
      plus: store.state.user.plan?.key === "parent",
    });
  } catch (e) {
    console.warn("Could not draw PawCard", e);
  }
}

async function downloadCard() {
  const canvas = document.getElementById("pawCardCanvas");
  if (!canvas) return;
  const ok = await downloadCanvas(canvas, `pawpledge-${(state.petName || "pet").replace(/[^a-z0-9]+/gi, "-").toLowerCase()}.png`);
  if (ok) toast("PawCard downloaded 🎴");
}

async function shareCard() {
  const canvas = document.getElementById("pawCardCanvas");
  const name = state.petName || "My pet";
  const text = `${name} scored ${Math.round(state.analysis?.score || 0)} PawScore on PawPledge 🐾 Turn boops into bowls for shelter pets.`;
  try {
    if (canvas && navigator.canShare) {
      const blob = await new Promise((res) => canvas.toBlob(res, "image/png"));
      if (blob) {
        const file = new File([blob], "pawcard.png", { type: "image/png" });
        if (navigator.canShare({ files: [file] })) {
          await navigator.share({ files: [file], title: "PawPledge PawCard", text });
          return;
        }
      }
    }
    if (navigator.share) {
      await navigator.share({ title: "PawPledge", text, url: location.href });
      return;
    }
    await navigator.clipboard.writeText(`${text} ${location.href}`);
    toast("Share text copied — paste it to a friend 💌");
  } catch (e) {
    if (e && e.name !== "AbortError") toast("Sharing isn't available here — download the PawCard instead.");
  }
}

function doBoop() {
  const petId = state.petId || "uploaded-pet";
  const res = store.addBoop(petId, state.petName || "this pet");
  refreshChrome();
  if (!res.ok) {
    toast("You've already booped this pet today — come back tomorrow for a new one!");
    return;
  }
  const btn = document.querySelector(".boop-btn");
  if (btn) btn.classList.add("popped");
  if (res.exhausted) toast("Boop counted! That sponsor pool just hit its cap — it will refresh next month.");
  else if (res.converted > 0) toast(`Boop verified 🎉 ${rm(res.converted, 2)} unlocked from ${res.pool?.sponsor || "a sponsor"}.`);
  else toast("Boop counted 🎉");
  paintResults();
}

function runForecast(form) {
  const fd = new FormData(form);
  const analysis = state.analysis;
  const input = {
    type: Number(fd.get("type")),
    age_months: Number(fd.get("age_months")),
    fee: Number(fd.get("fee")),
    sterilized: Number(fd.get("sterilized")),
    vaccinated: Number(fd.get("vaccinated")),
    dewormed: Number(fd.get("dewormed")),
    health: Number(fd.get("health")),
    photo_amt: Number(fd.get("photo_amt")),
    paw_score: Number(analysis?.score || 50),
  };
  (analysis?.flags || []).forEach((f, i) => { input[`flag_${i}`] = Number(f.prob); });
  const btn = form.querySelector('button[type="submit"]');
  if (btn) { btn.disabled = true; btn.textContent = "Running Adoption Forecaster…"; }
  predictAdoption(input)
    .then((res) => {
      state.adoption = res;
      state.adoptionInput = input;
      const out = document.getElementById("adoptionOut");
      if (out) out.innerHTML = adoptionOutHtml();
    })
    .catch((e) => {
      console.error(e);
      toast("The adoption model isn't ready yet. Please try again in a moment.");
    })
    .finally(() => {
      if (btn) { btn.disabled = false; btn.textContent = "Check adoption outlook"; }
    });
}

function openDonateModal(amount) {
  showDonateModal(amount, state.petName ? `Shelter fund — ${state.petName} (demo)` : "PetFinder.my rescue fund (demo)");
}
