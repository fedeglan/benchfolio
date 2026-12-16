"""Registry-wide causality: perturbing data after a cut date must not change any weight decided on or before it."""

import numpy as np
import pandas as pd
import pytest

from benchfolio._engine.fund import combiners as CB
from benchfolio._engine.fund import portfolio as PF
from conftest import shock_future

CUT = 78          # months of history before the cut (E2E/GBM need > 36 own months and refit every 12)
N_MONTHS = 108
DATA_INDEPENDENT = {"EW"}     # 1/N ignores the data by construction, so its weights cannot move


def _panel(seed: int = 3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2005-01-31", periods=N_MONTHS, freq="ME")
    R = pd.DataFrame(rng.standard_normal((N_MONTHS, 14)) * rng.uniform(0.01, 0.05, 14) + 0.004, index=idx, columns=[f"s{i}" for i in range(14)])
    ctx = pd.DataFrame(rng.standard_normal((N_MONTHS, 6)), index=idx, columns=["logvix", "vix_slope", "curve", "spy_r12", "spy_vol3", "spy_r1"])
    return R, ctx


@pytest.mark.parametrize("name", CB.ALL_COMBINERS)
def test_combiner_weights_ignore_future_data(name):
    R, ctx = _panel()
    dates = R.index
    cut = dates[CUT]
    base = CB.walk_forward(name, R, ctx, dates)
    R2, ctx2 = R.copy(), ctx.copy()
    R2.loc[R2.index > cut] = R2.loc[R2.index > cut] * -7.0 + 0.3      # violent regime change after the cut
    ctx2.loc[ctx2.index > cut] += 50.0
    shocked = CB.walk_forward(name, R2, ctx2, dates)                    # the FULL shocked series, not a truncated one
    assert (shocked.index > cut).sum() > 0 and (base.index <= cut).sum() >= 30
    a, b = base.loc[:cut], shocked.loc[:cut]
    pd.testing.assert_frame_equal(a, b, atol=1e-9, check_freq=False)
    if name not in DATA_INDEPENDENT:
        assert not np.allclose(base.loc[base.index > cut].to_numpy(), shocked.loc[shocked.index > cut].to_numpy()), \
            f"{name}: the shock did not reach later weights, the test would be vacuous"


def test_fund_decisions_ignore_future_data(mk_rich):
    """Whole-fund decisions (sleeves, volatility overlay, allocator) from a market whose every later input is noised."""
    names = ["tsmom_12m", "faber_gtaa", "min_variance", "fx_carry_value", "tom_seasonality"]
    cut = mk_rich.adj.index[2200]
    fr_full = PF.build_fund(mk_rich, names, "x:ERC")
    fr_shock = PF.build_fund(shock_future(mk_rich, cut, seed=9), names, "x:ERC")
    a, b = fr_full.decisions.loc[:cut].fillna(0), fr_shock.decisions.loc[:cut].fillna(0)
    assert len(a) > 5 and (a.abs().to_numpy() > 0).any()
    pd.testing.assert_frame_equal(a, b, atol=1e-9, check_freq=False)


def test_walk_forward_cache_is_exact_and_invalidates_on_new_data(tmp_path, monkeypatch):
    """The daily-job cache returns exactly what a fresh walk-forward returns, is hit on unchanged inputs, and misses when any input changes."""
    R, ctx = _panel()
    dates = R.index[:60]
    fresh = CB.walk_forward("ERC", R, ctx, dates)
    monkeypatch.setattr(CB, "CACHE_DIR", tmp_path)
    first = CB.walk_forward("ERC", R, ctx, dates)
    assert len(list(tmp_path.glob("wf_ERC_*.pkl"))) == 1
    calls = []
    real = CB._walk_forward
    monkeypatch.setattr(CB, "_walk_forward", lambda *a, **k: calls.append(1) or real(*a, **k))
    again = CB.walk_forward("ERC", R, ctx, dates)
    assert not calls                                                  # served from the cache
    pd.testing.assert_frame_equal(fresh, first)
    pd.testing.assert_frame_equal(fresh, again)
    R2 = R.copy()
    R2.iloc[10, 0] += 0.01                                            # a revised past observation
    CB.walk_forward("ERC", R2, ctx, dates)
    assert calls                                                      # a changed input is never served from the cache
    R3 = R.copy()
    R3.iloc[70, 0] += 0.5                                             # a change after the last decision date does not matter
    calls.clear()
    CB.walk_forward("ERC", R3, ctx, dates)
    assert not calls


def test_cache_key_covers_every_imported_module_and_the_library_versions(monkeypatch):
    """A change in a module the combiners import, or in numpy/pandas/scipy/scikit-learn/torch, must miss the cache."""
    from benchfolio._engine import config as cfg
    from benchfolio._engine import features
    from benchfolio._engine.fund import allocators, allocators3
    assert {m.__name__.rsplit(".", 1)[-1] for m in CB._CODE_DEPENDENCIES} >= {"combiners", "allocators3", "allocators", "features", "config"}
    assert {allocators, allocators3, features, cfg, CB} <= set(CB._CODE_DEPENDENCIES)
    idx = pd.to_datetime(["2020-01-31", "2020-02-29"])
    R, ctx = pd.DataFrame({"a": [0.01, 0.02]}, index=idx), pd.DataFrame({"b": [1.0, 2.0]}, index=idx)
    base = CB._cache_key("EW", R, ctx, idx)
    assert CB._cache_key("EW", R, ctx, idx) == base
    monkeypatch.setattr(CB, "_library_versions", lambda: "numpy=0.0")
    assert CB._cache_key("EW", R, ctx, idx) != base
    monkeypatch.undo()
    assert "scikit-learn=" in CB._library_versions() and "torch=" in CB._library_versions() and "numpy=" in CB._library_versions()
