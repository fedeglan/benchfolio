# benchFolio tearsheet

**Proof of concept: paper trading, no capital, not investment advice.**

One walk-forward over the full history (2004-01-30 to 2026-12-14). Flagship combiner (rule fixed before any round-5 backtest): **x:ERC**. Deflated Sharpe is computed per family: 49 combiner trials, 113 strategy trials. Backtest and live columns are separate evidence and are never added together. Live record starts 2026-12-14.

## 1. Strategy catalogue (59)

| Family | Strategy | Sharpe (95% CI) | Ann. vol | Max DD @10% vol | Live |
|---|---|---|---|---|---|
| carry | `curve_slope` | -0.11 (-0.50 to 0.29) | 2.7% | -48.4% | -0.67% (10d) |
| carry | `bond_carry` | -0.26 (-0.68 to 0.18) | 6.3% | -48.3% | +1.09% (10d) |
| carry | `fx_carry_value` | -0.28 (-0.66 to 0.11) | 7.0% | -48.5% | +0.34% (10d) |
| crypto | `crypto_trend` | 0.94 (0.34 to 1.50) | 10.6% | -12.7% | +0.00% (10d) |
| crypto | `crypto_xs` | -0.06 (-0.79 to 0.55) | 19.2% | -17.4% | -2.93% (10d) |
| defensive | `risk_parity` | 0.54 (0.11 to 1.00) | 8.9% | -24.5% | -0.81% (10d) |
| defensive | `min_variance` | 0.44 (0.01 to 0.92) | 7.4% | -29.0% | -1.14% (10d) |
| defensive | `low_beta` | 0.10 (-0.38 to 0.63) | 9.1% | -31.5% | +0.32% (10d) |
| defensive | `low_vol_sector` | -0.02 (-0.41 to 0.36) | 10.6% | -35.9% | -1.49% (10d) |
| defensive | `bab_country` | -0.03 (-0.44 to 0.38) | 10.8% | -48.2% | +0.60% (10d) |
| defensive | `quality_spread` | -0.26 (-0.84 to 0.31) | 1.5% | -49.5% | -0.14% (10d) |
| macro | `yc_equity_timing` | 0.53 (0.11 to 0.98) | 5.7% | -32.7% | +2.60% (10d) |
| macro | `gold_real` | 0.26 (-0.19 to 0.68) | 6.2% | -35.2% | +0.00% (10d) |
| macro | `credit_trend` | 0.22 (-0.29 to 0.79) | 3.7% | -35.3% | +0.00% (10d) |
| relative_value | `sector_pairs` | 0.21 (-0.15 to 0.59) | 9.1% | -20.3% | -0.57% (10d) |
| relative_value | `pairs_rev` | -0.28 (-0.67 to 0.12) | 8.1% | -57.4% | +1.13% (10d) |
| relative_value | `st_reversal` | -0.92 (-1.34 to -0.55) | 9.3% | -89.6% | +1.77% (10d) |
| seasonality | `halloween` | 0.52 (0.11 to 0.97) | 4.8% | -28.1% | +3.54% (10d) |
| seasonality | `tom_seasonality` | 0.32 (-0.05 to 0.71) | 3.4% | -19.2% | +0.00% (10d) |
| seasonality | `pre_holiday` | 0.31 (-0.05 to 0.67) | 1.2% | -21.0% | +0.37% (10d) |
| seasonality | `santa_claus` | 0.20 (-0.22 to 0.52) | 1.1% | -29.2% | +0.09% (10d) |
| seasonality | `sell_in_may_sectors` | 0.18 (-0.23 to 0.58) | 12.4% | -30.9% | +1.44% (10d) |
| seasonality | `january_size` | -0.05 (-0.47 to 0.34) | 1.5% | -36.9% | +0.00% (10d) |
| tactical | `paa` | 0.80 (0.36 to 1.24) | 8.0% | -25.5% | -0.81% (10d) |
| tactical | `permanent_portfolio` | 0.75 (0.31 to 1.19) | 9.0% | -24.5% | -0.25% (10d) |
| tactical | `vaa` | 0.74 (0.35 to 1.12) | 5.1% | -24.0% | -0.17% (10d) |
| tactical | `classic_6040` | 0.68 (0.23 to 1.14) | 6.6% | -27.0% | +2.50% (10d) |
| tactical | `daa` | 0.60 (0.08 to 1.11) | 8.8% | -27.5% | +1.21% (10d) |
| tactical | `dual_mom` | 0.59 (0.17 to 1.03) | 6.0% | -22.2% | +2.03% (10d) |
| tactical | `all_weather` | 0.58 (0.13 to 1.10) | 9.3% | -26.6% | +0.05% (10d) |
| tactical | `faber_gtaa` | 0.38 (-0.05 to 0.80) | 9.1% | -22.5% | +2.49% (10d) |
| trend | `tsmom_12m` | 0.41 (0.07 to 0.77) | 9.0% | -17.5% | +1.17% (10d) |
| trend | `trend_equity` (variant of `tsmom_12m`) | 0.32 (-0.08 to 0.73) | 9.7% | -36.0% | +2.16% (10d) |
| trend | `trend_commodity` (variant of `tsmom_12m`) | 0.30 (-0.12 to 0.72) | 9.9% | -23.4% | +0.70% (10d) |
| trend | `ts_trend_v2` | 0.27 (-0.09 to 0.63) | 8.7% | -26.5% | -0.56% (10d) |
| trend | `macd_trend` | 0.14 (-0.20 to 0.50) | 9.0% | -32.1% | -1.24% (10d) |
| trend | `donchian_breakout` | 0.14 (-0.23 to 0.52) | 8.5% | -30.3% | -0.31% (10d) |
| trend | `ma_crossover` | 0.09 (-0.30 to 0.51) | 9.0% | -38.7% | +0.32% (10d) |
| trend | `trend_bonds` (variant of `tsmom_12m`) | 0.02 (-0.37 to 0.41) | 4.5% | -29.7% | +0.39% (10d) |
| trend | `trend_fx` (variant of `tsmom_12m`) | -0.19 (-0.59 to 0.17) | 8.1% | -52.1% | +0.13% (10d) |
| value | `value_trend` | 0.37 (-0.00 to 0.74) | 4.6% | -21.4% | -0.78% (10d) |
| value | `cmdty_value` | -0.00 (-0.57 to 0.54) | 11.1% | -29.2% | -1.75% (10d) |
| value | `fx_value` | -0.04 (-0.53 to 0.45) | 6.2% | -35.4% | +0.56% (10d) |
| value | `size_trend` | -0.14 (-0.51 to 0.25) | 4.7% | -37.3% | +1.66% (10d) |
| value | `country_value` | -0.32 (-0.79 to 0.11) | 10.4% | -65.5% | +0.23% (10d) |
| value | `sector_value` | -0.53 (-1.00 to -0.07) | 9.5% | -78.6% | -2.05% (10d) |
| volatility | `vrp_term_structure` | 0.71 (0.32 to 1.17) | 6.6% | -15.3% | +3.53% (10d) |
| volatility | `vol_managed_spy` | 0.70 (0.28 to 1.16) | 5.8% | -31.8% | +1.28% (10d) |
| volatility | `vix_carry` | 0.44 (-0.05 to 0.89) | 7.6% | -16.8% | +0.87% (10d) |
| volatility | `tail_hedge` | -0.58 (-1.25 to -0.03) | 10.7% | -67.3% | -2.42% (10d) |
| xs_momentum | `cmdty_mom` | 0.48 (0.06 to 0.92) | 10.0% | -21.3% | +3.18% (10d) |
| xs_momentum | `asset_class_mom` | 0.19 (-0.23 to 0.63) | 10.3% | -28.5% | +2.73% (10d) |
| xs_momentum | `factor_mom` | -0.01 (-0.43 to 0.39) | 9.4% | -38.9% | -1.93% (10d) |
| xs_momentum | `sector_mom` | -0.01 (-0.39 to 0.36) | 10.4% | -33.4% | +1.79% (10d) |
| xs_momentum | `em_dm_mom` | -0.04 (-0.43 to 0.35) | 5.3% | -33.9% | -0.34% (10d) |
| xs_momentum | `residual_mom` | -0.06 (-0.47 to 0.36) | 10.4% | -40.9% | +0.40% (10d) |
| xs_momentum | `bond_mom` | -0.10 (-0.55 to 0.31) | 8.0% | -42.8% | +3.30% (10d) |
| xs_momentum | `country_mom` | -0.12 (-0.54 to 0.30) | 9.9% | -51.3% | +0.99% (10d) |
| xs_momentum | `fx_mom` | -0.15 (-0.56 to 0.26) | 6.9% | -46.0% | +0.70% (10d) |

Each strategy runs alone through the same overlay (ex-ante 10% volatility target, scale cap 6x, same limits and costs); realised volatility is below target when the net, asset or class limits bind. Sharpe does not depend on leverage; the combiner table gives return, drawdown, turnover and cost drag at an equal 10% volatility.

## 2. Combiner leaderboard

| Combiner | Sharpe (95% CI) | vs 1/N (p) | DSR | MCS 90% | Ann. vol | Return @10% vol | Max DD @10% vol | Turnover @10% vol (x NAV/yr) | Cost drag @10% vol | Eff. bets (min. torsion) | Div. ratio | Sharpe at 2x cost | Live |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E2E | 0.68 (0.34 to 1.06) | +0.05 (0.62) | 0.82 | yes | 9.2% | 6.5% | -22.1% | 45.4 | 2.22% | 43.2 | 3.0 | 0.50 | +3.06% (10d) |
| EW | 0.64 (0.27 to 1.02) | - | 0.76 | yes | 8.9% | 6.0% | -23.6% | 39.5 | 1.95% | 43.5 | 3.0 | 0.48 | +2.36% (10d) |
| DRO | 0.63 (0.26 to 1.03) | -0.00 (0.96) | 0.75 | yes | 8.9% | 6.0% | -29.0% | 26.5 | 1.37% | 37.4 | 2.6 | 0.52 | +2.17% (10d) |
| MV | 0.63 (0.24 to 1.04) | -0.00 (0.97) | 0.75 | yes | 8.9% | 6.0% | -30.0% | 21.3 | 1.26% | 31.1 | 2.2 | 0.53 | +2.56% (10d) |
| LW_MV | 0.63 (0.25 to 1.04) | -0.01 (0.93) | 0.74 | yes | 8.4% | 5.9% | -29.9% | 22.2 | 1.06% | 28.9 | 2.2 | 0.54 | +2.90% (10d) |
| IV | 0.61 (0.26 to 0.98) | -0.02 (0.57) | 0.73 | yes | 8.8% | 5.8% | -19.7% | 49.2 | 2.37% | 47.7 | 3.3 | 0.43 | +2.52% (10d) |
| NCO | 0.60 (0.24 to 0.98) | -0.03 (0.40) | 0.71 | yes | 8.9% | 5.7% | -24.1% | 47.5 | 2.36% | 46.6 | 3.2 | 0.41 | +2.30% (10d) |
| BL | 0.59 (0.22 to 0.98) | -0.05 (0.73) | 0.69 | yes | 8.0% | 5.5% | -20.0% | 18.8 | 0.87% | 31.3 | 2.2 | 0.52 | +1.10% (10d) |
| GBM | 0.58 (0.25 to 0.92) | -0.05 (0.56) | 0.68 | yes | 8.8% | 5.5% | -14.2% | 60.2 | 2.91% | 49.5 | 3.7 | 0.36 | +1.45% (10d) |
| ERC (flagship) | 0.51 (0.14 to 0.87) | -0.13 (0.23) | 0.54 | yes | 8.0% | 4.7% | -20.7% | 69.1 | 3.44% | 39.2 | 4.0 | 0.25 | +1.22% (10d) |
| ONS | 0.50 (0.12 to 0.90) | -0.14 (0.29) | 0.53 | yes | 8.9% | 4.6% | -32.3% | 20.0 | 0.91% | 22.1 | 1.8 | 0.43 | +1.78% (10d) |
| EG | 0.47 (0.11 to 0.83) | -0.17 (0.18) | 0.47 | yes | 9.5% | 4.3% | -25.3% | 29.8 | 1.36% | 16.5 | 1.7 | 0.36 | +1.60% (10d) |
| HMM | 0.42 (0.06 to 0.78) | -0.22 (0.09) | 0.38 | yes | 8.4% | 3.8% | -23.5% | 66.4 | 3.29% | 34.3 | 3.9 | 0.18 | -0.10% (10d) |
| HRP | 0.26 (-0.15 to 0.65) | -0.38 (0.06) | 0.14 | yes | 6.0% | 2.1% | -30.1% | 84.5 | 4.15% | 35.5 | 4.1 | -0.03 | +0.10% (10d) |
| CVAR | 0.22 (-0.21 to 0.63) | -0.42 (0.04) | 0.10 | yes | 7.9% | 1.7% | -35.1% | 47.7 | 2.53% | 22.7 | 3.8 | 0.06 | -0.05% (10d) |
| MDP | 0.21 (-0.22 to 0.62) | -0.42 (0.04) | 0.10 | yes | 6.7% | 1.7% | -32.5% | 75.1 | 3.96% | 21.3 | 3.9 | -0.04 | -0.14% (10d) |

## 3. Robustness by subperiod (descriptive, same walk-forward, nothing re-fitted)

| Period | EW | ERC | median strategy |
|---|---|---|---|
| 2004-01-30 to 2009-01-30 | 0.54 | 0.40 | 0.02 |
| 2009-02-02 to 2014-01-31 | 1.24 | 1.19 | 0.37 |
| 2014-02-03 to 2019-01-31 | 0.53 | 0.23 | 0.14 |
| 2019-02-01 to 2024-01-31 | 0.51 | 0.39 | 0.21 |
| 2024-02-01 to 2026-12-14 | 0.26 | 0.14 | 0.05 |

## 4. Correlations and diversification

![corr](figures/strategy_corr_clustered.png)

![dendrogram](figures/strategy_dendrogram.png)

## 5. Flagship vs 1/N

![nav](figures/backtest_nav.png)
