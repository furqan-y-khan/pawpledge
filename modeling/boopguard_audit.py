import sys
sys.path.insert(0, r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\modeling")
import boopguard as bg
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
import lightgbm as lgb

ev = bg.generate()
src = "quiet_bot"
sub = ev[ev["source"].isin(["human", src])].reset_index(drop=True)
y = (sub["source"] == src).astype(int).values
STATIC = ["account_age_days", "is_verified", "prior_donations", "prior_boops",
          "distinct_users_same_device_24h", "distinct_users_same_ip_24h",
          "captcha_fail_rate", "days_since_last_boop", "hour_of_day", "day_of_week"]
DYNAMIC = ["events_last_1m", "events_last_10m", "events_last_1h", "events_last_24h",
           "distinct_pets_last_1h", "time_since_last_event_sec", "interval_cv",
           "pet_events_last_1h", "action_boop", "action_vote", "action_share"]
for name, feats in [("static", STATIC), ("dynamic", DYNAMIC), ("all", bg.FEATURES)]:
    X = sub[feats].values.astype(np.float32)
    day = sub["day"].values
    tr, te = day <= 14, day > 14
    m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=31, random_state=42, verbose=-1)
    m.fit(X[tr], y[tr])
    p = m.predict_proba(X[te])[:, 1]
    print(name, "AUC", round(roc_auc_score(y[te], p), 4))
    imp = pd.DataFrame({"f": feats, "g": m.booster_.feature_importance("gain")}).sort_values("g", ascending=False)
    print(imp.head(6).to_string(index=False))
print("\nstatic means:")
print(sub.groupby("source")[STATIC].mean().T.to_string())
