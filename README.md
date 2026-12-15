# Systematic Paper Lab: a simulated multi-strategy systematic fund on open data

**Proof of concept — paper trading, no capital, not investment advice.**

This repository simulates how a small systematic fund is run, using only public data and public
literature: several strategy sleeves, a pre-registration gate that rejects most of them, a portfolio
constructor that nets positions across sleeves, and a daily paper-trading record that is append-only
and verifiable from git history. It is built to be honest about a modest result, not to look impressive.

## Headline, as run

- Seven candidate sleeves were pre-registered. **None passed the strict six-criterion gate.** Five are in
  `graveyard/`. Two (`risk_parity`, `vix_carry`) fail only the multiple-testing and placebo criteria and
  were admitted to the fund under a **provisional tier that I added after seeing the results** (see section 3).
- The fund of those two sleeves has a backtest net Sharpe of 0.33 (95% CI -0.17 to 0.82) over 2013-12 to 2026-12,
  versus 0.74 for a 60/40 SPY/AGG portfolio over the same window. It does not beat 60/40.
- **Update (rounds 2 and 3):** the live fund is now the round-3 fund (12 sleeves, ERC allocator): in-sample Sharpe 0.76, holdout 2023+ Sharpe -0.35 vs 60/40 0.92 (see 6b and 6c). The figures above are the round-1 result, kept for the record.
- The live record starts on the first run after this repository is published and enabled. Until then it is empty by design.

## 1. Fund design

Data (all public, `python scripts/fetch_data.py`): yfinance prices for 43 ETFs plus SVXY; FRED rates, OECD 3-month
interbank rates and daily USD crosses; CBOE VIX and VIX3M histories. The cross-asset research that predates this
extension is documented in [docs/xasset_research.md](docs/xasset_research.md).

Every sleeve is a module in `src/spl/fund/sleeves.py` with one interface: `targets(market)` returns decision rows,
each computed from data dated at or before the decision date. A decision at close `d` is filled at close `d+1`
and earns returns after that. Returns are in excess of cash; costs are one-way basis points by asset bucket
(2 to 10 bps) plus 50 bps per year on short notional; weights are held constant between decisions (no
drift-rebalancing, a stated simplification).

| Sleeve | Idea | Main references |
|---|---|---|
| `xasset_baseline`, `xasset_ml` | trend + carry long-short on 43 ETFs; with and without a LightGBM layer | Moskowitz-Ooi-Pedersen 2012; Koijen et al. 2018 |
| `ts_trend` | multi-horizon (1/3/6/12m) sign trend, vol-scaled, weekly | Moskowitz-Ooi-Pedersen 2012; Hurst-Ooi-Pedersen 2017 |
| `vix_carry` | long SVXY (short-VIX ETP) when VIX/VIX3M < 0.92, VIX < 25, no 5-day drawdown; flat otherwise | Carr-Wu 2009; Simon-Campasano 2014; Whaley 2013 |
| `st_reversal` | weekly within-class reversal | Jegadeesh 1990; Lehmann 1990; Nagel 2012 |
| `risk_parity` | equal risk across equities, nominal bonds and real assets, levered to 8% vol | Qian 2005; Asness-Frazzini-Pedersen 2012 |
| `fx_carry_value` | carry plus 5-year-reversal value on six USD crosses | Lustig-Roussanov-Verdelhan 2011; Asness-Moskowitz-Pedersen 2013 |

Risks of the short-vol sleeve, stated plainly: the ETP carries roll decay and fees inside its price; it changed from
-1x to -0.5x after the February 2018 collapse; gap risk (February 2018, March 2020) cannot be filtered with daily
closes; and there is only about 15 years of history, so tails are under-sampled. In the backtest its daily regime
filter happened to be flat before the February 2018 gap (worst day -3.7%); that is luck of timing, not protection.
`fx_carry_value` uses a 5-year spot reversal as the value proxy because CPI-based PPP vintages are not
point-in-time on FRED.

Portfolio constructor (`allocators.py`, `portfolio.py`): sleeve weights from one of EW, IV, risk parity, HRP or shrunk
mean-variance, re-estimated each month-end from trailing 36 months of sleeve returns; sleeve targets are multiplied by
allocation weights and summed (overlapping positions net before trading); fund volatility target 10%; limits on gross
(3.0), net (-0.5 to 1.5), per asset (0.5) and per asset class (1.0, volatility ETPs 0.25). Costs are charged on the netted trades
and allocated back to sleeves pro rata to their standalone trading. With the two admitted sleeves there is no overlapping
asset, so netting saves nothing in this fund; it is implemented and unit-tested, and matters only when sleeves overlap.

## 2. The pre-registration gate

`prereg/` holds each sleeve's hypothesis and pass criteria, committed before that sleeve's backtest existed (git
history shows the order: commit `95b1c50`, then the sleeve code and results). The two cross-asset sleeves were backtested before the
gate existed and are marked retroactive. Criteria (`prereg/gate.json`, read by the code), on net monthly returns:

1. net Sharpe >= 0.30; 2. 90% stationary-bootstrap CI lower bound > 0; 3. deflated Sharpe probability >= 0.50 counting all
7 registered trials; 4. Sharpe >= 0.15 with all costs doubled; 5. Sharpe > 0 in at least 2 of 3 equal subperiods and none below
-0.5; 6. real Sharpe above the 95th percentile of 200 circular time-shift placebos.

| Sleeve | Start | Net Sharpe | 90% CI | DSR prob. | Sharpe at 2x cost | Failed | Tier |
|---|---|---|---|---|---|---|---|
| xasset_baseline | 2009 | 0.15 | -0.22 to 0.53 | 0.02 | 0.01 | G1 G2 G3 G4 G6 | graveyard |
| xasset_ml | 2009 | 0.20 | -0.23 to 0.70 | 0.04 | -0.01 | G1 G2 G3 G4 G5 G6 | graveyard |
| ts_trend | 2001 | 0.32 | 0.01 to 0.62 | 0.06 | 0.12 | G3 G4 | graveyard |
| vix_carry | 2011 | 0.45 | 0.04 to 0.81 | 0.23 | 0.40 | G3 G6 | provisional |
| st_reversal | 2001 | -0.81 | -1.13 to -0.52 | 0.00 | -1.78 | all | graveyard |
| risk_parity | 2001 | 0.47 | 0.12 to 0.82 | 0.22 | 0.45 | G3 G6 | provisional |
| fx_carry_value | 2007 | -0.21 | -0.53 to 0.12 | 0.00 | -0.31 | all | graveyard |

Full reports: `reports/gate/`.

## 3. The provisional tier, and why it is a weakness

Under the strict gate the fund would have zero sleeves. Instead of loosening the thresholds I added a second tier
(`prereg/GATE_PROVISIONAL.md`): a sleeve that passes criteria 1, 2, 4 and 5 and fails only 3 and 6 is admitted and labelled
"provisional". This was decided after seeing the gate results, so it is not pre-registered in the strict sense; it is committed and
disclosed before any fund-level number existed. The argument for waiving 3 and 6 (the DSR bar is 0.62 annual Sharpe with N=7 and one
clearly broken trial; the shift placebo cannot separate static risk premia from timing) is reasonable but is exactly the kind of argument
one makes after the fact. Read the fund as: "two sleeves with weak, uncorrected evidence", not "two validated sleeves".

## 4. Graveyard

`graveyard/<sleeve>/` keeps the prereg text and the gate report (markdown, JSON, equity curve) of every sleeve that fails the provisional
tier as well: `xasset_baseline`, `xasset_ml`, `ts_trend`, `st_reversal`, `fx_carry_value`. They are not re-tuned. `ts_trend` fails
narrowly (Sharpe at 2x cost 0.12 against a 0.15 bar, DSR 0.06).

## 5. Allocator choice

Rule fixed before evaluation (`prereg/ALLOCATOR.md`): default inverse volatility; switch only if another allocator beats it by at least
0.10 Sharpe with a paired-bootstrap p-value below 0.10; default kept with fewer than three sleeves. Result: **IV**. With two sleeves and a 50%
cap, all five allocators produce the same 50/50 book, so the comparison says nothing about allocator quality. For information only,
`reports/allocators_all_candidates.json` runs the five allocators on all seven candidates (net Sharpe: EW 0.11, IV 0.10, RP 0.09, HRP 0.13,
MV -0.03; none differs significantly from IV). Fund-level backtest figures are in-sample for the gate and optimistically biased;
`reports/tearsheet.md` shows them with the 60/40 comparison.

## 6. Backtest versus live

Backtest and live are never mixed. The backtest (`reports/backtest/`, `reports/tearsheet.md` section 2) ends on the day the repository is initialised.
The live record (`track_record/`) begins at the first `scripts/daily_run.py` run: NAV = 100, then each later trading day
appends NAV, positions, netted trades, sleeve P&L attribution and the decisions made for the next close. A decision is logged
at close `d` and filled at close `d+1`, so each day's fills use targets that were written down the day before. Rows already
written are never modified; running twice on the same date is a no-op (tested). Volatility and Sharpe are not reported
before 60 live trading days. `track_record/summary.json` (backtest summary, plus live fields once they exist) is
the file the website reads.

`.github/workflows/daily.yml` (weekdays 22:30 UTC, after the US close) runs the same script and commits the appended rows. It is
**not active** until the repository is pushed and Actions is enabled by its owner.

## 6b. Round 2: more sleeves, a different gate, and a holdout (result: negative)

Goal set after round 1: pool several low-correlation sleeves so the fund reaches a net Sharpe of roughly 0.7-0.8 *by diversification, not tuning*.
Everything was pre-registered first (`prereg/round2/`, commit `03886d4`, before any round-2 backtest): 7 new sleeves with one frozen
literature-default configuration each, plus `vix_carry` and `risk_parity` re-gated; N = 14 trials counted across both rounds.

**Disclosed change of rule.** Gate v1 (above) and its graveyard are unchanged. Round 2 uses a *sleeve gate for a pooled fund* (gate v2, `prereg/round2/gate_v2.json`):
Sharpe > 0 with t >= 1.5 or CI lower bound > -0.1, positive at 2x costs, positive in 3 of 4 subperiods, placebo above the 90th percentile, and positive
leave-one-out marginal contribution to the fund Sharpe. It was written because v1 judged single sleeves too harshly for a fund; it is a rule change between rounds,
and `vix_carry` / `risk_parity`, admitted provisionally in round 1, are rejected by it (placebo).

**Split.** Admission, allocator and limits use data to 2022-12-31 only; 2023-01 onward is a holdout run once after the freeze commit (`e42d8fe`).
It is clean for the six new sleeves' parameters, **not** for `vix_carry` and `risk_parity` (selected in round 1 on the full history).

| | window | net Sharpe (95% CI) | return/yr | max DD |
|---|---|---|---|---|
| Round-2 fund (ts_trend_v2, crypto_trend, cmdty_mom; inverse-vol) | in-sample 2003-2022 | 0.77 (0.34 to 1.19) | 6.8% | -13.8% |
| | **holdout 2023-2026** | **-0.13 (-1.44 to 0.89)** | -1.4% | -14.7% |
| 60/40 | in-sample / holdout | 0.65 / 0.92 | 5.6% / 8.0% | -32.5% / -8.2% |

Only 3 of 9 candidates were admitted (6 rejected, in `graveyard/round2/`), the in-sample deflated Sharpe probability is 0.43 (< 0.5), and the holdout is negative:
`ts_trend_v2` went from 0.52 in-sample to -0.78 in 2023-2026. The diversification arithmetic needs 6-9 admitted sleeves and did not get there.
Full tables, correlation matrix and per-sleeve numbers: `reports/round2/REPORT.md`. The live (paper-trading) fund configuration is still the round-1 one; round 2 is research only.

**Not run (described only).** A second iteration would need its own pre-registration. The justified candidate is a *beta-adjusted placebo* (circular shift of the weights after
hedging out the market exposure), because the plain shift is nearly unbeatable for long-biased sleeves and removed `risk_parity`, `vix_carry` and `tom_seasonality` for that reason alone.
It would also be a new trial, would have to be run on a fresh holdout (2023+ is now used), and the honest expectation is a small improvement at best.

## 6c. Round 3: many sleeves plus an optimizer (result: negative on the contaminated holdout)

Idea (Federico): put many strategies in, then let a good optimizer exploit low correlation. Pre-registered in `prereg/round3/` and committed before any round-3 backtest.

- **Pool:** 24 sleeves (12 existing, including round-1/2 graveyard sleeves re-entered; 12 new from the literature at default parameters, no grid: dual momentum, Faber GTAA, quality spread, size and value factor trend, EM/DM momentum, gold vs real yields, curve slope, credit trend, cross-sectional crypto momentum, vol-scaled short vol, pairs reversion).
- **Gate v3 is a rule change, declared as such:** positive in-sample net Sharpe (at least 60 months) plus an *alpha* placebo (returns residualised on SPY with a causal rolling beta; real alpha Sharpe must beat the 75th percentile of 200 time-shifts). No t-stat threshold. This fixes v2's placebo, which long-biased sleeves could not beat. 12 of 24 sleeves passed.
- **Optimizer:** monthly walk-forward, expanding window, covariance from past data only (pairwise correlations, PSD clip, 30% shrinkage), 15% per-sleeve cap. Six allocators compared on 2008-2022 (EW, IV, ERC, HRP, shrunk MV, max-diversification). Rule fixed in advance: default ERC unless another beats it by 0.10 score and p<0.10. None did, so **ERC**.
- **Diversification:** average pairwise sleeve correlation 0.06, effective number of bets 5.1 (of 12), diversification ratio 2.7.
- **Results (net of costs, excess of cash):** in-sample 2003-2022 Sharpe 0.76 (95% CI 0.39 to 1.15) vs 60/40 0.65, max drawdown -9.4% vs -32.5%. Holdout 2023-2026: **-0.35** (CI -1.36 to 0.56) vs 60/40 0.92. The 0.7 target is not met out of sample. DSR in-sample 0.45 with N=26 trials counted across rounds 1-3.
- **Caveats:** the 2023+ window was already seen in round 2, so it is only partially out of sample; the real out-of-sample is the live paper record. The in-sample result is below the DSR significance region. Shorts are assumed borrowable; crypto_xs and crypto_trend carry survivorship risk (coins chosen with hindsight). Sleeves that failed gate v3 are in `graveyard/round3/`. The live fund now runs the round-3 frozen config regardless of the holdout, as pre-registered. Not iterated further.
- Files: `reports/round3/` (gate results, allocator comparison, frozen config, holdout result), `scripts/run_round3.py`, `scripts/run_round3_holdout.py`, `scripts/finalize_round3_live.py`.

## 7. Limitations

- Short history, a fixed hindsight-chosen ETF universe, and only about 15 years for the volatility sleeve.
- The gate and the allocator are evaluated on the same history; fund-level backtest numbers are optimistic.
- The provisional tier is a post-hoc decision (section 3). The cross-asset sleeves were gated retroactively.
- Fills are simulated at the close with assumed costs; no market impact, no capacity analysis, no intraday risk, weights held constant between decisions.
- The fund underperforms 60/40 in the backtest; nothing here is evidence of a tradable edge.
- The live hook for the cross-asset research sleeves (`spl.live`) is not wired into the daily run; they are in the graveyard.
- Public data can be revised or fail to update; the daily run uses the latest complete bar present in all sources.

## 8. Reproduce

```bash
make venv                      # uv venv + dependencies
python scripts/fetch_data.py   # public data into data/ (gitignored)
make test                      # unit tests (look-ahead, netting, idempotent append, allocator limits)
python scripts/run_gate.py     # gate verdicts -> reports/gate, graveyard/, fund/config.json
python scripts/run_fund_backtest.py   # allocator comparison and fund backtest (seed 42)
python scripts/daily_run.py    # one paper-trading step; appends to track_record/
```

All numbers in this README come from these scripts with seed 42; outputs are committed. The earlier cross-asset notebook and
results are in `notebooks/` and `results/`.
