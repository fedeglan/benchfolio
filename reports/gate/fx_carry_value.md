# fx_carry_value: gate v1 FAILED; tier: fail

FX carry + value (5y reversal proxy) on six USD crosses. Pre-registration: `prereg/fx_carry_value.md` (written before the backtest).
Window 2007-07-03 to 2026-12-15 (233 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | -0.21 (90% CI -0.52 to 0.12) |
| Gross Sharpe | -0.11 |
| Net Sharpe at 2x costs | -0.31 |
| Deflated Sharpe prob. (N=7, SR0=0.62) | 0.00 |
| Subperiod Sharpes | -0.34, -0.05, -0.26 |
| Placebo 95th pct / mean | 0.25 / -0.21 (real beats 58%) |
| Ann. return / vol | -1.44% / 6.05% |
| Max drawdown / worst day | -28.8% / -11.8% |
| Ann. turnover / cost+borrow drag | 3.9x / 0.59% |
| Avg gross / net exposure | 1.84 / -0.05 |

| Criterion | Result |
|---|---|
| G1_sharpe | FAIL |
| G2_ci_lower | FAIL |
| G3_dsr | FAIL |
| G4_cost_2x | FAIL |
| G5_subperiods | FAIL |
| G6_placebo | FAIL |
