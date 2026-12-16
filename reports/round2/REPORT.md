# Round 2 report (gate v2, frozen before the final window was read)

Frozen protocol: `protocols/round2/`. Fund = ts_trend_v2, crypto_trend, cmdty_mom; allocator IV (the frozen in advance default: no allocator beat it by 0.10 with p < 0.10);
fund vol target 10%. Selection-window = through 2022-12-31; final window = 2023-01-03 to 2026-12-15, evaluated once.

## Sleeves (selection-window gate; the final window column was not used for any decision)
| sleeve | from | IS Sharpe | t | Sharpe 2x cost | failed | marginal (LOO) | verdict | final window Sharpe (info only) |
|---|---|---|---|---|---|---|---|---|
| ts_trend_v2 | 2001 | 0.52 | 2.5 | 0.38 | - | +0.18 | **admitted** | -0.78 |
| sector_mom | 2001 | 0.09 | 0.4 | 0.02 | S1,S3,S4 | n/a | rejected | -0.16 |
| low_beta | 2012 | 0.19 | 0.6 | 0.15 | S1 | n/a | rejected | -0.31 |
| vix_carry | 2011 | 0.52 | 1.7 | 0.47 | S4 | n/a | rejected | 0.14 |
| risk_parity | 2001 | 0.49 | 2.3 | 0.47 | S4 | n/a | rejected | 0.35 |
| tom_seasonality | 2000 | 0.32 | 1.6 | 0.26 | S4 | n/a | rejected | 0.37 |
| crypto_trend | 2015 | 1.25 | 3.4 | 1.23 | - | +0.08 | **admitted** | 0.62 |
| bond_carry | 2008 | -0.18 | -0.7 | -0.29 | S1,S2,S3,S4 | n/a | rejected | -0.43 |
| cmdty_mom | 2008 | 0.50 | 1.9 | 0.44 | - | +0.06 | **admitted** | 0.14 |

Failed-criterion codes: S1 Sharpe/t-stat/CI, S2 cost at 2x, S3 subperiods (3 of 4 positive), S4 placebo (90th percentile).
`vix_carry`, `risk_parity` and `tom_seasonality` fail only the placebo: a circular time-shift of a long-biased panel keeps the
equity/bond beta, so the placebo is hard to beat for such sleeves. That is the frozen in advance rule and it was not relaxed.

## Fund
| window | dates | fund net Sharpe (95% CI) | at 2x costs | return/yr | vol | max DD | 60/40 Sharpe | 60/40 return | 60/40 DD |
|---|---|---|---|---|---|---|---|---|---|
| selection_window | 2003-01-03 to 2022-12-30 | 0.77 (0.34 to 1.19) | 0.65 | 6.8% | 9.2% | -13.8% | 0.65 | 5.6% | -32.5% |
| final window | 2023-01-03 to 2026-12-15 | -0.13 (-1.44 to 0.89) | -0.27 | -1.4% | 8.2% | -14.7% | 0.92 | 8.0% | -8.2% |
| full | 2003-01-03 to 2026-12-15 | 0.63 (0.23 to 1.04) | 0.51 | 5.4% | 9.1% | -17.2% | 0.69 | 6.0% | -32.5% |

Deflated Sharpe of the selection-window fund (N = 14 trials across v1 and v2): benchmark SR0 = 0.81/yr, DSR probability = 0.43.
Average pairwise selection-window correlation across the 9 candidates: 0.03.

## Sleeve correlation matrix (selection-window, monthly net returns)
| | ts_trend_v2 | sector_mom | low_beta | vix_carry | risk_parity | tom_seasonality | crypto_trend | bond_carry | cmdty_mom |
|---|---|---|---|---|---|---|---|---|---|
| ts_trend_v2 | 1.00 | 0.25 | 0.32 | -0.11 | 0.11 | 0.06 | 0.16 | -0.02 | 0.12 |
| sector_mom | 0.25 | 1.00 | 0.34 | -0.13 | -0.10 | -0.07 | -0.20 | 0.15 | 0.04 |
| low_beta | 0.32 | 0.34 | 1.00 | -0.22 | 0.03 | -0.06 | -0.09 | -0.09 | 0.11 |
| vix_carry | -0.11 | -0.13 | -0.22 | 1.00 | 0.14 | 0.14 | -0.14 | 0.05 | -0.00 |
| risk_parity | 0.11 | -0.10 | 0.03 | 0.14 | 1.00 | 0.18 | 0.34 | -0.32 | 0.17 |
| tom_seasonality | 0.06 | -0.07 | -0.06 | 0.14 | 0.18 | 1.00 | 0.12 | 0.04 | 0.07 |
| crypto_trend | 0.16 | -0.20 | -0.09 | -0.14 | 0.34 | 0.12 | 1.00 | -0.19 | -0.11 |
| bond_carry | -0.02 | 0.15 | -0.09 | 0.05 | -0.32 | 0.04 | -0.19 | 1.00 | 0.06 |
| cmdty_mom | 0.12 | 0.04 | 0.11 | -0.00 | 0.17 | 0.07 | -0.11 | 0.06 | 1.00 |

## Reading
- The selection-window fund Sharpe is in the target range, but it is selected selection-window (3 of 9 candidates kept) and its DSR is below 0.5.
- The final window is negative. The main drag is `ts_trend_v2` (positive selection-window, negative in 2023-2026); the other two sleeves were small positives.
- Only 3 sleeves were admitted, not 6-9, so the diversification arithmetic did not materialise: the placebo test removed the long-biased sleeves.
- The final window is clean for the six new sleeves (parameters frozen before running) but NOT for vix_carry and risk_parity (selected in round 1 on the full history).
- Not iterated.
