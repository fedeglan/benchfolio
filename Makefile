# benchFolio. `make all` rebuilds every published number from data: fetch, walk-forward, docs, README, report, checks.
PY := .venv/bin/python
RUN := PYTHONPATH=src $(PY) -W ignore

.PHONY: all venv data round5 docs5 readme report leaderboard test lint typecheck check daily legacy clean-results

all: data round5 docs5 readme report check   ## full rebuild (round5 takes tens of minutes)

venv:        ## create .venv with pinned dependencies
	uv venv --python 3.12 .venv && uv pip install --python $(PY) -r requirements.txt -e .

data:        ## download prices (Yahoo Finance), macro series (FRED) and VIX (CBOE)
	$(RUN) -m benchfolio.cli fetch

round5:      ## full-history walk-forward of the catalogue and 16 combiners, writes reports/round5/
	$(RUN) scripts/run_round5.py

docs5:       ## docs/strategies.md, docs/universe.md, figures
	$(RUN) scripts/make_docs5.py

readme:      ## README.md from reports/round5 (every number read from the JSON)
	$(RUN) scripts/make_readme.py

report:      ## tearsheet and track_record/summary.json from ledgers and published results
	$(RUN) -m benchfolio.cli report

leaderboard: ## print the published leaderboard (no data download needed)
	$(RUN) -m benchfolio.cli leaderboard

daily:       ## append one paper-trading day to every ledger (guarded, idempotent)
	$(RUN) -m benchfolio.cli daily

test:
	PYTHONPATH=src:tests $(PY) -W ignore -m pytest -q --tb=short

lint:
	uvx ruff check src tests scripts

typecheck:
	PYTHONPATH=src uvx --with pandas-stubs --with numpy mypy src/benchfolio --ignore-missing-imports --follow-imports=silent

check: lint typecheck test

legacy:      ## rounds 1-4 scripts, kept for the research log (see docs/research-log.md)
	$(PY) scripts/fetch_data.py && $(PY) scripts/run_backtest.py && $(PY) scripts/build_notebook.py

clean-results:
	rm -rf results/*
