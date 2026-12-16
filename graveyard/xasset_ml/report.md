# xasset_ml: gate v1 FAILED; tier: fail

Trend + carry + LightGBM layer (research). Frozen protocol: `protocols/xasset_ml.md` (retroactive).
Window 2009-02-03 to 2026-12-15 (214 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | 0.20 (90% CI -0.23 to 0.70) |
| Gross Sharpe | 0.41 |
| Net Sharpe at 2x costs | -0.01 |
| Deflated Sharpe prob. (N=7, SR0=0.63) | 0.04 |
| Subperiod Sharpes | 0.94, -0.54, 0.49 |
| Placebo 95th pct / mean | 0.51 / 0.14 (real beats 64%) |
| Ann. return / vol | 1.36% / 8.77% |
| Max drawdown / worst day | -39.5% / -12.5% |
| Ann. turnover / cost+borrow drag | 32.6x / 1.88% |
| Avg gross / net exposure | 2.34 / -0.00 |

| Criterion | Result |
|---|---|
| G1_sharpe | FAIL |
| G2_ci_lower | FAIL |
| G3_dsr | FAIL |
| G4_cost_2x | FAIL |
| G5_subperiods | FAIL |
| G6_placebo | FAIL |
