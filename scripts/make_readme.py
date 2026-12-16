"""Write README.md with every number read from reports/round5 (nothing typed by hand)."""
import json
from pathlib import Path

import pandas as pd

from benchfolio._engine import config as C
from benchfolio._engine.fund.catalogue import CATALOGUE, DISTINCT, PARENT, families

R5 = C.reports_dir() / "round5"
def f2(x):
    return f"{x:.2f}"


def render() -> str:
    """Return the README text; every number is read from reports/round5."""
    lb = json.loads(Path(R5 / "leaderboard.json").read_text())
    st = json.loads(Path(R5 / "strategies.json").read_text())
    res, sub, ds = lb["results"], lb["subperiods"], lb["dsr_spec"]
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
             f"{'yes' if v['in_mcs90'] else 'no'} | {v['ann_vol']:.1%} | {v['vm']['ann_return']:.1%} | {v['vm']['max_dd']:.1%} | {v['vm']['turnover']:.1f} | {v['vm']['cost_drag']:.2%} | {v['enb']:.1f} | {v['div_ratio']:.1f} | {f2(v['sharpe_2x_cost'])} |" for n, v in
             sorted(res.items(), key=lambda kv: -kv[1]["sharpe"])]
    cols = ["EW", "ERC", fl.split(":")[1] if ":" in fl else fl]
    cols = list(dict.fromkeys(cols + [top.index[0]]))
    subrows = [f"| {lab} | " + " | ".join(f2(d[c]) for c in cols) + f" | {f2(d['_strategies_median'])} |" for lab, d in sub.items()]
    famrows = [f"| {k.replace('_', ' ')} | {v} | " + ", ".join(f"`{n}`" for n in families()[k] if PARENT[n] is None) + " |" for k, v in fam.items()]
    t = f"""# benchFolio: {len(CATALOGUE)} classic systematic strategies on a paper tracker, and 16 ways to combine them

**benchFolio** (Benchmark Portfolio) evaluates {len(CATALOGUE)} published systematic strategies ({len(DISTINCT)} distinct ideas, the rest declared variants) on open data,
each as its own paper NAV (backtest, plus a paper tracker whose record starts at its first scheduled run), and benchmarks 16 portfolio-construction methods (1/N, ERC, HRP, Ledoit-Wolf MV, Black-Litterman, CVaR, Wasserstein-robust, online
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
{sigtxt} The Deflated Sharpe of the combiner family ({ds['combiner_family']['n_trials']} trials, variance of that family) is at most {f2(r['dsr'].max())} for any combiner.
The Model Confidence Set at 90%, run on volatility-matched returns so that leverage is not rewarded, keeps {n_mcs} of 16 combiners; on raw returns it would keep {lb['mcs_raw_returns']['retained']}. {n_pos} of {len(CATALOGUE)} strategies have a positive net Sharpe on their own;
the three best are {', '.join(f'`{n}` ({f2(v)})' for n, v in best_s.items())}.
Diversification of the 1/N book (time-averaged weights, shrunk covariance of strategy returns, [docs/stats.md](docs/stats.md)): average pairwise correlation {f2(ew['avg_pair_corr'])},
diversification ratio {f2(ew['div_ratio'])} (weighted average volatility over portfolio volatility), effective number of bets {f2(ew['enb'])} by minimum torsion
(Meucci-Santangelo-Deguest 2015), out of {ew['n_sleeves']} strategies. Equal capital is not equal risk: ERC spreads risk more evenly, with {f2(res['ERC']['enb'])} effective bets.
The flagship follows a rule committed before the run it governs (local git timestamps, not externally verified): default ERC; switch only if score >= ERC + 0.10 and paired p < 0.10 versus ERC and the Sharpe difference is positive (score = Sharpe - 0.02 x turnover). The sign condition was added after seeing a run in which the literal rule picked a combiner significantly worse than ERC (see `protocols/round5/AMENDMENT.md`, item 14). The flagship is
**{fl}**. {('No combiner met the switch condition, so the default stands' + (f"; without the sign condition {', '.join(lb['qualifiers_without_sign_condition'])} would have qualified while having a lower Sharpe than ERC" if lb.get('qualifiers_without_sign_condition') else '')) if not lb['qualifiers'] else 'It met the switch condition'}; it is not claimed to beat 1/N (p = {f2(res[fl.split(':')[-1]]['p_vs_EW']) if fl.split(':')[-1] != 'EW' else '-'}).

Top five by net Sharpe (full table below):

| Combiner | Sharpe | p vs 1/N | DSR | MCS p | Realised ann. vol |
|---|---|---|---|---|---|
""" + "\n".join(f"| {n} | {f2(v['sharpe'])} | {f2(v['p_vs_EW']) if n != 'EW' else '-'} | {f2(v['dsr'])} | {v['mcs_p']:.2f} | {v['ann_vol']:.1%} |" for n, v in top.iterrows()) + f"""

### Full combiner table

| Combiner | Sharpe (95% CI) | p vs 1/N | DSR (N={ds['combiner_family']['n_trials']}) | MCS p | In 90% MCS | Ann. vol | Return @10% vol | Max DD @10% vol | Turnover @10% vol (x NAV/yr) | Cost drag @10% vol | Eff. bets | Div. ratio | Sharpe at 2x cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
""" + "\n".join(lines) + f"""

### Robustness by subperiod (descriptive)

The same walk-forward, cut into consecutive non-overlapping 5-year blocks from its first date (the last block is the remainder); each label is the first and last date in the block. Nothing is re-fitted per block and no block is used to choose anything.

| Period | {' | '.join(cols)} | median strategy |
|---|{'---|' * (len(cols) + 1)}
""" + "\n".join(subrows) + f"""

## Design

- Daily adjusted closes for ETFs, FX, crypto and the VIX complex, excess of cash. A decision at close d is filled at close d+1; P&L on day t uses positions held from t-1.
- Costs by bucket (one-way bps), borrow 50 bps/yr on shorts, netting across strategies before trading.
- Every strategy runs alone through the same overlay as the combiners: ex-ante 10% volatility target (monthly re-estimate, scale cap {lb['limits']['scale_max']:g}x), gross <= {lb['limits']['gross_max']:g}, net -0.5..1.5, per-asset <= 0.5, class limits. The target is not always reached because the net, per-asset and class limits bind: the realised volatility is in the table, and return, drawdown, turnover and cost drag are shown at an equal 10% ex-post volatility so that rows compare risk, not leverage.
- **No train/test split.** Strategies are rules with fixed literature-default parameters; nothing is fitted on the sample. Every learning combiner (GBM, E2E, EG, ONS, HMM, BL, NCO, shrinkage, DRO) estimates only from
  data available at each rebalance (expanding window; GBM and E2E refit every 12 months on labels that end strictly before the decision month, a one-month gap; no longer purge is implemented). The audit is in [docs/audit.md](docs/audit.md); a look-ahead test runs for every registered strategy and combiner.
- Combiners see only strategy net returns up to the allocation date. Eligibility: >= 36 months. Cap max(15%, 1/n). Covariance: own volatilities, pairwise correlations, PSD clip, 30% shrinkage.
- Universe: free data only; each ETF enters on its own inception date, nothing backfilled ([docs/universe.md](docs/universe.md)).
- Frozen protocol in `protocols/round5/`, committed before the round-5 run: catalogue, window rule, flagship rule, MCS specification; amended before the re-run in `protocols/round5/AMENDMENT.md`.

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
| GBM | Gradient-boosting meta-allocator, annual refit with a one-month label gap, tilts ERC | Lopez de Prado 2018; Friedman 2001 |
| E2E | End-to-end Sharpe-trained linear softmax policy (numpy Adam) | Zhang-Zohren-Roberts 2020 |
| HMM | Two-component Gaussian-mixture regime allocator | Hamilton 1989; Ang-Bekaert 2002 |

Correlations and clustering: ![corr](reports/figures/strategy_corr_clustered.png) ![dendrogram](reports/figures/strategy_dendrogram.png)

## Paper tracker

Paper tracker ready; the record starts on the first scheduled run. `track_record/` will hold one append-only ledger per strategy and per combiner, counted from each ledger's inception date, on the same excess-of-cash basis as the backtest. Until real rows exist there is no live record, and backtest and live numbers are never combined.
The daily GitHub workflow appends one paper day to every ledger after each NYSE session; see [docs/operations.md](docs/operations.md).

## History

Rounds 1 to 4 (a single gate, then three expansions of the strategy set) are kept in [docs/research-log.md](docs/research-log.md); their frozen protocols and reports remain under `protocols/` and `reports/`.

## Limitations

- The strategy set, the universe and several design choices were made after seeing results of earlier rounds (see the research log), so the full-history numbers carry selection effects. They are covered only partly by the trial counts ({ds['combiner_family']['n_trials']} combiners, {ds['strategy_family']['n_trials']} strategies), which may still understate the real search. The flagship is selected on the same history it is reported on. The live record is the only evidence free of both effects, and it is short.
- ETF universe has survivorship (funds closed earlier are absent); value strategies use price-reversal proxies, not valuations; crypto has a short history (2015+) and survivorship; shorts are assumed borrowable at 50 bps.
- tail_hedge (VIXY, from 2011) decays by construction. Several catalogue strategies have negative Sharpe over this history and are kept: nothing was removed after the results.
- DRO is the Wasserstein expected-loss form, not full DRO-CVaR. No drawdown-constrained optimiser, no nonlinear shrinkage. E2E and ONS are simple versions with frozen in advance hyperparameters.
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
    (C.home() / "README.md").write_text(render())


if __name__ == "__main__":
    main()
