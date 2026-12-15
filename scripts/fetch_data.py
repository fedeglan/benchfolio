"""Fetch and cache public data (yfinance + FRED) into data/. Usage: python scripts/fetch_data.py [--force]"""
import sys
from spl.data import fetch_all
from spl import config as C
import pandas as pd

if __name__ == "__main__":
    fetch_all(force="--force" in sys.argv)
    inc = pd.read_csv(C.DATA_DIR / "inception.csv")
    print(inc.to_string(index=False))
    missing = set(C.TICKERS) - set(inc.ticker)
    if missing:
        print("MISSING:", sorted(missing))
