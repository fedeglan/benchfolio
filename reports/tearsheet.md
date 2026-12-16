# benchFolio tearsheet

**Proof of concept: paper trading, no capital, not investment advice.**

One walk-forward over the full history (2004-01-30 to 2026-12-15). Flagship combiner (rule fixed before any round-5 backtest): **x:ERC**. Deflated Sharpe is computed per family: 49 combiner trials, 113 strategy trials. Backtest and live columns are separate evidence and are never added together. Paper tracker ready; the record starts on the first scheduled run, so the Live columns are empty.

## 1. Strategy catalogue (59)

| Family | Strategy | Sharpe (95% CI) | Ann. vol | Max DD @10% vol | Live |
|---|---|---|---|---|---|
| carry | `curve_slope` | -0.11 (-0.50 to 0.29) | 2.7% | -48.4% | n/a (0d) |
| carry | `bond_carry` | -0.26 (-0.67 to 0.18) | 6.4% | -48.1% | n/a (0d) |
| carry | `fx_carry_value` | -0.28 (-0.67 to 0.10) | 7.0% | -48.6% | n/a (0d) |
| crypto | `crypto_trend` | 0.95 (0.35 to 1.51) | 10.7% | -12.6% | n/a (0d) |
| crypto | `crypto_xs` | -0.20 (-0.89 to 0.47) | 17.2% | -20.7% | n/a (0d) |
| defensive | `risk_parity` | 0.54 (0.11 to 1.00) | 8.9% | -24.5% | n/a (0d) |
| defensive | `min_variance` | 0.44 (0.01 to 0.91) | 7.4% | -28.9% | n/a (0d) |
| defensive | `low_beta` | 0.10 (-0.38 to 0.63) | 9.1% | -31.4% | n/a (0d) |
| defensive | `low_vol_sector` | -0.02 (-0.41 to 0.36) | 10.6% | -35.9% | n/a (0d) |
| defensive | `bab_country` | -0.03 (-0.45 to 0.38) | 10.8% | -48.2% | n/a (0d) |
| defensive | `quality_spread` | -0.26 (-0.84 to 0.31) | 1.5% | -49.4% | n/a (0d) |
| macro | `yc_equity_timing` | 0.53 (0.11 to 0.98) | 5.7% | -32.7% | n/a (0d) |
| macro | `gold_real` | 0.26 (-0.18 to 0.68) | 6.2% | -35.3% | n/a (0d) |
| macro | `credit_trend` | 0.23 (-0.29 to 0.80) | 3.7% | -35.4% | n/a (0d) |
| relative_value | `sector_pairs` | 0.20 (-0.14 to 0.57) | 9.0% | -20.1% | n/a (0d) |
| relative_value | `pairs_rev` | -0.28 (-0.67 to 0.12) | 8.1% | -57.4% | n/a (0d) |
| relative_value | `st_reversal` | -0.95 (-1.37 to -0.57) | 9.4% | -90.2% | n/a (0d) |
| seasonality | `halloween` | 0.52 (0.11 to 0.97) | 4.8% | -28.1% | n/a (0d) |
| seasonality | `tom_seasonality` | 0.31 (-0.05 to 0.70) | 3.4% | -19.2% | n/a (0d) |
| seasonality | `pre_holiday` | 0.30 (-0.07 to 0.65) | 1.2% | -21.0% | n/a (0d) |
| seasonality | `santa_claus` | 0.19 (-0.18 to 0.53) | 1.4% | -22.8% | n/a (0d) |
| seasonality | `sell_in_may_sectors` | 0.17 (-0.25 to 0.57) | 12.4% | -31.0% | n/a (0d) |
| seasonality | `january_size` | -0.06 (-0.48 to 0.33) | 1.5% | -38.2% | n/a (0d) |
| tactical | `paa` | 0.81 (0.37 to 1.25) | 8.0% | -25.2% | n/a (0d) |
| tactical | `permanent_portfolio` | 0.75 (0.31 to 1.19) | 9.0% | -24.6% | n/a (0d) |
| tactical | `vaa` | 0.74 (0.35 to 1.12) | 5.1% | -24.1% | n/a (0d) |
| tactical | `classic_6040` | 0.68 (0.23 to 1.14) | 6.6% | -27.0% | n/a (0d) |
| tactical | `daa` | 0.60 (0.08 to 1.12) | 8.8% | -27.2% | n/a (0d) |
| tactical | `dual_mom` | 0.59 (0.17 to 1.03) | 6.0% | -22.2% | n/a (0d) |
| tactical | `all_weather` | 0.58 (0.13 to 1.10) | 9.3% | -26.6% | n/a (0d) |
| tactical | `faber_gtaa` | 0.38 (-0.05 to 0.80) | 9.1% | -22.5% | n/a (0d) |
| trend | `tsmom_12m` | 0.41 (0.06 to 0.77) | 9.0% | -17.5% | n/a (0d) |
| trend | `trend_equity` (variant of `tsmom_12m`) | 0.32 (-0.08 to 0.73) | 9.7% | -36.1% | n/a (0d) |
| trend | `trend_commodity` (variant of `tsmom_12m`) | 0.30 (-0.12 to 0.73) | 9.9% | -23.3% | n/a (0d) |
| trend | `ts_trend_v2` | 0.26 (-0.10 to 0.63) | 8.7% | -28.0% | n/a (0d) |
| trend | `macd_trend` | 0.15 (-0.20 to 0.51) | 9.0% | -31.1% | n/a (0d) |
| trend | `donchian_breakout` | 0.14 (-0.23 to 0.52) | 8.5% | -30.2% | n/a (0d) |
| trend | `ma_crossover` | 0.10 (-0.28 to 0.52) | 9.0% | -37.9% | n/a (0d) |
| trend | `trend_bonds` (variant of `tsmom_12m`) | 0.02 (-0.36 to 0.41) | 4.5% | -29.7% | n/a (0d) |
| trend | `trend_fx` (variant of `tsmom_12m`) | -0.20 (-0.59 to 0.17) | 8.1% | -52.4% | n/a (0d) |
| value | `value_trend` | 0.37 (-0.00 to 0.74) | 4.6% | -21.4% | n/a (0d) |
| value | `cmdty_value` | -0.00 (-0.57 to 0.54) | 11.1% | -29.2% | n/a (0d) |
| value | `fx_value` | -0.04 (-0.53 to 0.45) | 6.2% | -35.4% | n/a (0d) |
| value | `size_trend` | -0.14 (-0.51 to 0.25) | 4.7% | -37.3% | n/a (0d) |
| value | `country_value` | -0.31 (-0.78 to 0.12) | 10.4% | -65.0% | n/a (0d) |
| value | `sector_value` | -0.53 (-1.00 to -0.07) | 9.5% | -78.6% | n/a (0d) |
| volatility | `vol_managed_spy` | 0.70 (0.28 to 1.16) | 5.8% | -31.8% | n/a (0d) |
| volatility | `vrp_term_structure` | 0.70 (0.30 to 1.17) | 6.5% | -15.4% | n/a (0d) |
| volatility | `vix_carry` | 0.44 (-0.05 to 0.89) | 7.6% | -16.8% | n/a (0d) |
| volatility | `tail_hedge` | -0.58 (-1.25 to -0.03) | 10.7% | -67.3% | n/a (0d) |
| xs_momentum | `cmdty_mom` | 0.48 (0.06 to 0.92) | 10.0% | -21.3% | n/a (0d) |
| xs_momentum | `asset_class_mom` | 0.19 (-0.23 to 0.63) | 10.3% | -28.5% | n/a (0d) |
| xs_momentum | `sector_mom` | -0.01 (-0.39 to 0.36) | 10.4% | -33.4% | n/a (0d) |
| xs_momentum | `factor_mom` | -0.01 (-0.43 to 0.39) | 9.4% | -39.0% | n/a (0d) |
| xs_momentum | `em_dm_mom` | -0.04 (-0.43 to 0.35) | 5.3% | -33.9% | n/a (0d) |
| xs_momentum | `residual_mom` | -0.05 (-0.47 to 0.36) | 10.4% | -40.9% | n/a (0d) |
| xs_momentum | `bond_mom` | -0.11 (-0.55 to 0.30) | 8.0% | -43.2% | n/a (0d) |
| xs_momentum | `country_mom` | -0.12 (-0.54 to 0.30) | 9.8% | -51.5% | n/a (0d) |
| xs_momentum | `fx_mom` | -0.15 (-0.56 to 0.26) | 6.9% | -46.0% | n/a (0d) |

Each strategy runs alone through the same overlay (ex-ante 10% volatility target, scale cap 6x, same limits and costs); realised volatility is below target when the net, asset or class limits bind. Sharpe does not depend on leverage; the combiner table gives return, drawdown, turnover and cost drag at an equal 10% volatility.

## 2. Combiner leaderboard

| Combiner | Sharpe (95% CI) | vs 1/N (p) | DSR | MCS 90% | Ann. vol | Return @10% vol | Max DD @10% vol | Turnover @10% vol | Cost drag @10% vol | Eff. bets | Sharpe at 2x cost | Live |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E2E | 0.67 (0.33 to 1.05) | +0.04 (0.65) | 0.80 | yes | 9.2% | 6.4% | -21.8% | 45.2 | 2.20% | 2.2 | 0.49 | n/a (0d) |
| LW_MV | 0.64 (0.26 to 1.05) | +0.01 (0.89) | 0.76 | yes | 8.4% | 6.1% | -28.8% | 22.0 | 0.99% | 2.7 | 0.56 | n/a (0d) |
| DRO | 0.63 (0.25 to 1.03) | +0.00 (0.95) | 0.74 | yes | 8.9% | 6.0% | -28.8% | 26.2 | 1.32% | 1.7 | 0.53 | n/a (0d) |
| EW | 0.63 (0.26 to 1.01) | - | 0.74 | yes | 8.9% | 5.9% | -23.9% | 39.2 | 1.94% | 2.1 | 0.48 | n/a (0d) |
| MV | 0.62 (0.23 to 1.03) | -0.01 (0.90) | 0.72 | yes | 8.8% | 5.8% | -30.6% | 20.8 | 1.12% | 2.0 | 0.53 | n/a (0d) |
| IV | 0.60 (0.24 to 0.97) | -0.02 (0.54) | 0.70 | yes | 8.8% | 5.7% | -20.1% | 48.7 | 2.35% | 2.9 | 0.43 | n/a (0d) |
| NCO | 0.57 (0.20 to 0.95) | -0.06 (0.23) | 0.65 | yes | 8.8% | 5.3% | -25.0% | 48.2 | 2.41% | 2.8 | 0.38 | n/a (0d) |
| BL | 0.57 (0.19 to 0.95) | -0.06 (0.65) | 0.64 | yes | 8.0% | 5.3% | -20.0% | 18.6 | 0.87% | 1.3 | 0.50 | n/a (0d) |
| GBM | 0.54 (0.21 to 0.88) | -0.09 (0.37) | 0.60 | yes | 8.9% | 5.0% | -16.7% | 61.0 | 2.96% | 5.6 | 0.32 | n/a (0d) |
| ERC (flagship) | 0.50 (0.13 to 0.87) | -0.13 (0.20) | 0.51 | yes | 8.0% | 4.6% | -21.3% | 69.6 | 3.48% | 9.8 | 0.24 | n/a (0d) |
| ONS | 0.50 (0.12 to 0.90) | -0.13 (0.29) | 0.51 | yes | 8.9% | 4.5% | -32.5% | 20.1 | 0.91% | 2.9 | 0.42 | n/a (0d) |
| EG | 0.46 (0.10 to 0.82) | -0.17 (0.19) | 0.44 | yes | 9.4% | 4.2% | -24.6% | 30.5 | 1.38% | 5.6 | 0.35 | n/a (0d) |
| HMM | 0.41 (0.04 to 0.77) | -0.22 (0.08) | 0.35 | yes | 8.4% | 3.7% | -23.9% | 66.8 | 3.33% | 10.2 | 0.17 | n/a (0d) |
| HRP | 0.26 (-0.13 to 0.64) | -0.36 (0.06) | 0.14 | yes | 6.1% | 2.2% | -30.1% | 84.4 | 4.18% | 15.4 | -0.03 | n/a (0d) |
| MDP | 0.20 (-0.23 to 0.61) | -0.43 (0.03) | 0.08 | yes | 6.8% | 1.5% | -33.8% | 75.6 | 4.01% | 13.4 | -0.06 | n/a (0d) |
| CVAR | 0.14 (-0.27 to 0.55) | -0.49 (0.02) | 0.05 | yes | 8.2% | 0.9% | -32.0% | 48.0 | 2.53% | 17.5 | -0.02 | n/a (0d) |

## 3. Robustness by subperiod (descriptive, same walk-forward, nothing re-fitted)

| Period | EW | ERC | median strategy |
|---|---|---|---|
| 2004-2009 | 0.52 | 0.43 | 0.04 |
| 2009-2014 | 1.25 | 1.18 | 0.38 |
| 2014-2019 | 0.51 | 0.21 | 0.15 |
| 2019-2024 | 0.53 | 0.42 | 0.18 |
| 2024-2026 | 0.25 | 0.10 | 0.05 |
| recent 2023+ | 0.01 | -0.34 | 0.04 |

## 4. Correlations and diversification

![corr](figures/strategy_corr_clustered.png)

![dendrogram](figures/strategy_dendrogram.png)

## 5. Flagship vs 1/N

![nav](figures/backtest_nav.png)
