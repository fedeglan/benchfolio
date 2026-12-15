# ts_trend: gate v1 FAILED; tier: fail

Multi-horizon vol-scaled time-series trend. Pre-registration: `prereg/ts_trend.md` (written before the backtest).
Window 2001-01-09 to 2026-12-15 (311 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | 0.33 (90% CI 0.03 to 0.62) |
| Gross Sharpe | 0.53 |
| Net Sharpe at 2x costs | 0.13 |
| Deflated Sharpe prob. (N=7, SR0=0.62) | 0.07 |
| Subperiod Sharpes | 0.79, 0.23, -0.08 |
| Placebo 95th pct / mean | 0.27 / 0.04 (real beats 98%) |
| Ann. return / vol | 2.98% / 10.68% |
| Max drawdown / worst day | -33.5% / -5.7% |
| Ann. turnover / cost+borrow drag | 46.8x / 2.09% |
| Avg gross / net exposure | 2.01 / 0.79 |

| Criterion | Result |
|---|---|
| G1_sharpe | PASS |
| G2_ci_lower | PASS |
| G3_dsr | FAIL |
| G4_cost_2x | FAIL |
| G5_subperiods | PASS |
| G6_placebo | PASS |
