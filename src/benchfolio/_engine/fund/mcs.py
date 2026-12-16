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
    """Model Confidence Set with the range statistic T_R and the t_i. elimination rule.

    loss: (T, m) period losses, e.g. minus the returns of strategies that have been scaled to a common volatility.
    Models are eliminated one at a time until a single model is left. The MCS p-value of the model eliminated at step
    k is the running maximum of the equal-predictive-ability p-values up to step k, and the last model gets 1.
    Returns (p_values (m,), mask of models with p-value >= alpha).
    """
    T, m = loss.shape
    rng = np.random.default_rng(seed)
    idx = stationary_indices(T, B, mean_block, rng)
    bm = loss[idx].mean(axis=1)                       # (B, m) bootstrap means of the loss
    mu = loss.mean(axis=0)
    active = list(range(m))
    pvals = np.ones(m)
    p_run = 0.0
    while len(active) > 1:
        a = np.array(active)
        k = len(a)
        d = mu[a][:, None] - mu[a][None, :]                                   # dbar_ij
        db = bm[:, a][:, :, None] - bm[:, a][:, None, :]                      # bootstrap dbar_ij, shape (B, k, k)
        sd = db.std(axis=0, ddof=1)
        np.fill_diagonal(sd, 1.0)
        t_obs = np.abs(d / sd).max()                                          # T_R on the data
        t_boot = (np.abs(db - d[None]) / sd[None]).reshape(B, -1).max(axis=1)  # T_R under the centred bootstrap
        p_run = max(p_run, float((t_boot >= t_obs).mean()))
        dbar_i = d.sum(axis=1) / k                                            # mean loss of model i relative to the set
        sd_i = (bm[:, a] - bm[:, a].mean(axis=1, keepdims=True)).std(axis=0, ddof=1)
        worst = a[int(np.argmax(dbar_i / (sd_i + 1e-18)))]                    # largest t_i.: eliminated
        pvals[worst] = p_run
        active.remove(worst)
    return pvals, pvals >= alpha
