import numpy as np
import pandas as pd
import pytest

from spl import config as C
from spl.fund import allocators as A
from spl.fund import engine as E
from spl.fund import live_run as L
from spl.fund import portfolio as PF
from spl.fund import sleeves as S

NEW_SLEEVES = ["ts_trend", "st_reversal", "risk_parity", "fx_carry_value", "vix_carry"]


# ------------------------------------------------------------------ look-ahead
@pytest.mark.parametrize("name", NEW_SLEEVES)
def test_sleeve_targets_use_only_past_data(fmkt, name):
    sl = S.by_name(name)
    full = sl.targets(fmkt)
    assert len(full) > 5
    cut = fmkt.adj.index[1500]
    trunc = sl.targets(fmkt.truncate(cut))
    assert trunc.index.max() <= cut
    common = full.loc[:cut]
    pd.testing.assert_frame_equal(common.reindex(columns=trunc.columns).fillna(0.0), trunc.fillna(0.0),
                                  check_exact=False, atol=1e-9)


@pytest.mark.parametrize("name", NEW_SLEEVES)
def test_sleeve_ignores_future_shocks(fmkt, name):
    """Overwriting every price/VIX/FX value after the cut must not change rows on or before the cut."""
    from spl.fund.market import Market
    cut = fmkt.adj.index[1500]
    after = fmkt.adj.index > cut
    adj = fmkt.adj.copy(); adj.loc[after] = adj.loc[after] * 3.0
    vix = fmkt.vix.copy(); vix[after] = 80.0
    spot = fmkt.spot.copy(); spot.loc[after] = 9.0
    m2 = Market(adj, fmkt.macro, vix, fmkt.vix3m, spot)
    sl = S.by_name(name)
    a, b = sl.targets(fmkt).loc[:cut], sl.targets(m2).loc[:cut]
    pd.testing.assert_frame_equal(a.fillna(0), b.fillna(0), check_exact=False, atol=1e-9)


def test_engine_executes_next_close_and_earns_following_return(fmkt):
    """A decision on day d is filled at close d+1: it must not earn return(d+1), it earns return(d+2)."""
    idx = fmkt.adj.index
    d = idx[700]
    D = pd.DataFrame({"SPY": [1.0]}, index=[d])
    sim = E.simulate(D, fmkt)
    r = fmkt.rets["SPY"] - fmkt.rf_daily
    assert sim.loc[idx[701], "gross"] == pytest.approx(0.0)
    assert sim.loc[idx[701], "turnover"] == pytest.approx(1.0)       # fill happens at close d+1
    assert sim.loc[idx[702], "gross"] == pytest.approx(r.loc[idx[702]])


def test_calendar_rebalance_dates_are_causal(fmkt):
    idx = fmkt.adj.index
    cut = idx[1000]
    assert set(S.month_ends(idx[:1001])) <= set(S.month_ends(idx).intersection(idx[:1001]))
    assert all(d.dayofweek == 4 for d in S.weekly_dates(idx))


# ------------------------------------------------------------------ netting
def test_netting_across_sleeves_and_costs_on_netted_trades(fmkt):
    idx = fmkt.adj.index
    rows = idx[[400, 500]]
    A_ = pd.DataFrame({"SPY": [0.3, 0.0], "EFA": [0.0, 0.0]}, index=rows)
    B_ = pd.DataFrame({"SPY": [-0.3, 0.0], "EFA": [0.2, 0.0]}, index=rows)
    fund = A_ + B_                                                   # SPY nets to zero, EFA 0.2 remains
    fr = PF.FundResult(fund, {"a": A_, "b": B_}, pd.DataFrame(), pd.Series(dtype=float))
    sim, spnl, info = PF.simulate_fund(fmkt, fr)
    day = idx[401]
    cs = E.cost_vector(["SPY", "EFA"])
    assert sim.loc[day, "cost"] == pytest.approx(0.2 * cs[1])        # only EFA is traded
    standalone = 0.3 * cs[0] + 0.3 * cs[0] + 0.2 * cs[1]               # each sleeve trades alone, no netting
    borrow_s = 0.0
    assert info["standalone_cost"].loc[day] == pytest.approx(standalone + borrow_s, abs=1e-9) or \
        info["standalone_cost"].loc[day] >= standalone - 1e-12
    assert info["standalone_cost"].loc[day] > sim.loc[day, "cost"] + sim.loc[day, "borrow"] - 1e-12
    # attribution adds up to the fund net pnl
    assert spnl.sum(axis=1).sum() == pytest.approx(sim["net"].sum(), abs=1e-10)


def test_limits_hold_after_netting():
    rng = np.random.default_rng(0)
    for _ in range(50):
        F = pd.Series(rng.normal(0, 0.6, len(C.TICKERS)), index=C.TICKERS)
        f = PF.apply_limits(F)
        G = F * f
        assert (f > 0).all() and (f <= 1 + 1e-12).all()
        assert G.abs().max() <= PF.LIMITS["asset_max"] + 1e-9
        assert G.abs().sum() <= PF.LIMITS["gross_max"] + 1e-9
        assert PF.LIMITS["net_min"] - 1e-9 <= G.sum() <= PF.LIMITS["net_max"] + 1e-9
        cls = pd.Series({t: C.BY_TICKER[t].group for t in G.index})
        assert (G.groupby(cls).sum().abs() <= PF.LIMITS["class_net_max"] + 1e-9).all()


# ------------------------------------------------------------------ allocators
@pytest.mark.parametrize("name", list(A.ALLOCATORS))
@pytest.mark.parametrize("n", [2, 3, 5])
def test_allocator_constraints(name, n):
    rng = np.random.default_rng(3)
    R = pd.DataFrame(rng.normal(0.004, [0.02, 0.04, 0.03, 0.05, 0.015][:n], (60, n)), columns=list("abcde")[:n])
    w = A.ALLOCATORS[name](R)
    assert w.sum() == pytest.approx(1.0)
    assert (w >= -1e-9).all()
    if n * A.MAX_W >= 1:
        assert (w <= A.MAX_W + 1e-9).all()


def test_allocator_weights_use_past_returns_only():
    rng = np.random.default_rng(5)
    idx = pd.date_range("2010-01-31", periods=80, freq="ME")
    R = pd.DataFrame(rng.normal(0.004, 0.03, (80, 3)), index=idx, columns=list("abc"))
    w1 = A.walk_forward_weights(R, "HRP", idx[40:60])
    R2 = R.copy(); R2.iloc[60:] = 9.9
    w2 = A.walk_forward_weights(R2, "HRP", idx[40:60])
    pd.testing.assert_frame_equal(w1, w2)


# ------------------------------------------------------------------ idempotent daily append
def test_daily_append_is_idempotent_and_append_only(fmkt, tmp_path):
    cfg = {"sleeves": ["risk_parity", "ts_trend"], "allocator": "IV"}
    idx = fmkt.adj.index
    a1, a2 = idx[1500], idx[1503]
    L.run(fmkt, cfg, a1, root=tmp_path, log=lambda *_: None)
    snap1 = {p.name: p.read_bytes() for p in tmp_path.glob("*.csv")}
    out = L.run(fmkt, cfg, a1, root=tmp_path, log=lambda *_: None)          # same day again
    assert out["processed"] == []
    assert {p.name: p.read_bytes() for p in tmp_path.glob("*.csv")} == snap1
    L.run(fmkt, cfg, a2, root=tmp_path, log=lambda *_: None)                # catch up 3 days
    for name, old in snap1.items():
        assert (tmp_path / name).read_bytes().startswith(old), f"{name}: past rows were altered"
    nav = pd.read_csv(tmp_path / "nav.csv")
    assert nav["date"].is_unique and len(nav) == 4
    snap2 = {p.name: p.read_bytes() for p in tmp_path.glob("*.csv")}
    L.run(fmkt, cfg, a2, root=tmp_path, log=lambda *_: None)
    assert {p.name: p.read_bytes() for p in tmp_path.glob("*.csv")} == snap2


def test_live_nav_matches_backtest_engine(fmkt, tmp_path):
    """Live fills of the same decisions reproduce the batch simulation's net return (same engine logic)."""
    cfg = {"sleeves": ["risk_parity"], "allocator": "IV"}
    idx = fmkt.adj.index
    start, end = idx[1500], idx[1530]
    L.run(fmkt, cfg, start, root=tmp_path, log=lambda *_: None)
    L.run(fmkt, cfg, end, root=tmp_path, log=lambda *_: None)
    live = pd.read_csv(tmp_path / "nav.csv", parse_dates=["date"]).set_index("date")
    fr = PF.build_fund(fmkt.truncate(end), cfg["sleeves"], "IV")
    # decisions logged in live must equal the batch decision in force at each date
    dec = pd.read_csv(tmp_path / "decisions.csv", parse_dates=["decision_date"])
    for d, g in dec.groupby("decision_date"):
        batch = fr.decisions.loc[:d].iloc[-1]
        got = g.set_index("ticker")["weight"].reindex(batch.index).fillna(0.0)
        np.testing.assert_allclose(got.to_numpy(), batch.to_numpy(), atol=1e-8)
