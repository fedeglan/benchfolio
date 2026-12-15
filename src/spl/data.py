"""Public-data download (yfinance, FRED CSV endpoint) with on-disk caching, and loaders.

No backfilling: an ETF's series starts on its first quoted day. Inception dates are recorded.
"""
from __future__ import annotations
import io
import time
import numpy as np
import pandas as pd
import requests
from . import config as C

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"


def _fred(series: str, retries: int = 3) -> pd.Series:
    for k in range(retries):
        try:
            r = requests.get(FRED_URL, params={"id": series}, timeout=60)
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text))
            df.columns = ["date", "value"]
            df["value"] = pd.to_numeric(df["value"], errors="coerce")
            s = df.dropna().set_index(pd.to_datetime(df.dropna()["date"]))["value"]
            s.name = series
            return s
        except Exception:
            if k == retries - 1:
                raise
            time.sleep(2)


def fetch_all(force: bool = False) -> None:
    """Download everything to data/ (gitignored). Skips files already cached unless force."""
    import yfinance as yf
    C.DATA_DIR.mkdir(exist_ok=True)
    p_adj, p_cl, p_div = C.DATA_DIR / "adj_close.csv", C.DATA_DIR / "close.csv", C.DATA_DIR / "dividends.csv"
    if force or not p_adj.exists():
        d = yf.download(C.TICKERS, start=C.START_DATE, auto_adjust=False, actions=True,
                        progress=False, threads=True)
        d.index = pd.to_datetime(d.index).tz_localize(None)
        adj = d["Adj Close"].dropna(how="all")
        adj.to_csv(p_adj)
        d["Close"].reindex(adj.index).to_csv(p_cl)
        d["Dividends"].reindex(adj.index).fillna(0.0).to_csv(p_div)
        inc = pd.DataFrame({
            "ticker": adj.columns,
            "name": [C.BY_TICKER[t].name for t in adj.columns],
            "group": [C.BY_TICKER[t].group for t in adj.columns],
            "inception": [adj[t].first_valid_index().date() for t in adj.columns],
            "last": [adj[t].last_valid_index().date() for t in adj.columns],
            "left_censored": [adj[t].first_valid_index() == adj.index[0] for t in adj.columns],
            "n_days": [int(adj[t].notna().sum()) for t in adj.columns],
        }).sort_values("inception")
        inc.to_csv(C.DATA_DIR / "inception.csv", index=False)
    ids = list(C.FRED_DAILY) + [C.FRED_BAA] + list(C.FRED_FX_RATES.values())
    for sid in ids:
        p = C.DATA_DIR / f"fred_{sid}.csv"
        if force or not p.exists():
            _fred(sid).to_csv(p, header=True)


def _read_fred(sid: str) -> pd.Series:
    s = pd.read_csv(C.DATA_DIR / f"fred_{sid}.csv", index_col=0, parse_dates=True).iloc[:, 0]
    return s.sort_index()


def load_prices() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rd = lambda n: pd.read_csv(C.DATA_DIR / n, index_col=0, parse_dates=True).sort_index()
    return rd("adj_close.csv"), rd("close.csv"), rd("dividends.csv")


def load_macro(index: pd.DatetimeIndex) -> dict[str, pd.DataFrame | pd.Series]:
    """Macro inputs aligned to trading dates and lagged so they are known at date t.

    Daily FRED series: lagged one business day (published next day).
    OECD monthly 3m rates: value for month m (dated m-01) treated as available from the
    start of month m+2 (conservative publication lag), forward filled up to 12 months.
    """
    curve = pd.DataFrame({m: _read_fred(s) / 100.0 for s, m in C.FRED_DAILY.items()})
    curve = curve.reindex(index.union(curve.index)).ffill().shift(1).reindex(index)
    rf = curve[0.25].copy()
    baa = (_read_fred(C.FRED_BAA) / 100.0)
    baa = baa.reindex(index.union(baa.index)).ffill().shift(1).reindex(index)
    fx = {}
    for ccy, sid in C.FRED_FX_RATES.items():
        s = _read_fred(sid) / 100.0
        s.index = s.index + pd.DateOffset(months=2)
        fx[ccy] = s.reindex(index.union(s.index)).ffill(limit=None).reindex(index)
        # cap staleness at ~12 months
        last_obs = pd.Series(s.index, index=s.index).reindex(index.union(s.index)).ffill().reindex(index)
        fx[ccy] = fx[ccy].where((index - pd.DatetimeIndex(last_obs)).days <= 365)
    return {"curve": curve, "rf": rf, "baa": baa, "fx": pd.DataFrame(fx)}
