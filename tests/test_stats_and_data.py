"""DSR family arithmetic, bar completeness, momentum on excess returns, empty-frame dtypes."""
import dataclasses

import numpy as np
import pandas as pd

from benchfolio._engine import data as D
from benchfolio._engine import metrics as M
from benchfolio._engine.fund import sleeves as S


def test_dsr_uses_the_variance_and_length_of_the_array_it_is_given():
    rng = np.random.default_rng(42)
    r = rng.normal(0.01, 0.03, 120)
    trials = rng.normal(0.4, 0.2, 30) / np.sqrt(12)
    d = M.deflated_sharpe(r, trials, n_trials=len(trials))
    assert d["n_trials"] == 30
    assert np.isclose(d["sr0_monthly"], M.expected_max_sr(float(np.var(trials, ddof=1)), 30))
    # a wider family has a higher selection-bias benchmark, hence a lower DSR
    wide = M.deflated_sharpe(r, np.r_[trials, rng.normal(0.4, 0.2, 60) / np.sqrt(12)])
    assert wide["n_trials"] == 90 and wide["sr0_annual"] > d["sr0_annual"] and wide["dsr"] < d["dsr"]


def test_dsr_with_a_single_trial_is_the_probabilistic_sharpe_ratio():
    r = np.random.default_rng(1).normal(0.01, 0.03, 200)
    d = M.deflated_sharpe(r, np.array([0.1, 0.2]), n_trials=1)
    assert d["sr0_monthly"] == 0.0 and np.isclose(d["dsr"], M.prob_sharpe(r, 0.0))


def test_bars_of_the_open_session_are_dropped_until_after_the_close():
    idx = pd.to_datetime(["2024-03-14", "2024-03-15", "2024-03-18"])
    df = pd.DataFrame({"x": [1.0, 2.0, 3.0]}, index=idx)
    midday = D.drop_incomplete_bars(df, pd.Timestamp("2024-03-15 11:00", tz="America/New_York"))
    assert list(midday.index) == list(idx[:1])                       # today's partial bar and the future are removed
    after = D.drop_incomplete_bars(df, pd.Timestamp("2024-03-15 17:30", tz="America/New_York"))
    assert list(after.index) == list(idx[:2])
    assert len(D.drop_incomplete_bars(df, pd.Timestamp("2024-03-19 09:00", tz="America/New_York"))) == 3


def test_tsmom_signs_use_returns_in_excess_of_cash(mk2):
    base = S.by_name("tsmom_12m").targets(mk2)
    rf = mk2.macro["rf"] * 0 + 0.60                                  # cash at 60% a year: every asset's excess return is negative
    high = S.by_name("tsmom_12m").targets(dataclasses.replace(mk2, macro={**mk2.macro, "rf": rf}))
    late = base.index[-1]
    assert (base.loc[late] > 0).any()
    assert not (high.loc[high.index[-1]] > 0).any() and (high.loc[high.index[-1]] < 0).any()


def test_crypto_xs_with_too_few_coins_returns_an_empty_float_frame(mk2):
    keep = [c for c in mk2.adj.columns if not c.endswith("-USD")] + ["BTC-USD", "ETH-USD", "LTC-USD"]   # < 5 coins: never trades
    t = S.by_name("crypto_xs").targets(dataclasses.replace(mk2, adj=mk2.adj[keep]))
    assert t.empty and list(t.columns) == ["BTC-USD", "ETH-USD", "LTC-USD"]
    assert all(dt == np.float64 for dt in t.dtypes) and isinstance(t.index, pd.DatetimeIndex)
