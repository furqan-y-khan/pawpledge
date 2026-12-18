"""Train PawPularity multi-task vision model (score + 12 composition flags).

Usage (smoke test locally):
  python modeling/train_pawpularity.py --data-dir data/raw/pawpularity \
      --out-dir modeling/outputs/pawpularity --folds 1 --epochs 1 --quick 256 --arch efficientnet_b0

Full run (Kaggle GPU):
  python modeling/train_pawpularity.py --data-dir /kaggle/input/petfinder-pawpularity-score-clean \
      --out-dir /kaggle/working/pawpularity --folds 5 --epochs 10 --arch efficientnet_b0 --batch 64 --workers 2
"""
import argparse
import json
import os
import random
import time
from pathlib import Path

import torch
import torch.nn as nn
import numpy as np
import pandas as pd
from PIL import Image
from sklearn.metrics import (
    average_precision_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

FLAG_COLS = [
    "Subject Focus", "Eyes", "Face", "Near", "Action", "Accessory",
    "Group", "Collage", "Human", "Occlusion", "Info", "Blur",
]
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def seed_everything(seed=42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = True


def build_model(arch, pretrained=True):
    weights = None
    if pretrained:
        try:
            weights = models.get_model_weights(arch).DEFAULT
        except Exception:
            weights = "DEFAULT"
    m = models.get_model(arch, weights=weights)
    if hasattr(m, "classifier"):
        if isinstance(m.classifier, nn.Linear):
            in_f = m.classifier.in_features
            m.classifier = nn.Linear(in_f, 13)
        else:
            in_f = m.classifier[-1].in_features
            m.classifier[-1] = nn.Linear(in_f, 13)
    elif hasattr(m, "fc"):
        in_f = m.fc.in_features
        m.fc = nn.Linear(in_f, 13)
    else:
        raise ValueError(f"Unsupported architecture structure: {arch}")
    return m


class PawDataset(Dataset):
    def __init__(self, df, img_dir, img_size, train=True):
        self.df = df.reset_index(drop=True)
        self.img_dir = Path(img_dir)
        self.train = train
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
        img = Image.open(self.img_dir / f"{row['Id']}.jpg").convert("RGB")
        x = self.tf(img)
        y_score = torch.tensor(float(row["Pawpularity"]) / 100.0, dtype=torch.float32)
        y_flags = torch.tensor([float(row[c]) for c in FLAG_COLS], dtype=torch.float32)
        return x, y_score, y_flags


class ExportWrapper(nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, x):
        out = self.model(x)
        score = out[:, 0:1] * 100.0
        flags = torch.sigmoid(out[:, 1:13])
        return score, flags


def evaluate(model, loader, device):
    model.eval()
    scores, y_scores, all_flags, all_yflags = [], [], [], []
    with torch.no_grad():
        for x, y, yf in loader:
            x = x.to(device, non_blocking=True)
            with torch.amp.autocast("cuda", enabled=device.type == "cuda"):
                out = model(x)
            s = out[:, 0].float().cpu().numpy() * 100.0
            f = torch.sigmoid(out[:, 1:13]).float().cpu().numpy()
            scores.append(s)
            y_scores.append(y.numpy() * 100.0)
            all_flags.append(f)
            all_yflags.append(yf.numpy())
    scores = np.concatenate(scores)
    y_scores = np.concatenate(y_scores)
    flags = np.concatenate(all_flags)
    yflags = np.concatenate(all_yflags)
    metrics = {
        "rmse": float(np.sqrt(mean_squared_error(y_scores, scores))),
        "mae": float(mean_absolute_error(y_scores, scores)),
        "r2": float(r2_score(y_scores, scores)),
        "pearson": float(np.corrcoef(y_scores, scores)[0, 1]),
    }
    flag_metrics = {}
    for i, col in enumerate(FLAG_COLS):
        try:
            flag_metrics[col] = {
                "ap": float(average_precision_score(yflags[:, i], flags[:, i])),
                "auc": float(roc_auc_score(yflags[:, i], flags[:, i])),
            }
        except Exception:
            flag_metrics[col] = {"ap": None, "auc": None}
    metrics["flag_mean_ap"] = float(np.mean([v["ap"] for v in flag_metrics.values() if v["ap"] is not None]))
    metrics["flag_mean_auc"] = float(np.mean([v["auc"] for v in flag_metrics.values() if v["auc"] is not None]))
    metrics["flags"] = flag_metrics
    return metrics, scores, flags


def export_onnx(model, out_path, img_size=224):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    model.eval()
    wrapper = ExportWrapper(model).cpu().eval()
    dummy = torch.randn(1, 3, img_size, img_size)
    torch.onnx.export(
        wrapper,
        dummy,
        str(out_path),
        input_names=["input"],
        output_names=["score", "flags"],
        dynamic_axes={"input": {0: "batch"}, "score": {0: "batch"}, "flags": {0: "batch"}},
        opset_version=17,
        do_constant_folding=True,
    )
    return str(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--fold", type=int, default=-1, help="run a single fold (0-based); -1=all folds")
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--arch", default="efficientnet_b0")
    ap.add_argument("--img-size", type=int, default=224)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--flip-lr", type=float, default=3e-3)
    ap.add_argument("--quick", type=int, default=0, help="subset size for smoke test")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--no-pretrained", action="store_true")
    args = ap.parse_args()

    seed_everything(args.seed)
    data_dir = Path(args.data_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(data_dir / "train.csv")
    df = df[~df["Id"].isin(["c5b4d0a6a4d7e3f0b37fbd1dc0e0c1e3"])].copy() if False else df.copy()
    if args.quick:
        df = df.sample(n=min(args.quick, len(df)), random_state=args.seed).reset_index(drop=True)
    print("rows:", len(df), "score mean/std:", df["Pawpularity"].mean(), df["Pawpularity"].std(), flush=True)
    df["bin"] = pd.qcut(df["Pawpularity"].rank(method="first"), 10, labels=False)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device:", device, torch.cuda.get_device_name(0) if torch.cuda.is_available() else "", flush=True)

    skf = StratifiedKFold(n_splits=args.folds, shuffle=True, random_state=args.seed)
    splits = list(skf.split(df, df["bin"]))
    if args.fold >= 0:
        splits = [splits[args.fold]]
        fold_ids = [args.fold]
    else:
        fold_ids = list(range(args.folds))

    all_oof = []
    for fold, (tr, va) in zip(fold_ids, [splits[0]] if args.fold >= 0 else splits):
        t0 = time.time()
        tr_df, va_df = df.iloc[tr].reset_index(drop=True), df.iloc[va].reset_index(drop=True)
        train_ds = PawDataset(tr_df, data_dir / "train", args.img_size, train=True)
        val_ds = PawDataset(va_df, data_dir / "train", args.img_size, train=False)
        train_loader = DataLoader(train_ds, batch_size=args.batch, shuffle=True, num_workers=args.workers,
                                  pin_memory=device.type == "cuda", drop_last=False)
        val_loader = DataLoader(val_ds, batch_size=args.batch, shuffle=False, num_workers=args.workers,
                                pin_memory=device.type == "cuda")

        model = build_model(args.arch, pretrained=not args.no_pretrained).to(device)
        criterion = nn.BCEWithLogitsLoss()
        head_params = [p for n, p in model.named_parameters() if "classifier" in n or "fc" in n]
        other_params = [p for n, p in model.named_parameters() if not ("classifier" in n or "fc" in n)]
        optimizer = torch.optim.AdamW([
            {"params": other_params, "lr": args.lr},
            {"params": head_params, "lr": args.flip_lr},
        ], weight_decay=1e-4)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
        scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")

        best_rmse = 1e9
        best_path = out_dir / f"{args.arch}_fold{fold}_best.pt"
        history = []
        for epoch in range(args.epochs):
            model.train()
            running = 0.0
            n = 0
            for x, y, yf in train_loader:
                x = x.to(device, non_blocking=True)
                y = y.to(device, non_blocking=True)
                yf = yf.to(device, non_blocking=True)
                optimizer.zero_grad(set_to_none=True)
                with torch.amp.autocast("cuda", enabled=device.type == "cuda"):
                    out = model(x)
                    loss_score = nn.functional.mse_loss(out[:, 0], y)
                    loss_flags = criterion(out[:, 1:13], yf)
                    loss = loss_score + 0.5 * loss_flags
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()
                running += loss.item() * x.size(0)
                n += x.size(0)
            scheduler.step()
            metrics, _, _ = evaluate(model, val_loader, device)
            history.append({"epoch": epoch + 1, "train_loss": running / max(n, 1), **{k: metrics[k] for k in ("rmse", "mae", "r2", "flag_mean_ap")}})
            print(f"[fold {fold}] epoch {epoch+1}/{args.epochs} loss={running/max(n,1):.4f} "
                  f"val_rmse={metrics['rmse']:.4f} val_mae={metrics['mae']:.4f} val_r2={metrics['r2']:.4f} "
                  f"flag_mAP={metrics['flag_mean_ap']:.4f}", flush=True)
            if metrics["rmse"] < best_rmse:
                best_rmse = metrics["rmse"]
                torch.save(model.state_dict(), best_path)
        model.load_state_dict(torch.load(best_path, map_location=device))
        final_metrics, scores, flags = evaluate(model, val_loader, device)
        elapsed = time.time() - t0
        print(f"[fold {fold}] BEST rmse={final_metrics['rmse']:.4f} in {elapsed/60:.1f} min", flush=True)
        fold_out = {
            "fold": fold, "arch": args.arch, "img_size": args.img_size, "epochs": args.epochs,
            "best_rmse": final_metrics["rmse"], "metrics": final_metrics, "history": history,
            "elapsed_min": elapsed / 60,
        }
        (out_dir / f"metrics_fold{fold}.json").write_text(json.dumps(fold_out, indent=2))
        oof = va_df[["Id", "Pawpularity"]].copy()
        oof["pred"] = scores
        for i, c in enumerate(FLAG_COLS):
            oof[f"pred_{c}"] = flags[:, i]
        all_oof.append(oof)
        if args.export:
            onnx_path = export_onnx(model, out_dir / "onnx" / f"pawpularity_{args.arch}_fold{fold}.onnx", args.img_size)
            print("[export]", onnx_path, flush=True)
        # free memory
        del model, optimizer, scaler, train_loader, val_loader
        torch.cuda.empty_cache()

    oof_df = pd.concat(all_oof, ignore_index=True)
    oof_df.to_csv(out_dir / "oof_predictions.csv", index=False)
    if len(oof_df) > 0:
        rmse = float(np.sqrt(mean_squared_error(oof_df["Pawpularity"], oof_df["pred"])))
        mae = float(mean_absolute_error(oof_df["Pawpularity"], oof_df["pred"]))
        r2 = float(r2_score(oof_df["Pawpularity"], oof_df["pred"]))
        summary = {
            "arch": args.arch, "folds_run": len(fold_ids), "n_oof": int(len(oof_df)),
            "oof_rmse": rmse, "oof_mae": mae, "oof_r2": r2,
            "mean_score": float(df["Pawpularity"].mean()), "std_score": float(df["Pawpularity"].std()),
        }
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
        print("SUMMARY", json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
