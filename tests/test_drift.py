"""Positions drift with prices between rebalances and the trade back to target is charged."""
import numpy as np
import pandas as pd
import pytest

from benchfolio._engine.fund import engine as E
from benchfolio._engine.fund import portfolio as PF


def test_drift_is_traded_back_at_the_next_rebalance(fmkt):
    idx = fmkt.adj.index
    d0, d1 = idx[600], idx[650]
    D = pd.DataFrame({"SPY": [0.4, 0.4]}, index=[d0, d1])           # same target twice: only drift has to be corrected
    sim = E.simulate(D, fmkt)
    x = fmkt.rets["SPY"].sub(fmkt.rf_daily).reindex(idx).fillna(0.0)
    rf = fmkt.rf_daily.reindex(idx).fillna(0.0)
    w = 0.4                                                          # filled at close of idx[601], earns from idx[602]
    for t in range(602, 652):
        w = w * (1 + rf.iloc[t] + x.iloc[t]) / (1 + rf.iloc[t] + w * x.iloc[t])
        if t < 651:
            assert sim["turnover"].iloc[t] == pytest.approx(0.0, abs=1e-15)
    # second decision d1 is filled at close of idx[651]; the trade is |0.4 - drifted weight| (drift through that close)
    assert sim["turnover"].iloc[651] == pytest.approx(abs(0.4 - w), rel=1e-9)
    assert sim["turnover"].iloc[651] > 0.0
    assert sim["cost"].iloc[651] == pytest.approx(sim["turnover"].iloc[651] * E.cost_vector(["SPY"])[0])


def test_drift_matches_buy_and_hold_nav(fmkt):
    """Between rebalances the P&L must equal a buy-and-hold position in excess-of-cash terms, i.e. NAV compounds exactly."""
    idx = fmkt.adj.index
    D = pd.DataFrame({"SPY": [0.5]}, index=[idx[300]])
    sim = E.simulate(D, fmkt)
    rf = fmkt.rf_daily.reindex(idx).fillna(0.0).to_numpy()
    nav = np.cumprod(1 + rf[302:] + sim["gross"].to_numpy()[302:])
    # buy-and-hold: half of NAV in SPY at close 301, the rest in cash
    spy_total = fmkt.rets["SPY"].reindex(idx).fillna(0.0).to_numpy()[302:]
    expected = 0.5 * np.cumprod(1 + spy_total) + 0.5 * np.cumprod(1 + rf[302:])
    assert nav == pytest.approx(expected, rel=1e-9)


def test_rebalance_days_are_decision_day_plus_one(fmkt):
    idx = fmkt.adj.index
    D = pd.DataFrame({"SPY": [1.0, 0.0]}, index=idx[[10, 20]])
    rb = E.rebalance_days(D, idx)
    assert list(np.flatnonzero(rb)) == [11, 21]


def test_sleeve_components_stay_additive_under_drift(fmkt):
    idx = fmkt.adj.index
    rows = idx[[400, 460, 520]]
    A_ = pd.DataFrame({"SPY": [0.3, 0.2, 0.3], "EFA": [0.0, 0.1, 0.0]}, index=rows)
    B_ = pd.DataFrame({"SPY": [0.1, 0.1, 0.0], "EFA": [0.2, 0.2, 0.3]}, index=rows)
    fr = PF.FundResult(A_ + B_, {"a": A_, "b": B_}, pd.DataFrame(), pd.Series(dtype=float))
    sim, spnl, info = PF.simulate_fund(fmkt, fr)
    assert (spnl.sum(axis=1) - sim["net"]).abs().max() < 1e-12


def test_no_trades_between_rebalances_when_prices_are_flat(fmkt):
    from benchfolio._engine.fund.market import Market
    adj = fmkt.adj.copy() * 0 + 100.0
    flat = Market(adj, fmkt.macro, fmkt.vix, fmkt.vix3m, fmkt.spot)
    idx = flat.adj.index
    D = pd.DataFrame({"SPY": [0.4, 0.4, 0.4]}, index=idx[[100, 200, 300]])
    sim = E.simulate(D, flat)
    # cash earns rf in the denominator, so even flat prices drift weights slightly: trades are tiny but strictly positive
    assert sim["turnover"].iloc[101] == pytest.approx(0.4)
    assert 0 < sim["turnover"].iloc[201] < 0.01
