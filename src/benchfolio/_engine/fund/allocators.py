"""Allocation across sleeves. Each allocator maps a window of sleeve returns (rows = months, <= t) to weights.

Literature: Maillard-Roncalli-Teiletche 2010 (ERC); Lopez de Prado 2016 (HRP); Ledoit-Wolf 2004
(shrunk covariance); Michaud 1989 / Jorion 1986 on shrinking mean estimates.
All weights are long-only, sum to one, capped at MAX_W per sleeve.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

MAX_W = 0.5
MIN_MONTHS, WINDOW = 24, 36


def _cap(w: np.ndarray, cap: float = MAX_W) -> np.ndarray:
    n = len(w)
    if n * cap < 1:
        return np.full(n, 1.0 / n)
    w = np.asarray(w, float).copy()
    for _ in range(20):
        over = w > cap
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        free = ~over
        w[free] += excess * w[free] / w[free].sum()
    return w / w.sum()


def equal_weight(R: pd.DataFrame) -> np.ndarray:
    return _cap(np.full(R.shape[1], 1.0 / R.shape[1]))


def inverse_vol(R: pd.DataFrame) -> np.ndarray:
    iv = 1.0 / R.std(ddof=1).clip(lower=1e-6).to_numpy()
    return _cap(iv / iv.sum())


def risk_parity(R: pd.DataFrame) -> np.ndarray:
    S = LedoitWolf().fit(R.to_numpy()).covariance_
    n = S.shape[0]
    def f(x):
        return 0.5 * x @ S @ x - (np.log(x)).sum() / n

    x = minimize(f, np.full(n, 1.0 / np.sqrt(np.trace(S) / n * n)), bounds=[(1e-6, None)] * n, method="L-BFGS-B").x
    return _cap(x / x.sum())


def hrp(R: pd.DataFrame) -> np.ndarray:
    n = R.shape[1]
    if n == 1:
        return np.array([1.0])
    C = R.corr().to_numpy()
    S = LedoitWolf().fit(R.to_numpy()).covariance_
    if n == 2:
        order = [0, 1]
    else:
        dist = np.sqrt(np.clip((1 - C) / 2, 0, None))
        iu = np.triu_indices(n, 1)
        order = list(leaves_list(linkage(dist[iu], method="single")))

    def cvar(idx):
        sub = S[np.ix_(idx, idx)]
        iv = 1.0 / np.diag(sub)
        w = iv / iv.sum()
        return float(w @ sub @ w)

    w = pd.Series(1.0, index=order)
    stack = [order]
    while stack:
        items = stack.pop()
        if len(items) <= 1:
            continue
        h = len(items) // 2
        a, b = items[:h], items[h:]
        va, vb = cvar(a), cvar(b)
        alpha = 1 - va / (va + vb)
        w[a] *= alpha
        w[b] *= 1 - alpha
        stack += [a, b]
    out = w.sort_index().to_numpy()
    return _cap(out / out.sum())


def shrunk_mv(R: pd.DataFrame, shrink_mu: float = 0.75) -> np.ndarray:
    mu = R.mean().to_numpy() * 12
    mu = (1 - shrink_mu) * mu + shrink_mu * mu.mean()
    S = LedoitWolf().fit(R.to_numpy()).covariance_ * 12
    n = len(mu)
    def obj(x):  # risk aversion 4
        return -(x @ mu) + 0.5 * 4.0 * x @ S @ x

    cons = [{"type": "eq", "fun": lambda x: x.sum() - 1}]
    x = minimize(obj, np.full(n, 1.0 / n), bounds=[(0, MAX_W if n * MAX_W >= 1 else 1)] * n, constraints=cons,  # type: ignore[call-overload]  # scipy-stubs: minimize overloads (bounds/constraints list types)
                 method="SLSQP").x
    x = np.clip(x, 0, None)
    return _cap(x / x.sum())


ALLOCATORS = {"EW": equal_weight, "IV": inverse_vol, "RP": risk_parity, "HRP": hrp, "MV": shrunk_mv}


def walk_forward_weights(monthly_returns: pd.DataFrame, name: str, month_ends: pd.DatetimeIndex) -> pd.DataFrame:
    """Allocation weights known at each month-end d (uses sleeve returns with index <= d only)."""
    fn = ALLOCATORS[name]
    rows = {}
    for d in month_ends:
        R = monthly_returns.loc[:d].dropna(how="all").tail(WINDOW)
        cols = [c for c in R.columns if R[c].notna().sum() >= MIN_MONTHS]
        w = pd.Series(0.0, index=monthly_returns.columns)
        if len(cols) == 0:
            continue
        Rc = R[cols].dropna()
        if len(Rc) < MIN_MONTHS or len(cols) == 1:
            w[cols] = 1.0 / len(cols)
        else:
            w[cols] = fn(Rc)
        rows[d] = w
    return pd.DataFrame(rows).T
