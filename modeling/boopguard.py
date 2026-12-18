"""BoopGuard: synthetic engagement-abuse data + account-level risk model.

Documented synthetic data (allowed by competition rules). We simulate humans and
coordinated bot accounts with overlapping distributions, aggregate per-account
behavioral features from the raw event log, split by held-out accounts, and train
LightGBM + a deployable MLP (exported to ONNX).
"""
import argparse
import json
from pathlib import Path

import torch
import torch.nn as nn
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

ACCOUNT_FEATURES = [
    "n_events", "active_days", "events_per_active_day", "max_events_1m", "max_events_10m",
    "max_events_1h", "mean_events_1h", "max_pet_share", "distinct_pets", "distinct_pets_per_event",
    "mean_interval_cv", "min_interval_sec", "median_interval_sec", "night_share", "max_hour_share",
    "account_age_days", "is_verified", "prior_donations", "prior_boops", "captcha_fail_rate",
    "device_accounts", "ip_accounts", "action_boop_share", "action_vote_share", "action_share_share",
]


def generate(seed=42, n_days=21, n_users=6000, n_pets=500):
    """Create a documented synthetic event log with overlapping human/bot patterns."""
    rng = np.random.default_rng(seed)
    events = []
    is_bot = rng.random(n_users) < 0.05
    bot_ids = np.where(is_bot)[0]
    human_ids = np.where(is_bot == 0)[0]
    account_age = rng.integers(0, 2000, n_users)
    new_bot = is_bot & (rng.random(n_users) < 0.15)
    account_age[new_bot] = rng.integers(0, 30, new_bot.sum())
    verified = (rng.random(n_users) < 0.85).astype(int)
    captcha_base = np.where(
        is_bot,
        0.01 + 0.04 * rng.beta(2, 6, n_users),
        0.01 + 0.03 * rng.beta(1, 8, n_users),
    )
    prior_donations = rng.poisson(0.35, n_users).astype(int)
    prior_boops = rng.poisson(25, n_users).astype(int)
    devices = np.arange(1, n_users + 1)
    ips = np.arange(1, n_users + 1) + 100000
    share_dev_bot = rng.random(len(bot_ids)) < 0.4
    devices[bot_ids[share_dev_bot]] = 1_000_000 + rng.integers(0, 300, share_dev_bot.sum())
    share_dev_human = rng.random(len(human_ids)) < 0.12
    devices[human_ids[share_dev_human]] = 2_000_000 + rng.integers(0, 1200, share_dev_human.sum())
    share_ip_bot = rng.random(len(bot_ids)) < 0.5
    ips[bot_ids[share_ip_bot]] = 3_000_000 + rng.integers(0, 400, share_ip_bot.sum())
    share_ip_human = rng.random(len(human_ids)) < 0.20
    ips[human_ids[share_ip_human]] = 4_000_000 + rng.integers(0, 1600, share_ip_human.sum())
    device_accounts = pd.Series(devices).map(pd.Series(devices).value_counts()).values
    ip_accounts = pd.Series(ips).map(pd.Series(ips).value_counts()).values
    users = pd.DataFrame({
        "user_id": np.arange(n_users),
        "is_bot": is_bot.astype(int),
        "account_age_days": account_age,
        "is_verified": verified,
        "prior_donations": prior_donations,
        "prior_boops": prior_boops,
        "device_id": devices,
        "ip_id": ips,
        "device_accounts": device_accounts,
        "ip_accounts": ip_accounts,
        "captcha_fail_base": captcha_base,
    })

    # human activity: per-user daily rates (lognormal), including a few power users
    rates = np.clip(rng.lognormal(mean=-0.3, sigma=1.0, size=len(human_ids)), 0.05, 60.0)
    counts = np.clip(rng.poisson(rates * n_days), 0, 2000)
    hu = np.repeat(human_ids, counts)
    events.append(pd.DataFrame({
        "user_id": hu, "t": rng.uniform(0, n_days * 86400, size=len(hu)),
        "pet_id": rng.integers(0, n_pets, size=len(hu)),
        "action": rng.choice([0, 1, 2], size=len(hu), p=[0.80, 0.15, 0.05]), "bot_event": 0,
    }))

    # 30% of humans also have engaged "binge sessions"
    session_users = rng.choice(human_ids, size=int(0.30 * len(human_ids)), replace=False)
    su, st, sp, sa = [], [], [], []
    for uid in session_users:
        for _ in range(rng.integers(1, 3)):
            center = rng.uniform(0, n_days * 86400)
            duration = rng.uniform(600, 5400)
            n_ev = rng.poisson(rng.uniform(5, 25))
            su.extend([uid] * n_ev)
            st.extend(np.clip(center + rng.uniform(0, duration, n_ev), 0, n_days * 86400 - 1))
            sp.extend(rng.integers(0, n_pets, n_ev))
            sa.extend(rng.choice([0, 1, 2], size=n_ev, p=[0.80, 0.15, 0.05]))
    events.append(pd.DataFrame({"user_id": su, "t": st, "pet_id": sp, "action": sa, "bot_event": 0}))

    # legitimate popularity surges
    n_surges = 50
    surge_pets = rng.choice(np.arange(n_pets), size=n_surges, replace=False)
    surge_centers = rng.uniform(0, n_days * 86400, size=n_surges)
    for spet, sc in zip(surge_pets, surge_centers):
        n_ev = rng.poisson(180)
        events.append(pd.DataFrame({
            "user_id": rng.choice(human_ids, size=n_ev),
            "t": np.clip(sc + rng.normal(0, 3600, n_ev), 0, n_days * 86400 - 1),
            "pet_id": spet,
            "action": rng.choice([0, 1, 2], size=n_ev, p=[0.78, 0.16, 0.06]), "bot_event": 0,
        }))

    # 40% of bot accounts behave like ordinary humans (quiet bots)
    quiet_bots = rng.choice(bot_ids, size=int(0.40 * len(bot_ids)), replace=False)
    qb_set = set(quiet_bots.tolist())
    q_rates = np.clip(rng.lognormal(mean=-0.2, sigma=0.9, size=len(quiet_bots)), 0.05, 40.0)
    q_counts = np.clip(rng.poisson(q_rates * n_days), 0, 1200)
    qu = np.repeat(quiet_bots, q_counts)
    events.append(pd.DataFrame({
        "user_id": qu, "t": rng.uniform(0, n_days * 86400, size=len(qu)),
        "pet_id": rng.integers(0, n_pets, size=len(qu)),
        "action": rng.choice([0, 1, 2], size=len(qu), p=[0.80, 0.15, 0.05]), "bot_event": 1,
    }))

    # attacking bots: 1-3 windows of 30-240 min, 1-2 target pets
    for uid in bot_ids:
        if uid in qb_set:
            continue
        for _ in range(rng.integers(1, 4)):
            begin = np.clip(rng.uniform(0, n_days * 86400 - 7200), 0, n_days * 86400 - 1)
            duration = rng.uniform(1800, 14400)
            n_ev = rng.poisson(rng.uniform(3, 20))
            if n_ev <= 0:
                continue
            bt = begin + np.sort(rng.uniform(0, duration, n_ev))
            target_pets = rng.choice(np.arange(n_pets), size=2, replace=False)
            events.append(pd.DataFrame({
                "user_id": uid, "t": bt, "pet_id": target_pets[rng.integers(0, 2, size=n_ev)],
                "action": rng.choice([0, 1, 2], size=n_ev, p=[0.85, 0.12, 0.03]), "bot_event": 1,
            }))

    ev = pd.concat(events, ignore_index=True)
    ev["day"] = (ev["t"] // 86400).astype(int)
    ev["hour_of_day"] = ((ev["t"] % 86400) // 3600).astype(int)
    ev["day_of_week"] = (ev["day"] % 7).astype(int)
    ev = ev.merge(users, on="user_id", how="left")
    ev["captcha_fail_rate"] = np.clip(rng.normal(ev["captcha_fail_base"], 0.04, len(ev)), 0, 1)
    return ev, users


def account_features(ev, users):
    """Aggregate raw events into one row per account (deployable feature contract)."""
    ev = ev.sort_values(["user_id", "t"]).reset_index(drop=True)
    g = ev.groupby("user_id")
    out = pd.DataFrame(index=g.size().index)
    out["n_events"] = g.size()
    out["active_days"] = g["day"].nunique()
    out["events_per_active_day"] = out["n_events"] / out["active_days"].clip(lower=1)

    # windows per user using searchsorted
    w1 = pd.Series(0.0, index=out.index)
    w10 = pd.Series(0.0, index=out.index)
    w60 = pd.Series(0.0, index=out.index)
    mean60 = pd.Series(0.0, index=out.index)
    for uid, idx in g.groups.items():
        ts = ev.loc[idx, "t"].values
        for win, agg in [(60, w1), (600, w10), (3600, w60)]:
            pos = np.arange(len(ts))
            left = np.searchsorted(ts, ts - win, side="left")
            cnt = pos - left + 1
            agg.loc[uid] = float(cnt.max())
        left = np.searchsorted(ts, ts - 3600, side="left")
        mean60.loc[uid] = float((np.arange(len(ts)) - left + 1).mean())
    out["max_events_1m"] = w1
    out["max_events_10m"] = w10
    out["max_events_1h"] = w60
    out["mean_events_1h"] = mean60

    pet_counts = ev.groupby(["user_id", "pet_id"]).size().rename("n").reset_index()
    pet_totals = pet_counts.groupby("user_id")["n"].transform("sum")
    pet_share = pet_counts["n"] / pet_totals
    out["max_pet_share"] = pet_share.groupby(pet_counts["user_id"]).max()
    out["distinct_pets"] = g["pet_id"].nunique()
    out["distinct_pets_per_event"] = out["distinct_pets"] / out["n_events"].clip(lower=1)

    # interval statistics per account
    cv_vals, min_vals, med_vals = {}, {}, {}
    for uid, idx in g.groups.items():
        ts = ev.loc[idx, "t"].values
        diffs = np.diff(ts)
        if len(diffs) == 0:
            cv_vals[uid], min_vals[uid], med_vals[uid] = 1.0, 86400.0, 86400.0
        else:
            cv = diffs.std() / (diffs.mean() + 1e-6) if len(diffs) > 1 else 1.0
            cv_vals[uid] = float(cv)
            min_vals[uid] = float(diffs.min())
            med_vals[uid] = float(np.median(diffs))
    out["mean_interval_cv"] = pd.Series(cv_vals)
    out["min_interval_sec"] = pd.Series(min_vals)
    out["median_interval_sec"] = pd.Series(med_vals)

    hour_counts = ev.groupby(["user_id", "hour_of_day"]).size().rename("n").reset_index()
    total = out["n_events"]
    out["max_hour_share"] = (hour_counts["n"] / hour_counts["user_id"].map(total)).groupby(
        hour_counts["user_id"]).max()
    night = ev[ev["hour_of_day"].isin([0, 1, 2, 3, 4, 5])].groupby("user_id").size()
    out["night_share"] = (night.reindex(out.index).fillna(0) / total)

    static = users.set_index("user_id")[
        ["account_age_days", "is_verified", "prior_donations", "prior_boops",
         "device_accounts", "ip_accounts"]
    ]
    out = out.join(static)
    out["captcha_fail_rate"] = ev.groupby("user_id")["captcha_fail_rate"].mean()
    out["action_boop_share"] = ev.assign(x=ev["action"].eq(0)).groupby("user_id")["x"].mean()
    out["action_vote_share"] = ev.assign(x=ev["action"].eq(1)).groupby("user_id")["x"].mean()
    out["action_share_share"] = ev.assign(x=ev["action"].eq(2)).groupby("user_id")["x"].mean()
    out["is_bot"] = users.set_index("user_id")["is_bot"].reindex(out.index).values
    out = out[out["n_events"] >= 3].reset_index()
    return out


def train_and_export(ev, users, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    acc = account_features(ev, users)
    X = acc[ACCOUNT_FEATURES].values.astype(np.float32)
    y = acc["is_bot"].values.astype(int)
    idx = np.arange(len(acc))
    tr_idx, te_idx = train_test_split(idx, test_size=0.2, random_state=42, stratify=y)
    Xtr, Xte, ytr, yte = X[tr_idx], X[te_idx], y[tr_idx], y[te_idx]

    import lightgbm as lgb

    model = lgb.LGBMClassifier(
        n_estimators=600, learning_rate=0.05, num_leaves=31, subsample=0.8,
        colsample_bytree=0.8, random_state=42, n_jobs=-1, verbose=-1,
    )
    model.fit(Xtr, ytr)
    p = model.predict_proba(Xte)[:, 1]
    auc = roc_auc_score(yte, p)
    ap = average_precision_score(yte, p)
    from sklearn.metrics import precision_recall_curve

    prec, rec, thr = precision_recall_curve(yte, p)
    best = np.argmax(2 * prec * rec / np.maximum(prec + rec, 1e-9))
    best_thr = float(thr[min(best, len(thr) - 1)])
    pred = (p >= best_thr).astype(int)
    top5 = int(np.ceil(0.05 * len(p)))
    metrics = {
        "n_accounts": int(len(acc)), "n_train": int(len(tr_idx)), "n_test": int(len(te_idx)),
        "bot_rate": float(y.mean()),
        "roc_auc": float(auc), "pr_auc": float(ap),
        "best_f1": float(f1_score(yte, pred)),
        "precision_at_best": float(precision_score(yte, pred)),
        "recall_at_best": float(recall_score(yte, pred)),
        "threshold": best_thr,
        "precision_at_top5pct": float(precision_score(yte, (p >= np.sort(p)[-top5]).astype(int))),
        "recall_at_top5pct": float(recall_score(yte, (p >= np.sort(p)[-top5]).astype(int))),
    }
    (out_dir / "boopguard_metrics.json").write_text(json.dumps(metrics, indent=2))
    model.booster_.save_model(str(out_dir / "boopguard_lgbm.txt"))
    pd.DataFrame({"feature": ACCOUNT_FEATURES, "gain": model.booster_.feature_importance("gain")}).sort_values(
        "gain", ascending=False).to_csv(out_dir / "boopguard_importance.csv", index=False)

    # Deployable MLP
    mean, std = Xtr.mean(0), Xtr.std(0) + 1e-6
    Xtr_s, Xte_s = (Xtr - mean) / std, (Xte - mean) / std
    torch.manual_seed(42)
    net = nn.Sequential(nn.Linear(len(ACCOUNT_FEATURES), 64), nn.ReLU(), nn.Dropout(0.1),
                        nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, 1))
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
    lossf = nn.BCEWithLogitsLoss()
    Xtr_t = torch.tensor(Xtr_s, dtype=torch.float32)
    ytr_t = torch.tensor(ytr, dtype=torch.float32)
    for ep in range(80):
        net.train()
        opt.zero_grad()
        loss = lossf(net(Xtr_t).squeeze(1), ytr_t)
        loss.backward()
        opt.step()
    net.eval()
    with torch.no_grad():
        pm = torch.sigmoid(net(torch.tensor(Xte_s, dtype=torch.float32)).squeeze(1)).numpy()
    metrics["mlp_roc_auc"] = float(roc_auc_score(yte, pm))
    metrics["mlp_pr_auc"] = float(average_precision_score(yte, pm))
    (out_dir / "boopguard_metrics.json").write_text(json.dumps(metrics, indent=2))
    (out_dir / "boopguard_norm.json").write_text(json.dumps({
        "mean": mean.tolist(), "std": std.tolist(), "features": ACCOUNT_FEATURES,
    }, indent=2))
    onnx_path = out_dir / "boopguard_mlp.onnx"
    torch.onnx.export(
        net, torch.zeros(1, len(ACCOUNT_FEATURES)), str(onnx_path),
        input_names=["features"], output_names=["logit"],
        dynamic_axes={"features": {0: "batch"}, "logit": {0: "batch"}}, opset_version=17,
    )
    print(json.dumps(metrics, indent=2))
    print("saved:", out_dir)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="modeling/outputs/boopguard")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    ev, users = generate(seed=args.seed)
    train_and_export(ev, users, args.out_dir)


if __name__ == "__main__":
    main()
