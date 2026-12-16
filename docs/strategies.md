# Strategy catalogue

59 strategies in 11 families; variants are listed under their parent and are not distinct ideas. Each strategy uses fixed literature-default parameters and no per-strategy tuning. Cards are generated from `benchfolio/_engine/fund/catalogue.py` and the strategy classes.

## trend

### `ts_trend_v2`
- **Rule:** Time-series trend, blended multi-horizon strength (weekly, vol-scaled)
- **Citation:** Moskowitz-Ooi-Pedersen 2012; Hurst-Ooi-Pedersen 2017
- **Rationale:** Own-asset past returns predict own future returns: under-reaction, herding and hedging demand create trends.
- **Universe / data:** Liquid ETFs across equities, bonds, commodities, FX, blended 1/3/12-month signals, volatility-scaled.
- **Failure modes:** Whipsaw in range-bound markets and at sharp reversals (2023 rate-regime flips).
- **Full walk-forward Sharpe:** 0.27 (95% CI -0.09 to 0.63), max drawdown -23.2%

### `tsmom_12m`
- **Rule:** Time-series momentum, sign of 12-month return, equal risk per asset (monthly)
- **Citation:** Moskowitz-Ooi-Pedersen 2012
- **Rationale:** Own-asset 12-month return sign predicts the next month.
- **Universe / data:** 43 liquid ETFs (equity, bond, commodity, FX), equal risk per asset.
- **Failure modes:** Whipsaw at trend reversals.
- **Full walk-forward Sharpe:** 0.41 (95% CI 0.07 to 0.77), max drawdown -15.8%

### `trend_equity` (variant of `tsmom_12m`)
- **Rule:** 12-month time-series momentum, equities only
- **Citation:** Moskowitz-Ooi-Pedersen 2012
- **Rationale:** Variant: the same rule on equities only.
- **Universe / data:** Equity ETFs.
- **Failure modes:** Equity-only trend misses diversification.
- **Full walk-forward Sharpe:** 0.32 (95% CI -0.08 to 0.73), max drawdown -35.2%

### `trend_bonds` (variant of `tsmom_12m`)
- **Rule:** 12-month time-series momentum, bonds only
- **Citation:** Moskowitz-Ooi-Pedersen 2012
- **Rationale:** Variant: bonds only.
- **Universe / data:** Bond ETFs.
- **Failure modes:** Rate-regime flips (2022).
- **Full walk-forward Sharpe:** 0.02 (95% CI -0.37 to 0.41), max drawdown -13.7%

### `trend_commodity` (variant of `tsmom_12m`)
- **Rule:** 12-month time-series momentum, commodities only
- **Citation:** Moskowitz-Ooi-Pedersen 2012
- **Rationale:** Variant: commodities only.
- **Universe / data:** Commodity ETFs.
- **Failure modes:** Sharp reversals.
- **Full walk-forward Sharpe:** 0.30 (95% CI -0.12 to 0.72), max drawdown -23.0%

### `trend_fx` (variant of `tsmom_12m`)
- **Rule:** 12-month time-series momentum, currencies only
- **Citation:** Moskowitz-Ooi-Pedersen 2012
- **Rationale:** Variant: currencies only.
- **Universe / data:** Currency ETFs.
- **Failure modes:** Range-bound FX.
- **Full walk-forward Sharpe:** -0.19 (95% CI -0.59 to 0.17), max drawdown -44.4%

### `donchian_breakout`
- **Rule:** Donchian 100-day channel breakout, long/short, weekly
- **Citation:** Donchian 1960s; Faith 2007 (Turtle rules)
- **Rationale:** A break of the 100-day channel marks a persistent move.
- **Universe / data:** 43 ETFs.
- **Failure modes:** False breakouts.
- **Full walk-forward Sharpe:** 0.14 (95% CI -0.23 to 0.52), max drawdown -26.4%

### `ma_crossover`
- **Rule:** SMA 50/200 crossover, long/short, weekly
- **Citation:** Brock-Lakonishok-LeBaron 1992
- **Rationale:** SMA(50) over SMA(200) identifies the medium-term trend.
- **Universe / data:** 43 ETFs.
- **Failure modes:** Slow exits.
- **Full walk-forward Sharpe:** 0.09 (95% CI -0.30 to 0.51), max drawdown -35.4%

### `macd_trend`
- **Rule:** MACD (8,24)/(16,48)/(32,96) average sign, long/short, weekly
- **Citation:** Baz et al. 2015 (Man AHL)
- **Rationale:** Average sign of three EMA-difference pairs spreads horizon risk.
- **Universe / data:** 43 ETFs.
- **Failure modes:** Correlated with the other trend rules.
- **Full walk-forward Sharpe:** 0.14 (95% CI -0.20 to 0.50), max drawdown -29.1%

## xs momentum

### `sector_mom`
- **Rule:** Industry momentum, SPDR sectors (12-1, long 3 / short 3, monthly)
- **Citation:** Jegadeesh-Titman 1993; Asness-Moskowitz-Pedersen 2013
- **Rationale:** Winners keep winning relative to losers over 3-12 months: slow information diffusion and behavioural under-reaction.
- **Universe / data:** US sector ETFs, 12-1 month rank, long top / short bottom.
- **Failure modes:** Momentum crashes at market rebounds; crowding.
- **Full walk-forward Sharpe:** -0.01 (95% CI -0.39 to 0.36), max drawdown -34.6%

### `cmdty_mom`
- **Rule:** Commodity momentum, public ETFs (12-1, long 2 / short 2, monthly)
- **Citation:** Miffre-Rallis 2007; Gorton-Rouwenhorst 2006
- **Rationale:** Commodity futures trend because inventories and supply adjust slowly.
- **Universe / data:** Commodity ETFs, 12-1 rank with implied-volatility filter.
- **Failure modes:** Sharp reversals; ETF roll costs are not the futures roll.
- **Full walk-forward Sharpe:** 0.48 (95% CI 0.06 to 0.92), max drawdown -21.3%

### `em_dm_mom`
- **Rule:** EM vs DM relative 12-1 momentum (EEM vs EFA), monthly
- **Citation:** Round 1-3 research strategy (see docs/research-log.md)
- **Rationale:** EM vs DM relative 12-1 momentum (EEM vs EFA), monthly
- **Universe / data:** ETF universe
- **Failure modes:** See research log.
- **Full walk-forward Sharpe:** -0.04 (95% CI -0.43 to 0.35), max drawdown -18.7%

### `country_mom`
- **Rule:** Country equity momentum, 22 country ETFs, 12-1, long 4 / short 4 (monthly)
- **Citation:** Asness-Moskowitz-Pedersen 2013; Rouwenhorst 1998
- **Rationale:** Winning countries keep winning (slow capital flows).
- **Universe / data:** 22 country ETFs (no backfill).
- **Failure modes:** Momentum crashes.
- **Full walk-forward Sharpe:** -0.12 (95% CI -0.54 to 0.30), max drawdown -50.8%

### `asset_class_mom`
- **Rule:** Cross-asset momentum within equity, bond, commodity and FX classes, top/bottom third (monthly)
- **Citation:** Asness-Moskowitz-Pedersen 2013
- **Rationale:** Momentum ranks within each asset class, then equal-risk across classes.
- **Universe / data:** 43 ETFs.
- **Failure modes:** Crashes at rebounds.
- **Full walk-forward Sharpe:** 0.19 (95% CI -0.23 to 0.63), max drawdown -29.2%

### `factor_mom`
- **Rule:** Factor momentum, 12 style ETFs, 12-1, long 3 / short 3 (monthly)
- **Citation:** Ehsani-Linnainmaa 2022; Arnott et al. 2023
- **Rationale:** Factors that did well keep doing well.
- **Universe / data:** 12 style ETFs.
- **Failure modes:** Short history of several ETFs.
- **Full walk-forward Sharpe:** -0.01 (95% CI -0.43 to 0.39), max drawdown -36.9%

### `residual_mom`
- **Rule:** Residual (market-neutral) sector momentum, 12-1, long 3 / short 3 (monthly)
- **Citation:** Blitz-Huij-Martens 2011
- **Rationale:** Momentum in market-beta-adjusted returns is steadier.
- **Universe / data:** SPDR sectors.
- **Failure modes:** Beta estimation noise.
- **Full walk-forward Sharpe:** -0.06 (95% CI -0.47 to 0.36), max drawdown -42.5%

### `bond_mom`
- **Rule:** Bond momentum, 11 bond ETFs, 12-1, long 3 / short 3 (monthly)
- **Citation:** Asness-Moskowitz-Pedersen 2013
- **Rationale:** Momentum across government and credit bond ETFs.
- **Universe / data:** 11 bond ETFs.
- **Failure modes:** Duration regime shifts.
- **Full walk-forward Sharpe:** -0.10 (95% CI -0.55 to 0.31), max drawdown -35.0%

### `fx_mom`
- **Rule:** Currency momentum, 6 currency ETFs, 12-1, long 2 / short 2 (monthly)
- **Citation:** Menkhoff-Sarno-Schmeling-Schrimpf 2012
- **Rationale:** Currency momentum earns a premium.
- **Universe / data:** 6 currency ETFs.
- **Failure modes:** Currency crashes.
- **Full walk-forward Sharpe:** -0.15 (95% CI -0.56 to 0.26), max drawdown -33.9%

## carry

### `fx_carry_value`
- **Rule:** FX carry + value (5y reversal proxy) on six USD crosses
- **Citation:** Lustig-Roussanov-Verdelhan 2011; Asness-Moskowitz-Pedersen 2013
- **Rationale:** High-yield currencies earn a premium for crash risk; PPP-style value mean-reverts over years.
- **Universe / data:** G10 spot FX with rate differentials from FRED, plus long-run real-rate value proxy.
- **Failure modes:** Carry unwinds in risk-off episodes (2008, 2015).
- **Full walk-forward Sharpe:** -0.28 (95% CI -0.66 to 0.11), max drawdown -35.8%

### `bond_carry`
- **Rule:** Treasury carry and roll-down, cross-section of duration (monthly)
- **Citation:** Koijen-Moskowitz-Pedersen-Vrugt 2018
- **Rationale:** Steep curves earn roll-down and term premium unless yields rise.
- **Universe / data:** Treasury ETFs (SHY/IEF/TLT) with FRED curve.
- **Failure modes:** Rate shocks erase carry (2022).
- **Full walk-forward Sharpe:** -0.26 (95% CI -0.68 to 0.18), max drawdown -33.6%

### `curve_slope`
- **Rule:** Curve factor momentum: steepener/flattener on SHY vs IEF (monthly)
- **Citation:** Round 1-3 research strategy (see docs/research-log.md)
- **Rationale:** Curve factor momentum: steepener/flattener on SHY vs IEF (monthly)
- **Universe / data:** ETF universe
- **Failure modes:** See research log.
- **Full walk-forward Sharpe:** -0.11 (95% CI -0.50 to 0.29), max drawdown -15.4%

## defensive

### `low_beta`
- **Rule:** Betting against beta: long USMV+SPLV, short SPHB, beta-neutral (monthly)
- **Citation:** Frazzini-Pedersen 2014; Baker-Bradley-Wurgler 2011
- **Rationale:** Leverage-constrained investors overpay for high-beta stocks, so low-beta earns higher risk-adjusted returns.
- **Universe / data:** Low-vol ETF versus SPY, beta-neutral.
- **Failure modes:** Long rate sensitivity; lags strong junk rallies.
- **Full walk-forward Sharpe:** 0.10 (95% CI -0.38 to 0.63), max drawdown -28.9%

### `risk_parity`
- **Rule:** Defensive risk parity across asset classes
- **Citation:** Qian 2005; Asness-Frazzini-Pedersen 2012
- **Rationale:** Balance risk, not capital, across asset classes; lever the low-vol assets.
- **Universe / data:** Equity/bond/commodity ETFs weighted by inverse volatility.
- **Failure modes:** Stock-bond correlation turning positive (2022).
- **Full walk-forward Sharpe:** 0.54 (95% CI 0.11 to 1.00), max drawdown -22.0%

### `quality_spread`
- **Rule:** Quality minus market (QUAL vs SPY, beta-neutral), monthly
- **Citation:** Round 1-3 research strategy (see docs/research-log.md)
- **Rationale:** Quality minus market (QUAL vs SPY, beta-neutral), monthly
- **Universe / data:** ETF universe
- **Failure modes:** See research log.
- **Full walk-forward Sharpe:** -0.26 (95% CI -0.84 to 0.31), max drawdown -8.9%

### `min_variance`
- **Rule:** Long-only minimum variance over 10 broad ETFs, 252d covariance (monthly)
- **Citation:** Clarke-de Silva-Thorley 2006
- **Rationale:** Long-only minimum variance with 20% diagonal shrinkage.
- **Universe / data:** 10 broad ETFs.
- **Failure modes:** Concentrates in bonds; rate risk.
- **Full walk-forward Sharpe:** 0.44 (95% CI 0.01 to 0.92), max drawdown -22.0%

### `bab_country`
- **Rule:** BAB on 22 country ETFs (beta to SPY, 252d), beta-neutral (monthly)
- **Citation:** Frazzini-Pedersen 2014
- **Rationale:** Betting against beta across countries, beta-neutral.
- **Universe / data:** 22 country ETFs.
- **Failure modes:** Long-rate sensitivity.
- **Full walk-forward Sharpe:** -0.03 (95% CI -0.44 to 0.38), max drawdown -51.2%

### `low_vol_sector`
- **Rule:** Low-volatility anomaly: long 3 lowest-vol sectors, short 3 highest (252d vol, monthly)
- **Citation:** Ang-Hodrick-Xing-Zhang 2006; Baker-Bradley-Wurgler 2011
- **Rationale:** Low-volatility sectors earn more per unit of risk.
- **Universe / data:** SPDR sectors.
- **Failure modes:** Crowded defensive sectors.
- **Full walk-forward Sharpe:** -0.02 (95% CI -0.41 to 0.36), max drawdown -37.6%

## value

### `value_trend`
- **Rule:** Value factor momentum: IWD/IWF ratio vs 10m SMA
- **Citation:** Fama-French 1992; Asness-Moskowitz-Pedersen 2013
- **Rationale:** Cheap stocks outperform expensive ones; here timed by the factor's own 10-month trend.
- **Universe / data:** IWD vs IWF ETF ratio against its 210-day average.
- **Failure modes:** Value droughts last a decade (2010s).
- **Full walk-forward Sharpe:** 0.37 (95% CI -0.00 to 0.74), max drawdown -10.1%

### `size_trend`
- **Rule:** Size factor momentum: IWM/SPY ratio vs 10m SMA
- **Citation:** Banz 1981; Fama-French 1993
- **Rationale:** Small caps carry a premium for illiquidity and risk; timed by relative trend.
- **Universe / data:** IWM vs SPY ratio against its 210-day average.
- **Failure modes:** Premium largely absent since the 1980s.
- **Full walk-forward Sharpe:** -0.14 (95% CI -0.51 to 0.25), max drawdown -19.1%

### `country_value`
- **Rule:** Country value proxy: long-term reversal (return from t-60m to t-12m), long 4 / short 4
- **Citation:** De Bondt-Thaler 1985; Asness-Moskowitz-Pedersen 2013 (5y reversal proxy)
- **Rationale:** Long-run losers mean-revert; 5y reversal is a price-only value proxy (no CAPE data).
- **Universe / data:** 22 country ETFs.
- **Failure modes:** Proxy is not true valuation.
- **Full walk-forward Sharpe:** -0.32 (95% CI -0.79 to 0.11), max drawdown -67.1%

### `fx_value`
- **Rule:** Currency value proxy: 5-year reversal, long 2 / short 2
- **Citation:** Asness-Moskowitz-Pedersen 2013
- **Rationale:** Currencies far from their 5y level revert (PPP proxy).
- **Universe / data:** 6 currency ETFs.
- **Failure modes:** Short history.
- **Full walk-forward Sharpe:** -0.04 (95% CI -0.53 to 0.45), max drawdown -23.3%

### `cmdty_value`
- **Rule:** Commodity value proxy: 5-year reversal, long 2 / short 2
- **Citation:** Asness-Moskowitz-Pedersen 2013
- **Rationale:** 5y reversal as commodity value proxy.
- **Universe / data:** 8 commodity ETFs.
- **Failure modes:** Short history.
- **Full walk-forward Sharpe:** -0.00 (95% CI -0.57 to 0.54), max drawdown -31.8%

### `sector_value`
- **Rule:** Sector value proxy: 5-year reversal (De Bondt-Thaler), long 3 / short 3
- **Citation:** De Bondt-Thaler 1985
- **Rationale:** Sector 5y reversal.
- **Universe / data:** SPDR sectors.
- **Failure modes:** Structural decline sectors.
- **Full walk-forward Sharpe:** -0.53 (95% CI -1.00 to -0.07), max drawdown -76.7%

## volatility

### `vix_carry`
- **Rule:** VIX term-structure short-vol (SVXY) with regime filters
- **Citation:** Carr-Wu 2009; Bollerslev-Tauchen-Zhou 2009
- **Rationale:** Implied variance exceeds realised: selling insurance earns a premium with crash risk.
- **Universe / data:** Short-vol ETF (SVXY) in contango with drawdown exit.
- **Failure modes:** Volmageddon-type losses in days (Feb 2018).
- **Full walk-forward Sharpe:** 0.44 (95% CI -0.05 to 0.89), max drawdown -12.9%

### `tail_hedge`
- **Rule:** Constant long volatility (VIXY at +5% of NAV, monthly): expected negative carry, crisis diversifier
- **Citation:** Bhansali 2014; Taleb 2012
- **Rationale:** Long volatility pays in crises. Expected carry is negative; the value is the diversification.
- **Universe / data:** VIXY at 5% of NAV, constant.
- **Failure modes:** Steady decay (roll yield) in calm markets.
- **Full walk-forward Sharpe:** -0.58 (95% CI -1.25 to -0.03), max drawdown -69.7%

### `vol_managed_spy`
- **Rule:** Volatility-managed S&P 500 (10% / 21d realised vol, cap 2x, monthly)
- **Citation:** Moreira-Muir 2017
- **Rationale:** Scale equity by inverse trailing variance; volatility is more predictable than returns.
- **Universe / data:** SPY.
- **Failure modes:** Fast vol spikes.
- **Full walk-forward Sharpe:** 0.70 (95% CI 0.28 to 1.16), max drawdown -19.6%

### `vrp_term_structure`
- **Rule:** Long SPY when the VIX curve is in contango (VIX3M > VIX), weekly
- **Citation:** Carr-Wu 2009; Simon-Campasano 2014
- **Rationale:** VIX in contango signals a positive variance risk premium.
- **Universe / data:** SPY, CBOE VIX and VIX3M.
- **Failure modes:** Late in sudden spikes.
- **Full walk-forward Sharpe:** 0.71 (95% CI 0.32 to 1.17), max drawdown -10.1%

## tactical

### `faber_gtaa`
- **Rule:** Faber GTAA: 5 assets, 10-month SMA filter, monthly
- **Citation:** Faber 2007
- **Rationale:** Own 10-month moving-average filter cuts exposure in prolonged bear markets.
- **Universe / data:** SPY, EFA, IEF, DBC, VNQ at 20% each, in cash when below the SMA.
- **Failure modes:** Whipsaw; late re-entry.
- **Full walk-forward Sharpe:** 0.38 (95% CI -0.05 to 0.80), max drawdown -20.7%

### `dual_mom`
- **Rule:** Dual momentum GEM (SPY/EFA vs cash, else AGG), monthly
- **Citation:** Round 1-3 research strategy (see docs/research-log.md)
- **Rationale:** Dual momentum GEM (SPY/EFA vs cash, else AGG), monthly
- **Universe / data:** ETF universe
- **Failure modes:** See research log.
- **Full walk-forward Sharpe:** 0.59 (95% CI 0.17 to 1.03), max drawdown -13.7%

### `paa`
- **Rule:** Protective Asset Allocation (12 assets, momentum = price/SMA12 - 1, top 6, a=1)
- **Citation:** Keller-Keuning 2016
- **Rationale:** Protective asset allocation moves to bonds as breadth deteriorates.
- **Universe / data:** 12 ETFs.
- **Failure modes:** Whipsaw.
- **Full walk-forward Sharpe:** 0.80 (95% CI 0.36 to 1.24), max drawdown -20.9%

### `daa`
- **Rule:** Defensive Asset Allocation (canary EEM+AGG, 13612W momentum, top 6 of 12)
- **Citation:** Keller-Keuning 2018
- **Rationale:** Canary assets signal when to defend.
- **Universe / data:** 15 ETFs.
- **Failure modes:** Canary false alarms.
- **Full walk-forward Sharpe:** 0.60 (95% CI 0.08 to 1.11), max drawdown -24.5%

### `vaa`
- **Rule:** Vigilant Asset Allocation G4 (SPY/EFA/EEM/AGG vs LQD/IEF/SHY, 13612W)
- **Citation:** Keller-Keuning 2017
- **Rationale:** Vigilant allocation: any weak offensive asset triggers defence.
- **Universe / data:** 7 ETFs.
- **Failure modes:** Concentration in one asset.
- **Full walk-forward Sharpe:** 0.74 (95% CI 0.35 to 1.12), max drawdown -12.8%

### `permanent_portfolio`
- **Rule:** Permanent Portfolio 25% SPY / TLT / GLD / SHY, monthly rebalanced (Browne 1981)
- **Citation:** Browne 1981
- **Rationale:** Four equal assets cover four macro regimes.
- **Universe / data:** SPY, TLT, GLD, SHY.
- **Failure modes:** Cash drag.
- **Full walk-forward Sharpe:** 0.75 (95% CI 0.31 to 1.19), max drawdown -22.2%

### `all_weather`
- **Rule:** All-weather style fixed weights 30% SPY / 40% TLT / 15% IEF / 7.5% GLD / 7.5% DBC (Dalio-style, published allocation)
- **Citation:** Published retail all-seasons allocation (Dalio-style)
- **Rationale:** Fixed 30/40/15/7.5/7.5 across growth, rates, inflation.
- **Universe / data:** SPY, TLT, IEF, GLD, DBC.
- **Failure modes:** Long-bond drawdowns (2022).
- **Full walk-forward Sharpe:** 0.58 (95% CI 0.13 to 1.10), max drawdown -24.9%

### `classic_6040`
- **Rule:** Classic 60/40 SPY/AGG, monthly rebalanced
- **Citation:** Static benchmark
- **Rationale:** 60% equities and 40% bonds, monthly rebalanced.
- **Universe / data:** SPY, AGG.
- **Failure modes:** Positive stock-bond correlation.
- **Full walk-forward Sharpe:** 0.68 (95% CI 0.23 to 1.14), max drawdown -18.6%

## seasonality

### `tom_seasonality`
- **Rule:** Turn-of-the-month: long SPY on trading days -1..+3 around month end
- **Citation:** Ariel 1987; Lakonishok-Smidt 1988
- **Rationale:** Flows (pay, pensions) concentrate at month-end, lifting equities around the turn.
- **Universe / data:** SPY held in the last 2 and first business days of the month.
- **Failure modes:** Anomaly decays once known.
- **Full walk-forward Sharpe:** 0.32 (95% CI -0.05 to 0.71), max drawdown -6.7%

### `halloween`
- **Rule:** Long SPY from end-October to end-April (Halloween indicator), monthly
- **Citation:** Bouman-Jacobsen 2002
- **Rationale:** Equity returns concentrate between November and April.
- **Universe / data:** SPY.
- **Failure modes:** Anomaly decay.
- **Full walk-forward Sharpe:** 0.52 (95% CI 0.11 to 0.97), max drawdown -14.3%

### `pre_holiday`
- **Rule:** Long SPY on the trading day before NYSE holidays
- **Citation:** Ariel 1990; Lakonishok-Smidt 1988
- **Rationale:** Equities rise the day before holidays.
- **Universe / data:** SPY, rule-based NYSE calendar.
- **Failure modes:** Tiny edge versus costs.
- **Full walk-forward Sharpe:** 0.31 (95% CI -0.05 to 0.67), max drawdown -2.7%

### `january_size`
- **Rule:** January small-cap effect: long IWM / short SPY during January (Keim 1983)
- **Citation:** Keim 1983
- **Rationale:** Small caps outperform in January.
- **Universe / data:** IWM minus SPY.
- **Failure modes:** Weak since the 1980s.
- **Full walk-forward Sharpe:** -0.05 (95% CI -0.47 to 0.34), max drawdown -5.7%

### `sell_in_may_sectors`
- **Rule:** Nov-Apr long cyclical (XLY,XLI,XLB,XLK) / short defensive (XLP,XLU,XLV) sectors
- **Citation:** Jacobsen-Visaltanachoti 2009
- **Rationale:** Cyclical-minus-defensive sector spread in winter months.
- **Universe / data:** SPDR sectors.
- **Failure modes:** Anomaly decay.
- **Full walk-forward Sharpe:** 0.18 (95% CI -0.23 to 0.58), max drawdown -37.2%

### `santa_claus`
- **Rule:** Long SPY over the last 5 trading days of December and first 2 of January
- **Citation:** Hirsch (Stock Trader's Almanac); Ariel 1987
- **Rationale:** Year-end rally over 7 trading days.
- **Universe / data:** SPY.
- **Failure modes:** Few observations per year.
- **Full walk-forward Sharpe:** 0.20 (95% CI -0.22 to 0.52), max drawdown -3.5%

## crypto

### `crypto_trend`
- **Rule:** Crypto trend, BTC/ETH long/flat, blended signal, small risk budget (weekly)
- **Citation:** Liu-Tsyvinski 2021; Hurst-Ooi-Pedersen-style rules
- **Rationale:** Retail-driven markets show strong time-series momentum.
- **Universe / data:** BTC and ETH, 252-day trend, volatility-scaled.
- **Failure modes:** Short, extreme history; survivorship in the choice of coins.
- **Full walk-forward Sharpe:** 0.94 (95% CI 0.34 to 1.50), max drawdown -13.5%

### `crypto_xs`
- **Rule:** Cross-sectional crypto momentum (28d, long 2 / short 2, weekly)
- **Citation:** Round 1-3 research strategy (see docs/research-log.md)
- **Rationale:** Cross-sectional crypto momentum (28d, long 2 / short 2, weekly)
- **Universe / data:** ETF universe
- **Failure modes:** See research log.
- **Full walk-forward Sharpe:** -0.06 (95% CI -0.79 to 0.55), max drawdown -31.4%

## relative value

### `pairs_rev`
- **Rule:** Pairs reversion on economic twins (z-score 126d, enter 2, exit 0.5, timeout 40d)
- **Citation:** Gatev-Goetzmann-Rouwenhorst 2006
- **Rationale:** Economically linked assets mean-revert in relative price.
- **Universe / data:** EWA/EWC, EWG/EWU, GLD/SLV, 126-day z-score of the log ratio.
- **Failure modes:** Structural breaks; spreads that never revert.
- **Full walk-forward Sharpe:** -0.28 (95% CI -0.67 to 0.12), max drawdown -49.1%

### `st_reversal`
- **Rule:** Short-term cross-asset reversal (weekly, within class)
- **Citation:** Round 1-3 research strategy (see docs/research-log.md)
- **Rationale:** Short-term cross-asset reversal (weekly, within class)
- **Universe / data:** ETF universe
- **Failure modes:** See research log.
- **Full walk-forward Sharpe:** -0.92 (95% CI -1.34 to -0.55), max drawdown -87.9%

### `sector_pairs`
- **Rule:** Mean reversion on 5 fixed sector pairs (z>2 entry, exit at 0), weekly
- **Citation:** Gatev-Goetzmann-Rouwenhorst 2006
- **Rationale:** Five economically paired sector ETFs mean-revert in relative price.
- **Universe / data:** SPDR sectors.
- **Failure modes:** Structural breaks.
- **Full walk-forward Sharpe:** 0.21 (95% CI -0.15 to 0.59), max drawdown -18.6%

## macro

### `gold_real`
- **Rule:** Gold long when real yields are falling (63d change in 10y TIPS yield < 0), weekly
- **Citation:** Round 1-3 research strategy (see docs/research-log.md)
- **Rationale:** Gold long when real yields are falling (63d change in 10y TIPS yield < 0), weekly
- **Universe / data:** ETF universe
- **Failure modes:** See research log.
- **Full walk-forward Sharpe:** 0.26 (95% CI -0.19 to 0.68), max drawdown -23.1%

### `credit_trend`
- **Rule:** Credit timing: long HYG / short IEF (duration hedge) when HYG > 10m SMA, monthly
- **Citation:** Round 1-3 research strategy (see docs/research-log.md)
- **Rationale:** Credit timing: long HYG / short IEF (duration hedge) when HYG > 10m SMA, monthly
- **Universe / data:** ETF universe
- **Failure modes:** See research log.
- **Full walk-forward Sharpe:** 0.22 (95% CI -0.29 to 0.79), max drawdown -14.4%

### `yc_equity_timing`
- **Rule:** SPY unless the 10y-3m Treasury curve is inverted, then IEF (monthly)
- **Citation:** Estrella-Mishkin 1998
- **Rationale:** An inverted 10y-3m curve precedes recessions.
- **Universe / data:** SPY, IEF, FRED Treasury curve.
- **Failure modes:** Few signals; long lead time.
- **Full walk-forward Sharpe:** 0.53 (95% CI 0.11 to 0.98), max drawdown -20.0%

## Not built

Overnight drift and FOMC drift (need open prices and a verified FOMC calendar), country CAPE and PPP (no free point-in-time series), equity dividend-yield carry and commodity futures carry (no point-in-time yields or futures curves in free data).
