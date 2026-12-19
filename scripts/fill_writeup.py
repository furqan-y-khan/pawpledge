"""Fill the Writeup placeholder tokens from metrics.json; print word count."""
import json
import re
from pathlib import Path

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
m = json.loads((ROOT / "app" / "data" / "metrics.json").read_text(encoding="utf-8"))
text = (ROOT / "docs" / "writeup.md").read_text(encoding="utf-8")
video_url = "https://www.youtube.com/watch?v=YOUR_VIDEO_ID"
if (ROOT / "docs" / "video_url.txt").exists():
    video_url = (ROOT / "docs" / "video_url.txt").read_text(encoding="utf-8").strip()


def f(x, d=2):
    return "n/a" if x is None else f"{float(x):.{d}f}"


def fpar(x):
    if x is None:
        return "n/a"
    x = float(x)
    if abs(x) < 1e-9:
        return "<1e-6"
    return f"{x:.1e}" if abs(x) < 1e-3 else f"{x:.6f}"


paw = m["pawpularity"]
bl = paw.get("baselines", {})
ad = m["adoption"]
bg = m["boopguard"]
def rm(x, d=0):
    return f"RM {float(x):,.{d}f}"

repl = {
    "{{VIDEO_URL}}": video_url,
    "{{PAW_RMSE}}": f(paw.get("oof_rmse")),
    "{{PAW_MAE}}": f(paw.get("oof_mae")),
    "{{PAW_R2}}": f(paw.get("oof_r2"), 3),
    "{{PAW_MAP}}": f(paw.get("flag_mean_ap"), 3),
    "{{PAW_MEAN_RMSE}}": f((bl.get("mean") or {}).get("rmse")),
    "{{PAW_RIDGE_RMSE}}": f((bl.get("ridge_handcrafted") or {}).get("rmse")),
    "{{PAW_HGB_RMSE}}": f((bl.get("hgb_handcrafted") or {}).get("rmse")),
    "{{PAW_ORACLE_RMSE}}": f((bl.get("ridge_flags_oracle") or {}).get("rmse")),
    "{{PAW_PARITY}}": fpar(
        (paw.get("onnx_parity") or {}).get("score_max_abs_diff")
        or ((m.get("local_verification") or {}).get("pawpularity_onnx_parity") or {}).get("score_max_abs_diff")
    ),
    "{{ADOPT_FULL_QWK}}": f((ad.get("full") or {}).get("qwk"), 3),
    "{{ADOPT_TAB_QWK}}": f((ad.get("ablations") or {}).get("tabular_only"), 3),
    "{{ADOPT_TAB_PHOTO_QWK}}": f((ad.get("ablations") or {}).get("tabular_photo"), 3),
    "{{ADOPT_TAB_TEXT_QWK}}": f((ad.get("ablations") or {}).get("tabular_text"), 3),
    "{{ADOPT_MAJ_QWK}}": f((ad.get("baseline") or {}).get("majority_qwk"), 3),
    "{{ADOPT_LOG_QWK}}": f((ad.get("baseline") or {}).get("logistic_qwk"), 3),
    "{{ADOPT_COMPACT_QWK}}": f((ad.get("compact") or {}).get("qwk"), 3),
    "{{ADOPT_PARITY}}": fpar((ad.get("onnx_parity") or {}).get("max_abs_diff")),
    "{{BOOP_AUC}}": f(bg.get("roc_auc"), 3),
    "{{BOOP_AP}}": f(bg.get("pr_auc"), 3),
    "{{BOOP_F1}}": f(bg.get("best_f1"), 3),
    "{{BOOP_RATE}}": f"{float(bg.get('bot_rate') or 0) * 100:.1f}%",
}
cost = m.get("unit_economics_at_1000_users", {})
cost_map = {
    "{{COST_DON_GROSS}}": rm(cost.get("donations_gross", 0)),
    "{{COST_FEES}}": rm(cost.get("payment_fees", 0)),
    "{{COST_DON_NET}}": rm(cost.get("donations_net", 0)),
    "{{COST_SPONSOR}}": rm(cost.get("sponsor_funds", 0)),
    "{{COST_FUNDS}}": rm(cost.get("funds_to_shelters", 0)),
    "{{COST_PREMIUM}}": rm(cost.get("premium_mrr", 0)),
    "{{COST_TOTAL}}": rm(cost.get("operating_cost", 0)),
    "{{COST_PER1000}}": rm(cost.get("cost_per_1000_users", 0), 2),
    "{{FUNDS_PER1000}}": rm(cost.get("funds_per_1000_users", 0)),
    "{{COST_PCT}}": f(cost.get("cost_pct_of_funds"), 1) + "%",
}
repl.update(cost_map)
missing = []
for k, v in repl.items():
    if k in text:
        text = text.replace(k, v)
left = re.findall(r"\{\{[A-Z0-9_]+\}\}", text)
out = ROOT / "docs" / "writeup_final.md"
out.write_text(text, encoding="utf-8")
# body-only file for pasting into the Kaggle Writeup form (title/subtitle go in their own fields)
lines = text.splitlines()
body_start = next((i for i, ln in enumerate(lines) if ln.startswith("**Live demo:**")), 0)
(ROOT / "docs" / "writeup_body.md").write_text("\n".join(lines[body_start:]), encoding="utf-8")
# rough word count: strip markdown tables/pipes/urls
words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-\./%]*", text)
print("wrote", out, "words:", len(words), "unfilled tokens:", sorted(set(left)))

budget = cost.get("funds_to_shelters", 0)
if m.get("unit_economics_assumptions") if False else False:
    pass
