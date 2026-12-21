"""Tracker: live paper NAV, one append-only ledger per strategy and per combiner."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from benchfolio._engine import config as C
from benchfolio._engine.data import stale_fred
from benchfolio._engine.fund import obs_reporting as RP
from benchfolio._engine.fund import observatory as OB
from benchfolio._engine.fund.live_run import completed_asof as L_last_complete
from benchfolio._engine.fund.market import Market, load_market

from .registry import BUILTIN_STRATEGIES, list_combiners


def last_bars(mkt: Market) -> dict[str, str]:
    """Last date of each input that decides which day is complete (printed by the daily job to explain a provider lag)."""
    cols = {t: mkt.adj[t] for t in ("SPY", *C.CRYPTO[:1]) if t in mkt.adj.columns}
    return {k: str(v.dropna().index[-1].date()) for k, v in cols.items() if v.notna().any()}


class Tracker:
    """``Tracker(root).update()`` appends the days since each ledger's last row (idempotent, never edits past rows)."""

    def __init__(self, root: str | Path | None = None, strategies: list[str] | None = None, combiners: list[str] | None = None):
        self.root = Path(root) if root else C.track_record_dir()
        self.strategies = list(strategies or BUILTIN_STRATEGIES)
        self.combiners = list(combiners or list_combiners())

    def config(self) -> dict:
        """Strategies, combiners and portfolio limits tracked by this ledger root."""
        from benchfolio._engine.fund import portfolio as PF
        return {"strategies": self.strategies, "combiners": ["x:" + c for c in self.combiners], "limits": dict(PF.LIMITS)}

    def update(self, asof: str | pd.Timestamp | None = None, market: Market | None = None) -> dict:
        """Append one paper day to every ledger as of ``asof`` (default: last bar); returns rows appended per ledger."""
        mkt = market if market is not None else load_market()
        t = pd.Timestamp(asof) if asof else mkt.adj.index[-1]
        return OB.run_all(mkt, self.config(), t, root=self.root)

    def daily(self, asof: str | pd.Timestamp | None = None, market: Market | None = None, now: pd.Timestamp | None = None) -> dict:
        """Guarded daily step: verify history, check freshness, append, refresh manifest, log. Never writes a row without a new bar.

        One session of provider lag is not an error: the ledgers are appended through the last complete bar and the next run
        catches up. Two or more sessions missing raise ``StaleData`` before anything is written."""
        from . import ops
        self.root.mkdir(parents=True, exist_ok=True)
        try:
            ops.verify_history(self.root)
            mkt = market if market is not None else load_market()
            if market is None:
                print("last bar by input:", last_bars(mkt))
            last = L_last_complete(mkt, now)
            t = pd.Timestamp(asof) if asof else last
            lag = asof is None and ops.check_fresh(last, now) == "lag"      # two or more sessions missing raises StaleData
            out = OB.run_all(mkt, self.config(), t, root=self.root)
            rows = sum(len(v) for v in out.values())
            ops.verify_history(self.root)
            ops.write_manifest(self.root)
            status = "appended" if rows else "noop"
            notes = ["provider lag: appended through the last complete bar"] if lag else []
            old = stale_fred() if market is None else []
            if old:
                notes.append(f"FRED unavailable: cached copy used for {' '.join(old)}")
            ops.log_run(self.root, t.date(), status, "; ".join(notes), rows=rows)
            return {"status": status, "rows": rows, "ledgers": out, "lag": lag}
        except Exception as e:
            ops.log_run(self.root, asof or "", "FAIL", f"{type(e).__name__}: {e}")
            raise

    def nav(self, kind: str, name: str) -> pd.DataFrame:
        """NAV time series of one ledger; ``kind`` is 'strategies' or 'combiners'."""
        return pd.read_csv(self.root / kind / name / "nav.csv", parse_dates=["date"]).set_index("date")

    def summary(self) -> dict:
        """Live summary of every ledger as a JSON-serialisable dict."""
        return json.loads(json.dumps(RP.write_summary(self.root), default=float))
