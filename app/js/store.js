// Client-side demo state. Everything persists to localStorage and is clearly simulated.
import { localDayKey, yesterdayKey, randomId } from "./ui.js";

const KEY = "pawpledge.v1";

const SEED_POOLS = [
  {
    id: "pool-maya",
    name: "Maya & Co. Daily Boop Pool",
    sponsor: "Maya & Co. — demo sponsor",
    budget: 500,
    rate: 0.1,
    spent: 342.5,
    kind: "boop",
    blurb: "RM0.10 per verified boop, hard-capped at RM500 this month.",
  },
  {
    id: "pool-kopi",
    name: "Kopi Cat Café Boop Battle Pool",
    sponsor: "Kopi Cat Café — demo sponsor",
    budget: 300,
    rate: 0.1,
    spent: 128.4,
    kind: "battle",
    blurb: "Every verified Boop Battle vote converts at RM0.10.",
  },
  {
    id: "pool-rescue",
    name: "Founders’ Rescue Match",
    sponsor: "PawPledge founding team — demo sponsor",
    budget: 1000,
    rate: 0.25,
    spent: 610.25,
    kind: "boop",
    blurb: "RM0.25 per verified boop on high-priority rescue pets.",
  },
];

const DEFAULT_STATE = () => ({
  v: 1,
  user: {
    name: "You (Demo Booper)",
    totalBoops: 0,
    streak: 0,
    lastBoopDay: null,
    totalDonated: 0,
    plan: null,
    analyses: 0,
  },
  petBoops: {}, // petId -> { day, count }
  petBoopsTotal: {}, // petId -> total boops (local)
  ledger: [],
  pools: SEED_POOLS.map((p) => ({ ...p })),
  invoices: [],
  battleVotes: {}, // battleId -> { choice, day, amount }
  sponsorPools: [], // user-created demo pools are part of pools
  usage: { day: null, analyses: 0 }, // free plan: up to 10 photo reports per day
});

function clone(obj) {
  return JSON.parse(JSON.stringify(obj));
}

export const store = {
  state: DEFAULT_STATE(),

  load() {
    try {
      const raw = localStorage.getItem(KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        this.state = { ...DEFAULT_STATE(), ...parsed };
        this.state.user = { ...DEFAULT_STATE().user, ...(parsed.user || {}) };
        if (!Array.isArray(this.state.pools) || !this.state.pools.length) {
          this.state.pools = clone(SEED_POOLS);
        }
      } else {
        this.state = DEFAULT_STATE();
      }
    } catch (e) {
      this.state = DEFAULT_STATE();
    }
    return this.state;
  },

  save() {
    try {
      localStorage.setItem(KEY, JSON.stringify(this.state));
    } catch (e) {
      console.warn("Could not persist demo state", e);
    }
  },

  reset() {
    this.state = DEFAULT_STATE();
    this.save();
  },

  get pools() {
    return this.state.pools;
  },

  activePools(kind) {
    return this.state.pools.filter(
      (p) => p.spent < p.budget && (!kind || p.kind === kind)
    );
  },

  canBoopPet(petId) {
    const rec = this.state.petBoops[petId];
    return !rec || rec.day !== localDayKey();
  },

  /** Free daily boop on a pet; converts to sponsor RM until the pool is capped. */
  addBoop(petId, petName = "this pet") {
    if (!this.canBoopPet(petId)) {
      return { ok: false, reason: "already-booped-today" };
    }
    const today = localDayKey();
    this.state.petBoops[petId] = { day: today, count: 1 };
    this.state.petBoopsTotal[petId] = (this.state.petBoopsTotal[petId] || 0) + 1;
    const user = this.state.user;
    user.totalBoops += 1;
    if (user.lastBoopDay === yesterdayKey()) user.streak += 1;
    else if (user.lastBoopDay !== today) user.streak = 1;
    user.lastBoopDay = today;

    // pick a pool: prefer the "rescue match" for high-priority pets, else the daily pool
    let pool =
      this.state.pools.find((p) => p.id === "pool-rescue" && p.spent < p.budget) ||
      this.state.pools.find((p) => p.kind === "boop" && p.spent < p.budget) ||
      this.state.pools.find((p) => p.spent < p.budget);
    if (!pool) {
      this.save();
      return { ok: true, converted: 0, pool: null, exhausted: true };
    }
    const converted = Math.min(pool.rate, Math.round((pool.budget - pool.spent) * 100) / 100);
    pool.spent = Math.round((pool.spent + converted) * 100) / 100;
    this.state.ledger.unshift({
      id: randomId("b"),
      type: "boop",
      amount: converted,
      ts: Date.now(),
      note: `Boop on ${petName} → ${pool.name}`,
      poolId: pool.id,
    });
    this.save();
    return { ok: true, converted, pool, exhausted: pool.spent >= pool.budget };
  },

  /** Sandbox donation. Real gateway adapters are described in the Method page. */
  donate(amount, target = "PetFinder.my rescue fund", method = "sandbox-card") {
    const value = Number(amount);
    if (!(value > 0)) return null;
    const fee = Math.round((value * 0.029 + 1.0) * 100) / 100;
    const entry = {
      id: randomId("d"),
      type: "donation",
      amount: value,
      fee,
      net: Math.round((value - fee) * 100) / 100,
      target,
      method,
      ts: Date.now(),
    };
    this.state.ledger.unshift(entry);
    this.state.user.totalDonated = Math.round((this.state.user.totalDonated + value) * 100) / 100;
    this.save();
    return entry;
  },

  subscribe(planKey, planName, price) {
    const entry = {
      id: randomId("s"),
      type: "subscription",
      amount: price,
      planKey,
      planName,
      ts: Date.now(),
    };
    this.state.user.plan = { key: planKey, name: planName, price, since: Date.now() };
    this.state.ledger.unshift(entry);
    this.state.invoices.unshift(entry);
    this.save();
    return entry;
  },

  cancelPlan() {
    this.state.user.plan = null;
    this.save();
  },

  addBoopPool({ name, budget, rate }) {
    const pool = {
      id: randomId("pool"),
      name: name || "My Sandbox Boop Pool",
      sponsor: "You (demo sponsor)",
      budget: Number(budget),
      rate: Number(rate),
      spent: 0,
      kind: "boop",
      blurb: `RM${Number(rate).toFixed(2)} per verified boop, hard-capped at RM${Number(budget).toFixed(2)}.`,
    };
    this.state.pools.push(pool);
    this.save();
    return pool;
  },

  voteBattle(battleId, petId, petName = "rescue pet") {
    const today = localDayKey();
    const prev = this.state.battleVotes[battleId];
    if (prev && prev.day === today) {
      return { ok: false, reason: "already-voted-today", prev };
    }
    let pool = this.state.pools.find((p) => p.kind === "battle" && p.spent < p.budget);
    let converted = 0;
    if (pool) {
      converted = Math.min(pool.rate, Math.round((pool.budget - pool.spent) * 100) / 100);
      pool.spent = Math.round((pool.spent + converted) * 100) / 100;
    }
    this.state.battleVotes[battleId] = { choice: petId, petName, day: today, amount: converted };
    if (converted > 0) {
      this.state.ledger.unshift({
        id: randomId("v"),
        type: "battle",
        amount: converted,
        ts: Date.now(),
        note: `Boop Battle vote for ${petName} → ${pool.name}`,
        poolId: pool.id,
      });
    }
    this.save();
    return { ok: true, converted, pool };
  },

  recordAnalysis(petName = "uploaded pet") {
    const today = localDayKey();
    if (!this.state.usage || this.state.usage.day !== today) {
      this.state.usage = { day: today, analyses: 0 };
    }
    this.state.usage.analyses += 1;
    this.state.user.analyses += 1;
    this.save();
  },

  canAnalyze() {
    if (this.state.user.plan?.key === "parent") return true;
    const u = this.state.usage;
    return !u || u.day !== localDayKey() || (u.analyses || 0) < 10;
  },

  sumLedger(type) {
    return this.state.ledger
      .filter((e) => e.type === type)
      .reduce((a, e) => a + (Number(e.amount) || 0), 0);
  },
};
