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


def test_crypto_bar_is_final_only_after_midnight_utc():
    idx = pd.to_datetime(["2024-03-14", "2024-03-15"])
    df = pd.DataFrame({"SPY": [1.0, 2.0], "BTC-USD": [10.0, 20.0]}, index=idx)
    # 22:30 UTC on the 15th = 18:30 ET: the equity bar is final, the crypto bar of the 15th is still open
    out = D.drop_incomplete_bars(df, pd.Timestamp("2024-03-15 22:30", tz="UTC"))
    assert out.loc["2024-03-15", "SPY"] == 2.0 and np.isnan(out.loc["2024-03-15", "BTC-USD"])
    assert out.loc["2024-03-14", "BTC-USD"] == 10.0
    after = D.drop_incomplete_bars(df, pd.Timestamp("2024-03-16 00:05", tz="UTC"))
    assert after.loc["2024-03-15", "BTC-USD"] == 20.0
    # a frame with yfinance-style (field, ticker) columns is handled the same way
    mi = pd.concat({"Adj Close": df}, axis=1)
    out2 = D.drop_incomplete_bars(mi, pd.Timestamp("2024-03-15 22:30", tz="UTC"))
    assert np.isnan(out2.loc["2024-03-15", ("Adj Close", "BTC-USD")]) and out2.loc["2024-03-15", ("Adj Close", "SPY")] == 2.0


def test_fetch_time_not_read_time_decides_which_bars_are_final(tmp_path, monkeypatch):
    monkeypatch.setattr(D.C, "data_dir", lambda: tmp_path)
    when = pd.Timestamp("2024-03-15 14:00", tz="America/New_York")          # fetched mid-session
    D.stamp_fetch("adj_close.csv", when=when)
    assert D.fetched_at("adj_close.csv") == when and D.fetched_at("nope.csv") is None
    df = pd.DataFrame({"SPY": [1.0, 2.0]}, index=pd.to_datetime(["2024-03-14", "2024-03-15"]))
    # read a week later: judged at the fetch time, the 15th is an intraday bar and must go
    assert list(D.drop_incomplete_bars(df, D.fetched_at("adj_close.csv")).index) == [pd.Timestamp("2024-03-14")]


def test_returns_cross_a_one_day_gap_instead_of_losing_the_move():
    from benchfolio._engine.features import price_returns
    idx = pd.bdate_range("2024-01-01", periods=5)
    p = pd.DataFrame({"A": [100.0, 110.0, np.nan, 121.0, 133.1], "B": [np.nan, 50.0, 55.0, 55.0, 60.5]}, index=idx)
    r = price_returns(p)
    assert np.isnan(r["A"].iloc[2]) and np.isclose(r["A"].iloc[3], 0.10)          # 110 -> 121 across the gap
    assert np.isclose((1 + r["A"].fillna(0)).prod(), 1.331)                       # nothing lost over the whole path
    assert np.isnan(r["B"].iloc[0]) and np.isnan(r["B"].iloc[1])                  # no return before/at inception
