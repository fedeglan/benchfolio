# st_reversal: gate v1 FAILED; tier: fail

Short-term cross-asset reversal (weekly, within class). Frozen protocol: `protocols/st_reversal.md` (written before the backtest).
Window 2001-01-03 to 2026-12-15 (311 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | -0.81 (90% CI -1.13 to -0.52) |
| Gross Sharpe | 0.16 |
| Net Sharpe at 2x costs | -1.78 |
| Deflated Sharpe prob. (N=7, SR0=0.63) | 0.00 |
| Subperiod Sharpes | -0.49, -1.26, -0.73 |
| Placebo 95th pct / mean | -0.66 / -0.97 (real beats 78%) |
| Ann. return / vol | -7.04% / 8.56% |
| Max drawdown / worst day | -85.5% / -9.2% |
| Ann. turnover / cost+borrow drag | 169.7x / 8.34% |
| Avg gross / net exposure | 2.45 / 0.01 |

| Criterion | Result |
|---|---|
| G1_sharpe | FAIL |
| G2_ci_lower | FAIL |
| G3_dsr | FAIL |
| G4_cost_2x | FAIL |
| G5_subperiods | FAIL |
| G6_placebo | FAIL |
