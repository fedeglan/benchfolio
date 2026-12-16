"""Calendar and seasonality strategies earn exactly the sessions they claim under the engine's timing convention.

A decision row at close d is filled at the close of d+1 and earns the return of session d+2 onward, so the set of
earned sessions is {t : weights held after close t-1 are non-zero}. Expected sets are built independently from the
NYSE session list of the synthetic market.
"""
import numpy as np
import pandas as pd
import pytest

from benchfolio._engine.fund import engine as E
from benchfolio._engine.fund import sleeves as S
from benchfolio._engine.fund.sleeves import nyse_holidays

FIRST_YEAR, LAST_YEAR = 2005, 2013          # strategies need up to a year of history before they trade


def earned_days(name: str, mkt) -> pd.DatetimeIndex:
    D = S.by_name(name).targets(mkt)
    H = E.held_from_decisions(D, mkt.adj.index)
    on = H.abs().sum(axis=1).shift(1, fill_value=0.0) > 0
    return mkt.adj.index[on.to_numpy()]


def sessions_in(idx: pd.DatetimeIndex, a: str, b: str) -> pd.DatetimeIndex:
    return idx[(idx >= pd.Timestamp(a)) & (idx <= pd.Timestamp(b))]


def window_only(days: pd.DatetimeIndex) -> pd.DatetimeIndex:
    return days[(days.year >= FIRST_YEAR) & (days.year <= LAST_YEAR)]


def test_tom_earns_last_session_and_first_three_of_next_month(mk_nyse):
    idx = mk_nyse.adj.index
    expected = []
    for _, grp in pd.Series(idx, index=idx).groupby([idx.year, idx.month]):
        expected += [grp.iloc[-1]]                       # day -1: the month's last session
        expected += list(grp.iloc[:3])                   # days +1..+3
    exp = pd.DatetimeIndex(sorted(set(expected)))
    got = earned_days("tom_seasonality", mk_nyse)
    assert list(window_only(got)) == list(window_only(exp))


def test_halloween_earns_first_session_of_november_to_last_session_of_april(mk_nyse):
    idx = mk_nyse.adj.index
    exp = pd.DatetimeIndex([d for y in range(FIRST_YEAR - 1, LAST_YEAR + 1) for d in sessions_in(idx, f"{y}-11-01", f"{y + 1}-04-30")])
    got = earned_days("halloween", mk_nyse)
    assert list(window_only(got)) == list(window_only(exp))


def test_january_size_earns_every_session_of_january(mk_nyse):
    idx = mk_nyse.adj.index
    exp = pd.DatetimeIndex([d for y in range(FIRST_YEAR, LAST_YEAR + 1) for d in sessions_in(idx, f"{y}-01-01", f"{y}-01-31")])
    got = earned_days("january_size", mk_nyse)
    assert list(window_only(got)) == list(exp)


def test_sell_in_may_sectors_earns_november_to_april(mk_nyse):
    idx = mk_nyse.adj.index
    exp = pd.DatetimeIndex([d for y in range(FIRST_YEAR - 1, LAST_YEAR + 1) for d in sessions_in(idx, f"{y}-11-01", f"{y + 1}-04-30")])
    got = earned_days("sell_in_may_sectors", mk_nyse)
    assert list(window_only(got)) == list(window_only(exp))


def test_pre_holiday_earns_only_the_session_before_each_holiday(mk_nyse):
    idx = mk_nyse.adj.index
    exp = []
    for h in nyse_holidays("2001-01-01", "2015-12-31", ad_hoc=False):
        before = idx[idx < h]
        if len(before) and h <= idx[-1]:
            exp.append(before[-1])
    got = earned_days("pre_holiday", mk_nyse)
    assert list(window_only(got)) == list(window_only(pd.DatetimeIndex(sorted(set(exp)))))


def test_santa_claus_earns_last_five_december_and_first_two_january_sessions(mk_nyse):
    idx = mk_nyse.adj.index
    exp = []
    for y in range(FIRST_YEAR - 1, LAST_YEAR + 1):
        dec = sessions_in(idx, f"{y}-12-01", f"{y}-12-31")
        jan = sessions_in(idx, f"{y + 1}-01-01", f"{y + 1}-01-31")
        exp += list(dec[-5:]) + list(jan[:2])
    got = earned_days("santa_claus", mk_nyse)
    assert list(window_only(got)) == list(window_only(pd.DatetimeIndex(sorted(exp))))


def test_month_end_helpers_use_the_nyse_calendar():
    # 2013-03-29 was Good Friday: the month's last session is Thursday the 28th, and the helper must see it.
    idx = pd.bdate_range("2013-03-01", "2013-04-30").difference(nyse_holidays("2013-01-01", "2013-12-31"))
    me, me1 = S.month_ends(idx), S.month_ends_minus1(idx)
    assert pd.Timestamp("2013-03-28") in me and pd.Timestamp("2013-03-29") not in me
    assert pd.Timestamp("2013-03-27") in me1
    assert pd.Timestamp("2013-04-30") in me and pd.Timestamp("2013-04-29") in me1


def test_earned_sets_are_not_empty():
    # guard against vacuous passes: the window helper must keep real years
    assert len(window_only(pd.bdate_range("2004-01-01", "2014-12-31"))) > 2000
    assert np.isfinite(FIRST_YEAR)


# ---------------------------------------------------------------- ad-hoc closures and the New Year rule
AD_HOC = ["2004-06-11", "2007-01-02", "2012-10-29", "2012-10-30", "2018-12-05", "2025-01-09"]
CALENDAR_STRATEGIES = ["tom_seasonality", "halloween", "january_size", "sell_in_may_sectors", "pre_holiday", "santa_claus"]


def test_calendar_knows_the_ad_hoc_closures_and_not_a_saturday_new_year_observance():
    h = nyse_holidays("2004-01-01", "2027-12-31")
    for d in AD_HOC:
        assert pd.Timestamp(d) in h
    for d in ["2004-12-31", "2010-12-31", "2021-12-31", "2027-12-31"]:        # New Year fell on a Saturday: no Friday closure
        assert pd.Timestamp(d) not in h
    assert pd.Timestamp("2006-01-02") in h                                         # Sunday New Year moves to Monday
    assert all(d.dayofweek < 5 for d in h)
    assert pd.Timestamp("2007-01-02") not in nyse_holidays("2004-01-01", "2027-12-31", ad_hoc=False)


def test_month_ends_are_unique_per_month_and_see_the_closures():
    idx = pd.bdate_range("2004-01-01", "2026-12-31").difference(nyse_holidays("2003-01-01", "2027-12-31"))
    me = S.month_ends(idx)
    assert not me.to_period("M").duplicated().any()
    assert len(me) == len(pd.period_range("2004-01", "2026-12", freq="M"))
    assert pd.Timestamp("2004-12-31") in me and pd.Timestamp("2010-12-31") in me and pd.Timestamp("2021-12-31") in me
    assert pd.Timestamp("2012-10-31") in me and pd.Timestamp("2012-10-26") not in me


def test_engine_moves_an_off_index_decision_to_the_next_session_instead_of_dropping_it():
    idx = pd.DatetimeIndex(["2006-12-29", "2007-01-03", "2007-01-04", "2007-01-05"])
    D = pd.DataFrame({"SPY": [1.0, 0.0]}, index=pd.DatetimeIndex(["2007-01-02", "2007-01-04"]))
    with pytest.warns(UserWarning, match="moved to the next session"):
        H = E.held_from_decisions(D, idx)
    assert H.loc["2007-01-04", "SPY"] == 1.0        # decided at the 3rd, held after the 3rd close
    assert H.loc["2007-01-05", "SPY"] == 0.0


@pytest.mark.parametrize("name", CALENDAR_STRATEGIES)
def test_calendar_strategies_never_decide_on_a_day_without_a_bar(name, mk_nyse):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        D = S.by_name(name).targets(mk_nyse)
        E.held_from_decisions(D, mk_nyse.adj.index)
    inside = D.index[(D.index >= mk_nyse.adj.index[0]) & (D.index <= mk_nyse.adj.index[-1])]
    assert inside.isin(mk_nyse.adj.index).all()


def test_santa_claus_2007_and_sandy_2012_are_not_lost(mk_nyse):
    idx = mk_nyse.adj.index
    assert pd.Timestamp("2007-01-02") not in idx and pd.Timestamp("2012-10-29") not in idx      # the fixture is the real calendar
    santa = earned_days("santa_claus", mk_nyse)
    assert pd.Timestamp("2007-01-03") in santa and pd.Timestamp("2007-01-04") in santa and pd.Timestamp("2007-01-05") not in santa
    for name in ("halloween", "sell_in_may_sectors"):
        got = earned_days(name, mk_nyse)
        assert pd.Timestamp("2012-11-01") in got and pd.Timestamp("2012-10-31") not in got
    toms = earned_days("tom_seasonality", mk_nyse)
    assert pd.Timestamp("2012-10-31") in toms          # last session of Oct 2012 (Sandy closed the 29th and 30th)


@pytest.mark.skipif(not (S.C.home() / "data" / "adj_close.csv").exists(), reason="needs the fetched data")
def test_real_index_has_no_session_the_calendar_misses_and_no_decision_off_the_index():
    a = pd.read_csv(S.C.home() / "data" / "adj_close.csv", index_col=0, parse_dates=True)
    idx = a["SPY"].dropna().index
    idx = idx[(idx >= "2004-01-01") & (idx <= "2026-06-30")]
    cal = pd.bdate_range(idx[0], idx[-1]).difference(nyse_holidays("2003-01-01", "2027-12-31"))
    assert list(cal) == list(idx)


def test_an_unforeseen_closure_does_not_strand_a_position_in_the_fund(monkeypatch):
    """If the strategy's calendar thinks a closed day was a session (2007-01-02, the day of mourning, removed from the closure
    list), its exit decision lands on a day without a bar. The fund must move it to the next session, as the sleeve's own
    simulation does, instead of dropping it and holding SPY until the next entry a year later."""
    from benchfolio._engine.fund import portfolio as PF
    from benchfolio._engine.fund import sleeves5 as S5
    from conftest import build_market

    real = S.nyse_holidays()
    sessions = pd.bdate_range("2006-01-02", "2008-06-30").difference(real)
    assert pd.Timestamp("2007-01-02") not in sessions                          # the market really was closed
    mkt = build_market(sessions, seed=3)
    monkeypatch.setattr(S, "AD_HOC_CLOSURES", tuple(d for d in S.AD_HOC_CLOSURES if d != "2007-01-02"))
    monkeypatch.setattr(S._NyseCal, "rules", [*S._RuleCal.rules, *[S._ad_hoc(d) for d in S.AD_HOC_CLOSURES]])
    S.nyse_holidays.cache_clear()
    S.nyse_bday.cache_clear()
    try:
        tg = S5.SantaClaus().targets(mkt)
        assert pd.Timestamp("2007-01-02") in tg.index and tg.loc["2007-01-02", "SPY"] == 0.0     # the off-index exit row exists
        with pytest.warns(UserWarning, match="moved to the next session"):
            fr = PF.build_fund(mkt, ["santa_claus"], "SOLO")
        d = fr.decisions
        assert d.loc["2007-01-03"].abs().sum() == 0.0                          # exit executed on the next session
        assert d.loc["2006-12-29"].abs().sum() > 0.0                           # and the position was on before
        held = E.held_from_decisions(d, mkt.adj.index)
        assert held.loc["2007-01-05":"2007-12-01"].abs().to_numpy().sum() == 0.0   # flat afterwards, nothing stranded
    finally:
        monkeypatch.undo()
        S.nyse_holidays.cache_clear()
        S.nyse_bday.cache_clear()
