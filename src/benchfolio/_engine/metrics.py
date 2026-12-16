"""Performance statistics, bootstrap inference and the deflated Sharpe ratio."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

EULER = 0.5772156649015329


def sharpe(r, periods: int = 12) -> float:
    r = np.asarray(r, dtype=float)
    sd = r.std(ddof=1)
    return float(r.mean() / sd * np.sqrt(periods)) if sd > 0 else np.nan


def ann_return(r, periods: int = 12) -> float:
    r = np.asarray(r, dtype=float)
    return float(np.prod(1 + r) ** (periods / len(r)) - 1)


def ann_vol(r, periods: int = 12) -> float:
    return float(np.asarray(r, dtype=float).std(ddof=1) * np.sqrt(periods))


def max_drawdown(r) -> float:
    eq = np.cumprod(1 + np.asarray(r, dtype=float))
    peak = np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:]
    return float((eq / peak - 1).min())


def stationary_bootstrap_idx(n: int, n_boot: int, mean_block: float, rng) -> np.ndarray:
    """Politis-Romano stationary bootstrap indices, shape (n_boot, n)."""
    p = 1.0 / mean_block
    idx = np.empty((n_boot, n), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, n_boot)
    jump = rng.random((n_boot, n)) < p
    new = rng.integers(0, n, (n_boot, n))
    for t in range(1, n):
        idx[:, t] = np.where(jump[:, t], new[:, t], (idx[:, t - 1] + 1) % n)
    return idx


def bootstrap_sharpe_ci(r, n_boot=5000, mean_block=4.0, seed=42, alpha=0.05):
    r = np.asarray(r, dtype=float)
    rng = np.random.default_rng(seed)
    idx = stationary_bootstrap_idx(len(r), n_boot, mean_block, rng)
    s = r[idx]
    srs = s.mean(1) / s.std(1, ddof=1) * np.sqrt(12)
    return float(np.quantile(srs, alpha / 2)), float(np.quantile(srs, 1 - alpha / 2))


def paired_bootstrap_sharpe_diff(a, b, n_boot=5000, mean_block=4.0, seed=42):
    """Paired stationary bootstrap of SR(a) - SR(b): same resampled dates for both series.

    Returns (observed diff, 95% CI, two-sided p-value for H0: diff = 0 via centred bootstrap).
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    rng = np.random.default_rng(seed)
    idx = stationary_bootstrap_idx(len(a), n_boot, mean_block, rng)
    sa, sb = a[idx], b[idx]
    d = (sa.mean(1) / sa.std(1, ddof=1) - sb.mean(1) / sb.std(1, ddof=1)) * np.sqrt(12)
    obs = sharpe(a) - sharpe(b)
    ci = (float(np.quantile(d, 0.025)), float(np.quantile(d, 0.975)))
    centred = d - d.mean()
    p = float((np.abs(centred) >= abs(obs)).mean())
    return float(obs), ci, p


def prob_sharpe(r, sr_benchmark: float = 0.0) -> float:
    """Probabilistic Sharpe ratio (Bailey & Lopez de Prado 2012); per-period SR inputs."""
    r = np.asarray(r, float)
    T = len(r)
    sr = r.mean() / r.std(ddof=1)
    g3, g4 = stats.skew(r), stats.kurtosis(r, fisher=False)
    denom = np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    return float(stats.norm.cdf((sr - sr_benchmark) * np.sqrt(T - 1) / denom))


def expected_max_sr(var_sr: float, n_trials: int) -> float:
    """Expected maximum per-period SR over n independent trials with SR variance var_sr."""
    if n_trials <= 1:
        return 0.0
    return float(np.sqrt(var_sr) * ((1 - EULER) * stats.norm.ppf(1 - 1.0 / n_trials)
                                    + EULER * stats.norm.ppf(1 - 1.0 / (n_trials * np.e))))


def deflated_sharpe(r, trial_srs_per_period, n_trials: int | None = None) -> dict:
    """Deflated Sharpe ratio (Bailey & Lopez de Prado 2014).

    trial_srs_per_period: per-period (monthly) Sharpe ratios of all configurations tried;
    their variance sets the selection-bias benchmark. n_trials defaults to their count.
    """
    trial = np.asarray(trial_srs_per_period, float)
    n = int(n_trials if n_trials is not None else len(trial))
    sr0 = expected_max_sr(float(np.var(trial, ddof=1)), n)
    return {"n_trials": n, "sr0_monthly": sr0, "sr0_annual": sr0 * np.sqrt(12),
            "dsr": prob_sharpe(r, sr0)}


def rank_ic(pred: pd.Series, target: pd.Series) -> float:
    if pred.notna().sum() < 6:
        return np.nan
    return float(pred.rank().corr(target.rank()))
