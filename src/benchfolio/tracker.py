"""Tracker: live paper NAV, one append-only ledger per strategy and per combiner."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from spl import config as C
from spl.fund import obs_reporting as RP
from spl.fund import observatory as OB
from spl.fund.market import Market, load_market

from .registry import BUILTIN_STRATEGIES, list_combiners


class Tracker:
    """``Tracker(root).update()`` appends the days since each ledger's last row (idempotent, never edits past rows)."""

    def __init__(self, root: str | Path | None = None, strategies: list[str] | None = None, combiners: list[str] | None = None):
        self.root = Path(root) if root else C.ROOT / "track_record"
        self.strategies = list(strategies or BUILTIN_STRATEGIES)
        self.combiners = list(combiners or list_combiners())

    def config(self) -> dict:
        from spl.fund import portfolio as PF
        return {"strategies": self.strategies, "combiners": ["x:" + c for c in self.combiners], "limits": dict(PF.LIMITS)}

    def update(self, asof: str | pd.Timestamp | None = None, market: Market | None = None) -> dict:
        mkt = market if market is not None else load_market()
        t = pd.Timestamp(asof) if asof else mkt.adj.index[-1]
        return OB.run_all(mkt, self.config(), t, root=self.root)

    def nav(self, kind: str, name: str) -> pd.DataFrame:
        return pd.read_csv(self.root / kind / name / "nav.csv", parse_dates=["date"]).set_index("date")

    def summary(self) -> dict:
        return json.loads(json.dumps(RP.write_summary(self.root), default=float))
