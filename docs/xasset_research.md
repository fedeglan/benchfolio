# Systematic Paper Lab: cross-asset trend + carry, and whether ML adds anything

**Proof of concept: research and paper trading only, not investment advice.**

A monthly-rebalanced, dollar-neutral, volatility-targeted long-short strategy across 43 liquid ETFs
(equity countries, government and credit bonds, commodities, FX), built from public data and public
literature only. The question is narrow: does a LightGBM layer beat a transparent, fit-free
equal-weight blend of trend and carry once validation, costs and multiple testing are handled properly?

**Short answer: no, not in a way the data can distinguish from zero.** Both strategies have a low net
Sharpe, both are statistically indistinguishable from zero and from each other, and both are clearly
worse than a 60/40 portfolio over the same out-of-sample window. That is the result; it is reported
as run.

## 1. Hypothesis

H0: a gradient-boosted model fed the same trend, reversal, volatility and carry features as the
baseline produces no better out-of-sample risk-adjusted return than the baseline.
H1: non-linear interactions (for example trend conditioned on volatility regime) add Sharpe.
Priors were sceptical: the signals are well known, the sample is short (about 18 years of monthly data),
and a tree model on a few thousand monthly rows has little to learn from.

## 2. Data (public only; `python scripts/fetch_data.py`, cached in `data/`, gitignored)

- Prices: yfinance, adjusted close (total return) and unadjusted close and dividends for carry.
- Rates: FRED public CSV endpoint (no key): US constant-maturity Treasury curve (3m to 30y), Moody's Baa-10y
  spread, OECD 3-month interbank rates for EUR, JPY, GBP, AUD, CAD, CHF.
- Universe (43 ETFs): 19 equity (US, REITs, EAFE, Eurozone, Japan, Germany, UK, Australia, Canada, Hong Kong,
  EM and Brazil, Korea, Taiwan, China, India, Mexico), 10 bond (UST 1-3y, 3-7y, 7-10y, 20y+, TIPS, aggregate,
  international government, IG, high yield, EM USD sovereign), 7 commodity (gold, silver, WTI, natural gas,
  agriculture, base metals, broad), 7 FX vs USD (USD index, EUR, JPY, GBP, AUD, CAD, CHF).
- Inception dates are recorded in `data/inception.csv` (the oldest ETFs are left-censored at the 2000-01 download
  start). An ETF enters the tradable set only after 252 trading days of its own history. There is no backfill.
  INDA (2012) is the latest starter; 9 assets are eligible at the first panel date and 43 by 2012.
- Survivorship: the universe is a fixed list of large, liquid, still-trading ETFs, chosen with hindsight. Bias exists but is
  small here: these are broad index or currency vehicles whose returns are mostly their underlying
  market, not a selection of winners. ETFs that closed (some country and commodity funds) are missing.
- Why not single stocks: free data has no point-in-time index constituents or fundamentals, so any
  stock-level study would carry large survivorship and look-ahead bias. A cross-asset ETF universe avoids that.

## 3. Method

**Features** (all computed from data dated at or before the signal date; cross-sectionally z-scored at each rebalance, clipped at 3):

| Feature | Definition | Source |
|---|---|---|
| mom_3, mom_6, mom_12_1 | raw return over 3 and 6 months, 12 months skipping the last month | Jegadeesh-Titman 1993; MOP 2012 |
| tsm_3, tsm_6, tsm_12_1 | the same returns divided by trailing volatility times sqrt(horizon) (time-series momentum, vol-normalised) | Moskowitz, Ooi, Pedersen 2012 |
| mom_12_1_cls | 12-1 momentum z-scored within asset class | |
| rev_1w, rev_1m | 1-week and 1-month returns (short-term reversal) | Jegadeesh 1990; Lehmann 1990 |
| vol_63, vol_trend | 63-day realised volatility; log of 21-day over 126-day volatility | |
| carry | z-scored within asset class: FX = foreign minus US 3m rate; bonds = yield minus cash plus one-year roll-down (assumed duration times curve slope), plus Baa spread for IG credit; equities = trailing 12m dividend yield minus cash | Koijen, Moskowitz, Pedersen, Vrugt 2018 |

Carry availability: **commodity carry is unavailable** (it needs futures curves, which are not free) and is left missing, not
approximated. HYG, EMB and BWX carry are also unavailable (ICE BofA spread series on FRED now cover only about 3 years; no free
international yield). Missing carry is NaN for LightGBM and is ignored (trend only) by the baseline.
Macro series are lagged: daily FRED by one business day, OECD monthly rates by two months.

**Timing.** Signal at the close of the last trading day of the month. Execution at the next trading day's close. The label of a sample is
the return from that execution close to the next month's execution close. This is also the convention a daily runner can use.

**Models.**
- (a) Baseline, no fitting: score = average of the available components of {mean z of tsm_3, tsm_6, tsm_12_1; carry z}.
- (b) LightGBM regressor of the next-month cross-sectional rank of the vol-adjusted excess return, on the 12 features. Refit every January
  on an expanding window. Grid of 8 configurations (leaves 4/8, trees 100/300, min leaf 50/150; learning rate 0.03,
  subsample 0.7, colsample 0.7, L2 5, single thread, fixed seed), chosen by mean monthly rank IC on three
  inner purged expanding folds inside the training window only. Every configuration and inner score is logged to
  `results/hyperparameter_log.csv`.

**Portfolio (identical for both).** Long the top tercile and short the bottom tercile of the eligible assets; inverse-volatility weights in each
leg (volatility floored at 4%); scaled to a 10% annual volatility target using a Ledoit-Wolf covariance of the last 252 daily returns
(data up to the signal date); gross leverage capped at 3x.

**Costs.** One-way, in basis points of traded notional: US equity 2, developed-market country equity 4, EM equity 8, government bonds 2, credit
5, commodities 8, FX 3; plus 50 bp a year on short notional as a financing assumption. Turnover is measured against the drifted prior book. Strategy
returns do not include interest on collateral (they are excess-of-cash style). 60/40 is 60% SPY and 40% AGG, rebalanced monthly, as excess of the 3m bill.

## 4. Validation design

- Walk-forward, expanding window, annual refit, test blocks are calendar years. First test year with at least 84 monthly training dates after
  purging is 2009 (out-of-sample 2009-01 to 2026-10, 214 months).
- Purging and embargo (Lopez de Prado): a training sample is removed if its label window comes within 30 calendar days of the test window.
  Tuning repeats the same purge inside the training window.
- Tests (`pytest`, 20 pass): features at t are identical when all data after t is deleted or wildly perturbed; labels start after the signal date;
  no backfill before inception; purge/embargo masks; OOS predictions are unchanged when all labels from the test year onward are rewritten (a direct
  leakage check); tuning only sees the training window; Sharpe, drawdown, bootstrap, PSR/DSR unit tests; portfolio neutrality and volatility target.
- Design was fixed before looking at results. The one change after the first run was the handling of the final partial month, not any modelling choice.

## 5. Results (out-of-sample, net of costs, 214 months; every number from `results/summary.json`)

| | Baseline | LightGBM | 60/40 | SPY |
|---|---|---|---|---|
| Sharpe | 0.15 | 0.20 | 0.88 | 0.87 |
| 95% bootstrap CI | [-0.30, 0.60] | [-0.27, 0.78] | [0.49, 1.35] | [0.49, 1.32] |
| Annual return | 1.0% | 1.4% | 8.7% | 13.4% |
| Annual vol | 9.0% | 9.4% | 10.1% | 16.1% |
| Max drawdown | -23.3% | -38.7% | -19.3% | -24.1% |
| Correlation to SPY | -0.12 | 0.33 | 0.98 | 1 |
| Correlation to 60/40 | -0.12 | 0.33 | 1 | |
| Turnover (x NAV per year) | 15.3 | 32.5 | | |
| Cost drag per year | 1.3% | 1.9% | | |
| Gross (pre-cost) Sharpe | 0.29 | 0.40 | | |
| Return skew | 0.26 | -1.83 | | |

Confidence intervals are Politis-Romano stationary bootstrap (mean block 4 months, 5,000 resamples, seed 42).

**Significance.**
- Paired bootstrap of Sharpe(ML) minus Sharpe(baseline): +0.05, 95% CI [-0.52, +0.69], two-sided p = 0.87. The monthly returns of the two are only 0.19 correlated, so this is
  not a case of the two being near-copies; the difference is simply noise-sized.
- Versus 60/40: ML minus 60/40 = -0.68 (CI [-1.18, -0.12], p = 0.01); baseline minus 60/40 = -0.73 (CI [-1.40, -0.10], p = 0.03).
- Deflated Sharpe (probability the true Sharpe is positive after selection bias), trial set = 8 fixed grid configurations plus the baseline (9 trials, variance of their Sharpes used):
  baseline 0.57, ML 0.64. Sensitivity in the number of trials: N=1 (probabilistic Sharpe) 0.74 / 0.79; N=25 0.51 / 0.59; N=100 0.45 / 0.53. Neither clears 0.95.
- Cost sensitivity (ML Sharpe, baseline Sharpe): 0.5x costs 0.30, 0.22; 1x 0.20, 0.15; 2x 0.00, 0.01.
- Subperiod Sharpe (baseline / ML / 60/40): 2009-13 0.26 / 0.61 / 1.22; 2014-18 -0.11 / 0.10 / 0.99; 2019-23 0.56 / -0.28 / 0.60; 2024-26 -0.50 / 1.24 / 0.87. The ranking of
  the two strategies flips in three of four blocks; there is no stable edge.

![Equity curves, drawdown and rolling Sharpe](../results/figures/equity_curves.png)

## 6. What ML added, and what it did not

- It did **not** add a statistically significant Sharpe. A +0.05 point estimate with a CI of roughly plus or minus 0.6 means we cannot even tell the sign.
- What it did change: roughly double the turnover (32.5 vs 15.3 times NAV per year), a negative skew (-1.8) and a deeper drawdown (-38.7%). Most of the
  drawdown is one month: the March 2020 holding period lost about 20%, when the baseline gained about 9%.
- Feature importance (mean |SHAP| and permutation drop in out-of-sample rank IC, `results/importance_real.csv`) puts the 1-week reversal first, followed by
  12-1 momentum (raw and vol-normalised) and 3-month momentum; carry is mid-table. The model does learn trend, but also leans on a high-turnover reversal
  effect that costs money to harvest.
- Sanity checks: a model trained on pure noise features has mean OOS rank IC -0.001 (Sharpe -0.15), so the pipeline does not manufacture skill. In the canary run (three
  noise columns added, `results/importance_canary.csv`) the top five features by SHAP (1-week reversal, 12-1 momentum raw and vol-normalised, volatility trend, 3-month
  momentum) clearly exceed every noise column, but the remaining seven real features (including carry, 6-month momentum, 1-month reversal) are at or below the noise level. So
  the model reliably uses reversal and momentum, and carry is weak or noisy in this sample. A model restricted to momentum and carry features has OOS IC 0.028 vs 0.044 for
  the full model, so reversal and volatility features carry part of the signal. Mean OOS rank IC: baseline 0.047 (t 2.6), ML 0.044 (t 2.3): a real but small cross-sectional
  predictive power that does not become a strong strategy after costs and volatility targeting.
- In-fold tuning did not help: the 8 fixed configurations run end-to-end have annual Sharpes 0.26 to 0.41, better than the tuned path (0.20). With so little data, picking
  a configuration each year adds selection noise.

![Feature importance](../results/figures/feature_importance.png)

## 7. Limitations

- One sample path, 214 months, wide confidence intervals. Statements about "no difference" are limited by power: a true Sharpe gap of about 0.5 would not be reliably detected.
- The deflated Sharpe counts only the hyperparameter grid and the baseline as trials. Feature, universe, horizon and portfolio-rule choices made before the run are not counted, so it is optimistic.
- The 2009-2026 window is hostile for cross-asset trend and carry (zero rates, central-bank regimes, fast reversals such as 2020). Results are not evidence about earlier decades.
- Carry is partial: commodity, HY, EM-debt and international-bond carry are missing; bond carry uses assumed ETF durations and the US curve; equity carry is the trailing ETF distribution yield; FX carry
  uses OECD interbank rates with a publication lag and, for some currencies, stale values (capped at 12 months). ETF total returns already embed internal roll yield (commodities) and deposit interest (FX).
- Execution is at the close, with flat bp costs and no market impact, no borrow fees by name, no collateral interest. Leverage of up to 3x in low-volatility ETFs (for example SHY) makes the portfolio sensitive to those costs.
- ETF survivorship is small but non-zero; yfinance adjusted closes are a third-party feed and unaudited.
- Not investment advice. Nothing here has been traded.

## 8. Reproduce

```bash
make venv        # uv venv (python 3.12), installs requirements and the package
make data        # download and cache public data in data/
make test        # 20 tests
make backtest    # walk-forward + inference, writes results/ (about 3 minutes)
make notebook    # executes notebooks/research.ipynb from results/
make weights     # today's target weights (data up to the last completed trading day)
```

Seeds are fixed (`spl.config.SEED = 42`); LightGBM runs single-threaded and deterministic. Re-downloading later data will change the numbers: the headline table
corresponds to the data cached on 2026-12-15 (last complete bar 2026-12-14).

**Daily runner hook.** `scripts/target_weights.py` truncates all inputs at the last completed trading day, retrains on purged history (tuning inside that window), and prints
target weights for ML and the baseline (`--asof` and `--json` available). The strategy is monthly; between month-ends the output is the current target, and the book is
held unchanged. A paper-trading track record would log these outputs daily.

## 9. Layout

```
src/spl/   config (universe, costs) | data | features | panel | validation (purging) | models | backtest | metrics | pipeline | live
tests/     look-ahead, purging, metrics and portfolio tests
scripts/   fetch_data, run_backtest, build_notebook, target_weights
notebooks/ research.ipynb (executed)      results/ csv, json and figures from the run
```

## Author

Federico M. Glancszpigel, quantitative researcher. MIT licence.
