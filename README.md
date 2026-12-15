# Systematic strategies observatory: classic hedge-fund strategies tracked live, and 16 ways to combine them

**Proof of concept. Paper trading only, no capital, not investment advice.** Open data only (Yahoo Finance daily adjusted prices, FRED-style public series), clean-room, every number comes from code with seed 42.

## What this is

A repository that (1) tracks 15 canonical systematic strategies, each reported separately, and (2) combines them with 16 portfolio-construction methods, from 1/N to a gradient-boosting meta-allocator and an end-to-end Sharpe-trained policy. Every strategy and every combiner has its own append-only paper NAV in `track_record/strategies/<name>/` and `track_record/combiners/<name>/`. One flagship combiner, chosen by a rule fixed before the holdout was read, is the headline fund.

**Honest headline.** On 2008-2022 no combiner beats 1/N with statistical significance (smallest paired-bootstrap p-value is 0.05, against the worst model HRP, in the wrong direction; the best, E2E at Sharpe 0.71 vs 0.66, has p=0.54). The Deflated Sharpe with 43 trials is at most 0.30 for any combiner. The ML methods do not earn their complexity on this data. The flagship rule therefore left the default, ERC, in place. On the 2023+ holdout (partially contaminated: seen in rounds 2 and 3) ERC has Sharpe -0.43 against 0.92 for 60/40, so the fund did not work there. The only real out-of-sample evidence is the live record, which starts at the first run after publication.

## Design

- Daily adjusted closes for ETFs, FX, crypto and the VIX complex, excess of cash. A decision at close d is filled at close d+1; P&L on day t uses positions held from t-1.
- Costs by bucket (one-way bps), borrow 50 bps/yr on shorts, netting across strategies before trading.
- Every strategy is run alone through the same overlay as the combiners: 10% volatility target (monthly re-estimate, scale 0.25-2.0), gross <= 3, net -0.5..1.5, per-asset <= 0.5, class limits.
- Combiners see only strategy net returns up to the allocation date. Eligibility: >= 36 months of history. Cap max(15%, 1/n). Covariance: own volatilities, pairwise-complete correlations, PSD clip, 30% shrinkage to constant correlation.
- Everything is pre-registered in `prereg/round4/` (committed before any round-4 backtest): hyperparameters, the 43-trial count, the Model Confidence Set spec and the flagship rule.
- Windows: walk-forward 2008-01 to 2022-12 (in-sample), 2023+ holdout (partially contaminated), then live paper.

## Strategy book (15)

**Time-series trend (managed futures)** (`ts_trend_v2`). Moskowitz-Ooi-Pedersen 2012; Hurst-Ooi-Pedersen 2017. Own-asset past returns predict own future returns: under-reaction, herding and hedging demand create trends. Data: Liquid ETFs across equities, bonds, commodities, FX, blended 1/3/12-month signals, volatility-scaled. Failure modes: Whipsaw in range-bound markets and at sharp reversals (2023 rate-regime flips).

**Cross-sectional momentum** (`sector_mom`). Jegadeesh-Titman 1993; Asness-Moskowitz-Pedersen 2013. Winners keep winning relative to losers over 3-12 months: slow information diffusion and behavioural under-reaction. Data: US sector ETFs, 12-1 month rank, long top / short bottom. Failure modes: Momentum crashes at market rebounds; crowding.

**FX carry and value** (`fx_carry_value`). Lustig-Roussanov-Verdelhan 2011; Asness-Moskowitz-Pedersen 2013. High-yield currencies earn a premium for crash risk; PPP-style value mean-reverts over years. Data: G10 spot FX with rate differentials from FRED, plus long-run real-rate value proxy. Failure modes: Carry unwinds in risk-off episodes (2008, 2015).

**Bond carry / curve** (`bond_carry`). Koijen-Moskowitz-Pedersen-Vrugt 2018. Steep curves earn roll-down and term premium unless yields rise. Data: Treasury ETFs (SHY/IEF/TLT) with FRED curve. Failure modes: Rate shocks erase carry (2022).

**Commodity momentum** (`cmdty_mom`). Miffre-Rallis 2007; Gorton-Rouwenhorst 2006. Commodity futures trend because inventories and supply adjust slowly. Data: Commodity ETFs, 12-1 rank with implied-volatility filter. Failure modes: Sharp reversals; ETF roll costs are not the futures roll.

**Betting against beta (defensive equity)** (`low_beta`). Frazzini-Pedersen 2014; Baker-Bradley-Wurgler 2011. Leverage-constrained investors overpay for high-beta stocks, so low-beta earns higher risk-adjusted returns. Data: Low-vol ETF versus SPY, beta-neutral. Failure modes: Long rate sensitivity; lags strong junk rallies.

**Value factor spread (timed)** (`value_trend`). Fama-French 1992; Asness-Moskowitz-Pedersen 2013. Cheap stocks outperform expensive ones; here timed by the factor's own 10-month trend. Data: IWD vs IWF ETF ratio against its 210-day average. Failure modes: Value droughts last a decade (2010s).

**Size factor (timed)** (`size_trend`). Banz 1981; Fama-French 1993. Small caps carry a premium for illiquidity and risk; timed by relative trend. Data: IWM vs SPY ratio against its 210-day average. Failure modes: Premium largely absent since the 1980s.

**Volatility risk premium (VIX carry)** (`vix_carry`). Carr-Wu 2009; Bollerslev-Tauchen-Zhou 2009. Implied variance exceeds realised: selling insurance earns a premium with crash risk. Data: Short-vol ETF (SVXY) in contango with drawdown exit. Failure modes: Volmageddon-type losses in days (Feb 2018).

**Tail hedge / long volatility** (`tail_hedge`). Bhansali 2014; Taleb 2012. Long volatility pays in crises. Expected carry is negative; the value is the diversification. Data: VIXY at 5% of NAV, constant. Failure modes: Steady decay (roll yield) in calm markets.

**Risk parity** (`risk_parity`). Qian 2005; Asness-Frazzini-Pedersen 2012. Balance risk, not capital, across asset classes; lever the low-vol assets. Data: Equity/bond/commodity ETFs weighted by inverse volatility. Failure modes: Stock-bond correlation turning positive (2022).

**Tactical asset allocation (GTAA)** (`faber_gtaa`). Faber 2007. Own 10-month moving-average filter cuts exposure in prolonged bear markets. Data: SPY, EFA, IEF, DBC, VNQ at 20% each, in cash when below the SMA. Failure modes: Whipsaw; late re-entry.

**Turn-of-month seasonality** (`tom_seasonality`). Ariel 1987; Lakonishok-Smidt 1988. Flows (pay, pensions) concentrate at month-end, lifting equities around the turn. Data: SPY held in the last 2 and first business days of the month. Failure modes: Anomaly decays once known.

**Crypto trend** (`crypto_trend`). Liu-Tsyvinski 2021; Hurst-Ooi-Pedersen-style rules. Retail-driven markets show strong time-series momentum. Data: BTC and ETH, 252-day trend, volatility-scaled. Failure modes: Short, extreme history; survivorship in the choice of coins.

**ETF pairs statistical arbitrage** (`pairs_rev`). Gatev-Goetzmann-Rouwenhorst 2006. Economically linked assets mean-revert in relative price. Data: EWA/EWC, EWG/EWU, GLD/SLV, 126-day z-score of the log ratio. Failure modes: Structural breaks; spreads that never revert.

## Combiners (16)

Baselines: EW (1/N), IV (inverse volatility), ERC (equal risk contribution), HRP (Lopez de Prado 2016).
Advanced optimisation: NCO (Lopez de Prado 2019) with Marchenko-Pastur denoising; LW_MV (Ledoit-Wolf shrunk mean-variance) and MV (the round-3 shrunk MV, the 16th entry added by a pre-backtest erratum); BL (Black-Litterman 1992 with trailing-12m momentum views); CVAR (Rockafellar-Uryasev 2000 on 120 monthly scenarios, LP via scipy); MDP (maximum diversification, Choueifaty-Coignard 2008); DRO (type-1 Wasserstein robust expected-loss form, Esfahani-Kuhn 2018 style; not the full DRO-CVaR).
Online and ML: EG (exponentiated gradient, Helmbold et al. 1998), ONS (online Newton step, Agarwal et al. 2006), GBM (sklearn gradient boosting meta-allocator with purged and embargoed refit every 12 months, tilting ERC), E2E (linear softmax policy trained directly on a Sharpe objective, Adam in numpy), HMM (two-component Gaussian mixture regime model with filtered posteriors, blends ERC and a defensive tilt).

## Leaderboard

Columns: net Sharpe 2008-2022, paired-bootstrap p-value of the Sharpe difference against 1/N, Deflated Sharpe (N=43 trials), membership of the 90% Model Confidence Set (Hansen-Lunde-Nason 2011), annual turnover, effective number of bets, Sharpe at 2x costs, and 2023+ holdout Sharpe (partially contaminated). Confidence intervals are in `reports/tearsheet.md`. 60/40: 0.64 in-sample, 0.92 holdout.

| Combiner | Sharpe IS | p vs 1/N | DSR | In MCS | Turnover | ENB | 2x cost | Holdout |
|---|---|---|---|---|---|---|---|---|
| E2E | 0.71 | 0.54 | 0.30 | yes | 27 | 4.7 | 0.55 | -0.29 |
| EG | 0.67 | 0.89 | 0.25 | yes | 26 | 3.7 | 0.56 | 0.14 |
| ONS | 0.66 | 0.94 | 0.24 | yes | 24 | 3.9 | 0.53 | -0.17 |
| EW | 0.66 | - | 0.23 | yes | 20 | 5.2 | 0.52 | -0.35 |
| DRO | 0.65 | 0.79 | 0.22 | yes | 22 | 4.4 | 0.51 | -0.31 |
| LW_MV | 0.62 | 0.67 | 0.19 | yes | 25 | 3.7 | 0.48 | -0.29 |
| MDP | 0.61 | 0.61 | 0.18 | yes | 19 | 7.4 | 0.47 | -0.52 |
| MV | 0.61 | 0.58 | 0.18 | yes | 24 | 3.5 | 0.48 | -0.31 |
| IV | 0.59 | 0.22 | 0.16 | yes | 18 | 6.5 | 0.47 | -0.37 |
| ERC | 0.58 | 0.28 | 0.15 | yes | 18 | 6.9 | 0.45 | -0.43 |
| NCO | 0.58 | 0.12 | 0.15 | yes | 20 | 5.7 | 0.44 | -0.40 |
| HMM | 0.56 | 0.19 | 0.13 | yes | 18 | 6.6 | 0.43 | -0.49 |
| GBM | 0.53 | 0.17 | 0.11 | yes | 25 | 6.7 | 0.37 | -0.24 |
| CVAR | 0.52 | 0.23 | 0.10 | yes | 19 | 8.6 | 0.37 | -0.16 |
| HRP | 0.46 | 0.05 | 0.07 | no | 18 | 7.5 | 0.33 | -0.28 |
| BL | 0.40 | 0.05 | 0.04 | yes | 26 | 4.5 | 0.28 | -0.52 |

Findings: the Model Confidence Set contains 15 of 16 combiners in-sample (only HRP is eliminated), meaning the data cannot rank them. In the holdout every combiner except EG is negative, and EG's p-value vs 1/N is 0.04 but that is one of 15 comparisons and the model was not ranked first in-sample. GBM purged-CV rank IC by fold is about zero (0.07, 0.01, -0.08, -0.02, 0.01), and its most used features are 12m volatility, SPY 12m return, 1m return and VIX slope. The strategies are barely correlated (average pairwise 0.02, in-sample), so diversification is real; what is missing is edge in the individual strategies after 2022.

## Reading the holdout and the live record

Backtest, holdout and live numbers are separate and never combined. The holdout was seen in rounds 2 and 3, so selection effects may flatter or hurt it. Live NAVs in `track_record/` count only from each ledger's `inception_date`; Sharpe is withheld below 60 trading days. `reports/tearsheet.md` shows per-strategy rows, the leaderboard (backtest | holdout | live) and the correlation heatmap; `track_record/summary.json` lists every strategy and combiner.

## Research log (rounds 1-3, kept)

Round 1: 0 of 7 sleeves passed the pre-registered gate. Round 2: more sleeves, a different gate, negative holdout. Round 3: 12 of 24 sleeves admitted, ERC, in-sample Sharpe 0.76 vs 0.65 for 60/40, holdout -0.35 vs 0.92, DSR 0.45 (N=26). Round 4 changed the question: not "which sleeves deserve capital" but "how do classic strategies behave and how well can they be combined". Details of the earlier design and gate follow.

### 1. Fund design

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

### 2. The pre-registration gate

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

### 3. The provisional tier, and why it is a weakness

Under the strict gate the fund would have zero sleeves. Instead of loosening the thresholds I added a second tier
(`prereg/GATE_PROVISIONAL.md`): a sleeve that passes criteria 1, 2, 4 and 5 and fails only 3 and 6 is admitted and labelled
"provisional". This was decided after seeing the gate results, so it is not pre-registered in the strict sense; it is committed and
disclosed before any fund-level number existed. The argument for waiving 3 and 6 (the DSR bar is 0.62 annual Sharpe with N=7 and one
clearly broken trial; the shift placebo cannot separate static risk premia from timing) is reasonable but is exactly the kind of argument
one makes after the fact. Read the fund as: "two sleeves with weak, uncorrected evidence", not "two validated sleeves".

### 4. Graveyard

`graveyard/<sleeve>/` keeps the prereg text and the gate report (markdown, JSON, equity curve) of every sleeve that fails the provisional
tier as well: `xasset_baseline`, `xasset_ml`, `ts_trend`, `st_reversal`, `fx_carry_value`. They are not re-tuned. `ts_trend` fails
narrowly (Sharpe at 2x cost 0.12 against a 0.15 bar, DSR 0.06).

### 5. Allocator choice

Rule fixed before evaluation (`prereg/ALLOCATOR.md`): default inverse volatility; switch only if another allocator beats it by at least
0.10 Sharpe with a paired-bootstrap p-value below 0.10; default kept with fewer than three sleeves. Result: **IV**. With two sleeves and a 50%
cap, all five allocators produce the same 50/50 book, so the comparison says nothing about allocator quality. For information only,
`reports/allocators_all_candidates.json` runs the five allocators on all seven candidates (net Sharpe: EW 0.11, IV 0.10, RP 0.09, HRP 0.13,
MV -0.03; none differs significantly from IV). Fund-level backtest figures are in-sample for the gate and optimistically biased;
`reports/tearsheet.md` shows them with the 60/40 comparison.

### 6. Backtest versus live

Backtest and live are never mixed. The backtest (`reports/backtest/`, `reports/tearsheet.md` section 2) ends on the day the repository is initialised.
The live record (`track_record/`) begins at the first `scripts/daily_run.py` run: NAV = 100, then each later trading day
appends NAV, positions, netted trades, sleeve P&L attribution and the decisions made for the next close. A decision is logged
at close `d` and filled at close `d+1`, so each day's fills use targets that were written down the day before. Rows already
written are never modified; running twice on the same date is a no-op (tested). Volatility and Sharpe are not reported
before 60 live trading days. `track_record/summary.json` (backtest summary, plus live fields once they exist) is
the file the website reads.

`.github/workflows/daily.yml` (weekdays 22:30 UTC, after the US close) runs the same script and commits the appended rows. It is
**not active** until the repository is pushed and Actions is enabled by its owner.

### 6b. Round 2: more sleeves, a different gate, and a holdout (result: negative)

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

### 6c. Round 3: many sleeves plus an optimizer (result: negative on the contaminated holdout)

Idea (Federico): put many strategies in, then let a good optimizer exploit low correlation. Pre-registered in `prereg/round3/` and committed before any round-3 backtest.

- **Pool:** 24 sleeves (12 existing, including round-1/2 graveyard sleeves re-entered; 12 new from the literature at default parameters, no grid: dual momentum, Faber GTAA, quality spread, size and value factor trend, EM/DM momentum, gold vs real yields, curve slope, credit trend, cross-sectional crypto momentum, vol-scaled short vol, pairs reversion).
- **Gate v3 is a rule change, declared as such:** positive in-sample net Sharpe (at least 60 months) plus an *alpha* placebo (returns residualised on SPY with a causal rolling beta; real alpha Sharpe must beat the 75th percentile of 200 time-shifts). No t-stat threshold. This fixes v2's placebo, which long-biased sleeves could not beat. 12 of 24 sleeves passed.
- **Optimizer:** monthly walk-forward, expanding window, covariance from past data only (pairwise correlations, PSD clip, 30% shrinkage), 15% per-sleeve cap. Six allocators compared on 2008-2022 (EW, IV, ERC, HRP, shrunk MV, max-diversification). Rule fixed in advance: default ERC unless another beats it by 0.10 score and p<0.10. None did, so **ERC**.
- **Diversification:** average pairwise sleeve correlation 0.06, effective number of bets 5.1 (of 12), diversification ratio 2.7.
- **Results (net of costs, excess of cash):** in-sample 2003-2022 Sharpe 0.76 (95% CI 0.39 to 1.15) vs 60/40 0.65, max drawdown -9.4% vs -32.5%. Holdout 2023-2026: **-0.35** (CI -1.36 to 0.56) vs 60/40 0.92. The 0.7 target is not met out of sample. DSR in-sample 0.45 with N=26 trials counted across rounds 1-3.
- **Caveats:** the 2023+ window was already seen in round 2, so it is only partially out of sample; the real out-of-sample is the live paper record. The in-sample result is below the DSR significance region. Shorts are assumed borrowable; crypto_xs and crypto_trend carry survivorship risk (coins chosen with hindsight). Sleeves that failed gate v3 are in `graveyard/round3/`. The live fund now runs the round-3 frozen config regardless of the holdout, as pre-registered. Not iterated further.
- Files: `reports/round3/` (gate results, allocator comparison, frozen config, holdout result), `scripts/run_round3.py`, `scripts/run_round3_holdout.py`, `scripts/finalize_round3_live.py`.


## Limitations

- The 2023+ holdout is partially contaminated. The live record is the only clean out-of-sample evidence and is short.
- 43 trials counted in the DSR (26 earlier, tail_hedge, 16 combiners); the count may still understate the true search.
- tail_hedge (VIXY) is new in round 4 and has data only from 2011. VIXY is a decaying instrument; crypto has survivorship and short history (2015+); shorts are assumed borrowable at 50 bps.
- DRO is the Wasserstein expected-loss form, not full DRO-CVaR. No drawdown-constrained optimiser. No nonlinear shrinkage. E2E and ONS are simple versions with pre-registered hyperparameters, not tuned.
- Prereg erratum: the text said 16 combiners but listed 15; the round-3 MV was added as the 16th before any backtest.
- Fills at next close, daily ETF data, assumed costs; no market impact model.

## Reproduce

```bash
make venv data test
PYTHONPATH=src .venv/bin/python scripts/run_round4.py          # in-sample leaderboard, freezes the flagship
PYTHONPATH=src .venv/bin/python scripts/run_round4_holdout.py  # 2023+ holdout, run once
PYTHONPATH=src .venv/bin/python scripts/daily_run.py           # appends one day per ledger, idempotent
```

The scheduled GitHub workflow is kept inactive; nothing is pushed.
