PY := .venv/bin/python

.PHONY: all venv data test backtest notebook weights clean-results gate fund daily
all: data test backtest notebook

venv:
	uv venv --python 3.12 .venv && uv pip install --python $(PY) -r requirements.txt -e .

data:
	$(PY) scripts/fetch_data.py

test:
	$(PY) -m pytest -q

backtest:
	$(PY) scripts/run_backtest.py

notebook:
	$(PY) scripts/build_notebook.py

weights:
	$(PY) scripts/target_weights.py

clean-results:
	rm -rf results/*

gate:
	$(PY) scripts/run_gate.py

fund:
	$(PY) scripts/run_fund_backtest.py

daily:
	$(PY) scripts/daily_run.py
