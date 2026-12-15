# Pre-registration gate (applies to every sleeve)

Written and committed before any new sleeve backtest was run. Machine-readable thresholds are in
`gate.json`; the code reads that file, so the thresholds cannot drift from this text.

A sleeve enters the fund only if it passes ALL six criteria on its full backtest window (net of costs,
monthly compounded returns). Parameters of each sleeve are fixed in its prereg file and are not tuned:
there is exactly one configuration per sleeve, so the trial count is the number of sleeves.

| # | Criterion | Rule |
|---|---|---|
| G1 | Net Sharpe | point estimate >= 0.30 |
| G2 | Sharpe CI | 90% stationary-bootstrap CI (5000 resamples, mean block 4 months, seed 42) has lower bound > 0 |
| G3 | Deflated Sharpe | DSR probability >= 0.50, counting ALL registered trials (N = 7 plus any logged variant) |
| G4 | Cost robustness | net Sharpe >= 0.15 with all costs (trading and borrow) doubled |
| G5 | Subperiod stability | window split into 3 equal consecutive parts: Sharpe > 0 in at least 2, none below -0.5 |
| G6 | Placebo | real net Sharpe exceeds the 95th percentile of 200 placebos: the weight panel circularly shifted in time by a random lag >= 126 trading days (preserves exposure, turnover and autocorrelation, destroys timing) |

Sleeves that fail are moved to `graveyard/<sleeve>/` with their report. They are never re-tuned and
re-submitted under the same name. The thresholds are deliberately demanding; most candidates are expected to fail.

Honesty notes fixed in advance:
- `xasset_baseline` and `xasset_ml` were backtested in earlier commits before this gate existed. Their
  pre-registration is therefore retroactive and labelled as such. They are gated by the same rules.
- The gate is evaluated on the same history that is later used to evaluate allocators. Passing sleeves are
  selected on that history, so fund-level backtest numbers are optimistically biased. Only the live
  track record is out of sample.
