# Contributing

benchFolio is a paper-trading research project. Contributions must keep it honest and reproducible.

- **Setup:** `make venv` (Python 3.12, pinned `requirements.txt`).
- **Checks before a pull request:** `make check` (ruff, mypy on `src/benchfolio`, pytest). All three must pass.
- **New strategy or combiner:** follow [docs/extending.md](docs/extending.md). It needs literature-default parameters (no tuning on this history), a card (rule, citation, rationale, data, failure modes) and a family. The registry-wide look-ahead tests (`tests/test_catalogue.py`, `tests/test_round4.py`) pick it up automatically and must pass.
- **Numbers:** never type a result by hand. README, docs and the tearsheet are generated from `reports/round5/`; `tests/test_published.py` fails if they disagree.
- **Frozen protocol:** changes to the catalogue, the window rule or the flagship rule need a new `protocols/` entry committed before the backtest that uses it. Every added strategy raises the trial count in the Deflated Sharpe.
- **Ledgers:** `track_record/` is append-only. Never edit it; `benchfolio verify` fails if history changes.
- **Data and clean-room:** public literature and open data only.
- **Commits:** imperative subject under 72 characters, scope first (`catalogue: add vaa variant`), body explains why.
