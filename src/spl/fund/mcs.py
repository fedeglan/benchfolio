"""Model Confidence Set (Hansen, Lunde, Nason 2011), T_R statistic, stationary bootstrap (Politis-Romano)."""
from __future__ import annotations

import numpy as np


def stationary_indices(T: int, B: int, mean_block: float, rng) -> np.ndarray:
    p = 1.0 / mean_block
    idx = np.empty((B, T), dtype=int)
    idx[:, 0] = rng.integers(0, T, B)
    jump = rng.random((B, T)) < p
    new = rng.integers(0, T, (B, T))
    for t in range(1, T):
        idx[:, t] = np.where(jump[:, t], new[:, t], (idx[:, t - 1] + 1) % T)
    return idx


def mcs(loss: np.ndarray, alpha: float = 0.10, B: int = 5000, mean_block: float = 6.0, seed: int = 42):
    """loss: (T, m). Returns (p_values (m,), surviving boolean mask at level alpha)."""
    T, m = loss.shape
    rng = np.random.default_rng(seed)
    idx = stationary_indices(T, B, mean_block, rng)
    bm = loss[idx].mean(axis=1)                       # (B, m) bootstrap means
    mu = loss.mean(axis=0)
    active = list(range(m))
    pvals = np.zeros(m)
    p_run = 0.0
    while len(active) > 1:
        a = np.array(active)
        d = mu[a][:, None] - mu[a][None, :]                                   # dbar_ij
        db = bm[:, a][:, :, None] - bm[:, a][:, None, :]                      # (B,k,k)
        sd = db.std(axis=0, ddof=1)
        np.fill_diagonal(sd, 1.0)
        t = d / sd
        TR = np.abs(t).max()
        Tb = (np.abs(db - d[None]) / sd[None]).reshape(B, -1).max(axis=1)
        p = float((Tb >= TR).mean())
        p_run = max(p_run, p)
        if p_run >= alpha:
            break
        ti = (d.sum(axis=1) / (len(a) - 1)) / np.sqrt(np.array([(bm[:, a][:, i] - bm[:, a].mean(axis=1)).var() for i in range(len(a))]) + 1e-18)
        worst = a[int(np.argmax(ti))]
        pvals[worst] = p_run
        active.remove(worst)
    for i in active:
        pvals[i] = max(p_run, 1.0 if len(active) == 1 else p_run)
    if len(active) == 1:
        pvals[active[0]] = 1.0
    surv = np.zeros(m, bool)
    surv[active] = True
    return pvals, surv
