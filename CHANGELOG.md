# Changelog

Format follows [Keep a Changelog](https://keepachangelog.com/). Dates are ISO.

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
