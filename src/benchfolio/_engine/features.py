"""Feature construction. Every feature at date t uses only data dated <= t.

Literature:
- Time-series / cross-sectional momentum: Moskowitz, Ooi, Pedersen (2012), "Time series momentum";
  Jegadeesh-Titman (1993) for the 12-1 convention.
- Short-term reversal: Jegadeesh (1990), Lehmann (1990).
- Carry: Koijen, Moskowitz, Pedersen, Vrugt (2018), "Carry".
  FX carry = foreign minus US 3m rate; bond carry = yield - cash + one-year roll-down
  (duration x curve slope); equity carry = trailing 12m dividend yield - cash.
  Commodity carry needs futures curves, not free: reported as unavailable (NaN).
- Volatility and its trend: realised vol (63d) and log(vol_21d / vol_126d).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C

ANN = 252


def eligibility(adj: pd.DataFrame) -> pd.DataFrame:
    """True once an asset has >= MIN_HISTORY_DAYS of its own price history (no backfill)."""
    return adj.notna().cumsum() >= C.MIN_HISTORY_DAYS


def carry_raw(adj, close, divs, macro) -> pd.DataFrame:
    """Annualised carry proxy per asset per day (decimal). NaN where unavailable."""
    idx = adj.index
    out = pd.DataFrame(np.nan, index=idx, columns=adj.columns)
    rf, curve, baa, fx = macro["rf"], macro["curve"], macro["baa"], macro["fx"]
    mats = np.array(sorted(curve.columns), dtype=float)
    cv = curve[mats.tolist()].to_numpy()

    def interp(m: float) -> np.ndarray:
        # linear interpolation across curve points, row by row
        j = int(np.searchsorted(mats, m))
        if mats[min(j, len(mats) - 1)] == m:
            return cv[:, j]
        lo, hi = max(j - 1, 0), min(j, len(mats) - 1)
        w = (m - mats[lo]) / (mats[hi] - mats[lo])
        return cv[:, lo] * (1 - w) + cv[:, hi] * w

    div_ttm = divs.rolling(ANN, min_periods=1).sum()
    for a in C.UNIVERSE:
        t = a.ticker
        if t not in adj.columns:
            continue
        if a.carry == "div":
            out[t] = div_ttm[t] / close[t] - rf
        elif a.carry == "bond":
            y = interp(a.p1)
            ylo = interp(max(a.p1 - 1.0, 0.25))
            c = y - rf.to_numpy() + a.p2 * (y - ylo)
            if a.spread:
                c = c + baa.to_numpy()
            out[t] = c
        elif a.carry == "fx":
            if a.ccy == "USD":
                bsk = sum(w * fx[k] for k, w in C.USD_BASKET.items()) / sum(C.USD_BASKET.values())
                out[t] = rf - bsk
            else:
                out[t] = fx[a.ccy] - rf
    return out


def price_returns(adj: pd.DataFrame) -> pd.DataFrame:
    """Simple returns from the last available price: a bar missing in the middle of a series does not erase the move,
    the next available bar carries the return across the gap (NaN on the missing day itself and before inception)."""
    return adj.ffill().pct_change(fill_method=None).where(adj.notna())


def daily_features(adj, close, divs, macro) -> dict[str, pd.DataFrame]:
    """Raw (un-normalised) daily feature panels, date x asset, strictly causal."""
    r = price_returns(adj)
    elig = eligibility(adj)
    f: dict[str, pd.DataFrame] = {}
    f["rev_1w"] = adj / adj.shift(5) - 1
    f["rev_1m"] = adj / adj.shift(21) - 1
    f["mom_3"] = adj / adj.shift(63) - 1
    f["mom_6"] = adj / adj.shift(126) - 1
    f["mom_12_1"] = adj.shift(21) / adj.shift(252) - 1
    vol126 = r.rolling(126, min_periods=100).std() * np.sqrt(ANN)
    f["vol_63"] = r.rolling(63, min_periods=50).std() * np.sqrt(ANN)
    f["vol_trend"] = np.log(r.rolling(21, min_periods=18).std() / r.rolling(126, min_periods=100).std())  # type: ignore[assignment]  # pandas-stubs: np.log(Series) typed ndarray; f[...] setitem typed DataFrame
    # MOP-style vol-normalised return ("t-stat like"), horizon in years h: ret / (vol * sqrt(h))
    f["tsm_3"] = f["mom_3"] / (vol126 * np.sqrt(63 / ANN))
    f["tsm_6"] = f["mom_6"] / (vol126 * np.sqrt(126 / ANN))
    f["tsm_12_1"] = f["mom_12_1"] / (vol126 * np.sqrt(231 / ANN))
    f["carry"] = carry_raw(adj, close, divs, macro)
    f["mom_12_1_cls"] = f["mom_12_1"]  # standardised within class later
    for k in f:
        f[k] = f[k].where(elig).replace([np.inf, -np.inf], np.nan)
    return f


def _z(x: pd.Series, clip: float = 3.0) -> pd.Series:
    s = x.std()
    if x.notna().sum() < 3 or not np.isfinite(s) or s == 0:
        return x * np.nan
    return ((x - x.mean()) / s).clip(-clip, clip)


def cross_section(f: dict[str, pd.DataFrame], dates) -> pd.DataFrame:
    """Cross-sectionally z-score each feature at each date (carry and mom_12_1_cls within class).

    Returns a long frame indexed (date, ticker). Also carries `vol_63_raw` (un-normalised, used
    only for risk weighting, never as a model feature) and `group`.
    """
    groups = pd.Series({a.ticker: a.group for a in C.UNIVERSE})
    rows = []
    for d in dates:
        cols = {}
        for k in C.FEATURES:
            x = f[k].loc[d]
            if k in ("carry", "mom_12_1_cls"):
                cols[k] = x.groupby(groups.reindex(x.index)).transform(_z)
            else:
                cols[k] = _z(x)
        df = pd.DataFrame(cols)
        df["vol_63_raw"] = f["vol_63"].loc[d]
        df["group"] = groups.reindex(df.index)
        df["date"] = d
        rows.append(df.dropna(subset=["vol_63_raw"]).reset_index(names="ticker"))
    out = pd.concat(rows, ignore_index=True).set_index(["date", "ticker"]).sort_index()
    return out


def month_end_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby([index.year, index.month]).max().values)
