# Round 2 frozen protocol: diversified sleeves, gate v2

Written and committed BEFORE any round-2 backtest was run. Nothing below is changed after results.

## Why a second gate
Gate v1 (protocols/GATE.md) asks every sleeve to be good on its own (Sharpe >= 0.30, DSR >= 0.5, placebo at the 95th
percentile). That is the right bar for a stand-alone product, and too strict for one component of a pooled fund,
where a sleeve with a modest Sharpe and low correlation to the others still raises the fund's Sharpe. Round 2
therefore uses a sleeve gate on stand-alone quality AND marginal contribution (gate_v2.json). v1, its verdicts and the
graveyard stay as they are in git history and in the README (disclosed as a change of rule between rounds).

## The logic, and what is NOT done
N sleeves with Sharpe s and average pairwise correlation rho combine to about s*sqrt(N/(1+(N-1)rho)). The target is
reached (if at all) by diversification across economically distinct, literature-based sleeves, never by tuning:
every sleeve has exactly ONE configuration, literature defaults, no grid. If the fund lands below 0.7 that is the
result. No second iteration is run; one would be described, not executed.

## Split
Selection-window = data through 2022-12-31. Final window = 2023-01-01 to the last available date, evaluated once at the end.
Disclosure that matters: `vix_carry` and `risk_parity` were selected in round 1 on the full history (they saw 2023+),
so the final window is NOT clean for those two. It is clean for the six new sleeves (their parameters are fixed here,
before running them), but the author knows the market path of 2023-2026, which cannot be undone.

## Sleeves (one configuration each; all rebalance dates are calendar rules; same engine, costs and timing as round 1:
## decision at close d, fill at close d+1; excess returns over cash; one-way costs by bucket; 50 bps/yr borrow on shorts)

| name | economic source | literature | rule (frozen) | rebalance | sizing |
|---|---|---|---|---|---|
| ts_trend_v2 | time-series trend, 43-ETF v1 universe | Hurst-Ooi-Pedersen 2017; Baltas-Kosowski 2013 | s_i = mean over h in {21,63,126,252} of clip(ret_h / (vol63 * sqrt(h)), -2, 2) / 2, in [-1,1] (continuous, not sign-only); w_i = s_i * 10%/vol63_i / N_eligible | weekly (Friday) | cov-scaled to 10% vol, gross <= 3 |
| sector_mom | industry momentum, 9 SPDR sectors (XLB XLE XLF XLI XLK XLP XLU XLV XLY) | Moskowitz-Grinblatt 1999 | rank by 12-1 month return (t-252 to t-21); long top 3, short bottom 3, equal weight | month-end | cov-scaled to 10% vol, gross <= 3 |
| low_beta | betting against beta, ETF form | Frazzini-Pedersen 2014 | long 50/50 USMV+SPLV, short SPHB; each leg scaled to unit beta vs SPY (beta = 0.5*OLS beta 252d + 0.5*1, Vasicek shrink), so the spread is beta-neutral | month-end | cov-scaled to 10% vol, gross <= 3 |
| vix_carry | variance risk premium (reused from v1, unchanged) | Simon-Campasano 2014; Whaley 2013 | as protocols/vix_carry.md | daily filter | as v1 |
| risk_parity | defensive multi-asset risk parity (reused from v1, unchanged) | Asness-Frazzini-Pedersen 2012 | as protocols/risk_parity.md | month-end | as v1 |
| tom_seasonality | turn-of-the-month effect | Lakonishok-Smidt 1988; McConnell-Xu 2008 | long SPY (weight 1.0) for returns on trading days -1..+3 around month end (calendar business-day rule), cash otherwise | monthly window | fixed weight 1.0, no scaling |
| crypto_trend | crypto time-series momentum | Liu-Tsyvinski 2021; Liu-Tsyvinski-Wu 2022 | per coin (BTC-USD, ETH-USD) same blended signal as ts_trend_v2, long/flat: w = max(s,0) * 5%/vol63 per coin, cap 0.25 per coin | weekly (Friday) | small fixed risk budget; cost 25 bps one-way |
| bond_carry | Treasury carry and roll-down | Koijen-Moskowitz-Pedersen-Vrugt 2018 | cross-section of SHY, IEI, IEF, TLT: carry = yield - cash + duration*slope roll-down (features.carry_raw), divided by duration; long top 2, short bottom 2, each leg weighted by inverse 126d vol | month-end | cov-scaled to 10% vol |
| cmdty_mom | commodity momentum (public ETFs, no curve data needed) | Miffre-Rallis 2007; Moskowitz-Ooi-Pedersen 2012 | GLD SLV USO UNG DBA DBB, rank by 12-1 month return; long top 2, short bottom 2 | month-end | cov-scaled to 10% vol |

Not run, by prior: FX carry/value (failed in round 1, no new information, would be a repeat); overnight-vs-intraday SPY
(a daily round trip at 2 bps each way costs about 10%/yr, larger than the documented premium; excluded before testing,
not backtested). New ETF costs: sectors 2 bps, USMV/SPLV 3 bps, SPHB 5 bps, SPY 2 bps, BTC/ETH 25 bps one-way.
Crypto net exposure is limited to 0.25 of NAV at fund level (new class cap, like volatility products).

## Fund construction (frozen)
Allocator by the rule in protocols/ALLOCATOR.md, applied selection-window (default inverse-vol; 8 sleeves so the rule is
active). Fund vol target 10%, same limits as round 1 plus crypto net <= 0.25. Walk-forward weights are causal, so
a single run covers selection-window and final window; only the admission list is decided from selection-window data.

## Trials
v1: 7. v2 new: 7 (ts_trend_v2, sector_mom, low_beta, tom_seasonality, crypto_trend, bond_carry, cmdty_mom).
vix_carry and risk_parity are re-gated, not new trials. Deflated Sharpe uses N = 14, plus 5 allocator comparisons
reported separately. Any extra variant ever run is appended to protocols/trial_log.csv.

## Reporting
Sleeve table (Sharpe, CI, t-stat, 2x cost, subperiods, placebo, marginal), sleeve correlation matrix (selection-window
monthly), admitted/rejected list (rejects go to graveyard/round2/), fund selection-window vs final window vs 60/40, DSR.
