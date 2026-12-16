# Changelog

Format follows [Keep a Changelog](https://keepachangelog.com/). Dates are ISO.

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
- Flagship by the unchanged frozen in advance rule: LW_MV. Deflated Sharpe counts 95 trials.
- Default evaluation start in `benchfolio.toml` is now 2004-01-30.
- `requirements.txt` is pinned.

## [benchFolio package]
### Added
- `benchfolio` package: Strategy and Combiner registries, Backtest, Leaderboard, Tracker, CLI, TOML configuration.

## [Rounds 1-4]
- Single-gate research, then three expansions of the strategy set; 16 combiners; per-strategy and per-combiner live ledgers.
  Details in `docs/research-log.md`.
