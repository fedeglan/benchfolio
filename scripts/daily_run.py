"""Daily paper-trading step for the observatory: every strategy and every combiner has its own ledger.

Usage: python scripts/daily_run.py [--no-fetch] [--asof YYYY-MM-DD] [--root DIR]

Appends to track_record/strategies/<name>/ and track_record/combiners/<name>/ (nav, positions, trades, decisions). Idempotent: running twice for
the same date changes nothing; past rows are never modified. Then refreshes track_record/summary.json
and the tearsheet. Paper trading proof of concept, no capital, not investment advice.
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from spl import config as C
from spl.data import fetch_all
from spl.fund import live_run as L
from spl.fund import obs_reporting as RP
from spl.fund import observatory as OB
from spl.fund.market import fetch_aux, load_market

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--asof", default=None)
    ap.add_argument("--root", default=str(L.TR))
    ap.add_argument("--no-report", action="store_true")
    a = ap.parse_args()
    if not a.no_fetch:
        fetch_all(force=True)
        fetch_aux()
    cfg = json.load(open(C.ROOT / "fund" / "config.json"))
    mkt = load_market()
    asof = pd.Timestamp(a.asof) if a.asof else L.completed_asof(mkt)
    root = Path(a.root)
    out = OB.run_all(mkt, cfg, asof, root=root)
    print("ledgers with new rows:", [k for k, v in out.items() if v] or "none (already up to date)")
    if not a.no_report:
        RP.write_summary(root)
        RP.write_tearsheet(root)
