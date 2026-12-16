"""Generate docs/universe.md, docs/strategies.md, docs/img/leaderboard.png and the correlation figures from reports/round5."""
import json
import pickle
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.cluster.hierarchy import dendrogram, leaves_list, linkage
from scipy.spatial.distance import squareform

from benchfolio._engine import config as C
from benchfolio._engine.fund.catalogue import CATALOGUE, card, families
from benchfolio._engine.fund.market import load_market
from benchfolio.leaderboard import Leaderboard

R5, FIG, DOCS = C.reports_dir() / "round5", C.reports_dir() / "figures", C.home() / "docs"

if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    (DOCS / "img").mkdir(exist_ok=True)
    mkt = load_market()
    # universe with inception dates (no backfill)
    first = mkt.adj.apply(lambda s: s.first_valid_index())
    rows = ["# Universe and inception dates", "", "Free daily data only (yfinance adjusted closes, FRED, CBOE VIX/VIX3M). Nothing is backfilled: each instrument enters the "
            "catalogue on its own first trading day, and a strategy needs 252 days of history for an instrument before using it.", "",
            "| Ticker | Class | First bar |", "|---|---|---|"]
    meta = {**{t.ticker: t.group for t in C.UNIVERSE}, **{k: v[0] for k, v in C.AUX_META.items()}}
    for t in sorted(first.index, key=lambda k: (first[k], k)):
        rows.append(f"| {t} | {meta.get(t, '')} | {first[t].date()} |")
    rows += ["", f"Last bar: {mkt.adj.index[-1].date()}. Survivorship: the ETFs listed are those alive today; funds closed earlier are absent."]
    (DOCS / "universe.md").write_text("\n".join(rows) + "\n")
    # strategy cards by family
    st = json.loads(Path(R5 / "strategies.json").read_text())
    L = ["# Strategy catalogue", "", f"{len(CATALOGUE)} strategies in {len(families())} families; variants are listed under their parent and are not distinct ideas. "
         "Each strategy uses fixed literature-default parameters and no per-strategy tuning. Cards are generated from `benchfolio/_engine/fund/catalogue.py` and the strategy classes.", ""]
    for fam, names in families().items():
        L += [f"## {fam.replace('_', ' ')}", ""]
        for n in names:
            c = card(n)
            v = f" (variant of `{c['variant_of']}`)" if c["variant_of"] else ""
            L += [f"### `{n}`{v}", f"- **Rule:** {c['rule']}", f"- **Citation:** {c['citation']}", f"- **Rationale:** {c['rationale']}",
                  f"- **Universe / data:** {c['data']}", f"- **Failure modes:** {c['failure_modes']}",
                  f"- **Full walk-forward Sharpe:** {st[n]['sharpe']:.2f} (95% CI {st[n]['ci'][0]:.2f} to {st[n]['ci'][1]:.2f}), max drawdown {st[n]['max_dd']:.1%}", ""]
    L += ["## Not built", "", "Overnight drift and FOMC drift (need open prices and a verified FOMC calendar), country CAPE and PPP (no free point-in-time series), "
          "equity dividend-yield carry and commodity futures carry (no point-in-time yields or futures curves in free data)."]
    (DOCS / "strategies.md").write_text("\n".join(L) + "\n")
    # leaderboard figure
    Leaderboard.published().plot(DOCS / "img" / "leaderboard.png")
    # clustered correlation heatmap and dendrogram
    cm = pd.read_csv(R5 / "strategy_corr.csv", index_col=0).fillna(0.0)
    dist = np.sqrt(0.5 * (1 - cm.clip(-1, 1)))
    d = squareform(dist.values, checks=False)
    Z = linkage(d, "average")
    order = leaves_list(Z)
    cc = cm.iloc[order, order]
    fig, ax = plt.subplots(figsize=(9, 8))
    im = ax.imshow(cc.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cc))); ax.set_xticklabels(cc.columns, rotation=90, fontsize=6)
    ax.set_yticks(range(len(cc))); ax.set_yticklabels(cc.index, fontsize=6)
    fig.colorbar(im, ax=ax, shrink=0.7); ax.set_title("Strategy correlations (monthly net returns, clustered)")
    fig.tight_layout(); fig.savefig(FIG / "strategy_corr_clustered.png", dpi=110); plt.close(fig)
    fig, ax = plt.subplots(figsize=(8, 9))
    dendrogram(Z, labels=list(cm.index), orientation="left", leaf_font_size=7, ax=ax)
    ax.set_title("Hierarchical clustering of strategies (distance = sqrt((1-rho)/2))")
    fig.tight_layout(); fig.savefig(FIG / "strategy_dendrogram.png", dpi=110); plt.close(fig)
    # effective bets of the catalogue (equal weight) and NAV of flagship vs 1/N
    lb = json.loads(Path(R5 / "leaderboard.json").read_text())
    enb = float(lb["catalogue_enb"]["enb"])          # same definition as the combiner table (allocators3.enb_and_dr)
    Path(R5 / "catalogue_enb.json").write_text(json.dumps({"effective_bets_equal_weight": enb, "n_strategies": len(cm)}))
    cache = pickle.loads(Path(R5 / "_cache.pkl").read_bytes())
    fl = lb["flagship"]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    for n, lab in [(fl, f"flagship {fl}"), ("EW", "1/N")]:
        r = cache["sims"][n][0].loc[lb["window"][0]:, "net"]
        (1 + r).cumprod().plot(ax=ax, label=lab)
    ax.legend(); ax.grid(alpha=.3); ax.set_title("Walk-forward NAV (excess of cash)")
    fig.tight_layout(); fig.savefig(FIG / "backtest_nav.png", dpi=110); plt.close(fig)
    print("docs written; catalogue ENB", round(enb, 1))
