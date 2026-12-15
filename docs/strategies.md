# Strategy cards (15)

Each strategy is run alone through the same overlay as the combiners. Paper only, not investment advice.

## Time-series trend (managed futures) (`ts_trend_v2`)

- **Reference:** Moskowitz-Ooi-Pedersen 2012; Hurst-Ooi-Pedersen 2017
- **Rationale:** Own-asset past returns predict own future returns: under-reaction, herding and hedging demand create trends.
- **Data:** Liquid ETFs across equities, bonds, commodities, FX, blended 1/3/12-month signals, volatility-scaled.
- **Failure modes:** Whipsaw in range-bound markets and at sharp reversals (2023 rate-regime flips).

## Cross-sectional momentum (`sector_mom`)

- **Reference:** Jegadeesh-Titman 1993; Asness-Moskowitz-Pedersen 2013
- **Rationale:** Winners keep winning relative to losers over 3-12 months: slow information diffusion and behavioural under-reaction.
- **Data:** US sector ETFs, 12-1 month rank, long top / short bottom.
- **Failure modes:** Momentum crashes at market rebounds; crowding.

## FX carry and value (`fx_carry_value`)

- **Reference:** Lustig-Roussanov-Verdelhan 2011; Asness-Moskowitz-Pedersen 2013
- **Rationale:** High-yield currencies earn a premium for crash risk; PPP-style value mean-reverts over years.
- **Data:** G10 spot FX with rate differentials from FRED, plus long-run real-rate value proxy.
- **Failure modes:** Carry unwinds in risk-off episodes (2008, 2015).

## Bond carry / curve (`bond_carry`)

- **Reference:** Koijen-Moskowitz-Pedersen-Vrugt 2018
- **Rationale:** Steep curves earn roll-down and term premium unless yields rise.
- **Data:** Treasury ETFs (SHY/IEF/TLT) with FRED curve.
- **Failure modes:** Rate shocks erase carry (2022).

## Commodity momentum (`cmdty_mom`)

- **Reference:** Miffre-Rallis 2007; Gorton-Rouwenhorst 2006
- **Rationale:** Commodity futures trend because inventories and supply adjust slowly.
- **Data:** Commodity ETFs, 12-1 rank with implied-volatility filter.
- **Failure modes:** Sharp reversals; ETF roll costs are not the futures roll.

## Betting against beta (defensive equity) (`low_beta`)

- **Reference:** Frazzini-Pedersen 2014; Baker-Bradley-Wurgler 2011
- **Rationale:** Leverage-constrained investors overpay for high-beta stocks, so low-beta earns higher risk-adjusted returns.
- **Data:** Low-vol ETF versus SPY, beta-neutral.
- **Failure modes:** Long rate sensitivity; lags strong junk rallies.

## Value factor spread (timed) (`value_trend`)

- **Reference:** Fama-French 1992; Asness-Moskowitz-Pedersen 2013
- **Rationale:** Cheap stocks outperform expensive ones; here timed by the factor's own 10-month trend.
- **Data:** IWD vs IWF ETF ratio against its 210-day average.
- **Failure modes:** Value droughts last a decade (2010s).

## Size factor (timed) (`size_trend`)

- **Reference:** Banz 1981; Fama-French 1993
- **Rationale:** Small caps carry a premium for illiquidity and risk; timed by relative trend.
- **Data:** IWM vs SPY ratio against its 210-day average.
- **Failure modes:** Premium largely absent since the 1980s.

## Volatility risk premium (VIX carry) (`vix_carry`)

- **Reference:** Carr-Wu 2009; Bollerslev-Tauchen-Zhou 2009
- **Rationale:** Implied variance exceeds realised: selling insurance earns a premium with crash risk.
- **Data:** Short-vol ETF (SVXY) in contango with drawdown exit.
- **Failure modes:** Volmageddon-type losses in days (Feb 2018).

## Tail hedge / long volatility (`tail_hedge`)

- **Reference:** Bhansali 2014; Taleb 2012
- **Rationale:** Long volatility pays in crises. Expected carry is negative; the value is the diversification.
- **Data:** VIXY at 5% of NAV, constant.
- **Failure modes:** Steady decay (roll yield) in calm markets.

## Risk parity (`risk_parity`)

- **Reference:** Qian 2005; Asness-Frazzini-Pedersen 2012
- **Rationale:** Balance risk, not capital, across asset classes; lever the low-vol assets.
- **Data:** Equity/bond/commodity ETFs weighted by inverse volatility.
- **Failure modes:** Stock-bond correlation turning positive (2022).

## Tactical asset allocation (GTAA) (`faber_gtaa`)

- **Reference:** Faber 2007
- **Rationale:** Own 10-month moving-average filter cuts exposure in prolonged bear markets.
- **Data:** SPY, EFA, IEF, DBC, VNQ at 20% each, in cash when below the SMA.
- **Failure modes:** Whipsaw; late re-entry.

## Turn-of-month seasonality (`tom_seasonality`)

- **Reference:** Ariel 1987; Lakonishok-Smidt 1988
- **Rationale:** Flows (pay, pensions) concentrate at month-end, lifting equities around the turn.
- **Data:** SPY held in the last 2 and first business days of the month.
- **Failure modes:** Anomaly decays once known.

## Crypto trend (`crypto_trend`)

- **Reference:** Liu-Tsyvinski 2021; Hurst-Ooi-Pedersen-style rules
- **Rationale:** Retail-driven markets show strong time-series momentum.
- **Data:** BTC and ETH, 252-day trend, volatility-scaled.
- **Failure modes:** Short, extreme history; survivorship in the choice of coins.

## ETF pairs statistical arbitrage (`pairs_rev`)

- **Reference:** Gatev-Goetzmann-Rouwenhorst 2006
- **Rationale:** Economically linked assets mean-revert in relative price.
- **Data:** EWA/EWC, EWG/EWU, GLD/SLV, 126-day z-score of the log ratio.
- **Failure modes:** Structural breaks; spreads that never revert.
