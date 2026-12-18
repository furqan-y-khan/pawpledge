// Static demo data: starter-dataset sample pets + model metrics produced by the Notebook.
export const demo = { pets: [], metrics: null, loaded: false };

let pending = null;

export function loadDemo() {
  if (pending) return pending;
  pending = (async () => {
    const [petsRes, metricsRes] = await Promise.all([
      fetch("data/demo_pets.json", { cache: "no-cache" }),
      fetch("data/metrics.json", { cache: "no-cache" }),
    ]);
    if (petsRes.ok) {
      const obj = await petsRes.json();
      demo.pets = Array.isArray(obj) ? obj : (obj.pets || []);
    }
    if (metricsRes.ok) demo.metrics = await metricsRes.json();
    demo.loaded = true;
    return demo;
  })().catch((e) => {
    console.warn("Demo data failed to load", e);
    demo.loaded = true;
    return demo;
  });
  return pending;
}

export function petById(id) {
  return demo.pets.find((p) => p.id === id) || null;
}

export const PRIORITY_META = {
  high: { label: "High boost priority", cls: "high" },
  med: { label: "Medium priority", cls: "med" },
  low: { label: "Low priority", cls: "low" },
};
