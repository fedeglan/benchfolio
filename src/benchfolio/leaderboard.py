"""Leaderboard: one table of strategies and combiners, as markdown or a PNG snapshot."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from spl import config as C

from .backtest import BacktestResult

R4 = C.ROOT / "reports" / "round4"


class Leaderboard:
    def __init__(self, table: pd.DataFrame, holdout: dict | None = None):
        self.table = table.copy()
        self.holdout = holdout or {}

    @classmethod
    def from_result(cls, res: BacktestResult) -> Leaderboard:
        return cls(res.table)

    @classmethod
    def published(cls) -> Leaderboard:
        """The frozen round-4 results shipped with the repository (2008-2022 walk-forward, holdout 2023+)."""
        ins = json.loads((R4 / "leaderboard_in_sample.json").read_text())["results"]
        ho = json.loads((R4 / "holdout_result.json").read_text())
        t = pd.DataFrame(ins).T.assign(kind="combiner")
        st = pd.DataFrame(json.loads((R4 / "strategies_in_sample.json").read_text())).T.assign(kind="strategy")
        t = pd.concat([t, st])
        t["holdout_sharpe"] = [ho["combiners"].get(i, {}).get("holdout", {}).get("sharpe") if k == "combiner"
                               else ho["strategies"].get(i, {}).get("holdout", {}).get("sharpe")
                               for i, k in zip(t.index, t["kind"])]
        return cls(t)

    def ranked(self, kind: str = "combiner") -> pd.DataFrame:
        t = self.table[self.table["kind"] == kind]
        return t.sort_values("sharpe", ascending=False)

    def to_markdown(self, kind: str = "combiner") -> str:
        cols = [c for c in ["sharpe", "p_vs_EW", "dsr", "max_dd", "turnover", "sharpe_2x_cost", "holdout_sharpe"] if c in self.table]
        t = self.ranked(kind)[cols].astype(float).round(2)
        head = "| name | " + " | ".join(cols) + " |\n|" + "---|" * (len(cols) + 1)
        return head + "\n" + "\n".join(f"| {i} | " + " | ".join("" if pd.isna(v) else f"{v:.2f}" for v in r) + " |" for i, r in t.iterrows())

    def plot(self, path: str | Path) -> Path:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        t = self.ranked("combiner")
        fig, ax = plt.subplots(figsize=(8, 4.2))
        x = range(len(t))
        ax.bar([i - 0.2 for i in x], t["sharpe"].astype(float), 0.4, label="walk-forward 2008-2022")
        if "holdout_sharpe" in t:
            ax.bar([i + 0.2 for i in x], t["holdout_sharpe"].astype(float), 0.4, label="holdout 2023+ (contaminated)")
        ax.set_xticks(list(x)); ax.set_xticklabels(t.index, rotation=60, fontsize=8)
        ax.axhline(0, color="k", lw=0.6); ax.set_ylabel("net Sharpe"); ax.legend(fontsize=8); ax.grid(alpha=0.3)
        ax.set_title("benchFolio leaderboard: 16 combiners over 15 strategies (paper, simulated)")
        fig.tight_layout(); fig.savefig(path, dpi=130); plt.close(fig)
        return Path(path)
