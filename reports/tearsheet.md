# benchFolio tearsheet

**Proof of concept: paper trading, no capital, not investment advice.**

One walk-forward over the full history (2004-01-30 to 2026-12-15). Flagship combiner (rule fixed before any round-5 backtest): **x:LW_MV**. 95 trials are counted in every Deflated Sharpe. Backtest and live columns are separate evidence and are never added together.

## 1. Strategy catalogue (59)

| Family | Strategy | Sharpe (95% CI) | Max DD | Live |
|---|---|---|---|---|
| carry | `curve_slope` | -0.10 (-0.48 to 0.31) | -14.7% | n/a (0d) |
| carry | `bond_carry` | -0.26 (-0.69 to 0.18) | -33.6% | n/a (0d) |
| carry | `fx_carry_value` | -0.30 (-0.68 to 0.09) | -37.1% | n/a (0d) |
| crypto | `crypto_trend` | 0.96 (0.35 to 1.51) | -9.9% | n/a (0d) |
| crypto | `crypto_xs` | -0.12 (-0.84 to 0.54) | -31.0% | n/a (0d) |
| defensive | `risk_parity` | 0.57 (0.14 to 1.03) | -21.8% | n/a (0d) |
| defensive | `min_variance` | 0.46 (0.03 to 0.93) | -21.9% | n/a (0d) |
| defensive | `low_beta` | 0.10 (-0.38 to 0.62) | -29.6% | n/a (0d) |
| defensive | `bab_country` | -0.03 (-0.46 to 0.38) | -48.3% | n/a (0d) |
| defensive | `low_vol_sector` | -0.04 (-0.44 to 0.34) | -38.6% | n/a (0d) |
| defensive | `quality_spread` | -0.26 (-0.85 to 0.31) | -8.8% | n/a (0d) |
| macro | `yc_equity_timing` | 0.54 (0.12 to 0.99) | -19.3% | n/a (0d) |
| macro | `gold_real` | 0.26 (-0.18 to 0.68) | -23.2% | n/a (0d) |
| macro | `credit_trend` | 0.23 (-0.28 to 0.80) | -13.7% | n/a (0d) |
| relative_value | `sector_pairs` | 0.19 (-0.16 to 0.56) | -20.0% | n/a (0d) |
| relative_value | `pairs_rev` | -0.27 (-0.66 to 0.13) | -47.6% | n/a (0d) |
| relative_value | `st_reversal` | -0.94 (-1.36 to -0.56) | -85.6% | n/a (0d) |
| seasonality | `halloween` | 0.57 (0.15 to 1.02) | -12.2% | n/a (0d) |
| seasonality | `tom_seasonality` | 0.30 (-0.06 to 0.68) | -6.4% | n/a (0d) |
| seasonality | `sell_in_may_sectors` | 0.15 (-0.24 to 0.54) | -22.5% | n/a (0d) |
| seasonality | `santa_claus` | 0.11 (-0.36 to 0.48) | -4.7% | n/a (0d) |
| seasonality | `january_size` | 0.01 (-0.41 to 0.42) | -4.7% | n/a (0d) |
| seasonality | `pre_holiday` | -0.07 (-0.44 to 0.28) | -7.7% | n/a (0d) |
| tactical | `paa` | 0.78 (0.34 to 1.22) | -21.0% | n/a (0d) |
| tactical | `permanent_portfolio` | 0.77 (0.34 to 1.22) | -22.0% | n/a (0d) |
| tactical | `vaa` | 0.72 (0.32 to 1.12) | -12.7% | n/a (0d) |
| tactical | `classic_6040` | 0.70 (0.25 to 1.16) | -17.8% | n/a (0d) |
| tactical | `all_weather` | 0.61 (0.16 to 1.12) | -24.8% | n/a (0d) |
| tactical | `dual_mom` | 0.60 (0.19 to 1.05) | -13.7% | n/a (0d) |
| tactical | `daa` | 0.57 (0.05 to 1.10) | -24.6% | n/a (0d) |
| tactical | `faber_gtaa` | 0.38 (-0.05 to 0.81) | -20.1% | n/a (0d) |
| trend | `tsmom_12m` | 0.35 (-0.01 to 0.72) | -18.0% | n/a (0d) |
| trend | `trend_commodity` (variant of `tsmom_12m`) | 0.28 (-0.15 to 0.71) | -22.4% | n/a (0d) |
| trend | `trend_equity` (variant of `tsmom_12m`) | 0.27 (-0.14 to 0.69) | -40.6% | n/a (0d) |
| trend | `ts_trend_v2` | 0.26 (-0.10 to 0.63) | -24.1% | n/a (0d) |
| trend | `macd_trend` | 0.15 (-0.19 to 0.51) | -27.0% | n/a (0d) |
| trend | `donchian_breakout` | 0.14 (-0.24 to 0.53) | -24.9% | n/a (0d) |
| trend | `ma_crossover` | 0.13 (-0.26 to 0.55) | -31.9% | n/a (0d) |
| trend | `trend_bonds` (variant of `tsmom_12m`) | 0.01 (-0.39 to 0.42) | -16.4% | n/a (0d) |
| trend | `trend_fx` (variant of `tsmom_12m`) | -0.19 (-0.57 to 0.17) | -40.7% | n/a (0d) |
| value | `value_trend` | 0.36 (-0.01 to 0.74) | -10.1% | n/a (0d) |
| value | `cmdty_value` | -0.02 (-0.58 to 0.54) | -34.8% | n/a (0d) |
| value | `fx_value` | -0.06 (-0.55 to 0.43) | -24.2% | n/a (0d) |
| value | `size_trend` | -0.13 (-0.51 to 0.26) | -19.4% | n/a (0d) |
| value | `country_value` | -0.34 (-0.81 to 0.08) | -67.5% | n/a (0d) |
| value | `sector_value` | -0.56 (-1.03 to -0.09) | -77.8% | n/a (0d) |
| volatility | `vol_managed_spy` | 0.71 (0.29 to 1.17) | -19.0% | n/a (0d) |
| volatility | `vrp_term_structure` | 0.70 (0.30 to 1.17) | -10.2% | n/a (0d) |
| volatility | `vix_carry` | 0.45 (-0.04 to 0.89) | -12.8% | n/a (0d) |
| volatility | `tail_hedge` | -0.66 (-1.28 to -0.15) | -54.2% | n/a (0d) |
| xs_momentum | `cmdty_mom` | 0.44 (0.02 to 0.87) | -21.4% | n/a (0d) |
| xs_momentum | `asset_class_mom` | 0.15 (-0.27 to 0.59) | -30.9% | n/a (0d) |
| xs_momentum | `factor_mom` | 0.02 (-0.41 to 0.43) | -36.6% | n/a (0d) |
| xs_momentum | `sector_mom` | 0.00 (-0.38 to 0.37) | -34.9% | n/a (0d) |
| xs_momentum | `em_dm_mom` | -0.00 (-0.39 to 0.39) | -18.5% | n/a (0d) |
| xs_momentum | `residual_mom` | -0.03 (-0.44 to 0.38) | -39.7% | n/a (0d) |
| xs_momentum | `country_mom` | -0.13 (-0.54 to 0.27) | -49.6% | n/a (0d) |
| xs_momentum | `bond_mom` | -0.13 (-0.58 to 0.28) | -37.5% | n/a (0d) |
| xs_momentum | `fx_mom` | -0.14 (-0.55 to 0.27) | -32.4% | n/a (0d) |

Each strategy runs alone through the same overlay (10% volatility target, same limits and costs).

## 2. Combiner leaderboard

| Combiner | Sharpe (95% CI) | vs 1/N (p) | DSR | MCS 90% | Max DD | Turnover | Eff. bets | Sharpe at 2x cost | Live |
|---|---|---|---|---|---|---|---|---|---|
| DRO | 0.69 (0.35 to 1.05) | +0.06 (0.16) | 0.12 | yes | -12.9% | 15.6 | 1.5 | 0.61 | n/a (0d) |
| LW_MV (flagship) | 0.69 (0.33 to 1.07) | +0.05 (0.54) | 0.12 | yes | -20.0% | 14.3 | 2.1 | 0.63 | n/a (0d) |
| MV | 0.67 (0.30 to 1.06) | +0.04 (0.68) | 0.10 | yes | -22.1% | 14.1 | 1.7 | 0.60 | n/a (0d) |
| EW | 0.63 (0.29 to 0.99) | - | 0.07 | no | -10.6% | 18.7 | 1.9 | 0.52 | n/a (0d) |
| E2E | 0.62 (0.27 to 0.98) | -0.02 (0.87) | 0.06 | yes | -13.5% | 24.1 | 2.0 | 0.48 | n/a (0d) |
| BL | 0.59 (0.22 to 0.97) | -0.05 (0.74) | 0.05 | yes | -14.1% | 12.0 | 1.3 | 0.53 | n/a (0d) |
| IV | 0.57 (0.22 to 0.94) | -0.06 (0.06) | 0.04 | no | -8.0% | 18.7 | 2.6 | 0.43 | n/a (0d) |
| NCO | 0.56 (0.21 to 0.92) | -0.07 (0.04) | 0.04 | no | -11.0% | 20.6 | 2.4 | 0.42 | n/a (0d) |
| ONS | 0.51 (0.14 to 0.91) | -0.12 (0.34) | 0.02 | yes | -26.6% | 14.3 | 2.1 | 0.45 | n/a (0d) |
| EG | 0.47 (0.12 to 0.83) | -0.16 (0.16) | 0.01 | yes | -18.7% | 21.8 | 4.6 | 0.39 | n/a (0d) |
| GBM | 0.46 (0.13 to 0.80) | -0.17 (0.05) | 0.01 | no | -8.5% | 22.2 | 4.5 | 0.29 | n/a (0d) |
| ERC | 0.43 (0.07 to 0.81) | -0.20 (0.03) | 0.01 | no | -6.7% | 19.3 | 8.3 | 0.23 | n/a (0d) |
| HMM | 0.36 (-0.00 to 0.71) | -0.28 (0.02) | 0.00 | no | -8.3% | 19.4 | 9.1 | 0.16 | n/a (0d) |
| CVAR | 0.29 (-0.13 to 0.71) | -0.34 (0.08) | 0.00 | no | -10.1% | 13.7 | 15.6 | 0.17 | n/a (0d) |
| MDP | 0.21 (-0.22 to 0.62) | -0.42 (0.03) | 0.00 | no | -8.6% | 17.3 | 16.2 | -0.01 | n/a (0d) |
| HRP | 0.19 (-0.19 to 0.57) | -0.44 (0.01) | 0.00 | no | -11.2% | 20.5 | 14.2 | -0.06 | n/a (0d) |

## 3. Robustness by subperiod (descriptive, same walk-forward, nothing re-fitted)

| Period | EW | ERC | LW_MV | median strategy |
|---|---|---|---|---|
| 2005-2009 | 0.53 | 0.32 | 0.60 | 0.11 |
| 2010-2014 | 1.04 | 0.91 | 1.11 | 0.35 |
| 2015-2019 | 0.67 | 0.46 | 0.81 | 0.13 |
| 2020-2024 | 0.38 | 0.11 | 0.36 | 0.03 |
| 2025-2026 | 0.20 | 0.01 | 0.25 | 0.13 |
| recent 2023+ | 0.08 | -0.30 | 0.29 | -0.03 |

## 4. Correlations and diversification

![corr](figures/strategy_corr_clustered.png)

![dendrogram](figures/strategy_dendrogram.png)

## 5. Flagship vs 1/N

![nav](figures/backtest_nav.png)
