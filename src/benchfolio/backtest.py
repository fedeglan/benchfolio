"""Walk-forward backtest of strategies (each run alone) and combiners (over the strategy book)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from benchfolio._engine import metrics as M
from benchfolio._engine.fund import engine as E
from benchfolio._engine.fund import portfolio as PF
from benchfolio._engine.fund import sleeves as S
from benchfolio._engine.fund.market import Market, load_market

from .config import Config
from .registry import BUILTIN_STRATEGIES, list_combiners


class Backtest:
    """Run strategies and combiners through the same overlay (vol target, caps, costs).

    ``bt = Backtest(); res = bt.run(); res.table``. Combiners trade the strategy ``book`` (default: the built-in catalogue (BUILTIN_STRATEGIES)).
    """

    def __init__(self, config: Config | None = None, market: Market | None = None, book: list[str] | None = None):
        self.cfg = config or Config()
        self.mkt = market if market is not None else load_market()
        if self.cfg.end:
            self.mkt = self.mkt.truncate(self.cfg.end)
        self.book = book or list(BUILTIN_STRATEGIES)
        self._targets: dict[str, pd.DataFrame] = {}

    def _tg(self, names: list[str]) -> dict:
        for n in names:
            if n not in self._targets:
                self._targets[n] = S.by_name(n).targets(self.mkt)
        return {n: self._targets[n] for n in names}

    def _stats(self, sim: pd.DataFrame, sim2: pd.DataFrame | None) -> dict:
        a = pd.Timestamp(self.cfg.start)
        r: pd.DataFrame = sim.loc[a:]  # type: ignore[misc]
        m = E.monthly(r["net"])  # type: ignore[arg-type]
        lo, hi = M.bootstrap_sharpe_ci(m.values, seed=self.cfg.seed) if len(m) >= 12 else (np.nan, np.nan)
        out = {"sharpe": M.sharpe(m), "ci_lo": lo, "ci_hi": hi, "ann_return": M.ann_return(m), "ann_vol": M.ann_vol(m),
               "max_dd": M.max_drawdown(m), "turnover": float(r["turnover"].mean() * 252), "months": int(len(m)), "_m": m}
        if sim2 is not None:
            out["sharpe_2x_cost"] = M.sharpe(E.monthly(sim2.loc[a:, "net"]))  # type: ignore[index, arg-type, misc]
        return out

    def run(self, strategies: list[str] | None = None, combiners: list[str] | None = None) -> BacktestResult:
        """Walk-forward backtest of the given strategies and combiners (default: all registered); returns a BacktestResult."""
        with self.cfg.using():
            return self._run(strategies, combiners)

    def _run(self, strategies: list[str] | None, combiners: list[str] | None) -> BacktestResult:
        strategies = list(self.book if strategies is None else strategies)
        combiners = list_combiners() if combiners is None else list(combiners)
        tg = self._tg(sorted(set(strategies) | set(self.book)))
        rows: dict[str, dict] = {}
        for n in strategies:
            fr = PF.build_fund(self.mkt, [n], "SOLO", sleeve_targets={n: tg[n]})
            sim, _, _ = PF.simulate_fund(self.mkt, fr)
            rows[f"strategy:{n}"] = {"kind": "strategy", **self._stats(sim, None)}
        for c in combiners:
            fr = PF.build_fund(self.mkt, self.book, "x:" + c, sleeve_targets={n: tg[n] for n in self.book})
            sim, _, _ = PF.simulate_fund(self.mkt, fr)
            sim2, _, _ = PF.simulate_fund(self.mkt, fr, cost_mult=2.0)
            rows[f"combiner:{c}"] = {"kind": "combiner", **self._stats(sim, sim2)}
        base = rows.get("combiner:EW")
        for k, v in rows.items():
            if base is not None and v["kind"] == "combiner" and k != "combiner:EW":
                d, _, p = M.paired_bootstrap_sharpe_diff(v["_m"].values, base["_m"].values, seed=self.cfg.seed)
                v.update({"diff_vs_EW": d, "p_vs_EW": p})
        for v in rows.values():
            v.pop("_m")
        table = pd.DataFrame(rows).T
        table.index = pd.Index([i.split(":", 1)[1] for i in table.index])
        return BacktestResult(table)


class BacktestResult:
    """Table of backtest statistics, one row per strategy or combiner."""
    def __init__(self, table: pd.DataFrame):
        self.table = table

    def combiners(self) -> pd.DataFrame:
        """Rows for combiners only."""
        return self.table[self.table["kind"] == "combiner"].drop(columns="kind")

    def strategies(self) -> pd.DataFrame:
        """Rows for strategies only."""
        return self.table[self.table["kind"] == "strategy"].drop(columns="kind")

    def save(self, path: str) -> None:
        """Write the table to ``path`` as JSON."""
        self.table.to_json(path, orient="index", indent=1)
