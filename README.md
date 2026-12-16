# benchFolio: 59 classic systematic strategies, tracked live, and 16 ways to combine them

**benchFolio** (Benchmark Portfolio) tracks 59 published systematic strategies (55 distinct ideas, the rest declared variants) on open data,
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

**One walk-forward, 2004-01-30 to 2026-12-15 (274 months, from the first month with at least 20 strategies having 36 months of history).**
No combiner beats 1/N with statistical significance. The best Sharpe is DRO at 0.69 against 0.63 for 1/N (paired-bootstrap p = 0.16);
8 combiners differ significantly from 1/N (p < 0.10), all of them for the worse (IV, ERC, HRP, NCO, CVAR, MDP, GBM, HMM). The Deflated Sharpe with 95 trials is at most 0.12 for any combiner.
The Model Confidence Set at 90% keeps 7 of 16 combiners, so the data cannot separate most of them. 37 of 59 strategies have a positive net Sharpe on their own;
the three best are `crypto_trend` (0.96), `paa` (0.78), `permanent_portfolio` (0.77).
The catalogue is not as diversified as its size suggests: the effective number of bets of the 1/N portfolio is 1.92 (principal-component entropy) and the catalogue's
correlation matrix has 26.4 effective bets for 59 strategies.
The flagship, chosen by a rule fixed before any round-5 backtest (default ERC; switch only if score >= ERC + 0.10 and paired p < 0.10 versus ERC; score = Sharpe - 0.02 x turnover),
is **LW_MV**. It qualified because ERC scored low here, not because it beats 1/N (p = 0.54).

Top five by net Sharpe (full table below):

| Combiner | Sharpe | p vs 1/N | DSR | MCS p |
|---|---|---|---|---|
| DRO | 0.69 | 0.16 | 0.12 | 0.45 |
| LW_MV | 0.69 | 0.54 | 0.12 | 0.45 |
| MV | 0.67 | 0.68 | 0.10 | 0.45 |
| EW | 0.63 | - | 0.07 | 0.01 |
| E2E | 0.62 | 0.87 | 0.06 | 0.45 |

### Full combiner table

| Combiner | Sharpe (95% CI) | p vs 1/N | DSR (N=95) | MCS p | In 90% MCS | Max DD | Sharpe at 2x cost |
|---|---|---|---|---|---|---|---|
| DRO | 0.69 (0.35 to 1.05) | 0.16 | 0.12 | 0.45 | yes | -12.9% | 0.61 |
| LW_MV | 0.69 (0.33 to 1.07) | 0.54 | 0.12 | 0.45 | yes | -20.0% | 0.63 |
| MV | 0.67 (0.30 to 1.06) | 0.68 | 0.10 | 0.45 | yes | -22.1% | 0.60 |
| EW | 0.63 (0.29 to 0.99) | - | 0.07 | 0.01 | no | -10.6% | 0.52 |
| E2E | 0.62 (0.27 to 0.98) | 0.87 | 0.06 | 0.45 | yes | -13.5% | 0.48 |
| BL | 0.59 (0.22 to 0.97) | 0.74 | 0.05 | 0.45 | yes | -14.1% | 0.53 |
| IV | 0.57 (0.22 to 0.94) | 0.06 | 0.04 | 0.00 | no | -8.0% | 0.43 |
| NCO | 0.56 (0.21 to 0.92) | 0.04 | 0.04 | 0.00 | no | -11.0% | 0.42 |
| ONS | 0.51 (0.14 to 0.91) | 0.34 | 0.02 | 0.45 | yes | -26.6% | 0.45 |
| EG | 0.47 (0.12 to 0.83) | 0.16 | 0.01 | 0.45 | yes | -18.7% | 0.39 |
| GBM | 0.46 (0.13 to 0.80) | 0.05 | 0.01 | 0.00 | no | -8.5% | 0.29 |
| ERC | 0.43 (0.07 to 0.81) | 0.03 | 0.01 | 0.00 | no | -6.7% | 0.23 |
| HMM | 0.36 (-0.00 to 0.71) | 0.02 | 0.00 | 0.00 | no | -8.3% | 0.16 |
| CVAR | 0.29 (-0.13 to 0.71) | 0.08 | 0.00 | 0.00 | no | -10.1% | 0.17 |
| MDP | 0.21 (-0.22 to 0.62) | 0.03 | 0.00 | 0.00 | no | -8.6% | -0.01 |
| HRP | 0.19 (-0.19 to 0.57) | 0.01 | 0.00 | 0.00 | no | -11.2% | -0.06 |

### Robustness by subperiod (descriptive)

The same walk-forward, cut into 5-year blocks and a recent-period block (2023+). Nothing is re-fitted per block and no block is used to choose anything.

| Period | EW | ERC | LW_MV | DRO | median strategy |
|---|---|---|---|---|---|
| 2005-2009 | 0.53 | 0.32 | 0.60 | 0.57 | 0.11 |
| 2010-2014 | 1.04 | 0.91 | 1.11 | 1.10 | 0.35 |
| 2015-2019 | 0.67 | 0.46 | 0.81 | 0.80 | 0.13 |
| 2020-2024 | 0.38 | 0.11 | 0.36 | 0.40 | 0.03 |
| 2025-2026 | 0.20 | 0.01 | 0.25 | 0.19 | 0.13 |
| recent 2023+ | 0.08 | -0.30 | 0.29 | 0.17 | -0.03 |

## Design

- Daily adjusted closes for ETFs, FX, crypto and the VIX complex, excess of cash. A decision at close d is filled at close d+1; P&L on day t uses positions held from t-1.
- Costs by bucket (one-way bps), borrow 50 bps/yr on shorts, netting across strategies before trading.
- Every strategy runs alone through the same overlay as the combiners: 10% volatility target (monthly re-estimate, scale 0.25-2.0), gross <= 3, net -0.5..1.5, per-asset <= 0.5, class limits.
- **No train/test split.** Strategies are rules with fixed literature-default parameters; nothing is fitted on the sample. Every learning combiner (GBM, E2E, EG, ONS, HMM, BL, NCO, shrinkage, DRO) estimates only from
  data available at each rebalance (expanding window; GBM and E2E refit every 12 months with a 2-month purge). The audit is in [docs/audit.md](docs/audit.md); a look-ahead test runs for every registered strategy and combiner.
- Combiners see only strategy net returns up to the allocation date. Eligibility: >= 36 months. Cap max(15%, 1/n). Covariance: own volatilities, pairwise correlations, PSD clip, 30% shrinkage.
- Universe: free data only; each ETF enters on its own inception date, nothing backfilled ([docs/universe.md](docs/universe.md)).
- Frozen protocol in `protocols/round5/`, committed before the round-5 run: catalogue, window rule, flagship rule, trial count (95), MCS specification.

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
| GBM | Gradient-boosting meta-allocator, purged/embargoed refit, tilts ERC | Lopez de Prado 2018; Friedman 2001 |
| E2E | End-to-end Sharpe-trained linear softmax policy (numpy Adam) | Zhang-Zohren-Roberts 2020 |
| HMM | Two-component Gaussian-mixture regime allocator | Hamilton 1989; Ang-Bekaert 2002 |

Correlations and clustering: ![corr](reports/figures/strategy_corr_clustered.png) ![dendrogram](reports/figures/strategy_dendrogram.png)

## Live record

`track_record/` holds one append-only ledger per strategy and per combiner, counted from each ledger's inception date. Backtest and live numbers are separate evidence and are never combined.
The daily GitHub workflow is written and tested but not active; see [docs/operations.md](docs/operations.md).

## History

Rounds 1 to 4 (a single gate, then three expansions of the strategy set) are kept in [docs/research-log.md](docs/research-log.md); their frozen protocols and reports remain under `protocols/` and `reports/`.

## Limitations

- The strategy set, the universe and several design choices were made after seeing results of earlier rounds (see the research log), so the full-history numbers carry selection effects. They are covered only partly by the trial count (95), which may still understate the real search. The flagship is selected on the same history it is reported on. The live record is the only evidence free of both effects, and it is short.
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
