"""Strategy sleeves. Common interface:

    sleeve.targets(mkt) -> DataFrame of DECISION rows (index = signal dates d, columns = tickers),
    each row computed only from data dated <= d (tested by truncation). Rows are vol-scaled to the
    sleeve's own risk target. Execution/costs are handled by `engine`.

Parameters are fixed in protocols/<sleeve>.md and are not tuned.
"""
from __future__ import annotations

from functools import lru_cache
from typing import cast

import numpy as np
import pandas as pd
from pandas.tseries.holiday import (
    AbstractHolidayCalendar,
    GoodFriday,
    Holiday,
    USLaborDay,
    USMartinLutherKingJr,
    USMemorialDay,
    USPresidentsDay,
    USThanksgivingDay,
    nearest_workday,
    sunday_to_monday,
)

from .. import config as C
from .market import Market

ANN = 252


# ---------------------------------------------------------------- helpers
# Closures that were not part of the holiday rules (national days of mourning, September 11 and Hurricane Sandy).
# They are known only after the fact, so the live job cannot foresee a new one: decisions that land on a day the
# market turned out to be closed are moved to the next session by the engine (see engine.align_decisions).
AD_HOC_CLOSURES = ("2001-09-11", "2001-09-12", "2001-09-13", "2001-09-14", "2004-06-11", "2007-01-02", "2012-10-29", "2012-10-30",
                   "2018-12-05", "2025-01-09")


def _ad_hoc(d: str) -> Holiday:
    t = pd.Timestamp(d)
    return Holiday(f"closure_{d}", year=t.year, month=t.month, day=t.day)


class _RuleCal(AbstractHolidayCalendar):
    """NYSE scheduled full-day holidays (rules only).

    New Year's Day moves from a Sunday to the Monday but NOT from a Saturday to the Friday (the exchange stays open on the
    last day of the year). July 4, Juneteenth and Christmas are observed on the Friday when they fall on a Saturday."""
    rules = [Holiday("NewYear", month=1, day=1, observance=sunday_to_monday), USMartinLutherKingJr, USPresidentsDay, GoodFriday,
             USMemorialDay, Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
             Holiday("July4", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay,
             Holiday("Christmas", month=12, day=25, observance=nearest_workday)]


class _NyseCal(_RuleCal):
    """Scheduled holidays plus the listed ad-hoc closures."""
    rules = [*_RuleCal.rules, *[_ad_hoc(d) for d in AD_HOC_CLOSURES]]


@lru_cache(maxsize=8)
def nyse_holidays(start: str = "1999-01-01", end: str = "2035-12-31", ad_hoc: bool = True) -> pd.DatetimeIndex:
    """Weekday NYSE closures. ``ad_hoc=False`` keeps only scheduled holidays (the 'pre-holiday' effect is about those)."""
    h = (_NyseCal() if ad_hoc else _RuleCal()).holidays(start, end)  # type: ignore[call-overload]  # pandas-stubs: holidays() takes Timestamps
    return h[h.dayofweek < 5]


@lru_cache(maxsize=1)
def nyse_bday() -> pd.offsets.CustomBusinessDay:
    """One NYSE trading day, as a pandas offset."""
    return pd.offsets.CustomBusinessDay(holidays=nyse_holidays())  # type: ignore[arg-type]  # pandas-stubs: holidays typed list, DatetimeIndex works


def sessions_of(index: pd.Index) -> pd.DatetimeIndex:
    """Trading sessions: the bars of ``index`` themselves, plus the calendar's sessions after its last bar.

    Inside the data the real bars decide what a session is (an unforeseen closure is simply absent), so calendar rules
    never point at a day without a bar. Beyond the last bar the holiday calendar is all that is known; the extension
    covers the next two months so that month and week boundaries are decided identically on truncated (live) and full data.
    """
    index = cast(pd.DatetimeIndex, index)
    if len(index) == 0:
        return index
    ahead = pd.bdate_range(index[-1] + pd.Timedelta(days=1), index[-1] + pd.Timedelta(days=75)).difference(nyse_holidays())
    return index.union(ahead)


def _last_k_of_group(S: pd.DatetimeIndex, key, k: int) -> pd.DatetimeIndex:
    """The k-th session from the end (k=1 last) of every group of ``S`` defined by ``key`` (aligned to S)."""
    s = pd.Series(S, index=S)
    return pd.DatetimeIndex(s.groupby(key).apply(lambda g: g.iloc[-k] if len(g) >= k else pd.NaT).dropna().values)


def weekly_dates(index: pd.Index) -> pd.DatetimeIndex:
    """Last session of every week (the Friday, or the Thursday before a Friday holiday), by the session list of ``sessions_of``."""
    S = sessions_of(index)
    iso = S.isocalendar()
    return _last_k_of_group(S, [iso["year"].to_numpy(), iso["week"].to_numpy()], 1).intersection(index)  # type: ignore[arg-type]  # pandas-stubs: Index.intersection wants DatetimeIndex


def month_ends(index: pd.Index) -> pd.DatetimeIndex:
    """Last trading session of each month, from the real bars plus the calendar beyond the last bar (``sessions_of``).
    A data-driven 'last date of the month in the index' would wrongly flag any mid-month date as a month-end when the
    data are truncated there (live), so the tail comes from the calendar."""
    S = sessions_of(index)
    return _last_k_of_group(S, [S.year.to_numpy(), S.month.to_numpy()], 1).intersection(index)  # type: ignore[arg-type]  # pandas-stubs: Index.intersection wants DatetimeIndex


def month_ends_minus1(index: pd.Index) -> pd.DatetimeIndex:
    """Second-to-last trading session of each month. Under the engine's convention (decision at close d earns from
    the close of d+1 to the close of d+2) a decision here makes the book earn from the FIRST session of the next
    month, which is what calendar-window strategies (Halloween, January, ...) need."""
    S = sessions_of(index)
    return _last_k_of_group(S, [S.year.to_numpy(), S.month.to_numpy()], 2).intersection(index)  # type: ignore[arg-type]  # pandas-stubs: Index.intersection wants DatetimeIndex


def eligible(adj: pd.DataFrame) -> pd.DataFrame:
    return (adj.notna().cumsum() >= C.MIN_HISTORY_DAYS) & adj.notna()


def vol_ann(rets: pd.DataFrame, window: int = 63) -> pd.DataFrame:
    return (rets.rolling(window, min_periods=int(window * 0.8)).std() * np.sqrt(ANN)).clip(lower=C.VOL_FLOOR)


def cov_scale(W: pd.DataFrame, rets: pd.DataFrame, target: float, gross_cap: float,
              window: int = 126, shrink: float = 0.2, min_obs: int = 100) -> pd.DataFrame:
    """Scale each decision row to `target` ann. vol (covariance of trailing returns <= d, shrunk to
    its diagonal), then cap gross. Rows without enough history are zeroed."""
    out = W.astype(float) * 0.0
    out_v = out.to_numpy().copy()
    col_pos = rets.columns.get_indexer(W.columns)                     # W's columns inside rets (row-independent)
    if (col_pos < 0).any():
        raise KeyError(f"cov_scale: targets name assets without returns: {list(W.columns[col_pos < 0][:5])}")
    ends = rets.index.searchsorted(W.index, side="right")             # rows with label <= d, as rets.loc[:d]
    Wv = W.to_numpy(dtype=float)
    for i in range(len(W)):
        nz = np.flatnonzero(np.abs(Wv[i]) > 1e-12)
        if nz.size == 0:
            continue
        end = int(ends[i])
        R = rets.iloc[max(end - window, 0):end, col_pos[nz]]            # the same rows and columns as .loc[:d, names].tail(window)
        if R.notna().all(axis=1).sum() < min_obs:
            continue
        w = Wv[i, nz]
        S: np.ndarray = R.fillna(0.0).cov().to_numpy() * ANN
        S = (1 - shrink) * S + shrink * np.diag(np.diag(S))
        pv = float(np.sqrt(max(w @ S @ w, 0.0)))
        if pv <= 0:
            continue
        k = min(target / pv, gross_cap / np.abs(w).sum())
        out_v[i, nz] = w * k
    return pd.DataFrame(out_v, index=out.index, columns=out.columns)


class Sleeve:
    name: str = ""
    label: str = ""

    def targets(self, mkt: Market) -> pd.DataFrame:  # pragma: no cover - interface
        raise NotImplementedError


def _universe(mkt: Market) -> list[str]:
    return [t for t in C.TICKERS if t in mkt.adj.columns]


# ---------------------------------------------------------------- new sleeves
class TsTrend(Sleeve):
    name, label = "ts_trend", "Multi-horizon vol-scaled time-series trend"
    HORIZONS = (21, 63, 126, 252)

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = _universe(mkt)
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        sig = cast("pd.DataFrame", sum(np.sign(P / P.shift(h) - 1) for h in self.HORIZONS) / len(self.HORIZONS))
        sig = sig.where(E)
        vol = vol_ann(R)
        N = E.sum(axis=1).replace(0, np.nan)
        raw = (sig * 0.10 / vol).div(N, axis=0)
        dates = weekly_dates(P.index)
        W = raw.loc[raw.index.isin(dates)].dropna(how="all").fillna(0.0)
        return cov_scale(W, R, 0.10, 3.0)


class StReversal(Sleeve):
    name, label = "st_reversal", "Short-term cross-asset reversal (weekly, within class)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = _universe(mkt)
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        vol = vol_ann(R)
        sig = (-(P / P.shift(5) - 1)).where(E)
        cls = pd.Series({t: C.BY_TICKER[t].group for t in u})
        dates = weekly_dates(P.index)
        rows = {}
        for d in dates:
            s, v = sig.loc[d].dropna(), vol.loc[d]
            w = pd.Series(0.0, index=u)
            used = 0
            for _, tk in cls.groupby(cls):
                tk = [t for t in tk.index if t in s.index]  # type: ignore[assignment]  # loop variable rebound from Series to list
                if len(tk) < 4:
                    continue
                x = s[tk] - s[tk].mean()
                x = x / v[tk]
                if x.abs().sum() <= 0:
                    continue
                w[tk] = x / x.abs().sum()  # type: ignore[assignment,index]  # pandas-stubs: Series setitem with list key
                used += 1
            if used:
                rows[d] = w / used
        W = pd.DataFrame(rows).T.reindex(columns=u) if rows else pd.DataFrame(columns=u, dtype=float)
        return cov_scale(W, R, 0.10, 3.0)


class RiskParity(Sleeve):
    name, label = "risk_parity", "Defensive risk parity across asset classes"
    CLASSES = {"equity": ["SPY", "EFA", "EEM", "VNQ"], "bonds": ["IEF", "TLT", "LQD"],
               "real": ["TIP", "GLD", "DBC"]}

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = [t for g in self.CLASSES.values() for t in g if t in mkt.adj.columns]
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        vol = vol_ann(R, 126)
        dates = month_ends(P.index)
        rows = {}
        for d in dates:
            w = pd.Series(0.0, index=u)
            for tk in self.CLASSES.values():
                tk = [t for t in tk if t in u and E.loc[d, t]]
                if not tk or vol.loc[d, tk].isna().any():  # type: ignore[index,union-attr]  # pandas-stubs: .loc[label, list] typed as a scalar union
                    continue
                iv = 1.0 / vol.loc[d, tk]  # type: ignore[index,operator]  # pandas-stubs: .loc[label, list] typed as a scalar union
                wc = iv / iv.sum()  # type: ignore[union-attr]  # pandas-stubs: .loc[label, list] typed as a scalar union
                Rc = R.loc[:d, tk].tail(126).fillna(0.0)
                cv = Rc.cov().to_numpy() * ANN
                sc = float(np.sqrt(max(wc.to_numpy() @ cv @ wc.to_numpy(), 1e-12)))
                w[tk] = wc / sc  # type: ignore[assignment,index]  # pandas-stubs: Series setitem with list key; equal risk budget per class (class vol normalised to 1)
            if (w != 0).any():
                rows[d] = w
        W = pd.DataFrame(rows).T.reindex(columns=u) if rows else pd.DataFrame(columns=u, dtype=float)
        return cov_scale(W, R, 0.08, 2.5)


class FxCarryValue(Sleeve):
    name, label = "fx_carry_value", "FX carry + value (5y reversal proxy) on six USD crosses"

    def targets(self, mkt: Market) -> pd.DataFrame:
        etf = {a.ccy: a.ticker for a in C.UNIVERSE if a.carry == "fx" and a.ccy != "USD"}
        ccys = list(etf)
        u = [etf[c] for c in ccys]
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        vol = vol_ann(R)
        rf = mkt.macro["rf"]
        carry = pd.DataFrame({c: mkt.macro["fx"][c] - rf for c in ccys})
        value = pd.DataFrame({c: -np.log(mkt.spot[c] / mkt.spot[c].shift(1260)) for c in ccys})
        dates = month_ends(P.index)
        def z(x):
            return (x - x.mean()) / x.std() if x.notna().sum() >= 4 and x.std() > 0 else x * np.nan

        rows = {}
        for d in dates:
            sc = 0.5 * z(carry.loc[d]) + 0.5 * z(value.loc[d])
            ok = [c for c in ccys if E.loc[d, etf[c]] and np.isfinite(sc.get(c, np.nan))]
            if len(ok) < 4:
                continue
            s = sc[ok] - sc[ok].mean()
            w = pd.Series(0.0, index=u)
            x = s.rename(etf) / vol.loc[d, [etf[c] for c in ok]]  # type: ignore[index]  # pandas-stubs: .loc[label, list] typed as a scalar union
            w[x.index] = x / x.abs().sum()
            rows[d] = w
        W = pd.DataFrame(rows).T.reindex(columns=u) if rows else pd.DataFrame(columns=u, dtype=float)
        return cov_scale(W, R, 0.08, 2.0)


class VixCarry(Sleeve):
    name, label = "vix_carry", "VIX term-structure short-vol (SVXY) with regime filters"
    SIZE, RATIO, VIXMAX, DD5, DELAY = 0.20, 0.92, 25.0, -0.10, 10

    def targets(self, mkt: Market) -> pd.DataFrame:
        if "SVXY" not in mkt.adj.columns:
            return pd.DataFrame(columns=["SVXY"], dtype=float)
        px = mkt.adj["SVXY"]
        ratio = mkt.vix / mkt.vix3m
        ret5 = px / px.shift(5) - 1
        ok = (ratio < self.RATIO) & (mkt.vix < self.VIXMAX) & (ret5 > self.DD5) & px.notna()
        have = ratio.notna() & ret5.notna()
        on, wait, rows = False, 0, {}
        for d in px.index[have.to_numpy()]:
            if wait > 0:
                wait -= 1
                cur = False
            else:
                cur = bool(ok.loc[d])
                if on and not cur:
                    wait = self.DELAY
            on = cur
            rows[d] = self.SIZE if cur else 0.0
        return pd.DataFrame({"SVXY": pd.Series(rows)}).sort_index()


def all_sleeves() -> list[Sleeve]:
    return [TsTrend(), VixCarry(), StReversal(), RiskParity(), FxCarryValue()]


EXTRA: dict[str, Sleeve] = {}   # user strategies registered through benchfolio.register_strategy


def by_name(name: str) -> Sleeve:
    if name in EXTRA:
        return EXTRA[name]
    from .sleeves2 import round2_sleeves
    from .sleeves3 import round3_sleeves, round4_sleeves
    from .sleeves5 import round5_sleeves
    return {s.name: s for s in all_sleeves() + round2_sleeves() + round3_sleeves() + round4_sleeves() + round5_sleeves()}[name]
