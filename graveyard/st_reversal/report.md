# st_reversal: gate v1 FAILED; tier: fail

Short-term cross-asset reversal (weekly, within class). Pre-registration: `prereg/st_reversal.md` (written before the backtest).
Window 2001-01-03 to 2026-12-15 (311 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | -0.80 (90% CI -1.12 to -0.51) |
| Gross Sharpe | 0.21 |
| Net Sharpe at 2x costs | -1.82 |
| Deflated Sharpe prob. (N=7, SR0=0.62) | 0.00 |
| Subperiod Sharpes | -0.40, -1.21, -0.81 |
| Placebo 95th pct / mean | -0.68 / -0.99 (real beats 83%) |
| Ann. return / vol | -6.88% / 8.44% |
| Max drawdown / worst day | -84.8% / -9.2% |
| Ann. turnover / cost+borrow drag | 175.4x / 8.60% |
| Avg gross / net exposure | 2.46 / 0.01 |

| Criterion | Result |
|---|---|
| G1_sharpe | FAIL |
| G2_ci_lower | FAIL |
| G3_dsr | FAIL |
| G4_cost_2x | FAIL |
| G5_subperiods | FAIL |
| G6_placebo | FAIL |
