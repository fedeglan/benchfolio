"""Round-5 catalogue: 32 further classic strategies plus asset-class trend variants.

Every strategy uses literature-default parameters, fixed in code and in prereg/round5/README.md; nothing is fitted or tuned.
Decision rows at date d use only data dated <= d (tests truncate and shock the future for every registered strategy).
New sleeves are scaled with `cov_scale` to a 10% volatility budget (gross cap 2) so that combiners see comparable risk units.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from dateutil.easter import easter
from pandas.tseries.holiday import (AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr,
                                    USMemorialDay, USPresidentsDay, USThanksgivingDay, nearest_workday)

from .. import config as C
from .market import Market
from .sleeves import Sleeve, cov_scale, eligible, month_ends, vol_ann, weekly_dates

TARGET, GROSS = 0.10, 2.0
CASH_VOL_MIN = 100


def _have(mkt: Market, cols) -> bool:
    return all(c in mkt.adj.columns for c in cols)


def _avail(mkt: Market, cols) -> list[str]:
    return [c for c in cols if c in mkt.adj.columns]


def _build(dates, fn, cols) -> pd.DataFrame:
    rows = {d: w for d in dates if (w := fn(d)) is not None}
    return pd.DataFrame(rows).T.reindex(columns=cols).fillna(0.0) if rows else pd.DataFrame(columns=cols)


def _scaled(W: pd.DataFrame, R: pd.DataFrame, gross: float = GROSS) -> pd.DataFrame:
    return cov_scale(W, R, TARGET, gross) if len(W) else W


def _rank_ls(score: pd.DataFrame, E: pd.DataFrame, cols, n_leg: int, dates) -> pd.DataFrame:
    """Long the n_leg highest scores, short the n_leg lowest, equal weight; asset eligible and score finite."""
    def fn(d):
        ok = [t for t in cols if bool(E.loc[d, t]) and pd.notna(score.loc[d, t])]
        if len(ok) < 2 * n_leg:
            return None
        s = score.loc[d, ok].sort_values()
        w = pd.Series(0.0, index=cols)
        w[s.index[-n_leg:]] = 1.0 / n_leg
        w[s.index[:n_leg]] = -1.0 / n_leg
        return w
    return _build(dates, fn, cols)


def _mom(P, look=252, skip=21):
    return P.shift(skip) / P.shift(look) - 1


# ------------------------------------------------------------------ NYSE calendar (rule-based, known in advance)
class _NyseCal(AbstractHolidayCalendar):
    rules = [Holiday("NewYear", month=1, day=1, observance=nearest_workday), USMartinLutherKingJr, USPresidentsDay, GoodFriday,
             USMemorialDay, Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
             Holiday("July4", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay,
             Holiday("Christmas", month=12, day=25, observance=nearest_workday)]


def nyse_holidays(start="1999-01-01", end="2035-12-31") -> pd.DatetimeIndex:
    return _NyseCal().holidays(start, end)


def _cbd() -> pd.offsets.CustomBusinessDay:
    return pd.offsets.CustomBusinessDay(holidays=nyse_holidays())


# ------------------------------------------------------------------ trend
class TsMom(Sleeve):
    """Time-series momentum (Moskowitz-Ooi-Pedersen 2012): sign of the 12-month return, equal risk per asset, monthly."""
    name, label = "tsmom_12m", "Time-series momentum, sign of 12-month return, equal risk per asset (monthly)"
    groups: tuple | None = None
    look = 252

    def _cols(self, mkt):
        u = [t for t in C.TICKERS if t in mkt.adj.columns]
        return [t for t in u if self.groups is None or C.BY_TICKER[t].group in self.groups]

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = self._cols(mkt)
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        sig = np.sign(P / P.shift(self.look) - 1).where(E)
        N = E.sum(axis=1).replace(0, np.nan)
        raw = (sig * TARGET / vol_ann(R)).div(N, axis=0)
        W = raw.loc[raw.index.isin(month_ends(P.index))].dropna(how="all").fillna(0.0)
        return _scaled(W, R, 3.0)


def _trend_variant(nm, groups, label):
    return type(f"Trend_{nm}", (TsMom,), {"name": nm, "label": label, "groups": groups})


TrendEquity = _trend_variant("trend_equity", ("equity",), "12-month time-series momentum, equities only")
TrendBonds = _trend_variant("trend_bonds", ("bond",), "12-month time-series momentum, bonds only")
TrendCommodity = _trend_variant("trend_commodity", ("commodity",), "12-month time-series momentum, commodities only")
TrendFx = _trend_variant("trend_fx", ("fx",), "12-month time-series momentum, currencies only")


class _TrendBase(Sleeve):
    def _sig(self, P: pd.DataFrame) -> pd.DataFrame:  # pragma: no cover
        raise NotImplementedError

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = [t for t in C.TICKERS if t in mkt.adj.columns]
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        sig = self._sig(P).where(E)
        N = E.sum(axis=1).replace(0, np.nan)
        raw = (sig * TARGET / vol_ann(R)).div(N, axis=0)
        W = raw.loc[raw.index.isin(weekly_dates(P.index))].dropna(how="all").fillna(0.0)
        return _scaled(W, R, 3.0)


class Donchian(_TrendBase):
    """Donchian channel breakout (Turtle-style): long above the prior 100-day high, short below the prior 100-day low, hold otherwise."""
    name, label = "donchian_breakout", "Donchian 100-day channel breakout, long/short, weekly"
    N = 100

    def _sig(self, P):
        hi, lo = P.shift(1).rolling(self.N).max(), P.shift(1).rolling(self.N).min()
        raw = pd.DataFrame(np.where(P > hi, 1.0, np.where(P < lo, -1.0, np.nan)), index=P.index, columns=P.columns)
        return raw.ffill().where(hi.notna())


class MaCross(_TrendBase):
    """Moving-average crossover (Brock-Lakonishok-LeBaron 1992): sign of SMA(50) minus SMA(200)."""
    name, label = "ma_crossover", "SMA 50/200 crossover, long/short, weekly"

    def _sig(self, P):
        a, b = P.rolling(50).mean(), P.rolling(200).mean()
        return np.sign(a - b).where(b.notna())


class MacdTrend(_TrendBase):
    """MACD trend (Baz et al. 2015): average sign of EMA(S)-EMA(L) over (8,24), (16,48), (32,96)."""
    name, label = "macd_trend", "MACD (8,24)/(16,48)/(32,96) average sign, long/short, weekly"

    def _sig(self, P):
        s = sum(np.sign(P.ewm(span=a, adjust=False, min_periods=b).mean() - P.ewm(span=b, adjust=False, min_periods=b).mean())
                for a, b in [(8, 24), (16, 48), (32, 96)]) / 3.0
        return s


# ------------------------------------------------------------------ cross-sectional momentum, reversal and value
COUNTRIES = ["EWJ", "EWG", "EWU", "EWA", "EWC", "EWH", "EWZ", "EWY", "EWT", "FXI", "INDA", "EWW"] + C.COUNTRIES5
FACTORS = ["IWD", "IWF", "IWM", "IWN", "IWO", "IWS", "IWP", "QUAL", "MTUM", "USMV", "VLUE", "VYM"]
BONDS = ["SHY", "IEI", "IEF", "TLT", "TIP", "AGG", "BWX", "LQD", "HYG", "EMB", "MBB"]
FXETF = ["FXE", "FXY", "FXB", "FXA", "FXC", "FXF"]
CMD = ["GLD", "SLV", "USO", "UNG", "DBA", "DBB", "DBC", "GDX"]
SECT = C.SECTORS + ["XLRE"]


class _XS(Sleeve):
    tickers: list = []
    n_leg = 3
    sign = 1.0
    look, skip = 252, 21
    cap = GROSS

    def score(self, P: pd.DataFrame, R: pd.DataFrame) -> pd.DataFrame:
        return self.sign * _mom(P, self.look, self.skip)

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = _avail(mkt, self.tickers)
        if len(u) < 2 * self.n_leg:
            return pd.DataFrame(columns=u)
        P, R = mkt.adj[u], mkt.rets[u]
        W = _rank_ls(self.score(P, R), eligible(P), u, self.n_leg, month_ends(P.index))
        return _scaled(W, R, self.cap)


def _xs(nm, label, tickers, n_leg, **kw):
    return type(f"XS_{nm}", (_XS,), {"name": nm, "label": label, "tickers": tickers, "n_leg": n_leg, **kw})


CountryMom = _xs("country_mom", "Country equity momentum, 22 country ETFs, 12-1, long 4 / short 4 (monthly)", COUNTRIES, 4)
FactorMom = _xs("factor_mom", "Factor momentum, 12 style ETFs, 12-1, long 3 / short 3 (monthly)", FACTORS, 3)
BondMom = _xs("bond_mom", "Bond momentum, 11 bond ETFs, 12-1, long 3 / short 3 (monthly)", BONDS, 3)
FxMom = _xs("fx_mom", "Currency momentum, 6 currency ETFs, 12-1, long 2 / short 2 (monthly)", FXETF, 2)
CountryValue = _xs("country_value", "Country value proxy: long-term reversal (return from t-60m to t-12m), long 4 / short 4", COUNTRIES, 4,
                   sign=-1.0, look=1260, skip=252)
FxValue = _xs("fx_value", "Currency value proxy: 5-year reversal, long 2 / short 2", FXETF, 2, sign=-1.0, look=1260, skip=252)
CommodityValue = _xs("cmdty_value", "Commodity value proxy: 5-year reversal, long 2 / short 2", CMD, 2, sign=-1.0, look=1260, skip=252)
SectorValue = _xs("sector_value", "Sector value proxy: 5-year reversal (De Bondt-Thaler), long 3 / short 3", SECT, 3,
                  sign=-1.0, look=1260, skip=252)


class AssetClassMom(Sleeve):
    """Asset-class momentum (Asness-Moskowitz-Pedersen 2013): within each class rank 12-1 and go long the top third, short the bottom third."""
    name, label = "asset_class_mom", "Cross-asset momentum within equity, bond, commodity and FX classes, top/bottom third (monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = [t for t in C.TICKERS if t in mkt.adj.columns]
        P, R = mkt.adj[u], mkt.rets[u]
        E, mom = eligible(P), _mom(P)
        grp = pd.Series({t: C.BY_TICKER[t].group for t in u})

        def fn(d):
            w, used = pd.Series(0.0, index=u), 0
            for g, tk in grp.groupby(grp):
                ok = [t for t in tk.index if bool(E.loc[d, t]) and pd.notna(mom.loc[d, t])]
                k = len(ok) // 3
                if k < 1 or len(ok) < 4:
                    continue
                s = mom.loc[d, ok].sort_values()
                w[s.index[-k:]] += 1.0 / k
                w[s.index[:k]] -= 1.0 / k
                used += 1
            return w / used if used else None
        return _scaled(_build(month_ends(P.index), fn, u), R)


class ResidualMom(Sleeve):
    """Residual momentum (Blitz-Huij-Martens 2011): 12-1 return net of the market beta (252d regression on SPY), SPDR sectors."""
    name, label = "residual_mom", "Residual (market-neutral) sector momentum, 12-1, long 3 / short 3 (monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = _avail(mkt, SECT)
        if "SPY" not in mkt.adj.columns or len(u) < 6:
            return pd.DataFrame(columns=u)
        P, R = mkt.adj[u], mkt.rets[u]
        m = mkt.rets["SPY"]
        beta = R.rolling(252, min_periods=200).cov(m).div(m.rolling(252, min_periods=200).var(), axis=0)
        res = R - beta.mul(m, axis=0)
        score = res.shift(21).rolling(231, min_periods=200).sum()
        return _scaled(_rank_ls(score, eligible(P), u, 3, month_ends(P.index)), R)


class LowVolSector(Sleeve):
    name, label = "low_vol_sector", "Low-volatility anomaly: long 3 lowest-vol sectors, short 3 highest (252d vol, monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = _avail(mkt, SECT)
        P, R = mkt.adj[u], mkt.rets[u]
        vol = R.rolling(252, min_periods=200).std()
        return _scaled(_rank_ls(-vol, eligible(P), u, 3, month_ends(P.index)), R)


class BabCountry(Sleeve):
    """Betting against beta (Frazzini-Pedersen 2014) on country ETFs: long low-beta half levered to beta 1, short high-beta half de-levered to beta 1."""
    name, label = "bab_country", "BAB on 22 country ETFs (beta to SPY, 252d), beta-neutral (monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = _avail(mkt, COUNTRIES)
        if "SPY" not in mkt.adj.columns or len(u) < 6:
            return pd.DataFrame(columns=u)
        P, R = mkt.adj[u], mkt.rets[u]
        m = mkt.rets["SPY"]
        beta = R.rolling(252, min_periods=200).cov(m).div(m.rolling(252, min_periods=200).var(), axis=0)
        E = eligible(P)

        def fn(d):
            ok = [t for t in u if bool(E.loc[d, t]) and pd.notna(beta.loc[d, t]) and beta.loc[d, t] > 0.05]
            if len(ok) < 6:
                return None
            b = beta.loc[d, ok]
            z = b.rank() - b.rank().mean()
            lo, hi = z[z < 0], z[z > 0]
            wl, wh = (-lo) / (-lo).sum(), hi / hi.sum()
            w = pd.Series(0.0, index=u)
            w[wl.index] = wl / b[wl.index].mul(wl).sum() * 1.0   # beta of the long leg = 1
            w[wh.index] = -wh / b[wh.index].mul(wh).sum() * 1.0
            return w
        return _scaled(_build(month_ends(P.index), fn, u), R)


class MinVariance(Sleeve):
    """Long-only global minimum variance (Clarke-de Silva-Thorley 2006) over 10 broad ETFs, 252d covariance shrunk 20% to its diagonal."""
    name, label = "min_variance", "Long-only minimum variance over 10 broad ETFs, 252d covariance (monthly)"
    T = ["SPY", "EFA", "EEM", "IEF", "TLT", "TIP", "LQD", "GLD", "DBC", "VNQ"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        from scipy.optimize import minimize
        u = _avail(mkt, self.T)
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)

        def fn(d):
            ok = [t for t in u if bool(E.loc[d, t])]
            if len(ok) < 5:
                return None
            X = R.loc[:d, ok].tail(252).dropna()
            if len(X) < 200:
                return None
            S = X.cov().to_numpy() * 252
            S = 0.8 * S + 0.2 * np.diag(np.diag(S))
            n = len(ok)
            r = minimize(lambda w: w @ S @ w, np.full(n, 1 / n), jac=lambda w: 2 * S @ w, bounds=[(0, 0.4)] * n,
                         constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}], method="SLSQP")
            return pd.Series(r.x, index=ok).reindex(u).fillna(0.0)
        return _scaled(_build(month_ends(P.index), fn, u), R)


# ------------------------------------------------------------------ volatility
class VolManagedSpy(Sleeve):
    """Volatility-managed equity (Moreira-Muir 2017): SPY scaled by 10% / trailing 21-day realised volatility, cap 2x, monthly."""
    name, label = "vol_managed_spy", "Volatility-managed S&P 500 (10% / 21d realised vol, cap 2x, monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        P, R = mkt.adj[["SPY"]], mkt.rets[["SPY"]]
        rv = R["SPY"].rolling(21, min_periods=18).std() * np.sqrt(252)
        w = (TARGET / rv.clip(lower=0.04)).clip(upper=2.0).where(eligible(P)["SPY"])
        return w.loc[w.index.isin(month_ends(P.index))].dropna().to_frame("SPY")


class VrpTermStructure(Sleeve):
    """VIX term structure timing: long SPY while VIX3M > VIX (contango, positive variance risk premium), flat otherwise; weekly."""
    name, label = "vrp_term_structure", "Long SPY when the VIX curve is in contango (VIX3M > VIX), weekly"

    def targets(self, mkt: Market) -> pd.DataFrame:
        P = mkt.adj[["SPY"]]
        on = ((mkt.vix3m > mkt.vix) & mkt.vix.notna() & mkt.vix3m.notna()).astype(float)
        w = (on * 1.0).where(eligible(P)["SPY"] & mkt.vix3m.notna())
        return w.loc[w.index.isin(weekly_dates(P.index))].dropna().to_frame("SPY")


# ------------------------------------------------------------------ seasonality
def _prior_state(P: pd.DataFrame, f) -> pd.Series:
    return pd.Series([f(d) for d in P.index], index=P.index, dtype=float)


class Halloween(Sleeve):
    """Halloween / sell in May (Bouman-Jacobsen 2002): long SPY from the end of October to the end of April."""
    name, label = "halloween", "Long SPY from end-October to end-April (Halloween indicator), monthly"

    def targets(self, mkt: Market) -> pd.DataFrame:
        P = mkt.adj[["SPY"]]
        d = month_ends(P.index)
        w = pd.Series([1.0 if x.month in (10, 11, 12, 1, 2, 3) else 0.0 for x in d], index=d)
        return w[eligible(P)["SPY"].reindex(d).to_numpy()].to_frame("SPY")


class JanuarySize(Sleeve):
    name, label = "january_size", "January small-cap effect: long IWM / short SPY during January (Keim 1983)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        P, R = mkt.adj[["IWM", "SPY"]], mkt.rets[["IWM", "SPY"]]
        E = eligible(P)
        d = [x for x in month_ends(P.index) if bool(E.loc[x].all())]
        W = pd.DataFrame({"IWM": [1.0 if x.month == 12 else 0.0 for x in d], "SPY": [-1.0 if x.month == 12 else 0.0 for x in d]}, index=d)
        return W


class SellInMaySectors(Sleeve):
    """Sector sell-in-May (Jacobsen-Visaltanachoti 2009): November-April long cyclical sectors, short defensive sectors; flat otherwise."""
    name, label = "sell_in_may_sectors", "Nov-Apr long cyclical (XLY,XLI,XLB,XLK) / short defensive (XLP,XLU,XLV) sectors"
    CYC, DEF = ["XLY", "XLI", "XLB", "XLK"], ["XLP", "XLU", "XLV"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = self.CYC + self.DEF
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)

        def fn(d):
            if not bool(E.loc[d].all()):
                return None
            on = d.month in (10, 11, 12, 1, 2, 3)
            w = pd.Series(0.0, index=u)
            if on:
                w[self.CYC] = 1.0 / len(self.CYC)
                w[self.DEF] = -1.0 / len(self.DEF)
            return w
        return _scaled(_build(month_ends(P.index), fn, u), R)


class PreHoliday(Sleeve):
    """Pre-holiday effect (Ariel 1990; Lakonishok-Smidt 1988): long SPY on the trading day before each NYSE holiday."""
    name, label = "pre_holiday", "Long SPY on the trading day before NYSE holidays"

    def targets(self, mkt: Market) -> pd.DataFrame:
        P = mkt.adj[["SPY"]]
        cb = _cbd()
        hol = nyse_holidays()
        rows = {}
        for h in hol:
            p = h - cb          # last trading day before the holiday
            q = p - cb          # decide at the close before it; flat again at the pre-holiday close
            if q >= P.index[0] and p <= P.index[-1]:
                rows[q], rows[p] = 1.0, 0.0
        s = pd.Series(rows).sort_index()
        s = s[s.index.isin(P.index) & eligible(P)["SPY"].reindex(s.index).fillna(False).to_numpy()]
        return s.to_frame("SPY")


class SantaClaus(Sleeve):
    """Santa Claus rally (Hirsch): long SPY over the last 5 trading days of December and the first 2 of January."""
    name, label = "santa_claus", "Long SPY over the last 5 trading days of December and first 2 of January"

    def targets(self, mkt: Market) -> pd.DataFrame:
        P = mkt.adj[["SPY"]]
        cb = _cbd()
        rows = {}
        for y in range(P.index[0].year, P.index[-1].year + 1):
            last = pd.Timestamp(f"{y}-12-31")
            last = last if last.normalize() == (last + cb - cb) else last - cb       # last trading day of December
            first = (pd.Timestamp(f"{y + 1}-01-01") - cb) + cb                      # first trading day of January
            start = last - 4 * cb
            end = first + cb                                                         # second trading day of January
            rows[start - cb], rows[end] = 1.0, 0.0                                   # enter at the close before the window, exit at its last close
        s = pd.Series(rows).sort_index()
        s = s[(s.index >= P.index[0]) & (s.index <= P.index[-1]) & s.index.isin(P.index)]
        return s.to_frame("SPY")


# ------------------------------------------------------------------ tactical allocation
def _m13612(P: pd.DataFrame) -> pd.DataFrame:
    r = lambda k: P / P.shift(k) - 1
    return (12 * r(21) + 4 * r(63) + 2 * r(126) + r(252)) / 19.0


def _static(cols_w: dict, nm: str, lab: str, note: str = ""):
    class Static(Sleeve):
        name, label = nm, lab

        def targets(self, mkt: Market) -> pd.DataFrame:
            cols = list(cols_w)
            if not _have(mkt, cols):
                return pd.DataFrame(columns=cols)
            P, R = mkt.adj[cols], mkt.rets[cols]
            E = eligible(P)
            d = [x for x in month_ends(P.index) if bool(E.loc[x].all())]
            W = pd.DataFrame({c: [cols_w[c]] * len(d) for c in cols}, index=d)
            return _scaled(W, R)
    Static.__name__ = f"Static_{nm}"
    Static.__doc__ = note
    return Static


PermanentPortfolio = _static({"SPY": 0.25, "TLT": 0.25, "GLD": 0.25, "SHY": 0.25}, "permanent_portfolio",
                             "Permanent Portfolio 25% SPY / TLT / GLD / SHY, monthly rebalanced (Browne 1981)", "Browne (1981)")
AllWeather = _static({"SPY": 0.30, "TLT": 0.40, "IEF": 0.15, "GLD": 0.075, "DBC": 0.075}, "all_weather",
                     "All-weather style fixed weights 30% SPY / 40% TLT / 15% IEF / 7.5% GLD / 7.5% DBC (Dalio-style, published allocation)",
                     "Published retail all-seasons allocation")
Classic6040 = _static({"SPY": 0.60, "AGG": 0.40}, "classic_6040", "Classic 60/40 SPY/AGG, monthly rebalanced", "Static benchmark")


class Paa(Sleeve):
    """Protective Asset Allocation (Keller-Keuning 2016), protection factor a=1: top 6 of 12 by price over SMA(12m), bond fraction (N-n)/(N-n1)."""
    name, label = "paa", "Protective Asset Allocation (12 assets, momentum = price/SMA12 - 1, top 6, a=1)"
    RISKY = ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "DBC", "GLD", "TLT", "LQD", "HYG", "IEF"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = self.RISKY
        if not _have(mkt, cols):
            return pd.DataFrame(columns=cols)
        P, R = mkt.adj[cols], mkt.rets[cols]
        mom = P / P.rolling(252, min_periods=252).mean() - 1
        N, a, top = 12, 1.0, 6
        n1 = a * N / 4

        def fn(d):
            m = mom.loc[d]
            if m.isna().any():
                return None
            n = int((m > 0).sum())
            bf = min(1.0, (N - n) / (N - n1))
            w = pd.Series(0.0, index=cols)
            best = m.sort_values().index[-top:]
            w[best] += (1 - bf) / top
            w["IEF"] += bf
            return w
        return _scaled(_build(month_ends(P.index), fn, cols), R)


class Daa(Sleeve):
    """Defensive Asset Allocation (Keller-Keuning 2018): canary EEM and AGG on 13612W momentum, top 6 of 12 risky, cash = best of SHY/IEF/LQD."""
    name, label = "daa", "Defensive Asset Allocation (canary EEM+AGG, 13612W momentum, top 6 of 12)"
    RISKY = ["SPY", "IWM", "QQQ", "VNQ", "DBC", "GLD", "TLT", "HYG", "LQD", "EFA", "EEM", "EZU"]
    CASH, CANARY = ["SHY", "IEF", "LQD"], ["EEM", "AGG"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = sorted(set(self.RISKY + self.CASH + self.CANARY))
        if not _have(mkt, cols):
            return pd.DataFrame(columns=cols)
        P, R = mkt.adj[cols], mkt.rets[cols]
        m = _m13612(P)

        def fn(d):
            x = m.loc[d]
            if x.isna().any():
                return None
            cf = float(np.mean([x[c] <= 0 for c in self.CANARY]))
            w = pd.Series(0.0, index=cols)
            w[x[self.RISKY].sort_values().index[-6:]] += (1 - cf) / 6
            w[x[self.CASH].idxmax()] += cf
            return w
        return _scaled(_build(month_ends(P.index), fn, cols), R)


class Vaa(Sleeve):
    """Vigilant Asset Allocation, G4 (Keller-Keuning 2017): all four offensive assets positive on 13612W -> best offensive, else best defensive."""
    name, label = "vaa", "Vigilant Asset Allocation G4 (SPY/EFA/EEM/AGG vs LQD/IEF/SHY, 13612W)"
    OFF, DEF = ["SPY", "EFA", "EEM", "AGG"], ["LQD", "IEF", "SHY"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = self.OFF + self.DEF
        if not _have(mkt, cols):
            return pd.DataFrame(columns=cols)
        P, R = mkt.adj[cols], mkt.rets[cols]
        m = _m13612(P)

        def fn(d):
            x = m.loc[d]
            if x.isna().any():
                return None
            w = pd.Series(0.0, index=cols)
            pick = x[self.OFF].idxmax() if (x[self.OFF] > 0).all() else x[self.DEF].idxmax()
            w[pick] = 1.0
            return w
        return _scaled(_build(month_ends(P.index), fn, cols), R)


# ------------------------------------------------------------------ relative value and macro
class SectorPairs(Sleeve):
    """Pairs trading on economically paired sector ETFs (Gatev-Goetzmann-Rouwenhorst 2006 style thresholds): pairs fixed ex ante by
    economics, log-ratio z-score over 252 days, enter beyond 2 standard deviations, exit at the mean; weekly."""
    name, label = "sector_pairs", "Mean reversion on 5 fixed sector pairs (z>2 entry, exit at 0), weekly"
    PAIRS = [("XLU", "XLP"), ("XLY", "XLP"), ("XLE", "XLB"), ("XLF", "XLI"), ("XLK", "XLV")]

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = sorted({t for p in self.PAIRS for t in p})
        if not _have(mkt, cols):
            return pd.DataFrame(columns=cols)
        P, R = mkt.adj[cols], mkt.rets[cols]
        idx = P.index[P.index.isin(weekly_dates(P.index))]
        W = pd.DataFrame(0.0, index=idx, columns=cols)
        for a, b in self.PAIRS:
            lr = np.log(P[a] / P[b])
            z = ((lr - lr.rolling(252).mean()) / lr.rolling(252).std()).reindex(idx)
            pos, cur = np.zeros(len(idx)), 0
            for i, v in enumerate(z.to_numpy()):
                if np.isnan(v):
                    cur = 0
                elif cur == 0:
                    cur = -1 if v > 2 else (1 if v < -2 else 0)
                elif (cur == -1 and v <= 0) or (cur == 1 and v >= 0):
                    cur = 0
                pos[i] = cur
            W[a] += pos / len(self.PAIRS)
            W[b] -= pos / len(self.PAIRS)
        ok = eligible(P).all(axis=1).reindex(idx) & z.notna()
        return _scaled(W[ok.to_numpy()], R)


class YcEquityTiming(Sleeve):
    """Yield-curve recession signal (Estrella-Mishkin 1998): hold SPY unless the 10y-3m curve is inverted, then IEF; monthly."""
    name, label = "yc_equity_timing", "SPY unless the 10y-3m Treasury curve is inverted, then IEF (monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        cv = mkt.macro["curve"]
        cols = ["SPY", "IEF"]
        if not _have(mkt, cols) or 10 not in cv.columns or 0.25 not in cv.columns:
            return pd.DataFrame(columns=cols)
        P, R = mkt.adj[cols], mkt.rets[cols]
        slope, E = (cv[10] - cv[0.25]).reindex(P.index), eligible(P)

        def fn(d):
            if not bool(E.loc[d].all()) or pd.isna(slope.loc[d]):
                return None
            return pd.Series({"SPY": 0.0, "IEF": 1.0}) if slope.loc[d] < 0 else pd.Series({"SPY": 1.0, "IEF": 0.0})
        return _scaled(_build(month_ends(P.index), fn, cols), R)


def round5_sleeves() -> list[Sleeve]:
    cls = [TsMom, Donchian, MaCross, MacdTrend, TrendEquity, TrendBonds, TrendCommodity, TrendFx, CountryMom, AssetClassMom, FactorMom,
           ResidualMom, BondMom, FxMom, CountryValue, FxValue, CommodityValue, SectorValue, MinVariance, BabCountry, LowVolSector,
           VolManagedSpy, VrpTermStructure, Halloween, PreHoliday, JanuarySize, SellInMaySectors, SantaClaus, Paa, Daa, Vaa,
           PermanentPortfolio, AllWeather, Classic6040, SectorPairs, YcEquityTiming]
    return [c() for c in cls]
