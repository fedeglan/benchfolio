# Round 3 frozen protocol: many sleeves, light filter, optimizer does the work

Written and committed BEFORE any round-3 backtest. Federico's design: put in many strategies and use a good optimizer that
exploits their low correlation. Selection and weighting move from the gate to the allocator, evaluated walk-forward.
No parameter is searched; every sleeve has one literature-default configuration. This is the last round: the result is
reported as it comes out and nothing is iterated.

## Honest caveats fixed in advance
- 2023+ is already examined in earlier rounds (seen in round 2). The live paper track record is the only real out-of-sample.
- The 12 older sleeves in the pool were seen in rounds 1-2 (their graveyard verdicts are in git history). Putting them back
  in the pool under a light filter is a change of rule, disclosed in the README. `xasset_baseline` and `xasset_ml` are excluded
  a priori (research-run weight files, no live decision rule).
- Gate v3 is not a statistical-significance gate. A pool of ~20 sleeves with an selection-window optimizer is a selection machine;
  the deflated Sharpe counts N = 26 trials and is the number to trust, together with the final window and the live record.

## Pool (24 sleeves)
Existing (12, unchanged code and parameters, see protocols/*.md and protocols/round2/README.md): ts_trend, vix_carry, st_reversal,
risk_parity, fx_carry_value, ts_trend_v2, sector_mom, low_beta, tom_seasonality, crypto_trend, bond_carry, cmdty_mom.

New (12 trials), literature defaults. Common engine/timing/costs as before; decision at close d, fill at close d+1.
"cov-scaled" = rows scaled to 10% vol with the round-1 shrunk 126d covariance, gross <= 3. Month-end/Friday are calendar rules.

| name | idea | literature | rule (frozen) |
|---|---|---|---|
| dual_mom | dual momentum GEM | Antonacci 2014 | month-end: if max(12m ret of SPY, EFA) > 12m cash return hold the better of the two at weight 1.0, else AGG 1.0 |
| faber_gtaa | tactical asset allocation | Faber 2007 | month-end: SPY, EFA, IEF, DBC, VNQ each 0.20 if price > 210d SMA else cash |
| quality_spread | quality minus junk, ETF form | Asness-Frazzini-Pedersen 2019 | month-end: long QUAL, short SPY x beta (beta = 0.5*252d OLS beta + 0.5), cov-scaled |
| size_trend | factor momentum, size | Gupta-Kelly 2019; Fama-French | month-end: spread IWM/SPY; +1 (long IWM, short SPY, 1:1) if ratio > 210d SMA else -1; cov-scaled |
| value_trend | factor momentum, value | Gupta-Kelly 2019 | same rule on IWD/IWF |
| em_dm_mom | country/region momentum | Asness-Moskowitz-Pedersen 2013 | month-end: long the winner, short the loser of EEM vs EFA by 12-1 month return, 1:1, cov-scaled |
| gold_real | gold and real yields | Erb-Harvey 2013 | weekly: long GLD, w = min(1, 10%/vol63), only if the 63d change of the 10y TIPS yield (FRED DFII10, lagged 1 day) is < 0 |
| curve_slope | curve factor momentum | Moskowitz-Ooi-Pedersen 2012 applied to slope | month-end: sign of 63d change in (10y - 2y); steepener (long SHY x 3.95, short IEF, duration-neutral) when steepening, flattener when flattening; cov-scaled |
| credit_trend | credit spread timing with trend | Faber 2007; Gilchrist-Zakrajsek 2012 | month-end: if HYG > 210d SMA long HYG 1.0 and short IEF 0.53 (duration hedge), else flat; cov-scaled |
| crypto_xs | cross-sectional crypto momentum | Liu-Tsyvinski-Wu 2022 | weekly: BTC ETH LTC XRP DOGE ADA BNB (each needs 90d history), rank by 28d return, long top 2 / short bottom 2, cov-scaled gross <= 2. Caveats: universe is chosen with hindsight (survivorship), shorts assumed borrowable at the flat 50 bps/yr: optimistic |
| vix_volscaled | short-vol with a vol-scaled hedge instead of the drawdown exit | Simon-Campasano 2014 | daily: hold SVXY with weight min(0.30, 3.0/VIX) while VIX < VIX3M (contango), else flat; no delay, no drawdown rule |
| pairs_rev | pairs reversion on economic twins | Gatev-Goetzmann-Rouwenhorst 2006 | pairs fixed a priori (EWA/EWC, EWG/EWU, GLD/SLV, no cointegration test on the results); z-score of log ratio over 126d; enter at |z|>2 (short rich, long cheap), exit at |z|<0.5 or after 40 trading days; weights +-0.5 per leg per pair /3 pairs; daily; cov-scaled |

New data: IWD, IWF, QUAL (ETF closes), LTC-USD XRP-USD DOGE-USD ADA-USD BNB-USD (Yahoo), DFII10 (FRED). Costs: IWD/IWF/QUAL 3 bps, others as
the existing buckets, new coins 25 bps one-way.
Not built, by prior: overnight-vs-intraday SPY (daily round trip about 10%/yr in costs, and the engine is close-to-close) and
pre-holiday effect (needs an exchange holiday calendar that is not in the data); neither is backtested.

## Gate v3 (protocols/round3/gate_v3.json)
Selection-window (through 2022-12-31) only: at least 60 months, net Sharpe > 0, and an ALPHA placebo: real alpha Sharpe above the 75th percentile of 200
circular-shift placebos, with alpha = daily net excess return minus causal rolling beta x SPY excess return. Declared methodological fix of v2's placebo.
No t-stat threshold. Everything passing goes to the allocator.

## Optimizer (the core), frozen
Monthly, walk-forward, expanding window, data <= month-end only. Sleeves are eligible once they have 36 months of their own history.
Covariance: vols from each sleeve's own history; correlations pairwise-complete (>= 24 overlapping months); projected to PSD (eigenvalue floor 1e-4);
shrunk 30% toward the constant-correlation target (average off-diagonal correlation). All weights long-only, sum to 1,
cap 15% per sleeve (cap = max(15%, 1/n) while fewer than 7 sleeves are eligible).
Candidates: EW; IV (1/sigma); ERC (equal risk contribution); HRP (single linkage on sqrt((1-corr)/2)); MV (long-only, risk aversion 4,
expected returns = 90% equal-Sharpe prior [mean sample Sharpe x own vol] + 10% sample mean); MDP (maximum diversification ratio, Choueifaty-Coignard 2008).
Fund overlay (all candidates identical): fund vol target 10% (63d realised vol, scale in [0.25, 2.0], re-estimated at month-ends), gross <= 3,
net in [-0.5, 1.5], |w| per asset <= 0.5, net per asset class <= 1.0 (volatility ETPs and crypto <= 0.25), positions netted across sleeves before trading, costs on netted trades.
Selection rule: window 2008-01-01 to 2022-12-31; score = net Sharpe - 0.02 x annual turnover (sum |dw| per year, NAV multiples).
Default ERC. Another allocator replaces it only if score >= ERC's + 0.10 AND the paired stationary-bootstrap p-value of the net-Sharpe difference vs ERC < 0.10;
if several qualify take the highest score.
Diagnostics reported: effective number of bets (Meucci entropy of principal-component risk contributions, selection-window covariance, average weights),
diversification ratio, average pairwise sleeve correlation.

## Evaluation and live
Selection-window through 2022 (walk-forward); final window 2023+ evaluated once after the freeze commit, labelled already examined in earlier rounds.
Fund-level deflated Sharpe with N = 26. Then fund/config.json points to the frozen fund (admitted sleeves + chosen allocator), regardless of the final window result,
because live paper trading is the real out-of-sample (decided in advance; no capital is involved).
