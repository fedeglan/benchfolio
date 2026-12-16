# ts_trend: gate v1 FAILED; tier: fail

Multi-horizon vol-scaled time-series trend. Frozen protocol: `protocols/ts_trend.md` (written before the backtest).
Window 2001-01-09 to 2026-12-15 (311 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | 0.32 (90% CI 0.01 to 0.62) |
| Gross Sharpe | 0.51 |
| Net Sharpe at 2x costs | 0.12 |
| Deflated Sharpe prob. (N=7, SR0=0.63) | 0.06 |
| Subperiod Sharpes | 0.79, 0.26, -0.13 |
| Placebo 95th pct / mean | 0.27 / 0.04 (real beats 97%) |
| Ann. return / vol | 2.85% / 10.67% |
| Max drawdown / worst day | -36.0% / -5.7% |
| Ann. turnover / cost+borrow drag | 45.9x / 2.05% |
| Avg gross / net exposure | 2.01 / 0.79 |

| Criterion | Result |
|---|---|
| G1_sharpe | PASS |
| G2_ci_lower | PASS |
| G3_dsr | FAIL |
| G4_cost_2x | FAIL |
| G5_subperiods | PASS |
| G6_placebo | PASS |
