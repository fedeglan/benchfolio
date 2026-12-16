"""Write README.md with every number read from reports/round5 (nothing typed by hand)."""
import json

import pandas as pd

from spl import config as C
from spl.fund.catalogue import CATALOGUE, DISTINCT, PARENT, families

R5 = C.ROOT / "reports" / "round5"
f2 = lambda x: f"{x:.2f}"


def render() -> str:
    """Return the README text; every number is read from reports/round5."""
    lb = json.load(open(R5 / "leaderboard.json"))
    st = json.load(open(R5 / "strategies.json"))
    enb = json.load(open(R5 / "catalogue_enb.json"))
    res, sub = lb["results"], lb["subperiods"]
    r = pd.DataFrame(res).T.astype({"sharpe": float, "p_vs_EW": float, "dsr": float, "enb": float})
    top = r.sort_values("sharpe", ascending=False).head(5)
    ew, fl = res["EW"], lb["flagship"]
    sps = pd.Series({k: v["sharpe"] for k, v in st.items()})
    n_pos, n_mcs = int((sps > 0).sum()), sum(1 for v in res.values() if v["in_mcs90"])
    fam = {k: len(v) for k, v in families().items()}
    best_s = sps.sort_values(ascending=False).head(3)
    better = [n for n, v in res.items() if n != "EW" and v["p_vs_EW"] < 0.10 and v["diff_vs_EW"] > 0]
    worse = [n for n, v in res.items() if n != "EW" and v["p_vs_EW"] < 0.10 and v["diff_vs_EW"] < 0]
    verdict = "No combiner beats 1/N with statistical significance." if not better else f"{', '.join(better)} beat(s) 1/N at p < 0.10."
    sigtxt = (f"{len(worse)} combiners differ significantly from 1/N (p < 0.10), all of them for the worse ({', '.join(worse)})." if worse and not better
              else f"Significant differences from 1/N (p < 0.10): better {better or 'none'}, worse {worse or 'none'}.")
    lines = [f"| {n} | {f2(v['sharpe'])} ({f2(v['ci'][0])} to {f2(v['ci'][1])}) | {'-' if n == 'EW' else f2(v['p_vs_EW'])} | {f2(v['dsr'])} | {v['mcs_p']:.2f} | "
             f"{'yes' if v['in_mcs90'] else 'no'} | {v['max_dd']:.1%} | {f2(v['sharpe_2x_cost'])} |" for n, v in
             sorted(res.items(), key=lambda kv: -kv[1]["sharpe"])]
    cols = ["EW", "ERC", fl.split(":")[1] if ":" in fl else fl]
    cols = list(dict.fromkeys(cols + [top.index[0]]))
    subrows = [f"| {lab} | " + " | ".join(f2(d[c]) for c in cols) + f" | {f2(d['_strategies_median'])} |" for lab, d in sub.items()]
    famrows = [f"| {k.replace('_', ' ')} | {v} | " + ", ".join(f"`{n}`" for n in families()[k] if PARENT[n] is None) + " |" for k, v in fam.items()]
    t = f"""# benchFolio: {len(CATALOGUE)} classic systematic strategies, tracked live, and 16 ways to combine them

**benchFolio** (Benchmark Portfolio) tracks {len(CATALOGUE)} published systematic strategies ({len(DISTINCT)} distinct ideas, the rest declared variants) on open data,
each as its own paper NAV, and benchmarks 16 portfolio-construction methods (1/N, ERC, HRP, Ledoit-Wolf MV, Black-Litterman, CVaR, Wasserstein-robust, online
learners, gradient boosting, an end-to-end Sharpe policy, a regime model) against each other. The whole history is evaluated as one walk-forward, with
honest statistics (bootstrap CIs, paired tests against 1/N, Deflated Sharpe, Model Confidence Set).

> **Proof of concept: paper trading, no capital, not investment advice.** Open data only, clean-room, every number from code with seed 42.

![leaderboard](docs/img/leaderboard.png)

## Quickstart

```bash
pip install -e .            # Python >= 3.11 (package name: benchfolio)
benchfolio leaderboard      # published results, no download needed
benchfolio fetch            # prices (Yahoo Finance), macro series (FRED) and VIX (CBOE)
benchfolio list             # registered strategies and combiners
```

Other commands: `benchfolio backtest [--strategies ...] [--combiners ...]`, `benchfolio daily` (append one paper day to every ledger, guarded and idempotent), `benchfolio verify`
(append-only check), `benchfolio report` (tearsheet and `track_record/summary.json`). Settings live in [benchfolio.toml](benchfolio.toml).
Python API: `Strategy`, `Combiner`, `register_strategy`, `register_combiner`, `Backtest`, `Leaderboard`, `Tracker`; see [docs/extending.md](docs/extending.md).
`make round5` recomputes the full leaderboard (tens of minutes), `make docs5` the docs and figures, `make leaderboard` prints it.

## Result, stated plainly

**One walk-forward, {lb['window'][0]} to {lb['window'][1]} ({top['sharpe'].size and res['EW']['n_months']} months, from the first month with at least 20 strategies having 36 months of history).**
{verdict} The best Sharpe is {top.index[0]} at {f2(top['sharpe'].iloc[0])} against {f2(ew['sharpe'])} for 1/N (paired-bootstrap p = {f2(top['p_vs_EW'].iloc[0]) if top.index[0] != 'EW' else '-'});
{sigtxt} The Deflated Sharpe with {lb['n_trials']} trials is at most {f2(r['dsr'].max())} for any combiner.
The Model Confidence Set at 90% keeps {n_mcs} of 16 combiners, so the data cannot separate most of them. {n_pos} of {len(CATALOGUE)} strategies have a positive net Sharpe on their own;
the three best are {', '.join(f'`{n}` ({f2(v)})' for n, v in best_s.items())}.
The catalogue is not as diversified as its size suggests: the effective number of bets of the 1/N portfolio is {f2(ew['enb'])} (principal-component entropy) and the catalogue's
correlation matrix has {enb['effective_bets_equal_weight_correlation_pca']:.1f} effective bets for {enb['n_strategies']} strategies.
The flagship, chosen by a rule fixed before any round-5 backtest (default ERC; switch only if score >= ERC + 0.10 and paired p < 0.10 versus ERC; score = Sharpe - 0.02 x turnover),
is **{fl}**. It qualified because ERC scored low here, not because it beats 1/N (p = {f2(res[fl.split(':')[-1]]['p_vs_EW'])}).

Top five by net Sharpe (full table below):

| Combiner | Sharpe | p vs 1/N | DSR | MCS p |
|---|---|---|---|---|
""" + "\n".join(f"| {n} | {f2(v['sharpe'])} | {f2(v['p_vs_EW']) if n != 'EW' else '-'} | {f2(v['dsr'])} | {v['mcs_p']:.2f} |" for n, v in top.iterrows()) + f"""

### Full combiner table

| Combiner | Sharpe (95% CI) | p vs 1/N | DSR (N={lb['n_trials']}) | MCS p | In 90% MCS | Max DD | Sharpe at 2x cost |
|---|---|---|---|---|---|---|---|
""" + "\n".join(lines) + f"""

### Robustness by subperiod (descriptive)

The same walk-forward, cut into 5-year blocks and a recent-period block (2023+). Nothing is re-fitted per block and no block is used to choose anything.

| Period | {' | '.join(cols)} | median strategy |
|---|{'---|' * (len(cols) + 1)}
""" + "\n".join(subrows) + f"""

## Design

- Daily adjusted closes for ETFs, FX, crypto and the VIX complex, excess of cash. A decision at close d is filled at close d+1; P&L on day t uses positions held from t-1.
- Costs by bucket (one-way bps), borrow 50 bps/yr on shorts, netting across strategies before trading.
- Every strategy runs alone through the same overlay as the combiners: 10% volatility target (monthly re-estimate, scale 0.25-2.0), gross <= 3, net -0.5..1.5, per-asset <= 0.5, class limits.
- **No train/test split.** Strategies are rules with fixed literature-default parameters; nothing is fitted on the sample. Every learning combiner (GBM, E2E, EG, ONS, HMM, BL, NCO, shrinkage, DRO) estimates only from
  data available at each rebalance (expanding window; GBM and E2E refit every 12 months with a 2-month purge). The audit is in [docs/audit.md](docs/audit.md); a look-ahead test runs for every registered strategy and combiner.
- Combiners see only strategy net returns up to the allocation date. Eligibility: >= 36 months. Cap max(15%, 1/n). Covariance: own volatilities, pairwise correlations, PSD clip, 30% shrinkage.
- Universe: free data only; each ETF enters on its own inception date, nothing backfilled ([docs/universe.md](docs/universe.md)).
- Pre-registered in `prereg/round5/` before any round-5 backtest: catalogue, window rule, flagship rule, trial count ({lb['n_trials']}), MCS specification.

## Strategy catalogue ({len(CATALOGUE)})

Family, strategy, variant. Cards (rule, citation, rationale, data, failure modes): [docs/strategies.md](docs/strategies.md).

| Family | Count | Distinct strategies |
|---|---|---|
""" + "\n".join(famrows) + f"""

Variants: {', '.join(f'`{n}` of `{p}`' for n, p in PARENT.items() if p)}. Not built, and why: overnight and FOMC drift (no open prices or verified FOMC calendar), country CAPE/PPP, dividend-yield carry and futures carry (no free point-in-time data).

## Combiners (16)

Cards: [docs/combiners.md](docs/combiners.md).

| Name | Method | Reference |
|---|---|---|
| EW | 1/N equal weight | DeMiguel-Garlappi-Uppal 2009 |
| IV | Inverse volatility | Standard risk-based baseline |
| ERC | Equal risk contribution | Maillard-Roncalli-Teiletche 2010 |
| HRP | Hierarchical risk parity | Lopez de Prado 2016 |
| NCO | Nested clustered optimisation, Marchenko-Pastur denoising | Lopez de Prado 2019; Marchenko-Pastur 1967 |
| LW_MV | Mean-variance with Ledoit-Wolf shrinkage | Ledoit-Wolf 2004 |
| MV | Shrunk mean-variance (round 3) | Markowitz 1952, shrinkage as in LW_MV |
| BL | Black-Litterman with trailing-12m momentum views | Black-Litterman 1992 |
| CVAR | CVaR(95%) minimisation, LP over 120 monthly scenarios | Rockafellar-Uryasev 2000 |
| MDP | Maximum diversification | Choueifaty-Coignard 2008 |
| DRO | Wasserstein-robust expected-loss form (not full DRO-CVaR) | Mohajerin Esfahani-Kuhn 2018 |
| EG | Exponentiated gradient (online learning) | Helmbold-Schapire-Singer-Warmuth 1998 |
| ONS | Online Newton step | Agarwal-Hazan-Kale-Schapire 2006 |
| GBM | Gradient-boosting meta-allocator, purged/embargoed refit, tilts ERC | Lopez de Prado 2018; Friedman 2001 |
| E2E | End-to-end Sharpe-trained linear softmax policy (numpy Adam) | Zhang-Zohren-Roberts 2020 |
| HMM | Two-component Gaussian-mixture regime allocator | Hamilton 1989; Ang-Bekaert 2002 |

Correlations and clustering: ![corr](reports/figures/strategy_corr_clustered.png) ![dendrogram](reports/figures/strategy_dendrogram.png)

## Live record

`track_record/` holds one append-only ledger per strategy and per combiner, counted from each ledger's inception date. Backtest and live numbers are separate evidence and are never combined.
The daily GitHub workflow is written and tested but not active; see [docs/operations.md](docs/operations.md).

## History

Rounds 1 to 4 (a single gate, then three expansions of the strategy set) are kept in [docs/research-log.md](docs/research-log.md); their pre-registrations and reports remain under `prereg/` and `reports/`.

## Limitations

- The strategy set, the universe and several design choices were made after seeing results of earlier rounds (see the research log), so the full-history numbers carry selection effects. They are covered only partly by the trial count ({lb['n_trials']}), which may still understate the real search. The flagship is selected on the same history it is reported on. The live record is the only evidence free of both effects, and it is short.
- ETF universe has survivorship (funds closed earlier are absent); value strategies use price-reversal proxies, not valuations; crypto has a short history (2015+) and survivorship; shorts are assumed borrowable at 50 bps.
- tail_hedge (VIXY, from 2011) decays by construction. Several catalogue strategies have negative Sharpe over this history and are kept: nothing was removed after the results.
- DRO is the Wasserstein expected-loss form, not full DRO-CVaR. No drawdown-constrained optimiser, no nonlinear shrinkage. E2E and ONS are simple versions with pre-registered hyperparameters.
- Fills at next close, daily ETF data, assumed costs; no market impact model. The most recent bar may be provisional.

## Reproduce

```bash
pip install -e .
benchfolio fetch
make round5     # PYTHONPATH=src python scripts/run_round5.py  (reports/round5/)
make docs5      # docs/strategies.md, docs/universe.md, figures
python scripts/make_readme.py
```
"""
    return t


def main() -> None:
    (C.ROOT / "README.md").write_text(render())


if __name__ == "__main__":
    main()
