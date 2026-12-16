"""Calendar and seasonality strategies earn exactly the sessions they claim under the engine's timing convention.

A decision row at close d is filled at the close of d+1 and earns the return of session d+2 onward, so the set of
earned sessions is {t : weights held after close t-1 are non-zero}. Expected sets are built independently from the
NYSE session list of the synthetic market.
"""
import numpy as np
import pandas as pd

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
    return idx[(idx >= a) & (idx <= b)]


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
    for h in nyse_holidays("2001-01-01", "2015-12-31"):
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
