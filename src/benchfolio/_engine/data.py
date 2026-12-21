"""Public-data download (yfinance, FRED CSV endpoint) with on-disk caching, and loaders.

No backfilling: an ETF's series starts on its first quoted day. Inception dates are recorded.
"""
from __future__ import annotations

import io
import json
import os
import time
import warnings

import numpy as np
import pandas as pd
import requests

from . import config as C

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
FRED_API_URL = "https://api.stlouisfed.org/fred/series/observations"     # used when FRED_API_KEY is set
FRED_MAX_AGE_DAYS = 7            # a refused download may reuse the last good copy for at most this long


def _fred(series: str, retries: int = 3) -> pd.Series:  # type: ignore[return]  # the loop always returns or re-raises
    for k in range(retries):
        try:
            df = _fred_table(series)
            df["value"] = pd.to_numeric(df["value"], errors="coerce")
            s = df.dropna().set_index(pd.to_datetime(df.dropna()["date"]))["value"]
            s.name = series
            return s
        except Exception:
            if k == retries - 1:
                raise
            time.sleep(2)


def _fred_table(series: str) -> pd.DataFrame:
    """Raw (date, value) observations: the official API when a key is configured, else the keyless CSV export."""
    key = os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        r = requests.get(FRED_URL, params={"id": series}, timeout=60)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        df.columns = ["date", "value"]
        return df
    r = requests.get(FRED_API_URL, params={"series_id": series, "api_key": key, "file_type": "json"}, timeout=60)
    if not r.ok:                                                  # never raise_for_status here: its message carries the key
        raise requests.HTTPError(f"{r.status_code} from the FRED API for {series}")
    return pd.DataFrame(r.json()["observations"], columns=["date", "value"])


def _fred_age_days(name: str, now: pd.Timestamp) -> float:
    """Days since the cached file was last downloaded (fetch stamp, else its modification time)."""
    t = fetched_at(name)
    if t is None:
        t = pd.Timestamp((C.data_dir() / name).stat().st_mtime, unit="s", tz="UTC")
    return (now - t) / pd.Timedelta(days=1)


def refresh_fred(series: str) -> None:
    """Download one FRED series. If FRED refuses, keep the last good copy while it is at most ``FRED_MAX_AGE_DAYS`` old
    (the observations are real, only not the newest; the loaders already forward-fill them), else raise."""
    name = f"fred_{series}.csv"
    now = pd.Timestamp.now(tz="UTC")
    try:
        s = _fred(series)
    except (requests.RequestException, ValueError) as e:
        if not (C.data_dir() / name).exists() or _fred_age_days(name, now) > FRED_MAX_AGE_DAYS:
            raise
        warnings.warn(f"FRED {series}: download failed ({type(e).__name__}); keeping the copy from "
                      f"{_fred_age_days(name, now):.1f} days ago", stacklevel=2)
        if fetched_at(name) is None:                              # pin the age so later restores cannot reset it
            stamp_fetch(name, when=now - pd.Timedelta(days=_fred_age_days(name, now)))
        return
    s.to_csv(C.data_dir() / name, header=True)
    stamp_fetch(name, when=now)


def stale_fred(now: pd.Timestamp | None = None) -> list[str]:
    """Series whose cached copy was not downloaded in the last 12 hours (named in the run log)."""
    now = pd.Timestamp.now(tz="UTC") if now is None else now
    return sorted(p.stem.removeprefix("fred_") for p in C.data_dir().glob("fred_*.csv")
                  if _fred_age_days(p.name, now) > 0.5)


CLOSE_BUFFER = (16, 45)          # US close 16:00 ET plus a settling buffer for the vendor's final bar
FETCH_LOG = "fetch_log.json"     # file name -> UTC time at which the download started


def is_crypto(col) -> bool:
    """Round-the-clock assets: their daily bar (UTC day) is final only after 00:00 UTC of the next day."""
    t = col[-1] if isinstance(col, tuple) else col
    return str(t).endswith("-USD") or (t in C.BY_TICKER and C.BY_TICKER[t].group == "crypto")


def drop_incomplete_bars(df: pd.DataFrame, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Blank the bars that were not final at ``now`` and drop the rows left empty.

    A bar must never carry an intraday price. Per-asset rule: an equity/ETF/index bar of day D is final once D's
    16:45 ET has passed; a crypto bar (Yahoo daily bars follow the UTC day) is final only after 00:00 UTC of D+1.
    A naive ``now`` is read as New York time. ``now`` should be the time the data were fetched, not the time they
    are read, so that a file fetched mid-session is not mistaken for a complete one later.
    """
    now = pd.Timestamp.now(tz="America/New_York") if now is None else pd.Timestamp(now)
    if now.tzinfo is None:
        now = now.tz_localize("America/New_York")
    et = now.tz_convert("America/New_York")
    today_et = et.tz_localize(None).normalize()
    eq_cut = today_et if (et.hour, et.minute) < CLOSE_BUFFER else today_et + pd.Timedelta(days=1)   # first non-final date
    cr_cut = now.tz_convert("UTC").tz_localize(None).normalize()                                     # today's UTC bar is open
    cut = np.array([cr_cut if is_crypto(c) else eq_cut for c in df.columns], dtype="datetime64[ns]")
    idx = np.asarray(df.index.values, dtype="datetime64[ns]")
    blank = idx[:, None] >= cut[None, :]
    out = df.mask(blank)
    return out.loc[~blank.all(axis=1)]  # type: ignore[index]  # pandas-stubs: .loc boolean-array mask


def stamp_fetch(*names: str, when: pd.Timestamp) -> None:
    """Record, per file, the UTC time its download started (taken before the request, so it can only be early)."""
    p = C.data_dir() / FETCH_LOG
    log = json.loads(p.read_text()) if p.exists() else {}
    log.update({n: when.isoformat() for n in names})
    p.write_text(json.dumps(log, indent=1, sort_keys=True))


def fetched_at(name: str) -> pd.Timestamp | None:
    p = C.data_dir() / FETCH_LOG
    if not p.exists():
        return None
    v = json.loads(p.read_text()).get(name)
    return pd.Timestamp(v) if v else None


def fetch_all(force: bool = False) -> None:
    """Download everything to data/ (gitignored). Skips files already cached unless force."""
    import yfinance as yf
    C.data_dir().mkdir(exist_ok=True)
    p_adj, p_cl, p_div = C.data_dir() / "adj_close.csv", C.data_dir() / "close.csv", C.data_dir() / "dividends.csv"
    if force or not p_adj.exists():
        started = pd.Timestamp.now(tz="UTC")
        d = yf.download(C.TICKERS, start=C.START_DATE, auto_adjust=False, actions=True,
                        progress=False, threads=True)
        d.index = pd.to_datetime(d.index).tz_localize(None)
        d = drop_incomplete_bars(d, started)
        stamp_fetch("adj_close.csv", "close.csv", "dividends.csv", when=started)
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
        inc.to_csv(C.data_dir() / "inception.csv", index=False)
    ids = list(C.FRED_DAILY) + [C.FRED_BAA] + list(C.FRED_FX_RATES.values())
    for sid in ids:
        if force or not (C.data_dir() / f"fred_{sid}.csv").exists():
            refresh_fred(sid)


def _read_fred(sid: str) -> pd.Series:
    s = pd.read_csv(C.data_dir() / f"fred_{sid}.csv", index_col=0, parse_dates=True).iloc[:, 0]
    return s.sort_index()


def load_prices() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    def rd(n):
        return pd.read_csv(C.data_dir() / n, index_col=0, parse_dates=True).sort_index()

    return rd("adj_close.csv"), rd("close.csv"), rd("dividends.csv")


def load_macro(index: pd.Index) -> dict[str, pd.DataFrame | pd.Series]:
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
        fx[ccy] = fx[ccy].where((index - pd.DatetimeIndex(last_obs)).days <= 365)  # type: ignore[call-overload]  # pandas-stubs: Series.where cond typed bool
    return {"curve": curve, "rf": rf, "baa": baa, "fx": pd.DataFrame(fx)}
