"""Select synthetic account snapshots for the Studio's BoopGuard console."""
import json
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\modeling")
import boopguard as bg
import numpy as np
import lightgbm as lgb

OUT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\app\data\boopguard_presets.json")
MODEL = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\modeling\outputs\boopguard\boopguard_lgbm.txt")

ev, users = bg.generate(seed=42)
acc = bg.account_features(ev, users).reset_index(drop=True)
booster = lgb.Booster(model_file=str(MODEL))
risk = booster.predict(acc[bg.ACCOUNT_FEATURES].values)
acc["risk"] = risk

human = acc[acc["is_bot"] == 0].copy()
bot = acc[acc["is_bot"] == 1].copy()

picks = []
h1 = human[(human["n_events"] >= 60) & (human["risk"] < 0.2)].sort_values("n_events", ascending=False)
if len(h1):
    picks.append(("fan", "Devoted superfan", "A very active human account with a long history and no fraud signals.", h1.iloc[0]))
h2 = human[(human["account_age_days"] <= 30) & (human["risk"] < 0.35)].sort_values("max_events_1h", ascending=False)
if len(h2):
    picks.append(("newfan", "New fan, viral moment", "A new account caught in a legitimate popularity surge.", h2.iloc[0]))
b1 = bot[bot["risk"] >= 0.75].sort_values("max_events_10m", ascending=False)
if len(b1):
    picks.append(("bot", "Coordinated bot burst", "A bot account with bursty timing and shared devices.", b1.iloc[0]))
b2 = bot[(bot["risk"] >= 0.25) & (bot["risk"] < 0.75)].sort_values("risk", ascending=False)
if len(b2):
    picks.append(("sneaky", "Sneaky bot", "A bot that tries to look like an ordinary fan — harder to catch.", b2.iloc[0]))

presets = []
for key, name, blurb, row in picks:
    feats = {f: float(row[f]) for f in bg.ACCOUNT_FEATURES}
    presets.append({
        "key": key, "name": name, "blurb": blurb,
        "features": feats, "expected_risk_lgbm": float(row["risk"]),
    })
    print(key, name, "risk", round(float(row["risk"]), 3), "features:",
          {k: round(feats[k], 3) for k in ["n_events", "max_events_1h", "max_events_10m", "device_accounts", "captcha_fail_rate", "account_age_days"]})

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"presets": presets, "note": "Synthetic account feature snapshots from seed 42; scores are computed live by the ONNX MLP in the browser."}, indent=2))
print("wrote", OUT)
