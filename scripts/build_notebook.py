"""Build the public Kaggle notebook (pawpledge-kaggle.ipynb) from markdown/code cells."""
import json
from pathlib import Path

import nbformat as nbf

OUT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\kaggle\notebook\pawpledge-kaggle.ipynb")

cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip("\n")))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip("\n")))


# --------------------------------------------------------------------------------------------
md(r"""
# PawPledge — the models behind an AI-powered pet fundraising system

**PetFinder.my – AI Fur Good hackathon** · Public, reproducible Notebook · runs end-to-end on a Kaggle GPU.

PawPledge turns everyday pet-lover moments into steady funding for shelters and rescuers. This Notebook is the
data-science backbone of the live demo and contains everything needed to reproduce the three models behind it:

| Model | What it does in the product | Data | Validation |
|---|---|---|---|
| **PawPularity Vision** | 0–100 photo-appeal score + 12 composition flags + coaching tips + shareable PawCard | 9,912 labelled PetFinder photos | 5-fold CV RMSE, flag AP/AUC, error analysis |
| **Adoption Forecaster** | Adoption-pace forecast + ML Spotlight Picker for rescue pets | 14,993 starter profiles + photo features | 5-fold QWK, baselines, ablations |
| **BoopGuard** | Abuse-risk score that protects capped sponsor Boop Pools | Documented **synthetic** event logs | Held-out-account ROC-AUC / PR-AUC |

Everything runs **on-device** in the live web app through ONNX Runtime Web: uploaded photos never leave the browser
and server inference cost is zero. The Notebook exports the exact ONNX files used by the app, checks parity with
PyTorch and estimates unit economics per 1,000 active users.

**Outputs** (saved to `/kaggle/working/pawpledge`): `metrics.json`, ONNX models, OOF predictions, figures.
""")

# --------------------------------------------------------------------------------------------
# --------------------------------------------------------------------------------------------
code(r"""
# Bootstrap: make sure the notebook is self-contained on a fresh Kaggle image.
import importlib, subprocess, sys
for mod, pkg in [("onnxruntime", "onnxruntime"), ("onnx", "onnx"), ("onnxscript", "onnxscript"),
                 ("lightgbm", "lightgbm"), ("sklearn", "scikit-learn")]:
    try:
        importlib.import_module(mod)
    except Exception:
        print("installing", pkg, flush=True)
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", pkg])
for mod in ["torch", "torchvision", "pandas", "numpy", "matplotlib", "scipy"]:
    try:
        importlib.import_module(mod)
    except Exception as e:
        print("MISSING REQUIRED PACKAGE:", mod, e, flush=True)
print("bootstrap done", flush=True)
""")

code(r"""
import os, sys, json, time, random, glob, warnings, subprocess, contextlib
warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from PIL import Image
from torchvision import transforms, models
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import (mean_squared_error, mean_absolute_error, r2_score,
    average_precision_score, roc_auc_score, cohen_kappa_score, f1_score, accuracy_score,
    confusion_matrix, classification_report, precision_score, recall_score)
from sklearn.linear_model import RidgeCV, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import HistGradientBoostingRegressor
from scipy import sparse

try:
    import onnxscript  # noqa: F401
except Exception:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "onnxscript"])

import onnx
import onnxruntime as ort
import lightgbm as lgb

SEED = 42
OUT = Path("/kaggle/working/pawpledge")
OUT.mkdir(parents=True, exist_ok=True)


def seed_everything(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = True


seed_everything(SEED)
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
USE_AMP = DEVICE.type == "cuda"
print("torch:", torch.__version__, "| device:", DEVICE, "|",
      torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu")
print("lightgbm:", lgb.__version__, "| onnxruntime:", ort.__version__)


def find_dirs():
    # Prefer the official competition starter data so runs are deterministic (same 9,912 photos every time).
    paw = None
    pref = Path("/kaggle/input/competitions/petfinder-ai-fur-good/petfinder-pawpularity-score")
    if (pref / "train.csv").is_file() and (pref / "train").is_dir():
        paw = pref
    if paw is None:
        for p in glob.glob("/kaggle/input/**/train.csv", recursive=True):
            d = Path(p).parent
            try:
                cols = pd.read_csv(p, nrows=1).columns
            except Exception:
                continue
            if "Pawpularity" in cols and (d / "train").is_dir():
                paw = d
                break
    adopt = None
    apref = Path("/kaggle/input/competitions/petfinder-ai-fur-good/petfinder-adoption-prediction")
    if (apref / "train" / "train.csv").is_file():
        adopt = apref
    if adopt is None:
        for p in glob.glob("/kaggle/input/**/train/train.csv", recursive=True):
            try:
                cols = pd.read_csv(p, nrows=1).columns
            except Exception:
                continue
            if "PetID" in cols and "AdoptionSpeed" in cols:
                adopt = Path(p).parent.parent
                break
    return paw, adopt


PAW_DIR, ADOPT_DIR = find_dirs()
print("PAW_DIR:", PAW_DIR)
print("ADOPT_DIR:", ADOPT_DIR)
assert PAW_DIR is not None, "Attach the petfinder-ai-fur-good competition data (contains the Pawpularity starter set)"
assert ADOPT_DIR is not None, "Attach the petfinder-ai-fur-good competition data"
""")

# --------------------------------------------------------------------------------------------
md(r"""
## 1 · Data overview

**Starter data used (both are PetFinder.my Kaggle starter datasets explicitly allowed by the competition):**

1. **Pawpularity starter set** — 9,912 pet photos, each with a page-view-derived Pawpularity score and 12 binary
   photo-composition flags (Subject Focus, Eyes, Face, Near, Action, Accessory, Group, Collage, Human,
   Occlusion, Info, Blur). This is the official copy shipped with the competition input.
2. **PetFinder.my Adoption Prediction** — 14,993 pet profiles (tabular attributes, free-text descriptions,
   photos, and the 5-level AdoptionSpeed label: 0 = same day, 1 = 1–7 days, 2 = 8–30 days, 3 = 31–90 days,
   4 = 100+ days / not adopted).
3. **Synthetic engagement logs** for BoopGuard (generated in §4 with a fixed seed — the competition allows
   documented synthetic transaction logs for testing flows).

No live PetFinder.my pages are scraped or queried.
""")

code(r"""
PAW_FLAGS = ["Subject Focus", "Eyes", "Face", "Near", "Action", "Accessory", "Group", "Collage",
             "Human", "Occlusion", "Info", "Blur"]
paw_df = pd.read_csv(PAW_DIR / "train.csv")
n_imgs = len(list((PAW_DIR / "train").glob("*.jpg")))
print("PawPularity rows:", len(paw_df), "| images:", n_imgs)
print("Score summary:", paw_df["Pawpularity"].describe().round(2).to_dict())
print("Flag means:", paw_df[PAW_FLAGS].mean().round(3).to_dict())
corr = paw_df[PAW_FLAGS].corrwith(paw_df["Pawpularity"]).sort_values()
print("Flag correlations with score:", corr.round(3).to_dict())

fig, ax = plt.subplots(1, 2, figsize=(12, 4))
ax[0].hist(paw_df["Pawpularity"], bins=50, color="#ff6b4a")
ax[0].set_title("PawPularity score distribution")
ax[0].set_xlabel("score")
ax[1].barh(corr.index, corr.values, color="#156b4a")
ax[1].axvline(0, color="black", lw=0.8)
ax[1].set_title("Correlation of composition flags with score")
plt.tight_layout()
plt.savefig(OUT / "fig_paw_eda.png", dpi=130, bbox_inches="tight")
plt.show()

fig, axes = plt.subplots(2, 4, figsize=(12, 6))
for ax, (_, row) in zip(axes.flat, paw_df.sample(8, random_state=SEED).iterrows()):
    ax.imshow(Image.open(PAW_DIR / "train" / f"{row['Id']}.jpg").convert("RGB"))
    ax.axis("off")
    ax.set_title(f"PawPularity {row['Pawpularity']}", fontsize=9)
plt.tight_layout()
plt.savefig(OUT / "fig_paw_samples.png", dpi=130, bbox_inches="tight")
plt.show()
""")

# --------------------------------------------------------------------------------------------
md(r"""
## 2 · PawPularity Vision — photo appeal + 12 composition flags

**Why it exists in the product.** A lonely "Donate Now" button is not a moment. A fun, personal score *is*: it
gives pet lovers a reason to share and boop, gives owners and rescuers concrete coaching tips, and gives the
Spotlight Picker a signal for which rescue pets deserve attention.

**Design.** One EfficientNet-B0 with a 13-output head trained multi-task on all 9,912 labelled photos:

- output 0 → PawScore (normalised score, trained with MSE; reported in 0–100 units),
- outputs 1–12 → sigmoid probabilities for each composition flag (BCE loss, weight 0.1).

At inference time the raw photo is the only input — flags are *predicted*, not required. That is what makes the
model usable on a fresh upload in the browser. The 12 flags exist in the starter CSV as binary annotations; we
use them as auxiliary supervision and as the basis for coaching tips (see `app/js/insights.js`).

**Splits.** 5-fold stratified CV on score deciles. Baselines: mean predictor, ridge on handcrafted image
statistics (colour, sharpness, brightness, edges), and a composition-flag "oracle" (uses ground-truth flags at
test time — an upper bound on what composition alone explains).
""")

code(r"""
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def autocast_ctx():
    if USE_AMP:
        try:
            return torch.amp.autocast("cuda")
        except Exception:
            return torch.cuda.amp.autocast()
    return contextlib.nullcontext()


class PawDataset(Dataset):
    def __init__(self, df, img_dir, img_size=224, train=True):
        self.df = df.reset_index(drop=True)
        self.img_dir = Path(img_dir)
        self.img_size = img_size
        if train:
            self.tf = transforms.Compose([
                transforms.RandomResizedCrop(img_size, scale=(0.7, 1.0), ratio=(0.85, 1.15)),
                transforms.RandomHorizontalFlip(),
                transforms.ColorJitter(0.08, 0.08, 0.08, 0.02),
                transforms.ToTensor(),
                transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
            ])
        else:
            self.tf = transforms.Compose([
                transforms.Resize((img_size, img_size)),
                transforms.ToTensor(),
                transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
            ])

    def __len__(self):
        return len(self.df)

    def __getitem__(self, idx):
        row = self.df.iloc[idx]
        im = Image.open(self.img_dir / f"{row['Id']}.jpg")
        im.draft("RGB", (self.img_size * 2, self.img_size * 2))
        img = im.convert("RGB")
        y_score = torch.tensor(float(row["Pawpularity"]) / 100.0, dtype=torch.float32)
        y_flags = torch.tensor([float(row[c]) for c in PAW_FLAGS], dtype=torch.float32)
        return self.tf(img), y_score, y_flags


def build_paw_model():
    m = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.IMAGENET1K_V1)
    m.classifier[-1] = nn.Linear(m.classifier[-1].in_features, 13)
    return m


def eval_paw(model, loader, need_flags=True):
    model.eval()
    ys, ps, yfs, pfs = [], [], [], []
    with torch.no_grad():
        for x, y, yf in loader:
            x = x.to(DEVICE, non_blocking=True)
            with autocast_ctx():
                out = model(x)
            ps.append((out[:, 0].float() * 100).cpu().numpy())
            ys.append(y.numpy() * 100)
            yfs.append(yf.numpy())
            pfs.append(torch.sigmoid(out[:, 1:13]).float().cpu().numpy())
    ys = np.concatenate(ys); ps = np.concatenate(ps)
    yfs = np.concatenate(yfs); pfs = np.concatenate(pfs)
    m = {"n": int(len(ys)),
         "rmse": float(np.sqrt(mean_squared_error(ys, ps))),
         "mae": float(mean_absolute_error(ys, ps)),
         "r2": float(r2_score(ys, ps))}
    if need_flags:
        m["flag_ap"] = {c: float(average_precision_score(yfs[:, i], pfs[:, i]))
                        for i, c in enumerate(PAW_FLAGS)}
        m["flag_mean_ap"] = float(np.mean(list(m["flag_ap"].values())))
    return m, ys, ps, yfs, pfs
""")

code(r"""
paw_df["bin"] = pd.qcut(paw_df["Pawpularity"].rank(method="first"), 10, labels=False)
paw_splits = list(StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED).split(paw_df, paw_df["bin"]))
y_paw = paw_df["Pawpularity"].values.astype(np.float32)
paw_baselines = {}
print("baselines: mean predictor, flag oracle, handcrafted image stats ...", flush=True)

# 1) mean predictor
oof = np.zeros(len(paw_df))
for tr, va in paw_splits:
    oof[va] = y_paw[tr].mean()
paw_baselines["mean"] = {"rmse": float(np.sqrt(mean_squared_error(y_paw, oof))),
                         "mae": float(mean_absolute_error(y_paw, oof))}

# 2) composition-flag oracle (ground-truth flags at test time)
flags_true = paw_df[PAW_FLAGS].values.astype(np.float32)
oof = np.zeros(len(paw_df))
for tr, va in paw_splits:
    mdl = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 4, 25))).fit(flags_true[tr], y_paw[tr])
    oof[va] = mdl.predict(flags_true[va])
paw_baselines["ridge_flags_oracle"] = {"rmse": float(np.sqrt(mean_squared_error(y_paw, oof))),
                                       "mae": float(mean_absolute_error(y_paw, oof))}

# 3) handcrafted image statistics (colour, sharpness, brightness, edge energy).
    #    CPU-bound reading of 9,912 images is slow on a notebook VM, so this baseline uses a random 3,000-image
#    subset (same folds logic) — clearly labelled as a subset baseline.
from concurrent.futures import ThreadPoolExecutor

def quick_feats(path):
    im = Image.open(path)
    im.draft("RGB", (128, 128))
    im = im.convert("RGB").resize((64, 64))
    a = np.asarray(im, dtype=np.float32) / 255.0
    gray = a.mean(2)
    sat = a.max(2) - a.min(2)
    gx = np.abs(np.diff(gray, axis=1)).mean()
    gy = np.abs(np.diff(gray, axis=0)).mean()
    return [a[..., 0].mean(), a[..., 0].std(), a[..., 1].mean(), a[..., 1].std(),
            a[..., 2].mean(), a[..., 2].std(), gray.mean(), gray.std(), sat.mean(), sat.std(),
            gx, gy, float(np.percentile(gray, 10)), float(np.percentile(gray, 90))]

t0 = time.time()
rng = np.random.default_rng(SEED)
sample_idx = np.sort(rng.choice(len(paw_df), size=min(3000, len(paw_df)), replace=False))
paths = [PAW_DIR / "train" / f"{i}.jpg" for i in paw_df["Id"].values[sample_idx]]
with ThreadPoolExecutor(max_workers=8) as ex:
    feats = list(ex.map(quick_feats, paths))
Xq = np.stack(feats).astype(np.float32)
yq = y_paw[sample_idx]
print("handcrafted features:", Xq.shape, "in", round(time.time() - t0, 1), "s", flush=True)
q_bins = pd.qcut(yq, 10, labels=False, duplicates="drop")
q_splits = list(StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED).split(Xq, q_bins))

oof = np.zeros(len(Xq))
for tr, va in q_splits:
    mdl = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 4, 25))).fit(Xq[tr], yq[tr])
    oof[va] = mdl.predict(Xq[va])
paw_baselines["ridge_handcrafted"] = {"rmse": float(np.sqrt(mean_squared_error(yq, oof))),
                                      "mae": float(mean_absolute_error(yq, oof)), "subset_n": int(len(Xq))}

oof = np.zeros(len(Xq))
for tr, va in q_splits:
    mdl = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
                                        l2_regularization=1.0, early_stopping=True,
                                        random_state=SEED).fit(Xq[tr], yq[tr])
    oof[va] = mdl.predict(Xq[va])
paw_baselines["hgb_handcrafted"] = {"rmse": float(np.sqrt(mean_squared_error(yq, oof))),
                                    "mae": float(mean_absolute_error(yq, oof)), "subset_n": int(len(Xq))}
print(json.dumps({k: round(v["rmse"], 3) for k, v in paw_baselines.items()}, indent=2))
""")

code(r"""
PAW_EPOCHS = 15
PAW_BATCH = 64
PAW_IMG = 224
PAW_LR = 3e-4
PAW_HEAD_LR = 3e-3

paw_fold_metrics = []
paw_oof_rows = []
paw_models = {}
paw_best = {"rmse": 1e9, "fold": None}

def make_scaler():
    try:
        return torch.amp.GradScaler("cuda", enabled=USE_AMP)
    except Exception:
        return torch.cuda.amp.GradScaler(enabled=USE_AMP)

for fold, (tr, va) in enumerate(paw_splits):
    t0 = time.time()
    tr_df = paw_df.iloc[tr].reset_index(drop=True)
    va_df = paw_df.iloc[va].reset_index(drop=True)
    train_loader = DataLoader(PawDataset(tr_df, PAW_DIR / "train", PAW_IMG, True),
                              batch_size=PAW_BATCH, shuffle=True, num_workers=4, pin_memory=True)
    val_loader = DataLoader(PawDataset(va_df, PAW_DIR / "train", PAW_IMG, False),
                            batch_size=128, shuffle=False, num_workers=4, pin_memory=True)

    model = build_paw_model().to(DEVICE)
    head = [p for n, p in model.named_parameters() if "classifier" in n]
    body = [p for n, p in model.named_parameters() if "classifier" not in n]
    opt = torch.optim.AdamW([{"params": body, "lr": PAW_LR}, {"params": head, "lr": PAW_HEAD_LR}],
                            weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=PAW_EPOCHS)
    scaler = make_scaler()
    bce = nn.BCEWithLogitsLoss()

    best_state, best_rmse, best_epoch = None, 1e9, 0
    for ep in range(1, PAW_EPOCHS + 1):
        model.train()
        total, n = 0.0, 0
        for x, y, yf in train_loader:
            x = x.to(DEVICE, non_blocking=True)
            y = y.to(DEVICE, non_blocking=True)
            yf = yf.to(DEVICE, non_blocking=True)
            opt.zero_grad(set_to_none=True)
            with autocast_ctx():
                out = model(x)
                loss = nn.functional.mse_loss(out[:, 0], y) + 0.1 * bce(out[:, 1:13], yf)
            scaler.scale(loss).backward()
            scaler.step(opt)
            scaler.update()
            total += loss.item() * x.size(0)
            n += x.size(0)
        sched.step()
        m, *_ = eval_paw(model, val_loader)
        print(f"fold {fold+1} epoch {ep}/{PAW_EPOCHS} loss={total/n:.4f} val_rmse={m['rmse']:.3f} "
              f"val_r2={m['r2']:.3f} flag_mAP={m['flag_mean_ap']:.3f}", flush=True)
        if m["rmse"] < best_rmse:
            best_rmse, best_epoch = m["rmse"], ep
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    model.load_state_dict(best_state)
    model.to(DEVICE)
    m, ys, ps, yfs, pfs = eval_paw(model, val_loader)
    elapsed = time.time() - t0
    print(f"fold {fold+1} BEST rmse={m['rmse']:.3f} (epoch {best_epoch}, {elapsed/60:.1f} min)", flush=True)
    paw_fold_metrics.append({"fold": fold, "best_epoch": best_epoch, "elapsed_min": elapsed / 60, **m})
    paw_models[fold] = best_state
    torch.save(best_state, OUT / f"paw_best_fold{fold}.pt")
    oof = va_df[["Id", "Pawpularity"]].copy()
    oof["pred"] = ps
    for c in PAW_FLAGS:
        oof[c] = va_df[c].values
    for i, c in enumerate(PAW_FLAGS):
        oof[f"prob_{c}"] = pfs[:, i]
    paw_oof_rows.append(oof)
    if m["rmse"] < paw_best["rmse"]:
        paw_best = {"rmse": m["rmse"], "fold": fold}
    del model, opt, scaler, train_loader, val_loader
    torch.cuda.empty_cache()

paw_oof = pd.concat(paw_oof_rows, ignore_index=True)
paw_oof.to_csv(OUT / "pawpularity_oof.csv", index=False)
paw_oof_metrics = {
    "n": int(len(paw_oof)),
    "rmse": float(np.sqrt(mean_squared_error(paw_oof["Pawpularity"], paw_oof["pred"]))),
    "mae": float(mean_absolute_error(paw_oof["Pawpularity"], paw_oof["pred"])),
    "r2": float(r2_score(paw_oof["Pawpularity"], paw_oof["pred"])),
    "flag_ap": {c: float(average_precision_score(paw_oof[c], paw_oof[f"prob_{c}"])) for c in PAW_FLAGS},
}
paw_oof_metrics["flag_mean_ap"] = float(np.mean(list(paw_oof_metrics["flag_ap"].values())))
print(json.dumps({k: v for k, v in paw_oof_metrics.items() if k != "flag_ap"}, indent=2))
print("Flag AP:", {k: round(v, 3) for k, v in paw_oof_metrics["flag_ap"].items()})
(OUT / "paw_oof_metrics.json").write_text(json.dumps(
    {"paw_oof_metrics": paw_oof_metrics, "paw_fold_metrics": paw_fold_metrics,
     "paw_best": paw_best, "paw_baselines": paw_baselines}, indent=2, default=float))
""")

code(r"""
# ---- Error analysis -------------------------------------------------------------
paw_oof["residual"] = paw_oof["pred"] - paw_oof["Pawpularity"]
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
ax[0].scatter(paw_oof["Pawpularity"], paw_oof["pred"], s=4, alpha=0.25, color="#156b4a")
ax[0].plot([0, 100], [0, 100], color="#ff6b4a", lw=1.2)
ax[0].set_xlabel("True PawPularity"); ax[0].set_ylabel("Predicted (OOF)")
ax[0].set_title("PawPularity Vision — out-of-fold predictions")
ax[1].hist(paw_oof["residual"], bins=60, color="#ff6b4a")
ax[1].set_xlabel("Error (predicted − true), points"); ax[1].set_title("Residual distribution")
plt.tight_layout()
plt.savefig(OUT / "fig_paw_oof_errors.png", dpi=130, bbox_inches="tight")
plt.show()

paw_oof["decile"] = pd.qcut(paw_oof["Pawpularity"].rank(method="first"), 10, labels=False)
rows = []
for d, g in paw_oof.groupby("decile"):
    rows.append({"true_score_decile": int(d) + 1, "n": len(g),
                 "mean_true": round(float(g["Pawpularity"].mean()), 1),
                 "mean_pred": round(float(g["pred"].mean()), 1),
                 "rmse": round(float(np.sqrt(mean_squared_error(g["Pawpularity"], g["pred"]))), 2),
                 "bias": round(float((g["pred"] - g["Pawpularity"]).mean()), 2)})
paw_error_table = pd.DataFrame(rows)
print(paw_error_table.to_string(index=False))
paw_oof["abs_err"] = paw_oof["residual"].abs()
worst = paw_oof.sort_values("abs_err", ascending=False).head(10)[["Id", "Pawpularity", "pred", "abs_err"]].round(2)
print("\nWorst out-of-fold predictions:\n", worst.to_string(index=False))
paw_oof.drop(columns=["abs_err"]).to_csv(OUT / "pawpularity_oof.csv", index=False)
""")

code(r"""
# ---- ONNX export + parity + optional int8 quantization ----------------------------
class ExportPaw(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, x):
        out = self.model(x)
        return out[:, 0:1] * 100.0, torch.sigmoid(out[:, 1:13])


def merge_onnx(path):
    m = onnx.load(str(path), load_external_data=True)
    onnx.save_model(m, str(path))
    ext = Path(str(path) + ".data")
    if ext.exists():
        ext.unlink()


def export_paw_onnx(state_dict, path):
    model = build_paw_model()
    model.load_state_dict(state_dict)
    model.eval()
    wrapper = ExportPaw(model).eval()
    dummy = torch.randn(1, 3, PAW_IMG, PAW_IMG)
    torch.onnx.export(wrapper, dummy, str(path), input_names=["input"], output_names=["score", "flags"],
                      dynamic_axes={"input": {0: "batch"}, "score": {0: "batch"}, "flags": {0: "batch"}},
                      opset_version=17)
    merge_onnx(path)
    return path


paw_onnx_path = OUT / f"pawpularity_best_fold{paw_best['fold']}.onnx"
export_paw_onnx(paw_models[paw_best["fold"]], paw_onnx_path)
print("exported:", paw_onnx_path.name, round(paw_onnx_path.stat().st_size / 1e6, 2), "MB")

sess = ort.InferenceSession(str(paw_onnx_path), providers=["CPUExecutionProvider"])
check_model = build_paw_model()
check_model.load_state_dict(paw_models[paw_best["fold"]])
check_model.eval()
x = torch.randn(2, 3, PAW_IMG, PAW_IMG)
paw_parity = {"score_max_abs_diff": None, "flags_max_abs_diff": None}
try:
    with torch.no_grad():
        pt_out = check_model(x)  # CPU parity check (avoids mixed fp16/fp32 device issues)
    pt_score = (pt_out[:, 0:1].float() * 100).numpy()
    pt_flags = torch.sigmoid(pt_out[:, 1:13]).float().numpy()
    ox_score, ox_flags = sess.run(None, {"input": x.numpy()})
    paw_parity = {"score_max_abs_diff": float(np.abs(pt_score - ox_score).max()),
                  "flags_max_abs_diff": float(np.abs(pt_flags - ox_flags).max())}
    print("ONNX parity:", paw_parity)
except Exception as e:
    print("ONNX parity check failed:", repr(e))

# int8 dynamic quantization (size vs accuracy tradeoff for the browser)
paw_quant_path = OUT / f"pawpularity_best_fold{paw_best['fold']}_int8.onnx"
paw_quant_eval = None
try:
    from onnxruntime.quantization import quantize_dynamic, QuantType
    quantize_dynamic(model_input=str(paw_onnx_path), model_output=str(paw_quant_path), weight_type=QuantType.QUInt8)
    paw_quant_eval = {"quantised_size_mb": float(paw_quant_path.stat().st_size / 1e6),
                      "note": "dynamic int8 export; evaluated locally for the deployment decision"}
    print("int8 quantization:", paw_quant_eval)
except Exception as e:
    print("quantization skipped:", repr(e))
""")

# --------------------------------------------------------------------------------------------
md(r"""
## 3 · Adoption Forecaster — adoption pace + Spotlight Picker input

**Why it exists in the product.** PawPledge needs to put community attention where it helps most. We train a
5-class ordinal model on the full PetFinder adoption starter dataset; it powers (a) the "adoption outlook" card
in the app and (b) the ML **Spotlight Picker** (`priority = 0.5 × appeal + 0.5 × slow-adoption risk + 0.15 × uncertainty`).

**Photo features.** For every adoption profile we take its first photo, run the 5-fold PawPularity ensemble,
and store the mean PawScore and 12 predicted flag probabilities. These are added to tabular and text features
for the full model — and are the *only* photo-related inputs used by the compact app model, so the model can be
served on-device from an uploaded image.

**Validation.** 5-fold stratified CV, quadratic weighted kappa (the standard PetFinder.my adoption metric).
Baselines: majority class and logistic regression on one-hot tabular + text-handcrafted features.
Ablations: tabular only → + photo features → + description text (TF-IDF + SVD, fit inside each fold) → full model.
""")

code(r"""
# First-photo features for every adoption profile, using the 5-fold PawPularity ensemble.
adopt_df = pd.read_csv(ADOPT_DIR / "train" / "train.csv")
print("Adoption rows:", len(adopt_df))
print("AdoptionSpeed distribution:", adopt_df["AdoptionSpeed"].value_counts().sort_index().to_dict())

img_dir = ADOPT_DIR / "train_images"
first_img = {}
for f in sorted(img_dir.iterdir()):
    pid = f.name.split("-")[0]
    if pid not in first_img:
        first_img[pid] = f
print("First-image coverage:", sum(str(pid) in first_img for pid in adopt_df["PetID"]), "/", len(adopt_df))


class PetImageDS(Dataset):
    def __init__(self, df, img_size=224):
        self.ids = [str(x) for x in df["PetID"].tolist()]
        self.tf = transforms.Compose([transforms.Resize((img_size, img_size)),
                                      transforms.ToTensor(),
                                      transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD)])
        self.pos = [(i, pid) for i, pid in enumerate(self.ids) if pid in first_img]

    def __len__(self):
        return len(self.pos)

    def __getitem__(self, j):
        i, pid = self.pos[j]
        try:
            im = Image.open(first_img[pid])
            im.draft("RGB", (448, 448))
            img = im.convert("RGB")
            x = self.tf(img)
        except Exception:
            x = torch.zeros(3, 224, 224)
        return x, i


paw_ensemble = []
for fold in range(5):
    m = build_paw_model().to(DEVICE)
    m.load_state_dict(paw_models[fold])
    m.eval()
    paw_ensemble.append(m)

ds = PetImageDS(adopt_df, 224)
loader = DataLoader(ds, batch_size=128, shuffle=False, num_workers=4, pin_memory=True)
scores = np.full(len(adopt_df), np.nan)
flags = np.full((len(adopt_df), 12), np.nan)
t0 = time.time()
with torch.no_grad():
    for xb, idx in loader:
        xb = xb.to(DEVICE, non_blocking=True)
        with autocast_ctx():
            outs = [m(xb) for m in paw_ensemble]
        s = torch.stack([o[:, 0] for o in outs]).mean(0).float().cpu().numpy() * 100
        f = torch.stack([torch.sigmoid(o[:, 1:13]) for o in outs]).mean(0).float().cpu().numpy()
        idx = np.asarray(idx)
        scores[idx] = s
        flags[idx] = f
photo_features = pd.DataFrame({"PetID": adopt_df["PetID"].astype(str), "paw_score": scores})
for i in range(12):
    photo_features[f"flag_{i}"] = flags[:, i]
photo_features.to_csv(OUT / "adoption_photo_features.csv", index=False)
tmp = adopt_df[["AdoptionSpeed"]].copy()
tmp["paw_score"] = scores
print("Photo features:", photo_features.shape, "| coverage:", round(photo_features["paw_score"].notna().mean(), 3),
      "| time:", round(time.time() - t0, 1), "s")
print("Correlation AdoptionSpeed vs PawScore:", round(float(tmp["AdoptionSpeed"].corr(tmp["paw_score"])), 3))
print("Mean PawScore by AdoptionSpeed:", tmp.groupby("AdoptionSpeed")["paw_score"].mean().round(1).to_dict())
del paw_ensemble, loader, ds
torch.cuda.empty_cache()
""")

code(r"""
AD_CAT = ["Type", "Breed1", "Breed2", "Gender", "Color1", "Color2", "Color3", "MaturitySize",
          "FurLength", "Vaccinated", "Dewormed", "Sterilized", "Health", "State"]
AD_NUM = ["Age", "Quantity", "Fee", "VideoAmt", "PhotoAmt", "rescuer_pet_count", "has_name", "name_len"]
AD_TEXT = ["desc_len", "desc_words", "desc_excl", "desc_quest", "desc_digits", "desc_upper",
           "desc_avg_word_len", "desc_unique_ratio", "desc_newlines"]
AD_PHOTO = ["paw_score"] + [f"flag_{i}" for i in range(12)]


def qwk(y_true, y_pred):
    return float(cohen_kappa_score(y_true, y_pred, weights="quadratic"))


ad = adopt_df.copy()
ad["Description"] = ad["Description"].fillna("")
ad["Name"] = ad["Name"].fillna("")
ad["has_name"] = (ad["Name"].str.len() > 0).astype(int)
ad["name_len"] = ad["Name"].str.len()
ad["rescuer_pet_count"] = ad.groupby("RescuerID")["PetID"].transform("count")
desc = ad["Description"].astype(str)
ad["desc_len"] = desc.str.len()
ad["desc_words"] = desc.str.split().str.len()
ad["desc_excl"] = desc.str.count("!")
ad["desc_quest"] = desc.str.count(r"\?")
ad["desc_digits"] = desc.str.count(r"\d")
ad["desc_upper"] = desc.str.count(r"[A-Z]")
ad["desc_newlines"] = desc.str.count("\n")
words = desc.str.lower().str.findall(r"[a-z]+")
ad["desc_avg_word_len"] = words.apply(lambda w: float(np.mean([len(x) for x in w])) if w else 0.0)
ad["desc_unique_ratio"] = words.apply(lambda w: len(set(w)) / max(len(w), 1))
for c in ["VideoAmt", "PhotoAmt", "Fee", "Age", "Quantity"]:
    ad[c] = pd.to_numeric(ad[c], errors="coerce")
ad["PhotoAmt"] = ad["PhotoAmt"].fillna(ad["PhotoAmt"].median())
ad["VideoAmt"] = ad["VideoAmt"].fillna(0)
ad["PetID"] = ad["PetID"].astype(str)
ad = ad.merge(photo_features, on="PetID", how="left")
y_ad = ad["AdoptionSpeed"].astype(int).values
ad_splits = list(StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED).split(ad, y_ad))

ad_baselines = {}
maj = int(pd.Series(y_ad).mode()[0])
ad_baselines["majority"] = {"class": maj, "qwk": qwk(y_ad, np.full_like(y_ad, maj))}
oof_log = np.zeros(len(ad), dtype=int)
for tr, va in ad_splits:
    dtr, dva = ad.iloc[tr], ad.iloc[va]
    cat = OneHotEncoder(handle_unknown="ignore")
    num = StandardScaler()
    Xtr = sparse.hstack([cat.fit_transform(dtr[AD_CAT]),
                         num.fit_transform(dtr[AD_NUM + AD_TEXT])]).tocsr()
    Xva = sparse.hstack([cat.transform(dva[AD_CAT]),
                         num.transform(dva[AD_NUM + AD_TEXT])]).tocsr()
    clf = LogisticRegression(max_iter=300, C=0.5).fit(Xtr, y_ad[tr])
    oof_log[va] = clf.predict(Xva)
ad_baselines["logistic_tabular"] = {"qwk": qwk(y_ad, oof_log)}
print("Baselines:", json.dumps(ad_baselines, indent=2))
""")

code(r"""
def make_lgb():
    return lgb.LGBMClassifier(objective="multiclass", num_class=5, n_estimators=2000,
                              learning_rate=0.03, num_leaves=63, min_child_samples=40,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.7,
                              reg_lambda=1.0, random_state=SEED, n_jobs=-1, verbose=-1)


def run_adoption_cv(use_photo, use_text, tag):
    oof = np.zeros((len(ad), 5))
    fold_q = []
    for fold, (tr, va) in enumerate(ad_splits):
        Xtr = ad.iloc[tr][AD_CAT + AD_NUM + AD_TEXT].copy().reset_index(drop=True)
        Xva = ad.iloc[va][AD_CAT + AD_NUM + AD_TEXT].copy().reset_index(drop=True)
        for c in AD_CAT:
            cats = ad[c].astype("category").cat.categories
            Xtr[c] = pd.Categorical(Xtr[c], categories=cats)
            Xva[c] = pd.Categorical(Xva[c], categories=cats)
        if use_photo:
            Xtr = pd.concat([Xtr, ad.iloc[tr][AD_PHOTO].reset_index(drop=True)], axis=1)
            Xva = pd.concat([Xva, ad.iloc[va][AD_PHOTO].reset_index(drop=True)], axis=1)
        if use_text:
            vec = TfidfVectorizer(max_features=20000, ngram_range=(1, 2), min_df=3,
                                  sublinear_tf=True, strip_accents="unicode")
            Ttr = vec.fit_transform(ad.iloc[tr]["Description"].astype(str))
            Tva = vec.transform(ad.iloc[va]["Description"].astype(str))
            svd = TruncatedSVD(n_components=48, random_state=SEED)
            Str = svd.fit_transform(Ttr)
            Sva = svd.transform(Tva)
            Xtr = pd.concat([Xtr, pd.DataFrame(Str, columns=[f"txt_{i}" for i in range(Str.shape[1])])], axis=1)
            Xva = pd.concat([Xva, pd.DataFrame(Sva, columns=[f"txt_{i}" for i in range(Sva.shape[1])])], axis=1)
        model = make_lgb()
        model.fit(Xtr, y_ad[tr], eval_set=[(Xva, y_ad[va])], eval_metric="multi_logloss",
                  callbacks=[lgb.early_stopping(100, verbose=False), lgb.log_evaluation(0)])
        probs = model.predict_proba(Xva)
        oof[va] = probs
        fold_q.append(qwk(y_ad[va], probs.argmax(1)))
        print(f"[{tag}] fold {fold+1} qwk={fold_q[-1]:.4f} best_iter={model.best_iteration_}", flush=True)
    expected = oof @ np.arange(5)
    res = {"fold_qwk": [round(x, 4) for x in fold_q],
           "mean_fold_qwk": float(np.mean(fold_q)),
           "qwk": qwk(y_ad, oof.argmax(1)),
           "qwk_expected_round": qwk(y_ad, np.clip(np.rint(expected), 0, 4).astype(int)),
           "accuracy": float(accuracy_score(y_ad, oof.argmax(1))),
           "macro_f1": float(f1_score(y_ad, oof.argmax(1), average="macro"))}
    return res, oof


ad_ablations = {}
ad_full_oof = None
configs = [("tabular_only", False, False), ("tabular_photo", True, False),
           ("tabular_text", False, True), ("full", True, True)]
for tag, up, ut in configs:
    res, oof = run_adoption_cv(up, ut, tag)
    ad_ablations[tag] = res
    print(tag, {k: round(v, 4) if isinstance(v, float) else v for k, v in res.items() if k != "fold_qwk"},
          flush=True)
    if tag == "full":
        ad_full_oof = oof
np.save(OUT / "adoption_oof_probs.npy", ad_full_oof)
pd.DataFrame({"AdoptionSpeed": y_ad, **{f"p{i}": ad_full_oof[:, i] for i in range(5)}}).to_csv(
    OUT / "adoption_oof.csv", index=False)
print("Ablation QWK:", {k: round(v["qwk"], 4) for k, v in ad_ablations.items()})
""")

code(r"""
# ---- Adoption error analysis + feature importance --------------------------------
pred = ad_full_oof.argmax(1)
print("Classification report (OOF full model):")
print(classification_report(y_ad, pred, digits=3))
cm = confusion_matrix(y_ad, pred)
print("Confusion matrix:\n", cm)
fig, ax = plt.subplots(figsize=(5, 4))
im = ax.imshow(cm, cmap="Greens")
ax.set_xticks(range(5)); ax.set_yticks(range(5))
ax.set_xlabel("Predicted AdoptionSpeed"); ax.set_ylabel("True AdoptionSpeed")
ax.set_title("Adoption Forecaster — OOF confusion matrix")
for i in range(5):
    for j in range(5):
        ax.text(j, i, cm[i, j], ha="center", va="center",
                color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=9)
plt.colorbar(im, ax=ax)
plt.tight_layout()
plt.savefig(OUT / "fig_adoption_confusion.png", dpi=130, bbox_inches="tight")
plt.show()

Ximp = ad[AD_CAT + AD_NUM + AD_TEXT + AD_PHOTO].copy()
for c in AD_CAT:
    Ximp[c] = Ximp[c].astype("category")
imp_model = make_lgb()
imp_model.fit(Ximp, y_ad)
imp = pd.DataFrame({"feature": Ximp.columns, "gain": imp_model.booster_.feature_importance("gain")}).sort_values(
    "gain", ascending=False)
imp.to_csv(OUT / "adoption_feature_importance.csv", index=False)
print("Top 15 features by gain:\n", imp.head(15).to_string(index=False))
""")

code(r"""
# ---- Compact deployable Adoption Forecaster (21 features -> ONNX) ----------------
COMPACT_FEATURES = ["type", "age_months", "fee", "sterilized", "vaccinated", "dewormed", "health",
                    "photo_amt", "paw_score"] + [f"flag_{i}" for i in range(12)]
cols = [ad["Type"], ad["Age"], ad["Fee"], ad["Sterilized"], ad["Vaccinated"], ad["Dewormed"],
        ad["Health"], ad["PhotoAmt"], ad["paw_score"]] + [ad[f"flag_{i}"] for i in range(12)]
Xc = np.column_stack([pd.to_numeric(c, errors="coerce").astype(float).values for c in cols]).astype(np.float32)
Xc = np.where(np.isnan(Xc), np.nanmedian(Xc, axis=0), Xc)
yc = y_ad.astype(np.int64)
print("Compact features:", COMPACT_FEATURES)
print("Compact matrix:", Xc.shape)


def compact_net(in_dim):
    return nn.Sequential(nn.Linear(in_dim, 64), nn.ReLU(), nn.Dropout(0.1),
                         nn.Linear(64, 64), nn.ReLU(), nn.Linear(64, 5))


oof_c = np.zeros((len(ad), 5), dtype=np.float32)
compact_fold_q = []
best_epochs = []
for fold, (tr, va) in enumerate(ad_splits):
    mean, std = Xc[tr].mean(0), Xc[tr].std(0) + 1e-6
    Xtr_t = torch.tensor((Xc[tr] - mean) / std, dtype=torch.float32, device=DEVICE)
    ytr_t = torch.tensor(yc[tr], dtype=torch.long, device=DEVICE)
    Xva_t = torch.tensor((Xc[va] - mean) / std, dtype=torch.float32, device=DEVICE)
    torch.manual_seed(SEED)
    net = compact_net(Xc.shape[1]).to(DEVICE)
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
    lossf = nn.CrossEntropyLoss()
    best_q, best_state, best_ep = -1, None, 0
    for ep in range(120):
        net.train()
        perm = torch.randperm(len(Xtr_t), device=DEVICE)
        for i in range(0, len(Xtr_t), 256):
            idx = perm[i:i + 256]
            opt.zero_grad()
            loss = lossf(net(Xtr_t[idx]), ytr_t[idx])
            loss.backward()
            opt.step()
        net.eval()
        with torch.no_grad():
            pr = torch.softmax(net(Xva_t), 1).cpu().numpy()
        q = qwk(yc[va], pr.argmax(1))
        if q > best_q:
            best_q, best_ep = q, ep + 1
            best_state = {k: v.detach().cpu().clone() for k, v in net.state_dict().items()}
            best_probs = pr
    net.load_state_dict(best_state)
    oof_c[va] = best_probs
    compact_fold_q.append(best_q)
    best_epochs.append(best_ep)
    print(f"compact fold {fold+1}: qwk={best_q:.4f} (best epoch {best_ep})", flush=True)

compact_metrics = {"qwk": qwk(yc, oof_c.argmax(1)), "fold_qwk": [round(x, 4) for x in compact_fold_q],
                   "mean_fold_qwk": float(np.mean(compact_fold_q)),
                   "qwk_expected_round": qwk(yc, np.clip(np.rint(oof_c @ np.arange(5)), 0, 4).astype(int)),
                   "features": COMPACT_FEATURES, "best_epochs": best_epochs}
print("Compact metrics:", json.dumps({k: v for k, v in compact_metrics.items() if k != "features"}, indent=2))

# final deployable MLP trained on all rows (epochs = median of fold best epochs)
mean_all, std_all = Xc.mean(0), Xc.std(0) + 1e-6
Xall = torch.tensor((Xc - mean_all) / std_all, dtype=torch.float32, device=DEVICE)
yall = torch.tensor(yc, dtype=torch.long, device=DEVICE)
torch.manual_seed(SEED)
net = compact_net(Xc.shape[1]).to(DEVICE)
opt = torch.optim.AdamW(net.parameters(), lr=1e-3, weight_decay=1e-4)
lossf = nn.CrossEntropyLoss()
for ep in range(int(np.median(best_epochs))):
    net.train()
    perm = torch.randperm(len(Xall), device=DEVICE)
    for i in range(0, len(Xall), 256):
        idx = perm[i:i + 256]
        opt.zero_grad()
        loss = lossf(net(Xall[idx]), yall[idx])
        loss.backward()
        opt.step()
net.eval()


class ExportAdoption(nn.Module):
    def __init__(self, net, mean, std):
        super().__init__()
        self.net = net
        self.register_buffer("mean", torch.tensor(mean, dtype=torch.float32))
        self.register_buffer("std", torch.tensor(std, dtype=torch.float32))

    def forward(self, x):
        z = (x - self.mean) / self.std
        return torch.softmax(self.net(z), dim=1)


exp = ExportAdoption(net.cpu(), mean_all, std_all).eval()
dummy = torch.zeros(1, len(COMPACT_FEATURES))
adopt_onnx_path = OUT / "adoption_compact.onnx"
torch.onnx.export(exp, dummy, str(adopt_onnx_path), input_names=["input"], output_names=["probs"],
                  dynamic_axes={"input": {0: "batch"}, "probs": {0: "batch"}}, opset_version=17)
merge_onnx(adopt_onnx_path)
adopt_sess = ort.InferenceSession(str(adopt_onnx_path), providers=["CPUExecutionProvider"])
xt = torch.tensor(Xc[:8], dtype=torch.float32)
with torch.no_grad():
    pt = exp(xt).numpy()
ox = adopt_sess.run(None, {"input": xt.numpy()})[0]
adopt_parity = {"max_abs_diff": float(np.abs(pt - ox).max())}
print("Adoption ONNX parity:", adopt_parity, "| size MB:", round(adopt_onnx_path.stat().st_size / 1e6, 2))
pd.DataFrame({"AdoptionSpeed": yc, **{f"p{i}": oof_c[:, i] for i in range(5)}}).to_csv(
    OUT / "adoption_oof_compact.csv", index=False)
""")

# --------------------------------------------------------------------------------------------
md(r"""
## 4 · BoopGuard — abuse-risk scoring for capped sponsor pools

**Why it exists in the product.** Sponsors only keep funding Boop Pools if the conversions are real. BoopGuard
is an account-level risk model that combines velocity, device/IP sharing, account age, captcha behaviour and pet
concentration. The app applies simple automatic guards *and* runs the exported MLP in the browser to show the
learned risk score (Studio → BoopGuard console).

**Data.** The competition explicitly allows documented synthetic transaction logs for testing flows. We generate
21 days of events (boops, votes, shares) for 6,000 accounts and 500 pets, with humans and coordinated bot
accounts deliberately overlapping: 40% of bots behave like ordinary fans; 30% of humans have "binge" sessions;
legitimate popularity surges create false-positive pressure. Accounts are the evaluation unit, split 80/20 by
held-out accounts (no account appears in both sides).

**Read the numbers honestly.** The synthetic generator is a test harness, not real fraud data. A production
deployment would retrain on production event logs and monitor drift.
""")

code(r"""
def boop_generate(seed=42, n_days=21, n_users=6000, n_pets=500):
    rng = np.random.default_rng(seed)
    events = []
    is_bot = rng.random(n_users) < 0.05
    bot_ids = np.where(is_bot)[0]
    human_ids = np.where(is_bot == 0)[0]
    account_age = rng.integers(0, 2000, n_users)
    new_bot = is_bot & (rng.random(n_users) < 0.15)
    account_age[new_bot] = rng.integers(0, 30, new_bot.sum())
    verified = (rng.random(n_users) < 0.85).astype(int)
    captcha_base = np.where(is_bot, 0.01 + 0.04 * rng.beta(2, 6, n_users),
                            0.01 + 0.03 * rng.beta(1, 8, n_users))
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
    users = pd.DataFrame({"user_id": np.arange(n_users), "is_bot": is_bot.astype(int),
                          "account_age_days": account_age, "is_verified": verified,
                          "prior_donations": prior_donations, "prior_boops": prior_boops,
                          "device_id": devices, "ip_id": ips, "device_accounts": device_accounts,
                          "ip_accounts": ip_accounts, "captcha_fail_base": captcha_base})
    rates = np.clip(rng.lognormal(mean=-0.3, sigma=1.0, size=len(human_ids)), 0.05, 60.0)
    counts = np.clip(rng.poisson(rates * n_days), 0, 2000)
    hu = np.repeat(human_ids, counts)
    events.append(pd.DataFrame({"user_id": hu, "t": rng.uniform(0, n_days * 86400, size=len(hu)),
                                "pet_id": rng.integers(0, n_pets, size=len(hu)),
                                "action": rng.choice([0, 1, 2], size=len(hu), p=[0.80, 0.15, 0.05]),
                                "bot_event": 0}))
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
    n_surges = 50
    surge_pets = rng.choice(np.arange(n_pets), size=n_surges, replace=False)
    surge_centers = rng.uniform(0, n_days * 86400, size=n_surges)
    for spet, sc in zip(surge_pets, surge_centers):
        n_ev = rng.poisson(180)
        events.append(pd.DataFrame({"user_id": rng.choice(human_ids, size=n_ev),
                                    "t": np.clip(sc + rng.normal(0, 3600, n_ev), 0, n_days * 86400 - 1),
                                    "pet_id": spet,
                                    "action": rng.choice([0, 1, 2], size=n_ev, p=[0.78, 0.16, 0.06]),
                                    "bot_event": 0}))
    quiet_bots = rng.choice(bot_ids, size=int(0.40 * len(bot_ids)), replace=False)
    qb_set = set(quiet_bots.tolist())
    q_rates = np.clip(rng.lognormal(mean=-0.2, sigma=0.9, size=len(quiet_bots)), 0.05, 40.0)
    q_counts = np.clip(rng.poisson(q_rates * n_days), 0, 1200)
    qu = np.repeat(quiet_bots, q_counts)
    events.append(pd.DataFrame({"user_id": qu, "t": rng.uniform(0, n_days * 86400, size=len(qu)),
                                "pet_id": rng.integers(0, n_pets, size=len(qu)),
                                "action": rng.choice([0, 1, 2], size=len(qu), p=[0.80, 0.15, 0.05]),
                                "bot_event": 1}))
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
            events.append(pd.DataFrame({"user_id": uid, "t": bt,
                                        "pet_id": target_pets[rng.integers(0, 2, size=n_ev)],
                                        "action": rng.choice([0, 1, 2], size=n_ev, p=[0.85, 0.12, 0.03]),
                                        "bot_event": 1}))
    ev = pd.concat(events, ignore_index=True)
    ev["day"] = (ev["t"] // 86400).astype(int)
    ev["hour_of_day"] = ((ev["t"] % 86400) // 3600).astype(int)
    ev = ev.merge(users, on="user_id", how="left")
    ev["captcha_fail_rate"] = np.clip(rng.normal(ev["captcha_fail_base"], 0.04, len(ev)), 0, 1)
    return ev, users


ACCOUNT_FEATURES = ["n_events", "active_days", "events_per_active_day", "max_events_1m", "max_events_10m",
                    "max_events_1h", "mean_events_1h", "max_pet_share", "distinct_pets", "distinct_pets_per_event",
                    "mean_interval_cv", "min_interval_sec", "median_interval_sec", "night_share", "max_hour_share",
                    "account_age_days", "is_verified", "prior_donations", "prior_boops", "captcha_fail_rate",
                    "device_accounts", "ip_accounts", "action_boop_share", "action_vote_share",
                    "action_share_share"]


def boop_account_features(ev, users):
    ev = ev.sort_values(["user_id", "t"]).reset_index(drop=True)
    g = ev.groupby("user_id")
    out = pd.DataFrame(index=g.size().index)
    out["n_events"] = g.size()
    out["active_days"] = g["day"].nunique()
    out["events_per_active_day"] = out["n_events"] / out["active_days"].clip(lower=1)
    w1 = pd.Series(0.0, index=out.index); w10 = pd.Series(0.0, index=out.index)
    w60 = pd.Series(0.0, index=out.index); mean60 = pd.Series(0.0, index=out.index)
    cv_vals, min_vals, med_vals = {}, {}, {}
    for uid, idx in g.groups.items():
        ts = ev.loc[idx, "t"].values
        for win, agg in [(60, w1), (600, w10), (3600, w60)]:
            left = np.searchsorted(ts, ts - win, side="left")
            agg.loc[uid] = float((np.arange(len(ts)) - left + 1).max())
        left = np.searchsorted(ts, ts - 3600, side="left")
        mean60.loc[uid] = float((np.arange(len(ts)) - left + 1).mean())
        diffs = np.diff(ts)
        if len(diffs) == 0:
            cv_vals[uid], min_vals[uid], med_vals[uid] = 1.0, 86400.0, 86400.0
        else:
            cv_vals[uid] = float(diffs.std() / (diffs.mean() + 1e-6)) if len(diffs) > 1 else 1.0
            min_vals[uid] = float(diffs.min()); med_vals[uid] = float(np.median(diffs))
    out["max_events_1m"], out["max_events_10m"], out["max_events_1h"], out["mean_events_1h"] = w1, w10, w60, mean60
    pet_counts = ev.groupby(["user_id", "pet_id"]).size().rename("n").reset_index()
    pet_share = pet_counts["n"] / pet_counts.groupby("user_id")["n"].transform("sum")
    out["max_pet_share"] = pet_share.groupby(pet_counts["user_id"]).max()
    out["distinct_pets"] = g["pet_id"].nunique()
    out["distinct_pets_per_event"] = out["distinct_pets"] / out["n_events"].clip(lower=1)
    out["mean_interval_cv"] = pd.Series(cv_vals); out["min_interval_sec"] = pd.Series(min_vals)
    out["median_interval_sec"] = pd.Series(med_vals)
    hour_counts = ev.groupby(["user_id", "hour_of_day"]).size().rename("n").reset_index()
    out["max_hour_share"] = (hour_counts["n"] / hour_counts["user_id"].map(out["n_events"])).groupby(
        hour_counts["user_id"]).max()
    night = ev[ev["hour_of_day"].isin([0, 1, 2, 3, 4, 5])].groupby("user_id").size()
    out["night_share"] = night.reindex(out.index).fillna(0) / out["n_events"]
    out = out.join(users.set_index("user_id")[["account_age_days", "is_verified", "prior_donations",
                                               "prior_boops", "device_accounts", "ip_accounts"]])
    out["captcha_fail_rate"] = ev.groupby("user_id")["captcha_fail_rate"].mean()
    out["action_boop_share"] = ev.assign(x=ev["action"].eq(0)).groupby("user_id")["x"].mean()
    out["action_vote_share"] = ev.assign(x=ev["action"].eq(1)).groupby("user_id")["x"].mean()
    out["action_share_share"] = ev.assign(x=ev["action"].eq(2)).groupby("user_id")["x"].mean()
    out["is_bot"] = users.set_index("user_id")["is_bot"].reindex(out.index).values
    return out[out["n_events"] >= 3].reset_index()


ev, users = boop_generate(SEED)
acc = boop_account_features(ev, users)
print("Synthetic events:", len(ev), "| accounts:", len(acc), "| bot rate:", round(float(acc["is_bot"].mean()), 3))
Xb = acc[ACCOUNT_FEATURES].values.astype(np.float32)
yb = acc["is_bot"].values.astype(int)
from sklearn.model_selection import train_test_split
tr_idx, te_idx = train_test_split(np.arange(len(acc)), test_size=0.2, random_state=SEED, stratify=yb)
Xtr_b, Xte_b, ytr_b, yte_b = Xb[tr_idx], Xb[te_idx], yb[tr_idx], yb[te_idx]
guard_lgb = lgb.LGBMClassifier(n_estimators=600, learning_rate=0.05, num_leaves=31, subsample=0.8,
                               colsample_bytree=0.8, random_state=SEED, n_jobs=-1, verbose=-1)
guard_lgb.fit(Xtr_b, ytr_b)
pb = guard_lgb.predict_proba(Xte_b)[:, 1]
from sklearn.metrics import precision_recall_curve
prec, rec, thr = precision_recall_curve(yte_b, pb)
best = int(np.argmax(2 * prec * rec / np.maximum(prec + rec, 1e-9)))
best_thr = float(thr[min(best, len(thr) - 1)])
pred_b = (pb >= best_thr).astype(int)
guard_metrics = {"n_accounts": int(len(acc)), "n_train": int(len(tr_idx)), "n_test": int(len(te_idx)),
                 "bot_rate": float(yb.mean()), "roc_auc": float(roc_auc_score(yte_b, pb)),
                 "pr_auc": float(average_precision_score(yte_b, pb)),
                 "best_f1": float(f1_score(yte_b, pred_b)),
                 "precision_at_best": float(precision_score(yte_b, pred_b)),
                 "recall_at_best": float(recall_score(yte_b, pred_b)),
                 "threshold": best_thr}
# deployable MLP
mean_b, std_b = Xtr_b.mean(0), Xtr_b.std(0) + 1e-6
torch.manual_seed(SEED)
guard_net = nn.Sequential(nn.Linear(len(ACCOUNT_FEATURES), 64), nn.ReLU(), nn.Dropout(0.1),
                          nn.Linear(64, 32), nn.ReLU(), nn.Linear(32, 1))
opt = torch.optim.AdamW(guard_net.parameters(), lr=1e-3, weight_decay=1e-4)
lossf = nn.BCEWithLogitsLoss()
Xtr_t = torch.tensor((Xtr_b - mean_b) / std_b, dtype=torch.float32)
ytr_t = torch.tensor(ytr_b, dtype=torch.float32)
for ep in range(80):
    guard_net.train(); opt.zero_grad()
    loss = lossf(guard_net(Xtr_t).squeeze(1), ytr_t); loss.backward(); opt.step()
guard_net.eval()
with torch.no_grad():
    pm = torch.sigmoid(guard_net(torch.tensor((Xte_b - mean_b) / std_b, dtype=torch.float32)).squeeze(1)).numpy()
guard_metrics["mlp_roc_auc"] = float(roc_auc_score(yte_b, pm))
guard_metrics["mlp_pr_auc"] = float(average_precision_score(yte_b, pm))
print(json.dumps(guard_metrics, indent=2))

# export MLP (normalisation inside the model)
class ExportGuard(nn.Module):
    def __init__(self, net, mean, std):
        super().__init__()
        self.net = net
        self.register_buffer("mean", torch.tensor(mean, dtype=torch.float32))
        self.register_buffer("std", torch.tensor(std, dtype=torch.float32))
    def forward(self, x):
        logit = self.net((x - self.mean) / self.std).squeeze(1)
        return torch.sigmoid(logit).unsqueeze(1)

guard_export = ExportGuard(guard_net, mean_b, std_b).eval()
guard_onnx_path = OUT / "boopguard.onnx"
torch.onnx.export(guard_export, torch.zeros(1, len(ACCOUNT_FEATURES)), str(guard_onnx_path),
                  input_names=["features"], output_names=["risk"],
                  dynamic_axes={"features": {0: "batch"}, "risk": {0: "batch"}}, opset_version=17)
merge_onnx(guard_onnx_path)
gsess = ort.InferenceSession(str(guard_onnx_path), providers=["CPUExecutionProvider"])
gtest = torch.tensor((Xte_b[:16] - mean_b) / std_b, dtype=torch.float32)
with torch.no_grad():
    gpt = guard_export(torch.tensor(Xte_b[:16], dtype=torch.float32)).numpy().ravel()
gox = gsess.run(None, {"features": Xte_b[:16]})[0].ravel()
print("BoopGuard ONNX parity max diff:", float(np.abs(gpt - gox).max()))
pd.DataFrame({"feature": ACCOUNT_FEATURES,
              "gain": guard_lgb.booster_.feature_importance("gain")}).sort_values("gain", ascending=False).to_csv(
    OUT / "boopguard_importance.csv", index=False)
""")

# --------------------------------------------------------------------------------------------
md(r"""
## 5 · Product connection, costs and honest limitations

**How the ONNX files connect to the live app**

- `pawpularity_best_fold*.onnx` → photo → score + 12 flag probabilities (PawReport, PawCard, coaching tips).
- `adoption_compact.onnx` → 21 profile + photo features → 5 adoption-pace probabilities (Adoption outlook,
  Spotlight Picker priority).
- `boopguard.onnx` → 25 account features → risk probability (Studio BoopGuard console + payout hold/block).
- `petcheck.onnx` (ImageNet MobileNetV3, exported separately in the repo) → cat/dog/non-pet check.

All three models run in the browser via ONNX Runtime Web. There is no server-side inference, no LLM API chain,
and no per-request cost. That is the core of the **Operating Cost & Margin** story.

**Unit economics (illustrative, conservative defaults at 1,000 monthly active users)**

| Line | Assumption |
|---|---|
| Donors | 3% of MAU give once per month, average RM12 |
| Payments | 2.9% + RM1 per donation (hosted FPX/card) |
| Sponsors | 1 Boop Pool per month × RM500, invoiced (no card fee) |
| Premium | 2% of MAU on Pet Parent Plus at RM9.90/month |
| Hosting | RM60/month static CDN + monitoring; RM100/month trust & safety / support |
| Inference | RM0 — on-device; ~16 MB model cached by the browser |

**Honest limitations**

- **Distribution shift**: the adoption labels are from a 2019 Malaysian dataset; PawPularity is page-view derived.
  These are relative signals, not guarantees of adoption or cuteness.
- **Correlational claims only**: better photo flags correlate with outcomes in the data; we do not claim causation.
- **Synthetic fraud data**: BoopGuard validates the pipeline and decision economics, not real-world fraud rates.
  Production would retrain on production event logs.
- **Compact vs full model**: the app ships a 21-feature MLP for the adoption forecast; the Notebook reports the
  stronger full LightGBM alongside it, so the tradeoff is transparent.
- **No live PetFinder.my scraping**: demo pets come from the starter datasets and are labelled as such.
- **Demo payments**: all checkouts, subscriptions and sponsor pools in the live demo are simulated and labelled
  "sandbox"; no real money moves.
""")

code(r"""
# ---- Final metrics.json (app-compatible) + ONNX parity summary -------------------
def unit_economics(mau=1000, donor_pct=0.03, avg_donation=12.0, premium_pct=0.02,
                   sponsors=1, pool=500.0, fixed=160.0):
    donors = mau * donor_pct
    fees = donors * (avg_donation * 0.029 + 1.0)
    donation_net = donors * avg_donation - fees
    sponsor_funds = sponsors * pool
    premium_mrr = mau * premium_pct * 9.9
    total_cost = fixed + fees
    funds = donation_net + sponsor_funds
    per1000 = mau / 1000.0
    return {"mau": mau, "donor_pct": donor_pct, "avg_donation": avg_donation,
            "premium_pct": premium_pct, "sponsors": sponsors, "pool": pool,
            "donations_gross": round(donors * avg_donation, 2), "payment_fees": round(fees, 2),
            "donations_net": round(donation_net, 2), "sponsor_funds": round(sponsor_funds, 2),
            "funds_to_shelters": round(funds, 2), "premium_mrr": round(premium_mrr, 2),
            "operating_cost": round(total_cost, 2), "funds_per_1000_users": round(funds / per1000, 2),
            "cost_per_1000_users": round(total_cost / per1000, 2),
            "cost_pct_of_funds": round(total_cost / max(funds, 1) * 100, 2)}


cost = unit_economics()
print("Unit economics at 1,000 MAU:"); print(pd.Series(cost).to_string())

metrics = {
    "generated_at": pd.Timestamp.utcnow().isoformat(),
    "datasets": {"pawpularity_photos": int(len(paw_df)), "adoption_profiles": int(len(ad)),
                 "adoption_photo_feature_coverage": float(ad["paw_score"].notna().mean())},
    "pawpularity": {
        "n": int(len(paw_df)), "arch": "efficientnet_b0", "image_size": PAW_IMG, "folds": 5,
        "oof_rmse": paw_oof_metrics["rmse"], "oof_mae": paw_oof_metrics["mae"], "oof_r2": paw_oof_metrics["r2"],
        "flag_mean_ap": paw_oof_metrics["flag_mean_ap"], "flag_ap": paw_oof_metrics["flag_ap"],
        "baselines": paw_baselines, "fold_metrics": paw_fold_metrics,
        "best_fold": paw_best["fold"], "deployed_fold_rmse": paw_best["rmse"],
        "deployed_onnx_rmse_note": "best single fold is exported; OOF metrics are the 5-fold ensemble",
        "onnx_parity": paw_parity, "int8_quantization": paw_quant_eval,
        "error_table": paw_error_table.to_dict(orient="records"),
    },
    "adoption": {
        "n": int(len(ad)), "full": {"qwk": ad_ablations["full"]["qwk"], "mean_fold_qwk": ad_ablations["full"]["mean_fold_qwk"],
                                    "macro_f1": ad_ablations["full"]["macro_f1"], "accuracy": ad_ablations["full"]["accuracy"],
                                    "qwk_expected_round": ad_ablations["full"]["qwk_expected_round"]},
        "compact": compact_metrics,
        "baseline": {"majority_qwk": ad_baselines["majority"]["qwk"],
                     "logistic_qwk": ad_baselines["logistic_tabular"]["qwk"]},
        "ablations": {k: v["qwk"] for k, v in ad_ablations.items()},
        "ablation_details": ad_ablations, "onnx_parity": adopt_parity,
    },
    "boopguard": guard_metrics,
    "unit_economics_at_1000_users": cost,
}
(OUT / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float))
manifest = {
    "onnx": {
        "pawpularity": {"file": paw_onnx_path.name, "input": "input [batch,3,224,224]",
                        "outputs": ["score (0-100)", "flags (12 sigmoid probs)"],
                        "preprocess": {"resize": [224, 224], "mean": IMAGENET_MEAN, "std": IMAGENET_STD}},
        "pawpularity_int8": {"file": paw_quant_path.name if paw_quant_path.exists() else None},
        "adoption": {"file": adopt_onnx_path.name, "input": "input [batch,21]", "outputs": ["probs [batch,5]"],
                     "features": COMPACT_FEATURES},
        "boopguard": {"file": guard_onnx_path.name, "input": "features [batch,25]", "outputs": ["risk [batch,1]"],
                      "features": ACCOUNT_FEATURES},
    },
    "figures": ["fig_paw_eda.png", "fig_paw_samples.png", "fig_paw_oof_errors.png", "fig_adoption_confusion.png"],
}
(OUT / "models_manifest.json").write_text(json.dumps(manifest, indent=2))
print("\nSaved outputs:")
for p in sorted(OUT.iterdir()):
    print(" -", p.name, f"{p.stat().st_size / 1e6:.2f} MB")
""")

md(r"""
## Summary

- **PawPularity Vision** turns a fresh photo into a PawScore, 12 coached composition flags and a shareable card —
  trained multi-task on 9,912 labelled photos with honest baselines and error analysis.
- **Adoption Forecaster** predicts adoption pace on 14,993 profiles, with ablations showing what photo features
  and text add; its compact 21-feature MLP runs in the browser for the Adoption outlook card.
- **BoopGuard** scores synthetic account behaviour to protect capped sponsor pools, with a clearly-labelled
  synthetic evaluation and held-out-account split.
- All three export to **ONNX** and run client-side in the PawPledge demo, which keeps operating cost near zero
  and keeps user photos private.
- **Live demo / repo:** see the competition Writeup for the current links.

### Reproduce

Attach the competition data `petfinder-ai-fur-good` and dataset `schulta/petfinder-pawpularity-score-clean`,
enable GPU + internet, then **Run all**. Expected runtime: under ~2 hours on a T4/P100-class GPU.
""")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
}
OUT.parent.mkdir(parents=True, exist_ok=True)
nbf.write(nb, str(OUT))
print("wrote", OUT, "cells:", len(cells))
