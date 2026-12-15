"""Print today's target weights from data up to the last completed trading day.

Usage: python scripts/target_weights.py [--asof YYYY-MM-DD] [--refresh] [--json out.json]

The model is re-trained on all purged history available at `asof` (hyperparameters tuned inside
that training window), then scores the cross-section at `asof`. The strategy rebalances monthly;
weights are meant to be executed at the next close after the last trading day of the month.
Proof of concept, paper trading only, not investment advice.
"""
import argparse
import json

import pandas as pd

from spl import config as C
from spl.data import fetch_all
from spl.live import target_weights

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default=None)
    ap.add_argument("--refresh", action="store_true", help="re-download data first")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    fetch_all(force=a.refresh)
    out = target_weights(pd.Timestamp(a.asof) if a.asof else None)
    names = {x.ticker: x.name for x in C.UNIVERSE}
    df = pd.DataFrame({"ml": out["weights_ml"], "baseline": out["weights_baseline"]}).fillna(0.0)
    df.insert(0, "name", [names[t] for t in df.index])
    df = df.sort_values("ml", ascending=False)
    print(f"As of close {out['asof'].date()} | eligible assets {out['n_eligible']} | "
          f"train rows {out['n_train_rows']} (last label ends {pd.Timestamp(out['train_last_label_end']).date()}) | "
          f"tuned params {out['params']}")
    print("Month-end rebalance day:" , out["is_month_end"], "(otherwise: current target, hold previous book until the next month-end)")
    print(df.round(4).to_string())
    print(f"gross ML {df['ml'].abs().sum():.2f} net {df['ml'].sum():+.3f} | gross baseline {df['baseline'].abs().sum():.2f} net {df['baseline'].sum():+.3f}")
    if a.json:
        json.dump({"asof": str(out["asof"].date()), "ml": df["ml"].round(6).to_dict(),
                   "baseline": df["baseline"].round(6).to_dict()}, open(a.json, "w"), indent=1)
