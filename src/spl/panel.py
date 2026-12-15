"""Assemble the (date, ticker) panel: features at signal date t, labels from t+1 close to next t+1 close.

Timing convention: the signal is computed with data up to the close of the last trading day t of
the month; execution is at the NEXT trading day's close (e_t). The label for sample t is the
return from e_t to e_{t+1}. No information after t is used by the features.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import data as D
from . import features as F


def load_inputs():
    adj, close, divs = D.load_prices()
    macro = D.load_macro(adj.index)
    return adj, close, divs, macro


def build_panel(adj, close, divs, macro, dates: pd.DatetimeIndex | None = None,
                with_labels: bool = True) -> pd.DataFrame:
    f = F.daily_features(adj, close, divs, macro)
    if dates is None:
        dates = F.month_end_dates(adj.index)
    dates = pd.DatetimeIndex(dates)
    X = F.cross_section(f, dates)
    # require enough eligible assets to form terciles
    cnt = X.groupby(level=0).size()
    X = X[X.index.get_level_values(0).isin(cnt[cnt >= C.MIN_ASSETS].index)]
    if with_labels:
        X = attach_labels(X, adj, macro["rf"])
    return X


def attach_labels(X: pd.DataFrame, adj: pd.DataFrame, rf: pd.Series) -> pd.DataFrame:
    idx = adj.index
    dates = X.index.get_level_values(0).unique().sort_values()
    pos = idx.get_indexer(dates)
    exec_d = pd.Series([idx[p + 1] if p + 1 < len(idx) else pd.NaT for p in pos], index=dates)
    nxt = exec_d.shift(-1)   # exec date of the following signal date
    X = X.copy()
    ls = exec_d.reindex(X.index.get_level_values(0)).values
    le = nxt.reindex(X.index.get_level_values(0)).values
    X["label_start"], X["label_end"] = ls, le
    tick = X.index.get_level_values(1)
    p0 = adj.stack().reindex(pd.MultiIndex.from_arrays([ls, tick]))
    p1 = adj.stack().reindex(pd.MultiIndex.from_arrays([le, tick]))
    ret = pd.Series(p1.values / p0.values - 1.0, index=X.index)
    days = (pd.to_datetime(le) - pd.to_datetime(ls)).days
    rfv = rf.reindex(pd.to_datetime(ls)).values * np.asarray(days, float) / 365.0
    X["fwd_ret"] = ret.values
    X["fwd_xret"] = ret.values - rfv
    adjr = X["fwd_xret"] / (X["vol_63_raw"] * np.sqrt(np.asarray(days, float) / 365.0))
    X["fwd_riskadj"] = adjr
    X["target"] = adjr.groupby(level=0).rank(pct=True) - 0.5   # cross-sectional rank target
    return X
