# Changelog

Format follows [Keep a Changelog](https://keepachangelog.com/). Dates are ISO.

## [Unreleased]

### Fixed
- The daily run of 2026-12-19 failed because FRED answered 403. A refused download now reuses the last good copy for up to 7 days and says so in the run log; `FRED_API_KEY`, if set, switches to the official API. The daily step also prints the last bar of the inputs that decide which day is complete.

## [Round 5d] - 2026-12-16

Third independent audit.

### Fixed
- **Crypto P&L was never booked live.** The job ran at 22:30 UTC, before the crypto daily bar closes (00:00 UTC), so each day's crypto bar was blanked, booked as a zero return and never revisited (a probe of `crypto_xs` over 2026-11-20..12-14 showed NAV 99.72 live against 96.05 on final data). The workflow now runs Tuesday to Saturday at 00:30 UTC, when equity and crypto bars are both final, and `completed_asof` books a day only if SPY, VIX and BTC-USD bars of that day exist, so a manual run at any hour stops at the last complete session. New tests replay consecutive daily runs at the real cron timestamps and require the live NAV, crypto included, to equal the backtest NAV; the same replay with the old schedule reproduces the audit's discrepancy.
- **Off-index decisions were dropped in `build_fund`.** Each sleeve's targets now pass through `engine.align_decisions` first, so a decision dated on a closed day moves to the next session (with a warning) as in the sleeve's own simulation. Test: with 2007-01-02 removed from the closure list, `santa_claus` still exits and the fund is flat afterwards.
- **A one-session provider lag no longer freezes the ledger.** The job appends through the last complete bar and logs `provider lag`; two or more sessions behind still fails before anything is written. Tests for both cases and for a provider that is always one bar behind.
- `benchfolio verify` outside a root exits 2 instead of printing "verified: 0".

### Changed
- Combiner cache key also hashes every module the combiners import (`allocators`, `allocators3`, `features`, `config`) and the Python, numpy, pandas, scipy, scikit-learn and torch versions.
- `cov_scale` raises if a target names an asset without returns.
- Lint: no per-file ignores (shared fixtures moved to `conftest.py`); every remaining `type: ignore` names its error code and a reason.
- CI: read-only permissions, pinned Python and tool versions, a mypy step, actions pinned to commit SHAs in both workflows. A failed daily run commits its `FAIL` row to `run_log.csv` and uploads it as an artifact.
- `make docs5` works on a fresh clone: `run_round5.py` writes `reports/round5/nav_flagship_vs_ew.csv` (committed) instead of `docs5` reading the git-ignored pickle.
- Sub-period edges are snapped to month-end sessions.
- Removed stale or duplicated tracked CSVs (`reports/backtest/`, `reports/round3/backtest/`); every tracked file is under 1 MB.

## [Round 5c] - 2026-12-16

Second independent audit.

### Fixed
- **Calendar.** The NYSE model no longer observes a Saturday New Year on the Friday, and encodes the ad-hoc closures (2004-06-11, 2007-01-02, 2012-10-29/30, 2018-12-05, 2025-01-09). Sessions come from the real index; a decision dated off the index moves to the next session with a warning. Tests run every calendar strategy and month-end rebalancing on the real index.
- **Bar completeness.** A crypto bar is final only after 00:00 UTC of the next day. Each data file is stamped with its fetch time and incomplete bars are judged by that stamp, not by the time of loading. The data was re-fetched.
- **Daily ledger.** Atomic per-day commit (detail ledgers first, `nav` last), recovery of an interrupted day, read-back check, crash-injection tests. The nav ledger gained `n_pos` and `n_pos_sleeves`.
- **Returns across gaps.** A missing bar no longer erases the move it spans.
- **Effective bets.** One number per row, minimum-torsion ENB, with the diversification ratio beside it; the PCA-based figure is diagnostic only.
- **Reporting.** Turnover in x NAV/yr, realised volatility beside every table, non-overlapping five-year sub-periods with exact labels, `purged_kfold` removed, CLI leaderboard prints the same risk-matched columns as the README.
- **Flagship rule.** A switch away from ERC must also improve the Sharpe: the literal rule picked a combiner significantly worse than ERC (AMENDMENT item 14).
- **Reproducibility.** `prior_trials()` raises on a missing record, the Config seed reaches the combiners, `Config.using()` is guarded.
- **Tooling.** ruff without blanket ignores, mypy over `src`, `tests` and `scripts`, dependency lower bounds, a look-ahead test that perturbs every input after the cut date (prices, spot FX, cash, credit, real yields, curve, FX rates, VIX) on a market with staggered inceptions, hash-based wording guard, `reports/round4/backtest/daily_net.csv` removed.
- **Daily job speed.** Unchanged combiner walk-forward weights are reused from an exact input-keyed cache; `cov_scale` no longer slices by label in a loop (bit-identical output).

## [Round 5b] - 2026-12-15

### Changed (independent audit fixes)
- Model Confidence Set on volatility-matched returns (raw returns ranked leverage). Deflated Sharpe per selection family. Leverage caps 6x scale / 5x gross so the 10% ex-ante target binds; return, drawdown, turnover and cost drag also reported at equal 10% volatility.
- Costs simulated with drifting weights; trades back to target charged on rebalance days. Paper ledger on the same excess-of-cash basis with drift, equality-tested against the engine.
- Calendar strategies earn exactly the sessions their rule names (NYSE calendar, unit-tested). One ENB definition. Data and report roots from `--root`, `BENCHFOLIO_HOME`, then the working directory.
- Package consolidated into `benchfolio`; legacy modules and `scripts/daily_run.py` removed; mypy and ruff (E, F, I, B, SIM, UP) clean. Wording moved to walk-forward language and "frozen protocol".

## [Round 5] - 2026-12-15

### Added
- Catalogue of 59 strategies (55 distinct ideas, the rest declared variants) in 11 families, with auto-generated cards (`docs/strategies.md`).
- 22 ETFs in the universe, each entering on its own inception date, nothing backfilled (`docs/universe.md`).
- Effective number of bets, clustered correlation heatmap and dendrogram for the catalogue.
- Hardened daily workflow (written, inactive): retries with backoff, staleness check, holiday calendar, append-only manifest with hash check,
  concurrency guard, run log, pinned requirements (`docs/operations.md`, `benchfolio verify`).
- `docs/audit.md` (full-sample information audit), `docs/research-log.md` (rounds 1-4), `CONTRIBUTING.md`.
- Tests: registry-wide look-ahead tests for strategies and combiners, daily-run tests, published-numbers consistency tests.

### Changed
- Evaluation is one full-history walk-forward (2004-01-30 to 2026-12-15) with 5-year and recent-period subperiod views; there is no train/test split.
- README, tearsheet and `track_record/summary.json` are generated from `reports/round5/` (`make readme`, `make report`).
- Flagship by the unchanged frozen rule: ERC (default; no combiner met the switch condition).
- Default evaluation start in `benchfolio.toml` is now 2004-01-30.
- `requirements.txt` is pinned.

## [benchFolio package]
### Added
- `benchfolio` package: Strategy and Combiner registries, Backtest, Leaderboard, Tracker, CLI, TOML configuration.

## [Rounds 1-4]
- Single-gate research, then three expansions of the strategy set; 16 combiners; per-strategy and per-combiner live ledgers.
  Details in `docs/research-log.md`.
