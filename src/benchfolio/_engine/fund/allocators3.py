"""Round-3 optimizer (protocols/round3/README.md): expanding-window, walk-forward, long-only, capped.

Covariance: own-history vols, pairwise-complete correlations (>= 24 overlapping months), PSD projection,
30% shrinkage toward the constant-correlation target. Only sleeve returns dated <= the decision month-end are used.
Literature: Maillard-Roncalli-Teiletche 2010 (ERC); Lopez de Prado 2016 (HRP); Choueifaty-Coignard 2008 (MDP);
Ledoit-Wolf 2004 / Elton-Gruber constant-correlation shrinkage; Jorion 1986 (shrink means); Meucci 2009 (effective bets).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import leaves_list, linkage
from scipy.optimize import minimize

from .allocators import _cap

CAP, MIN_OWN, MIN_PAIR, SHRINK_COV, SHRINK_MU, RISK_AVERSION = 0.15, 36, 24, 0.30, 0.90, 4.0


def estimate_cov(R: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    sig = R.std(ddof=1).to_numpy()
    C: np.ndarray = R.corr(min_periods=MIN_PAIR).to_numpy()
    n = C.shape[0]
    off = ~np.eye(n, dtype=bool)
    avg = float(np.nanmean(C[off])) if n > 1 else 0.0
    C = np.where(np.isnan(C), avg, C)
    np.fill_diagonal(C, 1.0)
    w, V = np.linalg.eigh((C + C.T) / 2)
    C = (V * np.clip(w, 1e-4, None)) @ V.T
    d = np.sqrt(np.diag(C))
    C = C / np.outer(d, d)
    T = np.full((n, n), avg)
    np.fill_diagonal(T, 1.0)
    C = (1 - SHRINK_COV) * C + SHRINK_COV * T
    return sig, C, C * np.outer(sig, sig)


def cap_for(n: int) -> float:
    return max(CAP, 1.0 / n)


def equal_weight(sig, C, S, mu):
    return _cap(np.full(len(sig), 1.0 / len(sig)), cap_for(len(sig)))


def inverse_vol(sig, C, S, mu):
    w = 1.0 / np.clip(sig, 1e-6, None)
    return _cap(w / w.sum(), cap_for(len(sig)))


def erc(sig, C, S, mu):
    n = len(sig)
    def f(x):
        return 0.5 * x @ S @ x - np.log(x).sum() / n

    x = minimize(f, np.full(n, 1.0 / np.sqrt(np.trace(S))), bounds=[(1e-8, None)] * n, method="L-BFGS-B").x
    return _cap(x / x.sum(), cap_for(n))


def hrp(sig, C, S, mu):
    n = len(sig)
    if n == 1:
        return np.array([1.0])
    order = [0, 1] if n == 2 else list(leaves_list(linkage(np.sqrt(np.clip((1 - C) / 2, 0, None))[np.triu_indices(n, 1)], method="single")))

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
        al = 1 - va / (va + vb)
        w[a] *= al
        w[b] *= 1 - al
        stack += [a, b]
    out = w.sort_index().to_numpy()
    return _cap(out / out.sum(), cap_for(n))


def mv(sig, C, S, mu):
    n = len(sig)
    def obj(x):
        return -(x @ mu) + 0.5 * RISK_AVERSION * x @ S @ x

    cap = cap_for(n)
    x = minimize(obj, np.full(n, 1.0 / n), bounds=[(0, cap)] * n, constraints=[{"type": "eq", "fun": lambda x: x.sum() - 1}],
                 method="SLSQP").x
    return _cap(np.clip(x, 0, None) / np.clip(x, 0, None).sum(), cap)


def mdp(sig, C, S, mu):
    n = len(sig)
    def obj(x):
        return -(x @ sig) / np.sqrt(max(x @ S @ x, 1e-14))

    cap = cap_for(n)
    x = minimize(obj, np.full(n, 1.0 / n), bounds=[(0, cap)] * n, constraints=[{"type": "eq", "fun": lambda x: x.sum() - 1}],
                 method="SLSQP").x
    return _cap(np.clip(x, 0, None) / np.clip(x, 0, None).sum(), cap)


ALLOCATORS3 = {"EW": equal_weight, "IV": inverse_vol, "ERC": erc, "HRP": hrp, "MV": mv, "MDP": mdp}


def weights_at(R: pd.DataFrame, name: str) -> pd.Series:
    """Allocation from the returns in R (rows <= decision date). Sleeves with < MIN_OWN months get weight 0."""
    cols = [c for c in R.columns if R[c].notna().sum() >= MIN_OWN]
    w = pd.Series(0.0, index=R.columns)
    if not cols:
        return w
    Rc = R[cols]
    if len(cols) == 1:
        w[cols] = 1.0
        return w
    sig, C, S = estimate_cov(Rc)
    sr = (Rc.mean() / Rc.std(ddof=1)).to_numpy()
    mu = SHRINK_MU * np.nanmean(sr) * sig + (1 - SHRINK_MU) * Rc.mean().to_numpy()
    w[cols] = ALLOCATORS3[name](sig, C, S, mu)
    return w


def walk_forward_weights3(monthly_returns: pd.DataFrame, name: str, dates) -> pd.DataFrame:
    rows = {}
    for d in dates:
        R = monthly_returns.loc[:d].dropna(how="all")
        w = weights_at(R, name)
        if w.sum() > 0:
            rows[d] = w
    return pd.DataFrame(rows).T


def _entropy_bets(b: np.ndarray) -> float:
    p = np.clip(np.asarray(b, float) ** 2, 0, None)
    p = p / p.sum()
    p = p[p > 1e-12]
    return float(np.exp(-(p * np.log(p)).sum()))


def enb_and_dr(w: pd.Series, R: pd.DataFrame) -> dict:
    """Diversification statistics of a weight vector on the shrunk, positive-definite covariance of ``R``.

    * ``enb``: effective number of bets by minimum torsion (Meucci, Santangelo and Deguest 2015). Standardised assets z
      (correlation rho) are mapped to uncorrelated factors f = t z with t rho t' = I and t as close to the identity as
      possible (min ||t - I||_F); the closed form is the symmetric orthogonalisation t = rho^(-1/2). The portfolio's
      exposure to the factors is b = rho^(1/2) D w (D = volatilities) and ENB = exp(entropy of the shares b_i^2 / sum b^2),
      between 1 and N. Unlike the principal-component version it does not collapse when all assets share a common factor.
    * ``enb_pca``: Meucci's (2009) entropy of principal-component risk shares, kept as a diagnostic only. For an equal-weight
      book of positively correlated assets it is dominated by the first component and reads close to 1 whatever N is.
    * ``div_ratio``: Choueifaty-Coignard diversification ratio, weighted average volatility over portfolio volatility.
    * ``avg_pair_corr``: mean pairwise correlation of the (shrunk) matrix.
    """
    cols = list(w.index[w > 0])
    sig, C, S = estimate_cov(R[cols])
    x = w[cols].to_numpy()
    n = len(cols)
    ev, V = np.linalg.eigh(S)
    enb_pca = _entropy_bets((V.T @ x) * np.sqrt(np.clip(ev, 0, None)))
    cv, cV = np.linalg.eigh((C + C.T) / 2.0)
    root = (cV * np.sqrt(np.clip(cv, 0, None))) @ cV.T                       # rho^(1/2)
    enb = _entropy_bets(root @ (x * sig))
    return {"n_sleeves": n, "enb": enb, "enb_pca": enb_pca, "div_ratio": float(x @ sig / np.sqrt(x @ S @ x)),
            "avg_pair_corr": float(C[~np.eye(n, dtype=bool)].mean()) if n > 1 else 0.0}
