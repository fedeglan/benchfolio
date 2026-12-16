"""Leaderboard: one table of strategies and combiners, as markdown or a PNG snapshot."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from benchfolio._engine import config as C

from .backtest import BacktestResult


class Leaderboard:
    """Ranked results table (Sharpe, paired p-value vs 1/N, Deflated Sharpe, drawdown, turnover) with optional subperiod Sharpes."""
    def __init__(self, table: pd.DataFrame, subperiods: dict | None = None):
        self.table = table.copy()
        self.subperiods = subperiods or {}

    @classmethod
    def from_result(cls, res: BacktestResult) -> Leaderboard:
        return cls(res.table)

    @classmethod
    def published(cls) -> Leaderboard:
        """The frozen round-5 results shipped with the repository (one walk-forward over the full history)."""
        lb = json.loads((C.reports_dir() / "round5" / "leaderboard.json").read_text())
        t = pd.DataFrame(lb["results"]).T.assign(kind="combiner")
        st = pd.DataFrame(json.loads((C.reports_dir() / "round5" / "strategies.json").read_text())).T.assign(kind="strategy")
        return cls(pd.concat([t, st]), lb["subperiods"])

    def ranked(self, kind: str = "combiner") -> pd.DataFrame:
        """Rows of one kind ('combiner' or 'strategy'), best net Sharpe first."""
        t = self.table[self.table["kind"] == kind]
        return t.sort_values("sharpe", ascending=False)

    COLUMNS = [("sharpe", "Sharpe"), ("p_vs_EW", "p vs 1/N"), ("dsr", "DSR"), ("mcs_p", "MCS p"), ("ann_vol", "Realised vol"),
               ("vm.ann_return", "Return @10% vol"), ("vm.max_dd", "Max DD @10% vol"), ("vm.turnover", "Turnover @10% vol (x NAV/yr)"),
               ("vm.cost_drag", "Cost drag @10% vol"), ("enb", "Eff. bets"), ("div_ratio", "Div. ratio"), ("sharpe_2x_cost", "Sharpe 2x cost")]
    PERCENT = {"ann_vol", "vm.ann_return", "vm.max_dd", "vm.cost_drag"}

    def _flat(self, kind: str) -> pd.DataFrame:
        t = self.ranked(kind)
        out = {}
        for key, _ in self.COLUMNS:
            if "." in key:
                outer, inner = key.split(".")
                if outer in t:
                    out[key] = [v.get(inner) if isinstance(v, dict) else None for v in t[outer]]
            elif key in t:
                out[key] = list(t[key])
        return pd.DataFrame(out, index=t.index).astype(float)

    def to_markdown(self, kind: str = "combiner") -> str:
        """Markdown table of the ranked rows. Return, drawdown, turnover and cost are stated at a common 10% volatility, so
        rows are comparable at equal risk; the realised volatility of each row is shown next to them."""
        t = self._flat(kind)
        labels = dict(self.COLUMNS)
        head = "| name | " + " | ".join(labels[c] for c in t.columns) + " |\n|" + "---|" * (len(t.columns) + 1)

        def fmt(c, v):
            return "" if pd.isna(v) else (f"{v:.1%}" if c in self.PERCENT else f"{v:.2f}")
        return head + "\n" + "\n".join(f"| {i} | " + " | ".join(fmt(c, v) for c, v in r.items()) + " |" for i, r in t.iterrows())

    def plot(self, path: str | Path) -> Path:
        """Write a bar chart of net Sharpe with 95% bootstrap intervals and the 1/N level; returns the path."""
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        t = self.ranked("combiner")
        fig, ax = plt.subplots(figsize=(8, 4.2))
        x = list(range(len(t)))
        sh = t["sharpe"].astype(float)
        ax.bar(x, sh, 0.6, label="net Sharpe, full walk-forward")
        if "ci" in t:
            lo = [c[0] if isinstance(c, (list, tuple)) else float("nan") for c in t["ci"]]
            hi = [c[1] if isinstance(c, (list, tuple)) else float("nan") for c in t["ci"]]
            sh_a = sh.to_numpy(dtype=float)
            yerr = np.vstack([sh_a - np.asarray(lo, dtype=float), np.asarray(hi, dtype=float) - sh_a])
            ax.errorbar(x, sh_a, yerr=yerr, fmt="none", ecolor="k", lw=0.8, capsize=2, label="95% CI")
        if "EW" in t.index:
            ew_sharpe = float(t["sharpe"].loc["EW"])  # type: ignore[arg-type]  # pandas-stubs: .loc[label] scalar typed as a wide union
            ax.axhline(ew_sharpe, color="C3", ls="--", lw=0.8, label="1/N")
        ax.set_xticks(x)
        ax.set_xticklabels(t.index, rotation=60, fontsize=8)
        ax.axhline(0, color="k", lw=0.6)
        ax.set_ylabel("net Sharpe")
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
        ax.set_title("benchFolio leaderboard: 16 combiners over the strategy catalogue (paper, simulated)")
        fig.tight_layout()
        fig.savefig(path, dpi=130)
        plt.close(fig)
        return Path(path)
