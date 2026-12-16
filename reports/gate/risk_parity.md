# risk_parity: gate v1 FAILED; tier: provisional

Defensive risk parity across asset classes. Frozen protocol: `protocols/risk_parity.md` (written before the backtest).
Window 2001-01-03 to 2026-12-15 (311 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | 0.47 (90% CI 0.12 to 0.82) |
| Gross Sharpe | 0.47 |
| Net Sharpe at 2x costs | 0.45 |
| Deflated Sharpe prob. (N=7, SR0=0.63) | 0.22 |
| Subperiod Sharpes | 0.43, 0.70, 0.27 |
| Placebo 95th pct / mean | 0.67 / 0.51 (real beats 36%) |
| Ann. return / vol | 4.06% / 9.49% |
| Max drawdown / worst day | -22.8% / -6.9% |
| Ann. turnover / cost+borrow drag | 1.4x / 0.05% |
| Avg gross / net exposure | 1.46 / 1.46 |

| Criterion | Result |
|---|---|
| G1_sharpe | PASS |
| G2_ci_lower | PASS |
| G3_dsr | FAIL |
| G4_cost_2x | PASS |
| G5_subperiods | PASS |
| G6_placebo | FAIL |
