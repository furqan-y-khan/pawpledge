// Human-readable interpretation layer for the PawPularity flag model.
// The 12 flags are binary attributes from PetFinder.my's Pawpularity starter dataset.
// `good` = 1 means presence is desirable, 0 means absence is desirable, null = informational.

export const FLAG_META = [
  {
    key: "Subject Focus", label: "Clean, focused framing", good: 1, weight: 3,
    badTip: "Try a cleaner background and frame your pet clearly — not too close or too far.",
    goodTip: "Pet stands out against a clean background.",
  },
  {
    key: "Eyes", label: "Eyes visible", good: 1, weight: 3,
    badTip: "Get both eyes facing the camera, with at least one clear pupil (a treat above the lens helps).",
    goodTip: "Eye contact makes the photo feel personal.",
  },
  {
    key: "Face", label: "Face visible", good: 1, weight: 3,
    badTip: "Show a clear face looking toward the camera — avoid shots of the back of the head.",
    goodTip: "A clear face helps people connect with your pet.",
  },
  {
    key: "Near", label: "Close-up", good: 1, weight: 2,
    badTip: "Move closer so one pet fills about half of the frame.",
    goodTip: "Close framing puts your pet front and centre.",
  },
  {
    key: "Action", label: "Action shot", good: null, weight: 0,
    badTip: "",
    goodTip: "Playful motion adds personality.",
    info: true,
  },
  {
    key: "Accessory", label: "Accessory", good: null, weight: 0,
    badTip: "",
    goodTip: "",
    info: true,
  },
  {
    key: "Group", label: "More than one pet", good: null, weight: 0,
    badTip: "",
    goodTip: "",
    info: true,
  },
  {
    key: "Collage", label: "Not digitally retouched", good: 0, weight: 2,
    badTip: "Use a single, unedited photo instead of a collage or digital frame.",
    goodTip: "Single-photo framing — nice and clean.",
  },
  {
    key: "Human", label: "Person in frame", good: 0, weight: 2,
    badTip: "Crop out people so your pet is the star.",
    goodTip: "No people distracting from your pet.",
  },
  {
    key: "Occlusion", label: "Unobstructed", good: 0, weight: 2,
    badTip: "Remove hands or toys covering your pet's face or body.",
    goodTip: "Nothing blocking your pet — great.",
  },
  {
    key: "Info", label: "No text overlay", good: 0, weight: 2,
    badTip: "Use a clean photo with no text, borders or watermarks.",
    goodTip: "Clean photo with no text overlay.",
  },
  {
    key: "Blur", label: "Sharp (no blur)", good: 0, weight: 3,
    badTip: "Hold steady, clean the lens and shoot in good light.",
    goodTip: "Crisp and clear.",
  },
];

export function gradeFor(score) {
  const s = Number(score);
  // Bands are calibrated to the PawPularity scale (median ~33, mean ~38 in the starter data), not a percentile.
  if (s >= 55) return { label: "Certified Boopable", blurb: "Hall-of-fame cute — lead with this photo." };
  if (s >= 45) return { label: "Very Pawpular", blurb: "A strong photo that should turn heads." };
  if (s >= 38) return { label: "Pretty Pawpular", blurb: "Lovely — a couple of tweaks could lift it further." };
  if (s >= 30) return { label: "Growing on people", blurb: "Promising bones; try the coaching tips below." };
  return { label: "Needs a glow-up", blurb: "Small changes to light, framing and focus will help a lot." };
}

/** flags: array of {key, prob} aligned with FLAG_META. Returns statuses + ranked tips. */
export function interpretFlags(flags) {
  const byKey = new Map(flags.map((f) => [f.key || f.name, f]));
  const statuses = [];
  const tips = [];
  for (const meta of FLAG_META) {
    const f = byKey.get(meta.key) || {};
    const prob = Number(f.prob ?? f.p ?? 0.5);
    let status = "info";
    let note = "";
    if (meta.good === 1) {
      status = prob >= 0.5 ? "pass" : "fix";
    } else if (meta.good === 0) {
      status = prob < 0.5 ? "pass" : "fix";
    } else {
      status = prob >= 0.5 ? "present" : "absent";
    }
    if (status === "fix") {
      tips.push({ weight: meta.weight, text: meta.badTip, key: meta.key, prob });
    }
    statuses.push({ ...meta, prob, status });
  }
  tips.sort((a, b) => b.weight - a.weight || b.prob - a.prob);
  return { statuses, tips: tips.map((t) => t.text) };
}

export function confidenceWord(prob) {
  if (prob >= 0.8) return "clearly";
  if (prob >= 0.65) return "likely";
  if (prob >= 0.55) return "maybe";
  return "unclear";
}

export const ADOPTION_LABELS = [
  { id: 0, label: "Same day", hint: "Adopted on listing day" },
  { id: 1, label: "1–7 days", hint: "Within a week" },
  { id: 2, label: "8–30 days", hint: "Within a month" },
  { id: 3, label: "31–90 days", hint: "One to three months" },
  { id: 4, label: "100+ days / long stay", hint: "Long stay or not adopted" },
];

export function priorityLabel(value) {
  if (value >= 0.66) return { label: "High boost priority", cls: "high" };
  if (value >= 0.38) return { label: "Medium priority", cls: "med" };
  return { label: "Low priority", cls: "low" };
}
