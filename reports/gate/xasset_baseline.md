# xasset_baseline: gate v1 FAILED; tier: fail

Trend + carry equal-weight long-short (research). Frozen protocol: `protocols/xasset_baseline.md` (retroactive).
Window 2009-02-03 to 2026-12-15 (214 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | 0.15 (90% CI -0.22 to 0.53) |
| Gross Sharpe | 0.30 |
| Net Sharpe at 2x costs | 0.01 |
| Deflated Sharpe prob. (N=7, SR0=0.63) | 0.02 |
| Subperiod Sharpes | 0.58, -0.35, 0.19 |
| Placebo 95th pct / mean | 0.53 / 0.16 (real beats 52%) |
| Ann. return / vol | 0.95% / 8.71% |
| Max drawdown / worst day | -24.5% / -4.8% |
| Ann. turnover / cost+borrow drag | 15.3x / 1.27% |
| Avg gross / net exposure | 2.61 / 0.00 |

| Criterion | Result |
|---|---|
| G1_sharpe | FAIL |
| G2_ci_lower | FAIL |
| G3_dsr | FAIL |
| G4_cost_2x | FAIL |
| G5_subperiods | PASS |
| G6_placebo | FAIL |
