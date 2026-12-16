"""Round-3 sleeves (protocols/round3/README.md). One frozen literature-default configuration each."""
from __future__ import annotations

from typing import cast

import numpy as np
import pandas as pd

from .. import config as C
from .market import Market
from .sleeves import Sleeve, cov_scale, eligible, month_ends, vol_ann, weekly_dates

SMA = 210


def _have(mkt, cols):
    return all(c in mkt.adj.columns for c in cols)


def _rows(d_list, build, cols):
    rows = {d: w for d in d_list if (w := build(d)) is not None}
    return pd.DataFrame(rows).T.reindex(columns=cols) if rows else pd.DataFrame(columns=cols, index=pd.DatetimeIndex([]), dtype=float)


class DualMom(Sleeve):
    name, label = "dual_mom", "Dual momentum GEM (SPY/EFA vs cash, else AGG), monthly"

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = ["SPY", "EFA", "AGG"]
        P = mkt.adj[cols]
        r12 = P / P.shift(252) - 1
        cash = mkt.rf_daily.rolling(252, min_periods=252).sum()
        E = eligible(P)

        def b(d):
            if not E.loc[d].all() or pd.isna(cash.loc[d]):
                return None
            w = pd.Series(0.0, index=cols)
            best = "SPY" if r12.loc[d, "SPY"] >= r12.loc[d, "EFA"] else "EFA"
            w[best if r12.loc[d, best] > cash.loc[d] else "AGG"] = 1.0
            return w
        return _rows(month_ends(P.index), b, cols)


class FaberGtaa(Sleeve):
    name, label = "faber_gtaa", "Faber GTAA: 5 assets, 10-month SMA filter, monthly"

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = ["SPY", "EFA", "IEF", "DBC", "VNQ"]
        P = mkt.adj[cols]
        up = (P.rolling(SMA, min_periods=SMA).mean() < P)
        ok = P.rolling(SMA, min_periods=SMA).mean().notna().all(axis=1)
        d = month_ends(P.index)
        W = up.loc[d].astype(float) * 0.20
        return W.loc[ok.loc[d]]


def _beta(R, y, m, window=252, minp=200):
    return 0.5 * (R[y].rolling(window, min_periods=minp).cov(R[m]) / R[m].rolling(window, min_periods=minp).var()) + 0.5


class QualitySpread(Sleeve):
    name, label = "quality_spread", "Quality minus market (QUAL vs SPY, beta-neutral), monthly"

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = ["QUAL", "SPY"]
        if not _have(mkt, cols):
            return pd.DataFrame(columns=cols, dtype=float)
        P, R = mkt.adj[cols], mkt.rets[cols]
        E = eligible(P)
        beta = _beta(R, "QUAL", "SPY")

        def b(d):
            if not E.loc[d].all() or pd.isna(beta.loc[d]):
                return None
            return pd.Series({"QUAL": 1.0, "SPY": -float(beta.loc[d])})
        return cov_scale(_rows(month_ends(P.index), b, cols), R, 0.10, 3.0)


class _SpreadTrend(Sleeve):
    A = B = ""

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = [self.A, self.B]
        if not _have(mkt, cols):
            return pd.DataFrame(columns=cols, dtype=float)
        P, R = mkt.adj[cols], mkt.rets[cols]
        ratio = P[self.A] / P[self.B]
        sma = ratio.rolling(SMA, min_periods=SMA).mean()
        E = eligible(P)

        def b(d):
            if not E.loc[d].all() or pd.isna(sma.loc[d]):
                return None
            s = 1.0 if ratio.loc[d] > sma.loc[d] else -1.0
            return pd.Series({self.A: s, self.B: -s})
        return cov_scale(_rows(month_ends(P.index), b, cols), R, 0.10, 3.0)


class SizeTrend(_SpreadTrend):
    name, label, A, B = "size_trend", "Size factor momentum: IWM/SPY ratio vs 10m SMA", "IWM", "SPY"


class ValueTrend(_SpreadTrend):
    name, label, A, B = "value_trend", "Value factor momentum: IWD/IWF ratio vs 10m SMA", "IWD", "IWF"


class EmDmMom(Sleeve):
    name, label = "em_dm_mom", "EM vs DM relative 12-1 momentum (EEM vs EFA), monthly"

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = ["EEM", "EFA"]
        P, R = mkt.adj[cols], mkt.rets[cols]
        mom = P.shift(21) / P.shift(252) - 1
        E = eligible(P)

        def b(d):
            if not E.loc[d].all() or mom.loc[d].isna().any():
                return None
            s = 1.0 if mom.loc[d, "EEM"] >= mom.loc[d, "EFA"] else -1.0
            return pd.Series({"EEM": s, "EFA": -s})
        return cov_scale(_rows(month_ends(P.index), b, cols), R, 0.10, 3.0)


class GoldReal(Sleeve):
    name, label = "gold_real", "Gold long when real yields are falling (63d change in 10y TIPS yield < 0), weekly"

    def targets(self, mkt: Market) -> pd.DataFrame:
        if "real10" not in mkt.macro or "GLD" not in mkt.adj.columns:
            return pd.DataFrame(columns=["GLD"], dtype=float)
        P, R = mkt.adj[["GLD"]], mkt.rets[["GLD"]]
        ry = mkt.macro["real10"].reindex(P.index)
        falling = (ry - ry.shift(63)) < 0
        vol = vol_ann(R)["GLD"]
        w = (0.10 / vol).clip(upper=1.0).where(falling & ry.shift(63).notna() & eligible(P)["GLD"], 0.0)
        w = w.loc[w.index.isin(weekly_dates(P.index))]
        return w.dropna().to_frame("GLD")


class CurveSlope(Sleeve):
    name, label = "curve_slope", "Curve factor momentum: steepener/flattener on SHY vs IEF (monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = ["SHY", "IEF"]
        cv = mkt.macro["curve"]
        if not _have(mkt, cols) or 10 not in cv.columns or 2 not in cv.columns:
            return pd.DataFrame(columns=cols, dtype=float)
        P, R = mkt.adj[cols], mkt.rets[cols]
        slope = cv[10] - cv[2]
        chg = slope - slope.shift(63)
        k = C.BY_TICKER["IEF"].p2 / C.BY_TICKER["SHY"].p2
        E = eligible(P)

        def b(d):
            if not E.loc[d].all() or pd.isna(chg.loc[d]):
                return None
            s = 1.0 if chg.loc[d] > 0 else -1.0
            return pd.Series({"SHY": s * k, "IEF": -s})
        return cov_scale(_rows(month_ends(P.index), b, cols), R, 0.10, 3.0)


class CreditTrend(Sleeve):
    name, label = "credit_trend", "Credit timing: long HYG / short IEF (duration hedge) when HYG > 10m SMA, monthly"

    def targets(self, mkt: Market) -> pd.DataFrame:
        cols = ["HYG", "IEF"]
        P, R = mkt.adj[cols], mkt.rets[cols]
        sma = P["HYG"].rolling(SMA, min_periods=SMA).mean()
        E = eligible(P)
        h = 4.0 / C.BY_TICKER["IEF"].p2

        def b(d):
            if not E.loc[d].all() or pd.isna(sma.loc[d]):
                return None
            on = P.loc[d, "HYG"] > sma.loc[d]
            return pd.Series({"HYG": 1.0 if on else 0.0, "IEF": -h if on else 0.0})
        return cov_scale(_rows(month_ends(P.index), b, cols), R, 0.10, 3.0)


class CryptoXs(Sleeve):
    name, label = "crypto_xs", "Cross-sectional crypto momentum (28d, long 2 / short 2, weekly)"
    COINS = ["BTC-USD", "ETH-USD", "LTC-USD", "XRP-USD", "DOGE-USD", "ADA-USD", "BNB-USD"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = [c for c in self.COINS if c in mkt.adj.columns]
        P, R = mkt.adj[u], mkt.rets[u]
        have = P.notna().cumsum() >= 90
        mom = P / P.shift(28) - 1

        def b(d):
            ok = [c for c in u if have.loc[d, c] and pd.notna(mom.loc[d, c])]
            if len(ok) < 5:
                return None
            s = mom.loc[d, ok].sort_values()
            w = pd.Series(0.0, index=u)
            w[s.index[-2:]] = 0.5
            w[s.index[:2]] = -0.5
            return w
        return cov_scale(_rows(weekly_dates(P.index), b, u), R, 0.10, 2.0)


class VixVolScaled(Sleeve):
    name, label = "vix_volscaled", "Short-vol (SVXY) in contango with weight min(0.30, 3/VIX), no drawdown exit"

    def targets(self, mkt: Market) -> pd.DataFrame:
        if "SVXY" not in mkt.adj.columns:
            return pd.DataFrame(columns=["SVXY"], dtype=float)
        vix, v3 = mkt.vix, mkt.vix3m
        have = mkt.adj["SVXY"].notna() & vix.notna() & v3.notna()
        w = (3.0 / vix).clip(upper=0.30).where(vix < v3, 0.0)
        return w.loc[have].to_frame("SVXY")


class PairsRev(Sleeve):
    name, label = "pairs_rev", "Pairs reversion on economic twins (z-score 126d, enter 2, exit 0.5, timeout 40d)"
    PAIRS = [("EWA", "EWC"), ("EWG", "EWU"), ("GLD", "SLV")]

    def targets(self, mkt: Market) -> pd.DataFrame:
        pairs = [p for p in self.PAIRS if _have(mkt, p)]
        u = sorted({t for p in pairs for t in p})
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        rows = {}
        pos = {p: 0 for p in pairs}
        age = {p: 0 for p in pairs}
        z = {}
        for p in pairs:
            lr = cast("pd.Series", np.log(P[p[0]] / P[p[1]]))
            z[p] = (lr - lr.rolling(126, min_periods=126).mean()) / lr.rolling(126, min_periods=126).std()
        for d in P.index:
            w = pd.Series(0.0, index=u)
            for p in pairs:
                zz = z[p].loc[d]
                if pd.isna(zz) or not (E.loc[d, p[0]] and E.loc[d, p[1]]):
                    pos[p], age[p] = 0, 0
                    continue
                if pos[p] != 0:
                    age[p] += 1
                    if abs(zz) < 0.5 or age[p] > 40:
                        pos[p], age[p] = 0, 0
                if pos[p] == 0 and abs(zz) > 2.0:
                    pos[p], age[p] = (-1 if zz > 0 else 1), 0       # z>0: first leg rich -> short A, long B
                w[p[0]] += 0.5 * pos[p] / len(pairs)
                w[p[1]] -= 0.5 * pos[p] / len(pairs)
            if (w != 0).any() or any(v != 0 for v in pos.values()):
                rows[d] = w
        W = pd.DataFrame(rows).T.reindex(columns=u) if rows else pd.DataFrame(columns=u, dtype=float)
        return cov_scale(W, R, 0.10, 3.0)


def round3_sleeves() -> list[Sleeve]:
    return [DualMom(), FaberGtaa(), QualitySpread(), SizeTrend(), ValueTrend(), EmDmMom(), GoldReal(), CurveSlope(),
            CreditTrend(), CryptoXs(), VixVolScaled(), PairsRev()]


class TailHedge(Sleeve):
    name, label = "tail_hedge", "Constant long volatility (VIXY at +5% of NAV, monthly): expected negative carry, crisis diversifier"

    def targets(self, mkt: Market) -> pd.DataFrame:
        if "VIXY" not in mkt.adj.columns:
            return pd.DataFrame(columns=["VIXY"], dtype=float)
        P = mkt.adj[["VIXY"]]
        d = [x for x in month_ends(P.index) if pd.notna(P.loc[x, "VIXY"]) and P["VIXY"].loc[:x].notna().sum() >= 21]
        return pd.DataFrame({"VIXY": 0.05}, index=pd.DatetimeIndex(d))


def round4_sleeves() -> list[Sleeve]:
    return [TailHedge()]
