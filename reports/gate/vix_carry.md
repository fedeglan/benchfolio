# vix_carry: gate v1 FAILED; tier: provisional

VIX term-structure short-vol (SVXY) with regime filters. Frozen protocol: `protocols/vix_carry.md` (written before the backtest).
Window 2011-12-20 to 2026-12-15 (179 months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | 0.45 (90% CI 0.04 to 0.81) |
| Gross Sharpe | 0.50 |
| Net Sharpe at 2x costs | 0.40 |
| Deflated Sharpe prob. (N=7, SR0=0.63) | 0.23 |
| Subperiod Sharpes | 0.75, 0.42, -0.15 |
| Placebo 95th pct / mean | 0.75 / 0.34 (real beats 69%) |
| Ann. return / vol | 2.71% / 6.48% |
| Max drawdown / worst day | -11.6% / -3.7% |
| Ann. turnover / cost+borrow drag | 3.1x / 0.31% |
| Avg gross / net exposure | 0.11 / 0.11 |

| Criterion | Result |
|---|---|
| G1_sharpe | PASS |
| G2_ci_lower | PASS |
| G3_dsr | FAIL |
| G4_cost_2x | PASS |
| G5_subperiods | PASS |
| G6_placebo | FAIL |
