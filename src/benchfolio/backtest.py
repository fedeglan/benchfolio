"""Walk-forward backtest of strategies (each run alone) and combiners (over the strategy book)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from spl import metrics as M
from spl.fund import engine as E
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from spl.fund.market import Market, load_market

from .config import Config
from .registry import BUILTIN_STRATEGIES, list_combiners


class Backtest:
    """Run strategies and combiners through the same overlay (vol target, caps, costs).

    ``bt = Backtest(); res = bt.run(); res.table``. Combiners trade the strategy ``book`` (default: the 15 built-ins).
    """

    def __init__(self, config: Config | None = None, market: Market | None = None, book: list[str] | None = None):
        self.cfg = (config or Config()).apply()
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
        r = sim.loc[a:]
        m = E.monthly(r["net"])
        lo, hi = M.bootstrap_sharpe_ci(m.values, seed=self.cfg.seed) if len(m) >= 12 else (np.nan, np.nan)
        out = {"sharpe": M.sharpe(m), "ci_lo": lo, "ci_hi": hi, "ann_return": M.ann_return(m), "ann_vol": M.ann_vol(m),
               "max_dd": M.max_drawdown(m), "turnover": float(r["turnover"].mean() * 252), "months": int(len(m)), "_m": m}
        if sim2 is not None:
            out["sharpe_2x_cost"] = M.sharpe(E.monthly(sim2.loc[a:, "net"]))
        return out

    def run(self, strategies: list[str] | None = None, combiners: list[str] | None = None) -> BacktestResult:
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
        table.index = [i.split(":", 1)[1] for i in table.index]
        return BacktestResult(table)


class BacktestResult:
    def __init__(self, table: pd.DataFrame):
        self.table = table

    def combiners(self) -> pd.DataFrame:
        return self.table[self.table["kind"] == "combiner"].drop(columns="kind")

    def strategies(self) -> pd.DataFrame:
        return self.table[self.table["kind"] == "strategy"].drop(columns="kind")

    def save(self, path: str) -> None:
        self.table.to_json(path, orient="index", indent=1)
