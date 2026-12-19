"""Assemble an interim app metrics.json from the completed v4 PawPularity run + local adoption/BoopGuard runs.
Will be replaced by the final Notebook metrics.json after v5 completes cleanly."""
import json
import re
import shutil
from pathlib import Path

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
APP = ROOT / "app"
# PawPularity OOF metrics printed by the v4 Notebook before its (fixed) parity check
paw_oof_rmse, paw_oof_mae, paw_oof_r2 = 19.79709081374079, 14.616554260253906, 0.07625502347946167
flag_ap = {"Subject Focus": 0.316, "Eyes": 0.951, "Face": 0.986, "Near": 0.989, "Action": 0.029,
           "Accessory": 0.458, "Group": 0.705, "Collage": 0.894, "Human": 0.911, "Occlusion": 0.85,
           "Info": 0.819, "Blur": 0.48}
mean_base = 20.598
paw = {
    "n": 9885, "arch": "efficientnet_b0", "image_size": 224, "folds": 5,
    "oof_rmse": paw_oof_rmse, "oof_mae": paw_oof_mae, "oof_r2": paw_oof_r2,
    "flag_mean_ap": sum(flag_ap.values()) / len(flag_ap), "flag_ap": flag_ap,
    "baselines": {
        "mean": {"rmse": mean_base, "mae": 15.43},
        "ridge_flags_oracle": {"rmse": 20.609, "mae": 15.44},
        "ridge_handcrafted": {"rmse": 20.476, "mae": 15.43},
        "hgb_handcrafted": {"rmse": 20.576, "mae": 15.45},
    },
    "fold_metrics": [
        {"fold": 0, "best_epoch": 12, "rmse": 19.606}, {"fold": 1, "best_epoch": 15, "rmse": 20.149},
        {"fold": 2, "best_epoch": 15, "rmse": 19.715}, {"fold": 3, "best_epoch": 14, "rmse": 19.684},
        {"fold": 4, "best_epoch": 13, "rmse": 19.827},
    ],
    "best_fold": 0, "deployed_fold_rmse": 19.606,
    "deployed_onnx_rmse_note": "best single fold is exported; OOF metrics are the 5-fold ensemble",
    "onnx_parity": None,
    "int8_quantization": None,
}

adopt_local = json.loads((ROOT / "modeling" / "outputs" / "adoption_local_final" / "adoption_metrics.json").read_text())
adopt = {
    "n": adopt_local["n"],
    "full": {"qwk": adopt_local["full"]["qwk_argmax"], "mean_fold_qwk": adopt_local["full"]["mean_fold_qwk"],
             "macro_f1": adopt_local["full"]["macro_f1_argmax"], "accuracy": adopt_local["full"]["accuracy_argmax"],
             "qwk_expected_round": adopt_local["full"]["qwk_expected_round"]},
    "compact": adopt_local["compact"],
    "baseline": {"majority_qwk": adopt_local["baseline"]["majority_qwk"],
                 "logistic_qwk": adopt_local["baseline"]["logistic_tabular_qwk"]},
    "ablations": {k: adopt_local["ablations"][k]["qwk_argmax"] for k in adopt_local["ablations"]},
    "ablation_details": adopt_local["ablations"],
    "onnx_parity": None,
}

bg = json.loads((ROOT / "modeling" / "outputs" / "boopguard" / "boopguard_metrics.json").read_text())

# unit economics matching the Notebook's function at 1,000 MAU
mau, donor_pct, avg, prem_pct, sponsors, pool, fixed = 1000, 0.03, 12.0, 0.02, 1, 500.0, 160.0
donors = mau * donor_pct
fees = donors * (avg * 0.029 + 1.0)
don_net = donors * avg - fees
sponsor = sponsors * pool
premium = mau * prem_pct * 9.9
cost = fixed + fees
funds = don_net + sponsor
cost_model = {"mau": mau, "donor_pct": donor_pct, "avg_donation": avg, "premium_pct": prem_pct,
              "sponsors": sponsors, "pool": pool, "donations_gross": round(donors * avg, 2),
              "payment_fees": round(fees, 2), "donations_net": round(don_net, 2),
              "sponsor_funds": round(sponsor, 2), "funds_to_shelters": round(funds, 2),
              "premium_mrr": round(premium, 2), "operating_cost": round(cost, 2),
              "funds_per_1000_users": round(funds, 2), "cost_per_1000_users": round(cost, 2),
              "cost_pct_of_funds": round(cost / max(funds, 1) * 100, 2)}

metrics = {"generated_at": "preview (v4 paw + local adoption/boopguard)", "pawpularity": paw,
           "adoption": adopt, "boopguard": bg, "unit_economics_at_1000_users": cost_model}
(APP / "data" / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
shutil.copyfile(ROOT / "modeling" / "outputs" / "adoption_local_final" / "adoption_compact.onnx",
                APP / "models" / "adoption.onnx")
print("preview metrics written; adoption model copied")
print("paw:", paw["oof_rmse"], paw["oof_mae"], paw["oof_r2"], paw["flag_mean_ap"])
print("adopt full/compact:", adopt["full"]["qwk"], adopt["compact"]["qwk"])
print("boop AUC:", bg["roc_auc"])
print("cost:", cost_model["funds_to_shelters"], cost_model["cost_per_1000_users"], cost_model["cost_pct_of_funds"])
