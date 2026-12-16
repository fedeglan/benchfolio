import numpy as np
import pandas as pd
import pytest

from benchfolio._engine import config as C
from benchfolio._engine.fund import allocators as A
from benchfolio._engine.fund import engine as E
from benchfolio._engine.fund import live_run as L
from benchfolio._engine.fund import portfolio as PF
from benchfolio._engine.fund import sleeves as S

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
    from benchfolio._engine.fund.market import Market
    cut = fmkt.adj.index[1500]
    after = fmkt.adj.index > cut
    adj = fmkt.adj.copy()
    adj.loc[after] = adj.loc[after] * 3.0
    vix = fmkt.vix.copy()
    vix[after] = 80.0
    spot = fmkt.spot.copy()
    spot.loc[after] = 9.0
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
    R2 = R.copy()
    R2.iloc[60:] = 9.9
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
    """The live ledger (day by day, positions drifting, trades back to target) reproduces the batch simulation exactly."""
    cfg = {"sleeves": ["risk_parity", "ts_trend"], "allocator": "IV"}
    idx = fmkt.adj.index
    fr_all = PF.build_fund(fmkt, cfg["sleeves"], "IV")
    decs = fr_all.decisions.index
    start = decs[decs >= idx[1400]][0]                                # inception on a decision date
    end = idx[idx.get_loc(start) + 80]
    L.run(fmkt, {**cfg, "_fr": fr_all}, start, root=tmp_path, log=lambda *_: None)
    for d in idx[(idx > start) & (idx <= end)]:                      # one day at a time, as the scheduled job runs
        L.run(fmkt, {**cfg, "_fr": fr_all}, d, root=tmp_path, log=lambda *_: None)
    live = pd.read_csv(tmp_path / "nav.csv", parse_dates=["date"]).set_index("date")
    D = fr_all.decisions.loc[start:end]
    sim = E.simulate(D, fmkt.truncate(end))
    got = live["ret"].iloc[1:]
    np.testing.assert_allclose(got.to_numpy(), sim["net"].reindex(got.index).to_numpy(), atol=1e-10)
    np.testing.assert_allclose(live["cost"].iloc[1:].to_numpy(), sim["cost"].reindex(got.index).to_numpy(), atol=1e-12)
    np.testing.assert_allclose(live["turnover"].iloc[1:].to_numpy(), sim["turnover"].reindex(got.index).to_numpy(), atol=1e-10)
    assert live["cost"].iloc[1:].sum() > 0 and (live["turnover"].iloc[1:] > 0).sum() >= 2     # drift is traded back, not only target changes
    sp = pd.read_csv(tmp_path / "sleeve_pnl.csv", parse_dates=["date"]).groupby("date")["pnl"].sum()
    np.testing.assert_allclose(sp.reindex(got.index).to_numpy(), (live["ret"].iloc[1:] ).to_numpy(), atol=1e-10)   # sleeve P&L adds up
    dec = pd.read_csv(tmp_path / "decisions.csv", parse_dates=["decision_date"])
    for d, g in dec.groupby("decision_date"):
        batch = fr_all.decisions.loc[d]
        got_w = g.set_index("ticker")["weight"].reindex(batch.index).fillna(0.0)
        np.testing.assert_allclose(got_w.to_numpy(), batch.to_numpy(), atol=1e-8)
    assert set(pd.to_datetime(dec["decision_date"])) <= set(fr_all.decisions.index)       # decisions logged only on decision dates
    # one catch-up run in a fresh ledger gives byte-identical files to the day-by-day run
    other = tmp_path / "catchup"
    L.run(fmkt, {**cfg, "_fr": fr_all}, start, root=other, log=lambda *_: None)
    L.run(fmkt, {**cfg, "_fr": fr_all}, end, root=other, log=lambda *_: None)
    for name in ("nav", "positions", "trades", "decisions", "sleeve_pnl"):
        assert (other / f"{name}.csv").read_bytes() == (tmp_path / f"{name}.csv").read_bytes(), name


class _Crash(Exception):
    pass


@pytest.mark.parametrize("crash_before", ["positions", "positions_sleeves", "trades", "sleeve_pnl", "nav"])
def test_a_crash_inside_a_day_leaves_no_half_written_ledger(fmkt, tmp_path, crash_before):
    """Kill the run before each file of day 2 is written: the next run must recover and end byte-identical to a clean run."""
    cfg = {"sleeves": ["risk_parity", "ts_trend"], "allocator": "IV"}
    idx = fmkt.adj.index
    a1, a2 = idx[1500], idx[1502]
    L.run(fmkt, cfg, a1, root=tmp_path, log=lambda *_: None)

    def boom(name):
        if name == crash_before:
            raise _Crash(name)
    with pytest.raises(_Crash):
        L.run(fmkt, cfg, a2, root=tmp_path, log=lambda *_: None, hook=boom)
    nav = pd.read_csv(tmp_path / "nav.csv")
    assert len(nav) <= 2                                            # the interrupted day is not committed (nav is the commit marker)
    L.run(fmkt, cfg, a2, root=tmp_path, log=lambda *_: None)        # restart: recovery, then the day is redone
    clean = tmp_path.parent / (tmp_path.name + "_clean")
    L.run(fmkt, cfg, a1, root=clean, log=lambda *_: None)
    L.run(fmkt, cfg, a2, root=clean, log=lambda *_: None)
    for p in clean.glob("*.csv"):
        assert (tmp_path / p.name).read_bytes() == p.read_bytes(), p.name
    assert not list(tmp_path.glob("*.tmp"))


def test_a_missing_positions_day_is_refused_not_read_as_a_flat_book(fmkt, tmp_path):
    cfg = {"sleeves": ["risk_parity", "ts_trend"], "allocator": "IV"}
    idx = fmkt.adj.index
    L.run(fmkt, cfg, idx[1500], root=tmp_path, log=lambda *_: None)
    L.run(fmkt, cfg, idx[1501], root=tmp_path, log=lambda *_: None)
    pos = pd.read_csv(tmp_path / "positions.csv")
    last = pos["date"].astype(str).max()
    pos[pos["date"].astype(str) != last].to_csv(tmp_path / "positions.csv", index=False)       # lose the last day's rows
    with pytest.raises(RuntimeError, match="nav says"):
        L.run(fmkt, cfg, idx[1502], root=tmp_path, log=lambda *_: None)


def test_lost_nav_file_with_a_long_history_is_refused(fmkt, tmp_path):
    cfg = {"sleeves": ["risk_parity", "ts_trend"], "allocator": "IV"}
    idx = fmkt.adj.index
    L.run(fmkt, cfg, idx[1500], root=tmp_path, log=lambda *_: None)
    L.run(fmkt, cfg, idx[1503], root=tmp_path, log=lambda *_: None)
    (tmp_path / "nav.csv").unlink()
    with pytest.raises(RuntimeError, match="nav.csv is missing"):
        L.run(fmkt, cfg, idx[1504], root=tmp_path, log=lambda *_: None)


# ------------------------------------------------------------------ crypto bars at the real cron times
def _as_seen_at(full, T, cron):
    """The market the daily job loads when it runs at ``cron`` (UTC): bars up to session T, with the bars that were not final
    at that moment blanked by the production rule (equities after 16:45 ET of the day, crypto after 00:00 UTC of the next)."""
    import dataclasses

    from benchfolio._engine import data as D
    m = full.truncate(T)
    return dataclasses.replace(m, adj=D.drop_incomplete_bars(m.adj, cron))


def _cron_replay(full, cfg, fr, start, end, root, cron_of):
    for T in full.adj.index[(full.adj.index >= start) & (full.adj.index <= end)]:
        cron = cron_of(T)
        mkt = _as_seen_at(full, T, cron)
        L.run(mkt, {**cfg, "_fr": fr}, L.completed_asof(mkt, cron), root=root, log=lambda *_: None)
    return pd.read_csv(root / "nav.csv", parse_dates=["date"]).set_index("date")


def _crypto_fund():
    from conftest import build_market
    full = build_market(pd.bdate_range("2009-06-01", "2011-06-30"), seed=5)
    cfg = {"sleeves": ["crypto_xs", "ts_trend"], "allocator": "SOLO"}
    fr = PF.build_fund(full, cfg["sleeves"], "SOLO")
    crypto_days = fr.decisions.index[(fr.decisions[["BTC-USD", "ETH-USD"]].abs().sum(axis=1) > 0) & (fr.decisions.index > "2010-09-01")]
    return full, cfg, fr, crypto_days[0]


def test_live_nav_with_crypto_equals_the_backtest_when_the_job_runs_after_the_crypto_bar_closes(tmp_path):
    """The scheduled job runs at 00:30 UTC the day after each session (Tue-Sat), when that session's equity and crypto
    bars are both final. Replayed day by day at those timestamps the ledger reproduces the backtest, crypto included."""
    full, cfg, fr, start = _crypto_fund()
    idx = full.adj.index
    end = idx[idx.get_loc(start) + 40]
    cron = lambda T: (T + pd.Timedelta(days=1)).tz_localize("UTC") + pd.Timedelta(minutes=30)       # noqa: E731
    assert all(cron(T).dayofweek in (1, 2, 3, 4, 5) for T in idx[:30])                                # Tue..Sat
    live = _cron_replay(full, cfg, fr, start, end, tmp_path, cron)
    sim = E.simulate(fr.decisions.loc[start:end], full.truncate(end))
    got = live["ret"].iloc[1:]
    assert len(got) >= 39
    np.testing.assert_allclose(got.to_numpy(), sim["net"].reindex(got.index).to_numpy(), atol=1e-10)
    pos = pd.read_csv(tmp_path / "positions.csv")
    held_crypto = pos[pos["ticker"].isin(["BTC-USD", "ETH-USD"])]
    assert held_crypto["date"].nunique() >= 5                                                          # crypto was actually held
    contrib = (E.excess_returns(full.truncate(end), idx, ["BTC-USD", "ETH-USD"]) * 1.0)
    assert np.abs(contrib[idx.get_indexer(got.index)]).sum() > 0                                       # and it moved
    np.testing.assert_allclose(live["nav"].to_numpy(), (100 * (1 + sim["net"].loc[live.index]).cumprod()).to_numpy(), rtol=1e-7)   # NAV, as stored


def test_a_run_before_the_crypto_bar_closes_books_only_complete_days(tmp_path):
    """At 22:30 UTC the same evening the crypto bar of that day is still open. The job must not book the day with a
    blanked (zero) crypto return that nothing would ever correct: it stops at the last complete session instead, so the
    ledger trails by one session and every booked day equals the backtest."""
    full, cfg, fr, start = _crypto_fund()
    idx = full.adj.index
    end = idx[idx.get_loc(start) + 25]
    cron = lambda T: T.tz_localize("UTC") + pd.Timedelta(hours=22, minutes=30)                       # noqa: E731
    live = _cron_replay(full, cfg, fr, idx[idx.get_loc(start) + 1], end, tmp_path, cron)       # first run books `start`, a session behind
    assert live.index[0] == start
    assert live.index[-1] == idx[idx.get_loc(end) - 1]                                                # one session behind, never wrong
    sim = E.simulate(fr.decisions.loc[start:end], full.truncate(end))
    got = live["ret"].iloc[1:]
    np.testing.assert_allclose(got.to_numpy(), sim["net"].reindex(got.index).to_numpy(), atol=1e-10)


def test_cov_scale_refuses_targets_for_assets_without_returns():
    cols = ["A", "B"]
    W = pd.DataFrame([[0.5, -0.5]], index=pd.to_datetime(["2020-03-31"]), columns=["A", "Z"])
    R = pd.DataFrame(np.random.default_rng(0).normal(0, 0.01, (200, 2)), index=pd.bdate_range("2019-06-03", periods=200), columns=cols)
    with pytest.raises(KeyError, match="without returns"):
        S.cov_scale(W, R, 0.10, 3.0)
