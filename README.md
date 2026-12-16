# benchFolio: 59 classic systematic strategies on a paper tracker, and 16 ways to combine them

**benchFolio** (Benchmark Portfolio) evaluates 59 published systematic strategies (55 distinct ideas, the rest declared variants) on open data,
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

**One walk-forward, 2004-01-30 to 2026-12-14 (274 months, from the first month with at least 20 strategies having 36 months of history).**
No combiner beats 1/N with statistical significance. The best Sharpe is E2E at 0.68 against 0.64 for 1/N (paired-bootstrap p = 0.62);
4 combiners differ significantly from 1/N (p < 0.10), all of them for the worse (HRP, CVAR, MDP, HMM). The Deflated Sharpe of the combiner family (49 trials, variance of that family) is at most 0.82 for any combiner.
The Model Confidence Set at 90%, run on volatility-matched returns so that leverage is not rewarded, keeps 16 of 16 combiners; on raw returns it would keep 14. 35 of 59 strategies have a positive net Sharpe on their own;
the three best are `crypto_trend` (0.94), `paa` (0.80), `permanent_portfolio` (0.75).
Diversification of the 1/N book (time-averaged weights, shrunk covariance of strategy returns, [docs/stats.md](docs/stats.md)): average pairwise correlation 0.08,
diversification ratio 2.99 (weighted average volatility over portfolio volatility), effective number of bets 43.53 by minimum torsion
(Meucci-Santangelo-Deguest 2015), out of 59 strategies. Equal capital is not equal risk: ERC spreads risk more evenly, with 39.18 effective bets.
The flagship follows a rule committed before the run it governs (local git timestamps, not externally verified): default ERC; switch only if score >= ERC + 0.10 and paired p < 0.10 versus ERC and the Sharpe difference is positive (score = Sharpe - 0.02 x turnover). The sign condition was added after seeing a run in which the literal rule picked a combiner significantly worse than ERC (see `protocols/round5/AMENDMENT.md`, item 14). The flagship is
**ERC**. No combiner met the switch condition, so the default stands; without the sign condition CVAR would have qualified while having a lower Sharpe than ERC; it is not claimed to beat 1/N (p = 0.23).

Top five by net Sharpe (full table below):

| Combiner | Sharpe | p vs 1/N | DSR | MCS p | Realised ann. vol |
|---|---|---|---|---|---|
| E2E | 0.68 | 0.62 | 0.82 | 1.00 | 9.2% |
| EW | 0.64 | - | 0.76 | 0.97 | 8.9% |
| DRO | 0.63 | 0.96 | 0.75 | 0.97 | 8.9% |
| MV | 0.63 | 0.97 | 0.75 | 0.97 | 8.9% |
| LW_MV | 0.63 | 0.93 | 0.74 | 0.97 | 8.4% |

### Full combiner table

| Combiner | Sharpe (95% CI) | p vs 1/N | DSR (N=49) | MCS p | In 90% MCS | Ann. vol | Return @10% vol | Max DD @10% vol | Turnover @10% vol (x NAV/yr) | Cost drag @10% vol | Eff. bets | Div. ratio | Sharpe at 2x cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E2E | 0.68 (0.34 to 1.06) | 0.62 | 0.82 | 1.00 | yes | 9.2% | 6.5% | -22.1% | 45.4 | 2.22% | 43.2 | 3.0 | 0.50 |
| EW | 0.64 (0.27 to 1.02) | - | 0.76 | 0.97 | yes | 8.9% | 6.0% | -23.6% | 39.5 | 1.95% | 43.5 | 3.0 | 0.48 |
| DRO | 0.63 (0.26 to 1.03) | 0.96 | 0.75 | 0.97 | yes | 8.9% | 6.0% | -29.0% | 26.5 | 1.37% | 37.4 | 2.6 | 0.52 |
| MV | 0.63 (0.24 to 1.04) | 0.97 | 0.75 | 0.97 | yes | 8.9% | 6.0% | -30.0% | 21.3 | 1.26% | 31.1 | 2.2 | 0.53 |
| LW_MV | 0.63 (0.25 to 1.04) | 0.93 | 0.74 | 0.97 | yes | 8.4% | 5.9% | -29.9% | 22.2 | 1.06% | 28.9 | 2.2 | 0.54 |
| IV | 0.61 (0.26 to 0.98) | 0.57 | 0.73 | 0.97 | yes | 8.8% | 5.8% | -19.7% | 49.2 | 2.37% | 47.7 | 3.3 | 0.43 |
| NCO | 0.60 (0.24 to 0.98) | 0.40 | 0.71 | 0.97 | yes | 8.9% | 5.7% | -24.1% | 47.5 | 2.36% | 46.6 | 3.2 | 0.41 |
| BL | 0.59 (0.22 to 0.98) | 0.73 | 0.69 | 0.97 | yes | 8.0% | 5.5% | -20.0% | 18.8 | 0.87% | 31.3 | 2.2 | 0.52 |
| GBM | 0.58 (0.25 to 0.92) | 0.56 | 0.68 | 0.97 | yes | 8.8% | 5.5% | -14.2% | 60.2 | 2.91% | 49.5 | 3.7 | 0.36 |
| ERC | 0.51 (0.14 to 0.87) | 0.23 | 0.54 | 0.82 | yes | 8.0% | 4.7% | -20.7% | 69.1 | 3.44% | 39.2 | 4.0 | 0.25 |
| ONS | 0.50 (0.12 to 0.90) | 0.29 | 0.53 | 0.78 | yes | 8.9% | 4.6% | -32.3% | 20.0 | 0.91% | 22.1 | 1.8 | 0.43 |
| EG | 0.47 (0.11 to 0.83) | 0.18 | 0.47 | 0.78 | yes | 9.5% | 4.3% | -25.3% | 29.8 | 1.36% | 16.5 | 1.7 | 0.36 |
| HMM | 0.42 (0.06 to 0.78) | 0.09 | 0.38 | 0.70 | yes | 8.4% | 3.8% | -23.5% | 66.4 | 3.29% | 34.3 | 3.9 | 0.18 |
| HRP | 0.26 (-0.15 to 0.65) | 0.06 | 0.14 | 0.41 | yes | 6.0% | 2.1% | -30.1% | 84.5 | 4.15% | 35.5 | 4.1 | -0.03 |
| CVAR | 0.22 (-0.21 to 0.63) | 0.04 | 0.10 | 0.41 | yes | 7.9% | 1.7% | -35.1% | 47.7 | 2.53% | 22.7 | 3.8 | 0.06 |
| MDP | 0.21 (-0.22 to 0.62) | 0.04 | 0.10 | 0.36 | yes | 6.7% | 1.7% | -32.5% | 75.1 | 3.96% | 21.3 | 3.9 | -0.04 |

### Robustness by subperiod (descriptive)

The same walk-forward, cut into consecutive non-overlapping 5-year blocks from its first date (the last block is the remainder); each label is the first and last date in the block. Nothing is re-fitted per block and no block is used to choose anything.

| Period | EW | ERC | E2E | median strategy |
|---|---|---|---|---|
| 2004-01-30 to 2009-01-30 | 0.54 | 0.40 | 0.54 | 0.02 |
| 2009-02-02 to 2014-01-31 | 1.24 | 1.19 | 1.18 | 0.37 |
| 2014-02-03 to 2019-01-31 | 0.53 | 0.23 | 0.73 | 0.14 |
| 2019-02-01 to 2024-01-31 | 0.51 | 0.39 | 0.50 | 0.21 |
| 2024-02-01 to 2026-12-14 | 0.26 | 0.14 | 0.43 | 0.05 |

## Design

- Daily adjusted closes for ETFs, FX, crypto and the VIX complex, excess of cash. A decision at close d is filled at close d+1; P&L on day t uses positions held from t-1.
- Costs by bucket (one-way bps), borrow 50 bps/yr on shorts, netting across strategies before trading.
- Every strategy runs alone through the same overlay as the combiners: ex-ante 10% volatility target (monthly re-estimate, scale cap 6x), gross <= 5, net -0.5..1.5, per-asset <= 0.5, class limits. The target is not always reached because the net, per-asset and class limits bind: the realised volatility is in the table, and return, drawdown, turnover and cost drag are shown at an equal 10% ex-post volatility so that rows compare risk, not leverage.
- **No train/test split.** Strategies are rules with fixed literature-default parameters; nothing is fitted on the sample. Every learning combiner (GBM, E2E, EG, ONS, HMM, BL, NCO, shrinkage, DRO) estimates only from
  data available at each rebalance (expanding window; GBM and E2E refit every 12 months on labels that end strictly before the decision month, a one-month gap; no longer purge is implemented). The audit is in [docs/audit.md](docs/audit.md); a look-ahead test runs for every registered strategy and combiner.
- Combiners see only strategy net returns up to the allocation date. Eligibility: >= 36 months. Cap max(15%, 1/n). Covariance: own volatilities, pairwise correlations, PSD clip, 30% shrinkage.
- Universe: free data only; each ETF enters on its own inception date, nothing backfilled ([docs/universe.md](docs/universe.md)).
- Frozen protocol in `protocols/round5/`, committed before the round-5 run: catalogue, window rule, flagship rule, MCS specification; amended before the re-run in `protocols/round5/AMENDMENT.md`.

## Strategy catalogue (59)

Family, strategy, variant. Cards (rule, citation, rationale, data, failure modes): [docs/strategies.md](docs/strategies.md).

| Family | Count | Distinct strategies |
|---|---|---|
| trend | 9 | `ts_trend_v2`, `tsmom_12m`, `donchian_breakout`, `ma_crossover`, `macd_trend` |
| xs momentum | 9 | `sector_mom`, `cmdty_mom`, `em_dm_mom`, `country_mom`, `asset_class_mom`, `factor_mom`, `residual_mom`, `bond_mom`, `fx_mom` |
| carry | 3 | `fx_carry_value`, `bond_carry`, `curve_slope` |
| defensive | 6 | `low_beta`, `risk_parity`, `quality_spread`, `min_variance`, `bab_country`, `low_vol_sector` |
| value | 6 | `value_trend`, `size_trend`, `country_value`, `fx_value`, `cmdty_value`, `sector_value` |
| volatility | 4 | `vix_carry`, `tail_hedge`, `vol_managed_spy`, `vrp_term_structure` |
| tactical | 8 | `faber_gtaa`, `dual_mom`, `paa`, `daa`, `vaa`, `permanent_portfolio`, `all_weather`, `classic_6040` |
| seasonality | 6 | `tom_seasonality`, `halloween`, `pre_holiday`, `january_size`, `sell_in_may_sectors`, `santa_claus` |
| crypto | 2 | `crypto_trend`, `crypto_xs` |
| relative value | 3 | `pairs_rev`, `st_reversal`, `sector_pairs` |
| macro | 3 | `gold_real`, `credit_trend`, `yc_equity_timing` |

Variants: `trend_equity` of `tsmom_12m`, `trend_bonds` of `tsmom_12m`, `trend_commodity` of `tsmom_12m`, `trend_fx` of `tsmom_12m`. Not built, and why: overnight and FOMC drift (no open prices or verified FOMC calendar), country CAPE/PPP, dividend-yield carry and futures carry (no free point-in-time data).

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

- The strategy set, the universe and several design choices were made after seeing results of earlier rounds (see the research log), so the full-history numbers carry selection effects. They are covered only partly by the trial counts (49 combiners, 113 strategies), which may still understate the real search. The flagship is selected on the same history it is reported on. The live record is the only evidence free of both effects, and it is short.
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
