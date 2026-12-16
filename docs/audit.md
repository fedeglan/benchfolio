# Audit: is anything fitted on the full sample?

Scope: every registered strategy and combiner, checked by reading the code and by tests. The result is one walk-forward over the full history with no train/test split.

## Strategies (59)
- Parameters are fixed constants taken from the cited literature (12-month lookbacks, 10-month averages, 50/200 and 100-day windows, 5-year reversal, 252-day betas, VIX contango). None is fitted, chosen or tuned on the sample.
- Every decision row at date d uses data dated <= d. Cross-sectional ranks and z-scores are computed per date; volatility scaling uses trailing windows (`cov_scale`, 126 days).
- Calendar strategies (Halloween, pre-holiday, Santa Claus, January, turn of month) use rules known in advance (a rule-based NYSE holiday calendar).
- Test: `tests/test_catalogue.py` truncates the data at a past date and compares rows (must be identical), then multiplies all later prices by 3 and shifts VIX and the macro curve (earlier rows must not move). It runs once per catalogue strategy; `tests/test_round2.py`, `tests/test_round3.py` and `tests/test_fund.py` do the same for the earlier sleeves.

## Combiners (16)
- EW, IV, ERC, HRP, NCO (Marchenko-Pastur denoising), LW_MV/MV (shrinkage), BL, CVAR, MDP, DRO: functions of the strategy-return history up to the allocation month only.
- EG and ONS are online learners: the weights at month t depend on returns up to t-1.
- GBM and E2E refit every 12 months. The training labels are next-month returns that end strictly before the decision month (rows up to t-2 when t is the latest observed month, a one-month gap; no longer purge is implemented). Features are rolling and causal. HMM refits a 2-component Gaussian mixture on the expanding history at each date.
- Test: `tests/test_round4.py` shocks all future strategy returns and requires the weights at earlier dates to be unchanged, once per combiner.

## Findings
Nothing was found that uses full-sample information in a strategy or a combiner, so no weight or signal changed. What the audit does flag, as selection effects rather than look-ahead:

1. **The flagship rule is applied to the same history it is reported on.** The rule was fixed before the run, but its result is not out of sample. The live ledgers are the only clean evidence.
2. **The strategy set and universe were informed by rounds 1-4** (which strategies existed, which ETFs were available). The trial counts in the Deflated Sharpe (49 combiner trials, 113 strategy trials, one DSR per family; see docs/stats.md) are a partial correction.
3. **A diagnostic in round 4** (purged-CV rank IC of the GBM features, `scripts/run_round4.py`) was computed over the whole 2008-2022 window. It is a report only; it never fed a weight.
4. **ETF survivorship** and value proxies based on price reversal (no free point-in-time valuations).
5. **The window start** (first month with 20 strategies each having 36 months of data) is a data-availability rule, fixed in `protocols/round5/`.

## Live-operation audit (third pass)
- **Crypto bars at booking time.** A daily run before 00:00 UTC sees an unfinished crypto bar. It used to book that day with the bar blanked (a zero crypto return) and never revisit it. The job now runs at 00:30 UTC and books a day only when the SPY, VIX and BTC-USD bars are final; `tests/test_fund.py` replays consecutive runs at the real cron timestamps and requires the live NAV to equal the backtest NAV.
- **Off-calendar decisions** are moved to the next session inside `build_fund` as in the sleeve simulation (`tests/test_calendar.py`).
- **Provider lag**: one missing session appends through the last complete bar; two or more fail before any write (`tests/test_ops.py`).
- **Reproducibility**: the combiner cache key covers every imported module and the library versions; every tracked file is under 1 MB.
