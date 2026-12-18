"""Baselines for PawPularity: mean predictor, handcrafted image features + ridge/HGB,
and a composition-flag 'oracle' regression (upper bound on what the 12 flags explain).

Outputs: <out-dir>/baselines.json and oof CSVs.
"""
import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from scipy.ndimage import laplace, sobel
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FLAG_COLS = [
    "Subject Focus", "Eyes", "Face", "Near", "Action", "Accessory",
    "Group", "Collage", "Human", "Occlusion", "Info", "Blur",
]


def image_features(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    arr = np.asarray(im.resize((224, 224)), dtype=np.float32) / 255.0
    R, G, B = arr[..., 0], arr[..., 1], arr[..., 2]
    gray = 0.299 * R + 0.587 * G + 0.114 * B
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    small = np.asarray(im.convert("L").resize((224, 224)), dtype=np.float32) / 255.0
    lap = laplace(small)
    gx = sobel(small, axis=1)
    gy = sobel(small, axis=0)
    mag = np.hypot(gx, gy)
    rg = R - G
    yb = 0.5 * (R + G) - B
    colorfulness = np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2)
    hist = np.histogram(gray, bins=16, range=(0, 1), density=True)[0]
    hist = hist / (hist.sum() + 1e-9)
    entropy = float(-(hist * np.log(hist + 1e-9)).sum())
    feats = [
        w, h, w / max(h, 1), w * h / 1e6,
        R.mean(), G.mean(), B.mean(), R.std(), G.std(), B.std(),
        gray.mean(), gray.std(), np.percentile(gray, 10), np.percentile(gray, 50), np.percentile(gray, 90),
        sat.mean(), sat.std(), colorfulness,
        float(lap.var()), float(mag.mean()), float(np.percentile(mag, 90)), float(mag.std()),
        entropy,
        float(gray[:112].mean() - gray[112:].mean()), float(gray[:, :112].mean() - gray[:, 112:].mean()),
    ]
    for ch in range(3):
        hh = np.histogram(arr[..., ch], bins=8, range=(0, 1))[0] / (224 * 224)
        feats.extend(hh.tolist())
    return np.asarray(feats, dtype=np.float32)


def metrics(y, pred):
    return {
        "rmse": float(np.sqrt(mean_squared_error(y, pred))),
        "mae": float(mean_absolute_error(y, pred)),
        "r2": float(r2_score(y, pred)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    data_dir = Path(args.data_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(data_dir / "train.csv")
    cache = out_dir / "image_features.csv"
    if cache.exists() and len(pd.read_csv(cache)) == len(df):
        feat_df = pd.read_csv(cache)
        X = feat_df.values.astype(np.float32)
    else:
        X = np.stack([image_features(data_dir / "train" / f"{i}.jpg") for i in df["Id"]])
        pd.DataFrame(X).to_csv(cache, index=False)
    y = df["Pawpularity"].values.astype(np.float32)
    df["bin"] = pd.qcut(df["Pawpularity"].rank(method="first"), 10, labels=False)
    skf = StratifiedKFold(n_splits=args.folds, shuffle=True, random_state=args.seed)
    splits = list(skf.split(df, df["bin"]))

    results = {}
    # 1) mean predictor
    oof_mean = np.zeros(len(df))
    for tr, va in splits:
        oof_mean[va] = y[tr].mean()
    results["mean_predictor"] = metrics(y, oof_mean)

    # 2) ridge on handcrafted features
    oof_ridge = np.zeros(len(df))
    for tr, va in splits:
        model = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 4, 25)))
        model.fit(X[tr], y[tr])
        oof_ridge[va] = model.predict(X[va])
    results["ridge_handcrafted"] = metrics(y, oof_ridge)

    # 3) HistGradientBoosting on handcrafted features
    oof_hgb = np.zeros(len(df))
    for tr, va in splits:
        model = HistGradientBoostingRegressor(max_iter=400, learning_rate=0.05, max_leaf_nodes=31,
                                              l2_regularization=1.0, early_stopping=True, random_state=args.seed)
        model.fit(X[tr], y[tr])
        oof_hgb[va] = model.predict(X[va])
    results["hgb_handcrafted"] = metrics(y, oof_hgb)

    # 4) flag-oracle ridge (uses ground-truth composition flags)
    flags = df[FLAG_COLS].values.astype(np.float32)
    oof_oracle = np.zeros(len(df))
    for tr, va in splits:
        model = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 4, 25)))
        model.fit(flags[tr], y[tr])
        oof_oracle[va] = model.predict(flags[va])
    results["ridge_flags_oracle"] = metrics(y, oof_oracle)

    # 5) baseline: score mean conditioned on species? not available; skip

    results["target_mean"] = float(y.mean())
    results["target_std"] = float(y.std())
    results["n"] = int(len(df))
    (out_dir / "baselines.json").write_text(json.dumps(results, indent=2))
    pd.DataFrame({"Id": df["Id"], "Pawpularity": y, "oof_mean": oof_mean,
                  "oof_ridge": oof_ridge, "oof_hgb": oof_hgb, "oof_flags_oracle": oof_oracle}).to_csv(
        out_dir / "baseline_oof.csv", index=False)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
