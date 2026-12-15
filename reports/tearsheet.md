# Systematic strategies observatory: tearsheet

**Proof of concept: paper trading, no capital, not investment advice.**

Flagship combiner (chosen by a rule fixed before the holdout): **x:ERC**. 43 trials counted in every Deflated Sharpe.
Backtest, holdout and live columns are separate evidence and are never added together. The 2023+ holdout is partially contaminated (seen in rounds 2 and 3).

## 1. Strategy cards

| Strategy | Backtest Sharpe (95% CI) | Holdout 2023+ | Live | Gate v3 label | Reference |
|---|---|---|---|---|---|
| **Time-series trend (managed futures)** (`ts_trend_v2`) | 0.53 (0.17 to 0.91) | -0.59 | n/a (0d) | passed | Moskowitz-Ooi-Pedersen 2012; Hurst-Ooi-Pedersen 2017 |
| **Cross-sectional momentum** (`sector_mom`) | 0.14 (-0.27 to 0.53) | -0.28 | n/a (0d) | failed | Jegadeesh-Titman 1993; Asness-Moskowitz-Pedersen 2013 |
| **FX carry and value** (`fx_carry_value`) | -0.28 (-0.73 to 0.20) | -0.38 | n/a (0d) | failed | Lustig-Roussanov-Verdelhan 2011; Asness-Moskowitz-Pedersen 2013 |
| **Bond carry / curve** (`bond_carry`) | -0.18 (-0.68 to 0.33) | -0.54 | n/a (0d) | failed | Koijen-Moskowitz-Pedersen-Vrugt 2018 |
| **Commodity momentum** (`cmdty_mom`) | 0.52 (0.04 to 1.00) | 0.16 | n/a (0d) | passed | Miffre-Rallis 2007; Gorton-Rouwenhorst 2006 |
| **Betting against beta (defensive equity)** (`low_beta`) | 0.30 (-0.28 to 0.90) | -0.33 | n/a (0d) | passed | Frazzini-Pedersen 2014; Baker-Bradley-Wurgler 2011 |
| **Value factor spread (timed)** (`value_trend`) | 0.43 (0.02 to 0.86) | 0.32 | n/a (0d) | passed | Fama-French 1992; Asness-Moskowitz-Pedersen 2013 |
| **Size factor (timed)** (`size_trend`) | 0.06 (-0.32 to 0.43) | -0.64 | n/a (0d) | passed | Banz 1981; Fama-French 1993 |
| **Volatility risk premium (VIX carry)** (`vix_carry`) | 0.52 (0.01 to 1.02) | 0.14 | n/a (0d) | passed | Carr-Wu 2009; Bollerslev-Tauchen-Zhou 2009 |
| **Tail hedge / long volatility** (`tail_hedge`) | -0.62 (-1.35 to -0.07) | -0.88 | n/a (0d) | failed | Bhansali 2014; Taleb 2012 |
| **Risk parity** (`risk_parity`) | 0.56 (0.07 to 1.06) | 0.36 | n/a (0d) | failed | Qian 2005; Asness-Frazzini-Pedersen 2012 |
| **Tactical asset allocation (GTAA)** (`faber_gtaa`) | 0.45 (-0.06 to 0.97) | 0.10 | n/a (0d) | passed | Faber 2007 |
| **Turn-of-month seasonality** (`tom_seasonality`) | 0.30 (-0.08 to 0.70) | 0.36 | n/a (0d) | passed | Ariel 1987; Lakonishok-Smidt 1988 |
| **Crypto trend** (`crypto_trend`) | 1.12 (0.35 to 1.85) | 0.58 | n/a (0d) | passed | Liu-Tsyvinski 2021; Hurst-Ooi-Pedersen-style rules |
| **ETF pairs statistical arbitrage** (`pairs_rev`) | -0.17 (-0.56 to 0.23) | -0.75 | n/a (0d) | failed | Gatev-Goetzmann-Rouwenhorst 2006 |

Each strategy is run alone through the same fund overlay (10% volatility target, same limits and costs). Rationale, data and failure modes are in the README cards.

## 2. Combiner leaderboard (walk-forward, 2008-2022 in-sample | 2023+ holdout | live)

| Combiner | Sharpe (95% CI) | vs 1/N (p) | DSR | MCS 90% | Max DD | Turnover | Eff. bets | Sharpe at 2x cost | Holdout Sharpe | Live |
|---|---|---|---|---|---|---|---|---|---|---|
| E2E | 0.71 (0.32 to 1.13) | +0.06 (0.54) | 0.30 | yes | -6.2% | 26.7 | 4.7 | 0.55 | -0.29 | n/a (0d) |
| EG | 0.67 (0.24 to 1.12) | +0.02 (0.89) | 0.25 | yes | -12.1% | 26.0 | 3.7 | 0.56 | 0.14 | n/a (0d) |
| ONS | 0.66 (0.22 to 1.12) | +0.01 (0.94) | 0.24 | yes | -11.8% | 24.3 | 3.9 | 0.53 | -0.17 | n/a (0d) |
| EW | 0.66 (0.25 to 1.08) | - | 0.23 | yes | -6.6% | 20.0 | 5.2 | 0.52 | -0.35 | n/a (0d) |
| DRO | 0.65 (0.24 to 1.08) | -0.01 (0.79) | 0.22 | yes | -8.0% | 21.6 | 4.4 | 0.51 | -0.31 | n/a (0d) |
| LW_MV | 0.62 (0.19 to 1.04) | -0.04 (0.67) | 0.19 | yes | -11.3% | 25.4 | 3.7 | 0.48 | -0.29 | n/a (0d) |
| MDP | 0.61 (0.21 to 1.05) | -0.04 (0.61) | 0.18 | yes | -7.2% | 18.5 | 7.4 | 0.47 | -0.52 | n/a (0d) |
| MV | 0.61 (0.19 to 1.03) | -0.05 (0.58) | 0.18 | yes | -9.8% | 24.0 | 3.5 | 0.48 | -0.31 | n/a (0d) |
| IV | 0.59 (0.20 to 1.02) | -0.06 (0.22) | 0.16 | yes | -7.1% | 17.8 | 6.5 | 0.47 | -0.37 | n/a (0d) |
| ERC (flagship) | 0.58 (0.19 to 1.01) | -0.07 (0.28) | 0.15 | yes | -7.0% | 17.9 | 6.9 | 0.45 | -0.43 | n/a (0d) |
| NCO | 0.58 (0.18 to 0.99) | -0.08 (0.12) | 0.15 | yes | -8.0% | 20.4 | 5.7 | 0.44 | -0.40 | n/a (0d) |
| HMM | 0.56 (0.19 to 0.96) | -0.09 (0.19) | 0.13 | yes | -7.0% | 18.4 | 6.6 | 0.43 | -0.49 | n/a (0d) |
| GBM | 0.53 (0.13 to 0.95) | -0.12 (0.17) | 0.11 | yes | -6.4% | 25.1 | 6.7 | 0.37 | -0.24 | n/a (0d) |
| CVAR | 0.52 (0.14 to 0.94) | -0.14 (0.23) | 0.10 | yes | -8.0% | 19.2 | 8.6 | 0.37 | -0.16 | n/a (0d) |
| HRP | 0.46 (0.07 to 0.90) | -0.19 (0.05) | 0.07 | no | -7.5% | 18.2 | 7.5 | 0.33 | -0.28 | n/a (0d) |
| BL | 0.40 (-0.05 to 0.85) | -0.25 (0.05) | 0.04 | yes | -16.3% | 25.9 | 4.5 | 0.28 | -0.52 | n/a (0d) |

60/40 (SPY/AGG) Sharpe: 0.64 in 2008-2022, 0.92 in 2023+.

GBM purged-CV rank IC by fold: 0.075, 0.006, -0.082, -0.020, 0.006. Top GBM features by mean |SHAP| (TreeExplainer): vol_12m (0.054), spy_ret_12m (0.052), ret_1m (0.046), vix_slope (0.042), ret_3m (0.037).

## 3. Correlation heatmap

![corr](figures/strategy_corr.png)

## 4. Flagship vs 1/N vs 60/40

![nav](figures/backtest_nav.png)
