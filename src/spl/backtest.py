"""Portfolio construction (top/bottom tercile, risk-parity legs, vol target) and backtest with costs."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf

from . import config as C


def construct_weights(score: pd.Series, vol: pd.Series, rets_hist: pd.DataFrame) -> pd.Series:
    """Long top tercile, short bottom tercile (by score), inverse-vol within legs,
    scaled to TARGET_VOL using a Ledoit-Wolf covariance of trailing daily returns (data <= t)."""
    s = score.dropna()
    n = len(s)
    if n < C.MIN_ASSETS:
        return pd.Series(dtype=float)
    k = max(1, n // 3)
    order = s.sort_values()
    short, long_ = order.index[:k], order.index[-k:]
    iv = 1.0 / vol.reindex(s.index).clip(lower=C.VOL_FLOOR)
    w = pd.Series(0.0, index=s.index)
    w[long_] = iv[long_] / iv[long_].sum()
    w[short] = -iv[short] / iv[short].sum()
    held = list(long_) + list(short)
    R = rets_hist[held].tail(C.COV_WINDOW).dropna()
    if len(R) >= 120:
        cov = LedoitWolf().fit(R.values).covariance_ * 252
        pv = float(np.sqrt(w[held].values @ cov @ w[held].values))
    else:
        pv = float(np.sqrt(((w[held] * vol.reindex(held)) ** 2).sum()))
    scale = min(C.TARGET_VOL / pv, C.MAX_GROSS / w.abs().sum()) if pv > 0 else 0.0
    return (w * scale)[w != 0]


def run_backtest(scores: pd.Series, adj: pd.DataFrame, panel: pd.DataFrame,
                 cost_bps: dict[str, float] | None = None) -> dict:
    """scores: Series indexed (date, ticker). Returns monthly gross/cost/borrow/net, turnover, weights."""
    cost_bps = cost_bps or C.COST_BPS
    sub = {a.ticker: a.sub for a in C.UNIVERSE}
    rets = adj.pct_change(fill_method=None)
    dates = scores.index.get_level_values(0).unique().sort_values()
    W = {}
    for d in dates:
        s = scores.loc[d]
        vol = panel.loc[d, "vol_63_raw"]
        W[d] = construct_weights(s, vol, rets.loc[:d])
    idx = adj.index
    rows, w_prev, last_exec = [], pd.Series(dtype=float), None
    for i, d in enumerate(dates):
        p = idx.get_indexer([d])[0]
        if p + 1 >= len(idx):
            break
        e0 = idx[p + 1]
        if i + 1 < len(dates):
            p2 = idx.get_indexer([dates[i + 1]])[0]
            if p2 + 1 >= len(idx):
                break
            e1 = idx[p2 + 1]
        else:
            break
        w = W[d]
        pr = (adj.loc[e1, w.index] / adj.loc[e0, w.index] - 1.0)
        gross = float((w * pr).sum())
        # turnover vs drifted previous weights
        allk = w.index.union(w_prev.index)
        wn, wo = w.reindex(allk).fillna(0.0), w_prev.reindex(allk).fillna(0.0)
        tvr = (wn - wo).abs()
        cost = float(sum(tvr[k] * cost_bps[sub[k]] / 1e4 for k in allk))
        short_notional = float(-w[w < 0].sum())
        borrow = short_notional * C.BORROW_BPS_PER_YEAR / 1e4 * (e1 - e0).days / 365.0
        rows.append({"date": d, "exec": e0, "gross": gross, "cost": cost, "borrow": borrow,
                     "turnover": float(tvr.sum()), "gross_lev": float(w.abs().sum()),
                     "n_pos": int((w != 0).sum())})
        # drift weights to next rebalance
        pw = w * (1 + pr)
        w_prev = pw / (1 + gross) if (1 + gross) != 0 else pw
    df = pd.DataFrame(rows).set_index("date")
    df["net"] = df["gross"] - df["cost"] - df["borrow"]
    wdf = pd.concat({d: w for d, w in W.items()}, names=["date", "ticker"]).rename("w")
    return {"monthly": df, "weights": wdf}
