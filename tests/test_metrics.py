import numpy as np
import pandas as pd

from spl import backtest as B
from spl import config as C
from spl import metrics as M


def test_sharpe_and_returns():
    r = np.array([0.01, -0.005, 0.02, 0.0, 0.015, -0.01])
    assert np.isclose(M.sharpe(r), r.mean() / r.std(ddof=1) * np.sqrt(12))
    assert np.isclose(M.ann_return(np.full(12, 0.01)), 1.01 ** 12 - 1)
    assert np.isclose(M.ann_vol(np.array([0.01, -0.01, 0.01, -0.01])), 0.01 * np.sqrt(4 / 3) * np.sqrt(12))


def test_max_drawdown():
    r = np.array([0.1, -0.2, 0.05, -0.1])
    eq = np.cumprod(1 + r)
    assert np.isclose(M.max_drawdown(r), (eq[3] / eq[0]) - 1) or np.isclose(M.max_drawdown(r), eq[3] / 1.1 - 1)
    assert M.max_drawdown(np.array([0.01, 0.02])) == 0.0


def test_bootstrap_ci_deterministic_and_brackets():
    rng = np.random.default_rng(1)
    r = rng.normal(0.01, 0.03, 200)
    a = M.bootstrap_sharpe_ci(r, n_boot=2000, seed=7)
    b = M.bootstrap_sharpe_ci(r, n_boot=2000, seed=7)
    assert a == b and a[0] < M.sharpe(r) < a[1]


def test_paired_bootstrap_identical_series_has_zero_diff():
    rng = np.random.default_rng(2)
    r = rng.normal(0.005, 0.03, 150)
    obs, ci, p = M.paired_bootstrap_sharpe_diff(r, r, n_boot=500)
    assert obs == 0 and ci == (0.0, 0.0)


def test_paired_bootstrap_detects_real_difference():
    rng = np.random.default_rng(3)
    z = rng.standard_normal(300)
    a, b = 0.03 * z + 0.02, 0.03 * rng.standard_normal(300)
    obs, ci, p = M.paired_bootstrap_sharpe_diff(a, b, n_boot=2000)
    assert obs > 1 and p < 0.05 and ci[0] > 0


def test_expected_max_sr_matches_extreme_value_theory():
    assert M.expected_max_sr(1.0, 1) == 0.0
    assert 1.4 < M.expected_max_sr(1.0, 10) < 1.7       # E[max of 10 N(0,1)] ~ 1.54
    assert M.expected_max_sr(1.0, 100) > M.expected_max_sr(1.0, 10)


def test_deflated_sharpe_monotone_in_trials_and_equals_psr_for_one():
    rng = np.random.default_rng(4)
    r = rng.normal(0.01, 0.03, 200)
    trials = rng.normal(0.1, 0.05, 20)
    d1 = M.deflated_sharpe(r, trials, n_trials=1)
    assert np.isclose(d1["dsr"], M.prob_sharpe(r, 0.0))
    d10, d100 = M.deflated_sharpe(r, trials, 10), M.deflated_sharpe(r, trials, 100)
    assert d1["dsr"] >= d10["dsr"] >= d100["dsr"]


def test_psr_half_at_own_sharpe():
    r = np.random.default_rng(5).normal(0.01, 0.03, 100)
    assert abs(M.prob_sharpe(r, r.mean() / r.std(ddof=1)) - 0.5) < 1e-9


def test_construct_weights_neutral_long_top_and_vol_target():
    rng = np.random.default_rng(6)
    tick = [f"T{i}" for i in range(12)]
    R = pd.DataFrame(rng.standard_normal((400, 12)) * 0.01, columns=tick)
    score = pd.Series(np.arange(12.0), index=tick)
    vol = pd.Series(0.16, index=tick)
    w = B.construct_weights(score, vol, R)
    assert set(w[w > 0].index) == set(tick[-4:]) and set(w[w < 0].index) == set(tick[:4])
    assert abs(w.sum()) < 1e-9
    cov = np.cov(R[w.index].values.T) * 252
    assert abs(np.sqrt(w.values @ cov @ w.values) - C.TARGET_VOL) < 0.04   # LW shrinkage tolerance
    assert w.abs().sum() <= C.MAX_GROSS + 1e-9
