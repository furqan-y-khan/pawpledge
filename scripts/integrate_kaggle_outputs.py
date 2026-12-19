"""Download the final Kaggle notebook outputs and wire the ONNX models/metrics into the app."""
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
APP = ROOT / "app"
VERSION = sys.argv[1] if len(sys.argv) > 1 else "4"
OUT = ROOT / "kaggle" / "outputs" / f"v{VERSION}"
KERNEL = f"furkaan309/pawpledge-ai-fur-good-models/{VERSION}"


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    print(p.stdout[-1500:])
    if p.stderr.strip():
        print(p.stderr[-1500:], file=sys.stderr)
    if p.returncode != 0:
        raise RuntimeError(f"failed: {cmd}")
    return p.stdout


def find(pattern):
    matches = sorted(OUT.rglob(pattern))
    if not matches:
        raise FileNotFoundError(f"no {pattern} under {OUT}")
    return matches[0]


def sanitize(obj):
    if isinstance(obj, dict):
        return {k: sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize(v) for v in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def copy_merged_onnx(src, dst):
    """Load (following external-data files next to src) and save as one self-contained ONNX file."""
    model = onnx.load(str(src), load_external_data=True)
    onnx.save_model(model, str(dst))
    print("merged", src.name, "->", dst, f"{dst.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    run([sys.executable, "-m", "kaggle", "kernels", "output", KERNEL, "-p", str(OUT), "--force",
         "--file-pattern", r"\.(onnx|json|csv|png)$"], env=env)

    models_dir = APP / "models"
    fp32 = [p for p in OUT.rglob("pawpularity_best_fold*.onnx") if not p.name.endswith("_int8.onnx")]
    if not fp32:
        raise FileNotFoundError("no fp32 pawpularity ONNX found")
    copy_merged_onnx(fp32[0], models_dir / "pawpularity.onnx")
    copy_merged_onnx(find("adoption_compact.onnx"), models_dir / "adoption.onnx")
    copy_merged_onnx(find("boopguard.onnx"), models_dir / "boopguard.onnx")

    metrics = sanitize(json.loads(find("metrics.json").read_text(encoding="utf-8")))
    (APP / "data" / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    manifest = json.loads(find("models_manifest.json").read_text(encoding="utf-8"))

    cfg = json.loads((APP / "data" / "models.json").read_text(encoding="utf-8"))
    cfg["pawpularity"]["file"] = "models/pawpularity.onnx"
    cfg["adoption"]["file"] = "models/adoption.onnx"
    cfg["adoption"]["features"] = manifest["onnx"]["adoption"]["features"]
    bg = manifest["onnx"]["boopguard"]
    cfg["boopguard"]["file"] = "models/boopguard.onnx"
    cfg["boopguard"]["input_name"] = "features"
    cfg["boopguard"]["output_name"] = "risk"
    cfg["boopguard"]["features"] = bg["features"]
    cfg["boopguard"]["normalize_in_model"] = True
    cfg["boopguard"]["apply_sigmoid"] = False
    cfg["boopguard"]["mean"] = [0.0] * len(bg["features"])
    cfg["boopguard"]["std"] = [1.0] * len(bg["features"])
    (APP / "data" / "models.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    # copy notebook figures + OOF tables into docs for the submission
    fig_dir = ROOT / "docs" / "notebook_figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    for p in OUT.rglob("fig_*.png"):
        shutil.copyfile(p, fig_dir / p.name)
    out_tables = ROOT / "docs" / "notebook_outputs"
    out_tables.mkdir(parents=True, exist_ok=True)
    for name in ["pawpularity_oof.csv", "adoption_oof.csv", "adoption_oof_compact.csv",
                 "adoption_photo_features.csv", "adoption_feature_importance.csv",
                 "boopguard_importance.csv"]:
        try:
            shutil.copyfile(find(name), out_tables / name)
        except Exception as e:
            print("skip", name, e)

    # sanity: load models and print shapes
    for f in ["pawpularity.onnx", "adoption.onnx", "boopguard.onnx", "petcheck.onnx"]:
        sess = ort.InferenceSession(str(models_dir / f), providers=["CPUExecutionProvider"])
        print(f, "in:", [(i.name, i.shape) for i in sess.get_inputs()],
              "out:", [(o.name, o.shape) for o in sess.get_outputs()])

    print("METRICS SUMMARY")
    print(json.dumps({k: metrics.get(k) for k in ["datasets", "unit_economics_at_1000_users"]}, indent=2, default=str))
    print("paw:", {k: metrics["pawpularity"].get(k) for k in ["oof_rmse", "oof_mae", "oof_r2", "flag_mean_ap", "best_fold", "deployed_fold_rmse"]})
    print("author baselines:", metrics["pawpularity"].get("baselines"))
    print("adoption full:", metrics["adoption"]["full"])
    print("adoption compact:", {k: metrics["adoption"]["compact"].get(k) for k in ["qwk", "mean_fold_qwk"]})
    print("adoption ablations:", metrics["adoption"].get("ablations"))
    print("adoption baselines:", metrics["adoption"].get("baseline"))
    print("boopguard:", {k: metrics["boopguard"].get(k) for k in ["roc_auc", "pr_auc", "best_f1", "bot_rate"]})
