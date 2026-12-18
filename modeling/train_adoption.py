"""Adoption Forecaster: full LightGBM (tabular + text + photo features) + ablations +
deployable compact MLP exported to ONNX.

Run locally (no photo features):
  python modeling/train_adoption.py --data-dir data/raw/petfinder-ai-fur-good/petfinder-adoption-prediction \
      --out-dir modeling/outputs/adoption
With photo features (CSV: PetID, paw_score, flag_0..flag_11):
  python modeling/train_adoption.py ... --photo-features path/to/photo_features.csv --export
"""
import argparse
import json
import re
from pathlib import Path

import torch
import torch.nn as nn
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import cohen_kappa_score, f1_score, accuracy_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

import lightgbm as lgb

CAT_COLS = ["Type", "Breed1", "Breed2", "Gender", "Color1", "Color2", "Color3",
            "MaturitySize", "FurLength", "Vaccinated", "Dewormed", "Sterilized", "Health", "State"]
NUM_COLS = ["Age", "Quantity", "Fee", "VideoAmt", "PhotoAmt", "rescuer_pet_count", "has_name", "name_len"]
TEXT_HAND_COLS = ["desc_len", "desc_words", "desc_excl", "desc_quest", "desc_digits", "desc_upper",
                  "desc_avg_word_len", "desc_unique_ratio", "desc_newlines"]
PHOTO_COLS = ["paw_score"] + [f"flag_{i}" for i in range(12)]
COMPACT_FEATURES = ["type", "age_months", "fee", "sterilized", "vaccinated", "dewormed", "health",
                    "photo_amt", "paw_score"] + [f"flag_{i}" for i in range(12)]
COMPACT_MAP = {"type": "Type", "age_months": "Age", "fee": "Fee", "sterilized": "Sterilized",
               "vaccinated": "Vaccinated", "dewormed": "Dewormed", "health": "Health",
               "photo_amt": "PhotoAmt", "paw_score": "paw_score"}


def qwk(y, p):
    return float(cohen_kappa_score(y, p, weights="quadratic"))


def load_data(data_dir: Path, photo_csv: Path | None = None):
    df = pd.read_csv(data_dir / "train" / "train.csv")
    df["Description"] = df["Description"].fillna("")
    df["Name"] = df["Name"].fillna("")
    df["has_name"] = (df["Name"].str.len() > 0).astype(int)
    df["name_len"] = df["Name"].str.len()
    df["rescuer_pet_count"] = df.groupby("RescuerID")["PetID"].transform("count")
    desc = df["Description"].astype(str)
    df["desc_len"] = desc.str.len()
    df["desc_words"] = desc.str.split().str.len()
    df["desc_excl"] = desc.str.count("!")
    df["desc_quest"] = desc.str.count(r"\?")
    df["desc_digits"] = desc.str.count(r"\d")
    df["desc_upper"] = desc.str.count(r"[A-Z]")
    df["desc_newlines"] = desc.str.count("\n")
    words = desc.str.lower().str.findall(r"[a-z]+")
    df["desc_avg_word_len"] = words.apply(lambda w: np.mean([len(x) for x in w]) if w else 0)
    df["desc_unique_ratio"] = words.apply(lambda w: len(set(w)) / max(len(w), 1))
    for c in ["VideoAmt", "PhotoAmt", "Fee", "Age", "Quantity"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["PhotoAmt"] = df["PhotoAmt"].fillna(df["PhotoAmt"].median())
    df["VideoAmt"] = df["VideoAmt"].fillna(0)
    df["paw_score"] = np.nan
    for i in range(12):
        df[f"flag_{i}"] = np.nan
    if photo_csv and Path(photo_csv).exists():
        pf = pd.read_csv(photo_csv)
        if "paw_score" not in pf.columns:
            raise ValueError("photo csv needs paw_score and flag_0..flag_11")
        pf["PetID"] = pf["PetID"].astype(str)
        m = df[["PetID"]].merge(pf, on="PetID", how="left")
        df["paw_score"] = m["paw_score"].values
        for i in range(12):
            df[f"flag_{i}"] = m[f"flag_{i}"].values
    return df


def prepare_features(df, use_text_svd=False):
    num = df[NUM_COLS].astype(float).copy()
    cats = df[CAT_COLS].astype("category").copy()
    text_hand = df[TEXT_HAND_COLS].astype(float).copy()
    photo = df[PHOTO_COLS].astype(float).copy()
    return pd.concat([cats.reset_index(drop=True), num.reset_index(drop=True),
                      text_hand.reset_index(drop=True), photo.reset_index(drop=True)], axis=1)


def make_lgb():
    return lgb.LGBMClassifier(
        objective="multiclass", num_class=5, n_estimators=2000, learning_rate=0.03,
        num_leaves=63, min_child_samples=40, subsample=0.8, subsample_freq=1,
        colsample_bytree=0.7, reg_lambda=1.0, random_state=42, n_jobs=-1, verbose=-1,
    )


def fit_fold_lgb(Xtr, ytr, Xva):
    model = make_lgb()
    model.fit(Xtr, ytr, eval_set=[(Xva, ytr.iloc[:0] if False else ytr)], eval_metric="multi_logloss",
              callbacks=[lgb.early_stopping(100, verbose=False), lgb.log_evaluation(0)]) if False else None
    # proper validation set is passed by caller
    return model


def predict_strategies(probs):
    arg = probs.argmax(1)
    expected = probs @ np.arange(5)
    return {"argmax": arg, "expected_round": np.clip(np.rint(expected), 0, 4).astype(int), "expected": expected}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--photo-features", default=None)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--skip-ablations", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    data_dir = Path(args.data_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df = load_data(data_dir, args.photo_features)
    y = df["AdoptionSpeed"].astype(int).values
    skf = StratifiedKFold(n_splits=args.folds, shuffle=True, random_state=args.seed)
    folds = list(skf.split(df, y))
    has_photo = df["paw_score"].notna().mean() > 0.5
    print("rows", len(df), "has_photo", has_photo, "photo coverage", round(df["paw_score"].notna().mean(), 3), flush=True)

    results = {
        "n": int(len(df)),
        "class_distribution": df["AdoptionSpeed"].value_counts().sort_index().to_dict(),
        "photo_feature_coverage": float(df["paw_score"].notna().mean()),
    }

    # ---------- baselines ----------
    maj = pd.Series(y).mode()[0]
    results["baseline"] = {"majority_class": int(maj), "majority_qwk": qwk(y, np.full_like(y, maj))}

    # Logistic regression on one-hot tabular (text-free)
    oof_log = np.zeros(len(df), dtype=int)
    for tr, va in folds:
        dtr, dva = df.iloc[tr], df.iloc[va]
        cat = OneHotEncoder(handle_unknown="ignore", min_frequency=10)
        num = StandardScaler()
        Xtr = sparse.hstack([cat.fit_transform(dtr[CAT_COLS]), num.fit_transform(dtr[NUM_COLS + TEXT_HAND_COLS])]).tocsr()
        Xva = sparse.hstack([cat.transform(dva[CAT_COLS]), num.transform(dva[NUM_COLS + TEXT_HAND_COLS])]).tocsr()
        clf = LogisticRegression(max_iter=300, C=0.5, n_jobs=-1)
        clf.fit(Xtr, y[tr])
        oof_log[va] = clf.predict(Xva)
    results["baseline"]["logistic_tabular_qwk"] = qwk(y, oof_log)
    print("baseline majority", results["baseline"]["majority_qwk"], "logistic", results["baseline"]["logistic_tabular_qwk"], flush=True)

    # ---------- feature sets ----------
    base_feats = CAT_COLS + NUM_COLS + TEXT_HAND_COLS
    full_feats = base_feats + (PHOTO_COLS if has_photo else [])
    print("full feature count (without text svd):", len(full_feats), flush=True)

    def run_cv(use_photo: bool, use_text: bool, tag: str):
        oof = np.zeros((len(df), 5))
        fold_q = []
        oof_strategy = {"argmax": [], "expected_round": [], "expected": []}
        for fi, (tr, va) in enumerate(folds):
            Xtr = df.iloc[tr][CAT_COLS + NUM_COLS + TEXT_HAND_COLS].copy()
            Xva = df.iloc[va][CAT_COLS + NUM_COLS + TEXT_HAND_COLS].copy()
            Xtr = Xtr.rename(columns={c: c for c in Xtr.columns})
            # categories consistent across folds
            for c in CAT_COLS:
                cats = df[c].astype("category").cat.categories
                Xtr[c] = pd.Categorical(Xtr[c], categories=cats)
                Xva[c] = pd.Categorical(Xva[c], categories=cats)
            Xtr = Xtr.reset_index(drop=True); Xva = Xva.reset_index(drop=True)
            if use_photo and has_photo:
                Xtr = pd.concat([Xtr, df.iloc[tr][PHOTO_COLS].reset_index(drop=True)], axis=1)
                Xva = pd.concat([Xva, df.iloc[va][PHOTO_COLS].reset_index(drop=True)], axis=1)
            if use_text:
                vec = TfidfVectorizer(max_features=20000, ngram_range=(1, 2), min_df=3,
                                      sublinear_tf=True, strip_accents="unicode")
                Ttr = vec.fit_transform(df.iloc[tr]["Description"].astype(str))
                Tva = vec.transform(df.iloc[va]["Description"].astype(str))
                svd = TruncatedSVD(n_components=48, random_state=args.seed)
                Str = svd.fit_transform(Ttr); Sva = svd.transform(Tva)
                Xtr = pd.concat([Xtr, pd.DataFrame(Str, columns=[f"txt_{i}" for i in range(Str.shape[1])])], axis=1)
                Xva = pd.concat([Xva, pd.DataFrame(Sva, columns=[f"txt_{i}" for i in range(Sva.shape[1])])], axis=1)
            model = make_lgb()
            model.fit(Xtr, y[tr], eval_set=[(Xva, y[va])], eval_metric="multi_logloss",
                      callbacks=[lgb.early_stopping(100, verbose=False), lgb.log_evaluation(0)])
            probs = model.predict_proba(Xva)
            oof[va] = probs
            fold_q.append(qwk(y[va], probs.argmax(1)))
            print(f"[{tag}] fold {fi+1}/{len(folds)} best_iter={model.best_iteration_} qwk={fold_q[-1]:.4f}", flush=True)
        strats = predict_strategies(oof)
        res = {"fold_qwk_argmax": fold_q, "mean_fold_qwk": float(np.mean(fold_q))}
        for k, v in strats.items():
            if k == "expected":
                for thr_name, thr in [("rounded", None)]:
                    pass
                # threshold search for expected value -> 5 bins via quartiles of expected
                pred = strats["expected"]
                # simple equal-width thresholds on [0,4]
                res["qwk_expected"] = qwk(y, np.clip(np.rint(pred), 0, 4).astype(int))
            else:
                res[f"qwk_{k}"] = qwk(y, v)
        res["accuracy_argmax"] = float(accuracy_score(y, strats["argmax"]))
        res["macro_f1_argmax"] = float(f1_score(y, strats["argmax"], average="macro"))
        return res, oof

    # single combined full model (tabular + handcrafted text + photo; + text SVD)
    configs = [("tabular_only", False, False)]
    if not args.skip_ablations:
        if has_photo:
            configs.append(("tabular_photo", True, False))
        configs.append(("tabular_text", False, True))
    if has_photo:
        configs.append(("full", True, True))
    results["ablations"] = {}
    best_oof = None
    for tag, up, ut in configs:
        res, oof = run_cv(up, ut, tag)
        results["ablations"][tag] = res
        print(tag, json.dumps({k: v for k, v in res.items() if "fold" not in k}), flush=True)
        if tag == ("full" if has_photo else "tabular_text"):
            best_oof = oof
    if best_oof is not None:
        results["full"] = results["ablations"]["full" if has_photo else "tabular_text"]
        results["full"]["feature_set"] = "tabular+text_svd+photo" if has_photo else "tabular+text_svd"
        # Save OOF predictions
        np.save(out_dir / "adoption_oof_probs.npy", best_oof)
        pd.DataFrame({"AdoptionSpeed": y, **{f"p{i}": best_oof[:, i] for i in range(5)}}).to_csv(
            out_dir / "adoption_oof.csv", index=False)
        # feature importance from a full-data fit (for interpretation only)
        if has_photo:
            Xfull = df[CAT_COLS + NUM_COLS + TEXT_HAND_COLS + PHOTO_COLS].copy()
        else:
            Xfull = df[CAT_COLS + NUM_COLS + TEXT_HAND_COLS].copy()
        for c in CAT_COLS:
            Xfull[c] = Xfull[c].astype("category")
        imp_model = make_lgb()
        imp_model.fit(Xfull, y)
        pd.DataFrame({"feature": Xfull.columns, "gain": imp_model.booster_.feature_importance("gain")}).sort_values(
            "gain", ascending=False).to_csv(out_dir / "adoption_feature_importance.csv", index=False)

    # ---------- compact deployable MLP (only if photo features exist) ----------
    if has_photo:
        Xc_raw = pd.concat([df[[COMPACT_MAP[c] for c in COMPACT_FEATURES[:9]]].astype(float),
                            df[[f"flag_{i}" for i in range(12)]].astype(float)], axis=1)
        Xc_raw.columns = COMPACT_FEATURES
        # Fill missing photo flags with column medians (kept for deployment fallback)
        Xc = Xc_raw.fillna(Xc_raw.median()).values.astype(np.float32)
        yc = y.astype(np.int64)
        oof_c = np.zeros((len(df), 5), dtype=np.float32)
        best_epochs = []
        for fi, (tr, va) in enumerate(folds):
            mean = Xc[tr].mean(0); std = Xc[tr].std(0) + 1e-6
            Xtr_t = torch.tensor((Xc[tr] - mean) / std, dtype=torch.float32)
            ytr_t = torch.tensor(yc[tr], dtype=torch.long)
            Xva_t = torch.tensor((Xc[va] - mean) / std, dtype=torch.float32)
            torch.manual_seed(args.seed)
            net = nn.Sequential(nn.Linear(len(COMPACT_FEATURES), 64), nn.ReLU(), nn.Dropout(0.1),
                                nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, 5))
            opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
            lossf = nn.CrossEntropyLoss()
            best_q = -1; best_state = None; best_ep = 0
            for ep in range(150):
                net.train(); opt.zero_grad()
                perm = torch.randperm(len(Xtr_t))
                for i in range(0, len(Xtr_t), 256):
                    idx = perm[i:i + 256]
                    loss = lossf(net(Xtr_t[idx]), ytr_t[idx])
                    loss.backward(); opt.step(); opt.zero_grad()
                net.eval()
                with torch.no_grad():
                    probs = torch.softmax(net(Xva_t), 1).numpy()
                q = qwk(y[va], probs.argmax(1))
                if q > best_q:
                    best_q = q; best_state = {k: v.clone() for k, v in net.state_dict().items()}; best_ep = ep + 1
            net.load_state_dict(best_state)
            net.eval()
            with torch.no_grad():
                oof_c[va] = torch.softmax(net(Xva_t), 1).numpy()
            best_epochs.append(best_ep)
            print(f"[compact] fold {fi+1} best_epoch={best_ep} qwk={best_q:.4f}", flush=True)
        compact_q = qwk(y, oof_c.argmax(1))
        results["compact"] = {
            "qwk": compact_q, "oof_qwk_argmax": compact_q,
            "mean_fold_qwk": float(np.mean([qwk(y[va], oof_c[va].argmax(1)) for _, va in folds])),
            "fold_qwk": [qwk(y[va], oof_c[va].argmax(1)) for _, va in folds],
            "features": COMPACT_FEATURES, "best_epochs": best_epochs,
            "architecture": "MLP 21->64->64->5, ReLU, dropout 0.1, 150 epochs max, early stop on fold QWK",
        }
        (out_dir / "adoption_oof_compact.csv").write_csv if False else None
        pd.DataFrame({"AdoptionSpeed": y, **{f"p{i}": oof_c[:, i] for i in range(5)}}).to_csv(
            out_dir / "adoption_oof_compact.csv", index=False)
        if args.export:
            mean = Xc.mean(0); std = Xc.std(0) + 1e-6
            Xall = torch.tensor((Xc - mean) / std, dtype=torch.float32)
            yall = torch.tensor(yc, dtype=torch.long)
            torch.manual_seed(args.seed)
            net = nn.Sequential(nn.Linear(len(COMPACT_FEATURES), 64), nn.ReLU(), nn.Dropout(0.1),
                                nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, 5))
            opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
            lossf = nn.CrossEntropyLoss()
            epochs = int(np.median(best_epochs)) if best_epochs else 60
            for ep in range(epochs):
                net.train(); opt.zero_grad()
                perm = torch.randperm(len(Xall))
                for i in range(0, len(Xall), 256):
                    idx = perm[i:i + 256]
                    loss = lossf(net(Xall[idx]), yall[idx]); loss.backward(); opt.step(); opt.zero_grad()
            net.eval()

            class Export(nn.Module):
                def __init__(self, net, mean, std):
                    super().__init__()
                    self.net = net
                    self.register_buffer("mean", torch.tensor(mean, dtype=torch.float32))
                    self.register_buffer("std", torch.tensor(std, dtype=torch.float32))

                def forward(self, x):
                    z = (x - self.mean) / self.std
                    return torch.softmax(self.net(z), dim=1)

            exp = Export(net, mean, std).eval()
            dummy = torch.zeros(1, len(COMPACT_FEATURES))
            onnx_path = out_dir / "adoption_compact.onnx"
            torch.onnx.export(exp, dummy, str(onnx_path), input_names=["input"], output_names=["probs"],
                              dynamic_axes={"input": {0: "batch"}, "probs": {0: "batch"}}, opset_version=17)

    # ---------- save metrics ----------
    (out_dir / "adoption_metrics.json").write_text(json.dumps(results, indent=2, default=float))
    print("DONE", json.dumps({k: v for k, v in results.items() if k in ("baseline", "compact", "full")}, indent=2, default=float), flush=True)


if __name__ == "__main__":
    main()
