// On-device inference with ONNX Runtime Web (WASM). Every model runs in the browser:
// no image ever leaves the device and server inference cost is zero.
import { FLAG_META } from "./insights.js";

const ORT = window.ort;
const S = { cfg: null, sessions: {}, loading: {}, labels: null };

if (ORT) {
  ORT.env.wasm.wasmPaths = new URL("../vendor/ort/", import.meta.url).href;
  ORT.env.wasm.numThreads = 1;
  ORT.env.logLevel = "error";
}

export async function getConfig() {
  if (S.cfg) return S.cfg;
  const res = await fetch("data/models.json", { cache: "no-cache" });
  if (!res.ok) throw new Error("Could not load model configuration");
  S.cfg = await res.json();
  return S.cfg;
}

export async function ensureModel(key) {
  const cfg = await getConfig();
  const def = cfg[key];
  if (!def) throw new Error(`Unknown model: ${key}`);
  if (S.sessions[key]) return S.sessions[key];
  if (!S.loading[key]) {
    if (!ORT) throw new Error("ONNX Runtime failed to load");
    S.loading[key] = ORT.InferenceSession.create(def.file, {
      executionProviders: ["wasm"],
      graphOptimizationLevel: "all",
    });
  }
  S.sessions[key] = await S.loading[key];
  return S.sessions[key];
}

export async function preloadModels() {
  const results = await Promise.allSettled([
    ensureModel("pawpularity"),
    ensureModel("petcheck"),
  ]);
  return results;
}

function imageToTensor(img, size, mean, std) {
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = "high";
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, size, size);
  ctx.drawImage(img, 0, 0, size, size);
  const { data } = ctx.getImageData(0, 0, size, size);
  const plane = size * size;
  const f = new Float32Array(3 * plane);
  for (let i = 0; i < plane; i++) {
    const p = i * 4;
    f[i] = (data[p] / 255 - mean[0]) / std[0];
    f[plane + i] = (data[p + 1] / 255 - mean[1]) / std[1];
    f[2 * plane + i] = (data[p + 2] / 255 - mean[2]) / std[2];
  }
  return new ORT.Tensor("float32", f, [1, 3, size, size]);
}

function softmax(arr) {
  let max = -Infinity;
  for (const v of arr) if (v > max) max = v;
  const exps = Array.from(arr, (v) => Math.exp(v - max));
  const sum = exps.reduce((a, b) => a + b, 0);
  return exps.map((v) => v / sum);
}

export async function loadImageFromFile(file) {
  if (!file) throw new Error("No file selected.");
  if (!file.type.startsWith("image/")) throw new Error("That file is not an image. Try a JPG, PNG or WebP photo.");
  if (file.size > 15 * 1024 * 1024) throw new Error("That image is over 15 MB. Please use a smaller photo.");
  const url = URL.createObjectURL(file);
  try {
    const img = await loadImage(url);
    if (!img.naturalWidth || !img.naturalHeight) throw new Error("empty");
    return { img, url, name: file.name };
  } catch (e) {
    URL.revokeObjectURL(url);
    throw new Error("We couldn't read that image. Please try another photo.");
  }
}

export function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("image-decode-failed"));
    img.src = src;
  });
}

async function loadLabels(def) {
  if (S.labels) return S.labels;
  const res = await fetch(def.labels_file || "data/imagenet_labels.json");
  S.labels = await res.json();
  return S.labels;
}

async function runPetCheck(img) {
  const cfg = await getConfig();
  const def = cfg.petcheck;
  await ensureModel("petcheck");
  const tensor = imageToTensor(img, def.input_size, def.mean, def.std);
  const out = await S.sessions.petcheck.run({ [def.input_name]: tensor });
  const logits = out[def.output_name].data;
  const probs = softmax(logits);
  let topIdx = 0;
  for (let i = 1; i < probs.length; i++) if (probs[i] > probs[topIdx]) topIdx = i;
  const labels = await loadLabels(def);
  const [d0, d1] = def.dog_indices;
  const [c0, c1] = def.cat_indices;
  let dog = 0;
  let cat = 0;
  for (let i = d0; i <= d1; i++) dog += probs[i] || 0;
  for (let i = c0; i <= c1; i++) cat += probs[i] || 0;
  const petProb = Math.min(1, dog + cat);
  let species = "Pet";
  if (cat > dog) species = "Cat";
  else if (dog > 0) species = "Dog";
  return {
    species: petProb > 0.18 ? species : "Not sure",
    dogProb: dog,
    catProb: cat,
    petProb,
    topClass: labels[topIdx] || "",
    topProb: probs[topIdx],
    isPet: petProb > 0.18,
  };
}

export async function analyzePhoto(img) {
  const cfg = await getConfig();
  const def = cfg.pawpularity;
  const petPromise = runPetCheck(img).catch(() => null);
  await ensureModel("pawpularity");
  const tensor = imageToTensor(img, def.input_size, def.mean, def.std);
  const out = await S.sessions.pawpularity.run({ [def.input_name]: tensor });
  const score = Math.max(0, Math.min(100, Number(out[def.score_output].data[0])));
  const rawFlags = Array.from(out[def.flags_output].data, Number);
  const flags = def.flags.map((key, i) => ({ key, prob: Math.max(0, Math.min(1, rawFlags[i] || 0)) }));
  const pet = await petPromise;
  return { score, flags, pet };
}

function normalizeVector(vector, mean, std) {
  return vector.map((v, i) => (v - mean[i]) / (std[i] || 1));
}

export async function predictAdoption(input) {
  const cfg = await getConfig();
  const def = cfg.adoption;
  await ensureModel("adoption");
  const vector = def.features.map((f) => {
    const v = input?.[f];
    return Number.isFinite(Number(v)) ? Number(v) : 0;
  });
  const tensor = new ORT.Tensor("float32", Float32Array.from(vector), [1, vector.length]);
  const out = await S.sessions.adoption.run({ [def.input_name]: tensor });
  const raw = out[def.output_name];
  let probs = Array.from(raw.data, Number);
  if (def.apply_softmax) {
    probs = softmax(probs);
  }
  const total = probs.reduce((a, b) => a + b, 0) || 1;
  probs = probs.map((p) => p / total);
  let best = 0;
  for (let i = 1; i < probs.length; i++) if (probs[i] > probs[best]) best = i;
  return { probs, best };
}

export async function boopRisk(features) {
  const cfg = await getConfig();
  const def = cfg.boopguard;
  await ensureModel("boopguard");
  const raw = def.features.map((f) => {
    const v = features?.[f];
    return Number.isFinite(Number(v)) ? Number(v) : 0;
  });
  const norm = def.normalize_in_model
    ? raw
    : normalizeVector(raw, def.mean, def.std);
  const tensor = new ORT.Tensor("float32", Float32Array.from(norm), [1, norm.length]);
  const out = await S.sessions.boopguard.run({ [def.input_name]: tensor });
  const value = Number(out[def.output_name].data[0]);
  if (def.apply_sigmoid === false) return Math.max(0, Math.min(1, value));
  return 1 / (1 + Math.exp(-value));
}

/** Draw a 1080x1350 shareable PawCard into the given canvas. */
export async function drawPawCard(canvas, img, data) {
  const W = 1080;
  const H = 1350;
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  const { name = "My pet", score = 0, grade = "", species = "", flagStatuses = [], plus = false } = data;
  // cover-fit image
  const iw = img.naturalWidth || img.width;
  const ih = img.naturalHeight || img.height;
  const scale = Math.max(W / iw, H / ih);
  const sw = W / scale;
  const sh = H / scale;
  const sx = (iw - sw) / 2;
  const sy = (ih - sh) / 2;
  ctx.drawImage(img, sx, sy, sw, sh, 0, 0, W, H);
  // gradient veils
  let g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, "rgba(10, 32, 23, 0.35)");
  g.addColorStop(0.42, "rgba(10, 32, 23, 0.0)");
  g.addColorStop(0.66, "rgba(10, 32, 23, 0.15)");
  g.addColorStop(1, "rgba(10, 32, 23, 0.88)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);

  const roundRect = (x, y, w, h, r) => {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  };

  // top brand pill
  try {
    await document.fonts.ready;
  } catch (e) { /* no-op */ }
  ctx.font = '800 44px "Baloo 2", sans-serif';
  ctx.fillStyle = "#fff8f1";
  ctx.fillText("PawPledge", 64, 100);
  ctx.font = '600 26px "Inter", sans-serif';
  ctx.fillStyle = "rgba(255,248,241,0.82)";
  ctx.fillText("Turn boops into bowls", 64, 142);
  // top-right chip
  const chipText = "on-device AI";
  ctx.font = '700 24px "Inter", sans-serif';
  const chipW = ctx.measureText(chipText).width + 44;
  roundRect(W - chipW - 56, 58, chipW, 52, 26);
  ctx.fillStyle = "rgba(255,248,241,0.92)";
  ctx.fill();
  ctx.fillStyle = "#156b4a";
  ctx.fillText(chipText, W - chipW - 34, 93);
  if (plus) {
    roundRect(64, 166, 196, 48, 24);
    ctx.fillStyle = "#ffb703";
    ctx.fill();
    ctx.font = '800 24px "Inter", sans-serif';
    ctx.fillStyle = "#2b1d00";
    ctx.fillText("★ PLUS CARD", 84, 198);
  }

  // score disc
  const cx = 208;
  const cy = H - 300;
  ctx.beginPath();
  ctx.arc(cx, cy, 128, 0, Math.PI * 2);
  ctx.fillStyle = "#fff8f1";
  ctx.fill();
  ctx.beginPath();
  ctx.arc(cx, cy, 112, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * (score / 100));
  ctx.lineWidth = 18;
  ctx.strokeStyle = "#ff6b4a";
  ctx.lineCap = "round";
  ctx.stroke();
  ctx.textAlign = "center";
  ctx.fillStyle = "#16261f";
  ctx.font = '800 88px "Baloo 2", sans-serif';
  ctx.fillText(String(Math.round(score)), cx, cy + 22);
  ctx.font = '700 22px "Inter", sans-serif';
  ctx.fillStyle = "#71837a";
  ctx.fillText("PAWSCORE", cx, cy + 58);

  // name / grade / species
  ctx.textAlign = "left";
  ctx.font = '800 70px "Baloo 2", sans-serif';
  ctx.fillStyle = "#fff8f1";
  ctx.fillText(String(name).slice(0, 22), 372, H - 300);
  ctx.font = '600 34px "Inter", sans-serif';
  ctx.fillStyle = "#ffd166";
  ctx.fillText(grade || "", 374, H - 248);
  ctx.font = '500 28px "Inter", sans-serif';
  ctx.fillStyle = "rgba(255,248,241,0.8)";
  const petsLine = [species && `${species}`, "scored in your browser"].filter(Boolean).join("  ·  ");
  ctx.fillText(petsLine, 374, H - 202);

  // bottom flag summary
  const fixes = flagStatuses.filter((f) => f.status === "fix").length;
  const summary = fixes ? `${fixes} photo tip${fixes > 1 ? "s" : ""} inside` : "Photo looks adoption-ready";
  ctx.font = '700 30px "Inter", sans-serif';
  ctx.fillStyle = "rgba(255,248,241,0.92)";
  ctx.fillText(summary, 64, H - 84);
  ctx.textAlign = "right";
  ctx.font = '600 26px "Inter", sans-serif';
  ctx.fillStyle = "rgba(255,248,241,0.72)";
  ctx.fillText("pawpledge · demo", W - 64, H - 84);
}

export function downloadCanvas(canvas, filename) {
  return new Promise((resolve) => {
    canvas.toBlob((blob) => {
      if (!blob) return resolve(false);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      resolve(true);
    }, "image/png");
  });
}

// Re-export for views that need the ordered flag keys.
export const FLAG_KEYS = FLAG_META.map((f) => f.key);
