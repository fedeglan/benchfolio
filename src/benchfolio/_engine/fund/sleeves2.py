"""Round-2 sleeves (protocols/round2/README.md). One frozen configuration each; literature defaults."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config as C
from .. import features as F
from .market import Market
from .sleeves import ANN, Sleeve, _universe, cov_scale, eligible, month_ends, sessions_of, vol_ann, weekly_dates

HORIZONS = (21, 63, 126, 252)


def blended_signal(P: pd.DataFrame, R: pd.DataFrame) -> pd.DataFrame:
    """Mean over horizons of the clipped, vol-normalised cumulative return, in [-1, 1]."""
    v = R.rolling(63, min_periods=50).std().clip(lower=0.0025)
    parts = [((P / P.shift(h) - 1) / (v * np.sqrt(h))).clip(-2, 2) / 2 for h in HORIZONS]
    return sum(parts) / len(parts)


class TsTrendV2(Sleeve):
    name, label = "ts_trend_v2", "Time-series trend, blended multi-horizon strength (weekly, vol-scaled)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = _universe(mkt)
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        sig = blended_signal(P, R).where(E)
        vol = vol_ann(R)
        N = E.sum(axis=1).replace(0, np.nan)
        raw = (sig * 0.10 / vol).div(N, axis=0)
        W = raw.loc[raw.index.isin(weekly_dates(P.index))].dropna(how="all").fillna(0.0)
        return cov_scale(W, R, 0.10, 3.0)


def _xs_rank_ls(P, R, E, tickers, n_leg, dates, lag_skip=21, look=252):
    """Cross-sectional 12-1 momentum, long top n_leg / short bottom n_leg, equal weight."""
    mom = P.shift(lag_skip) / P.shift(look) - 1
    rows = {}
    for d in dates:
        ok = [t for t in tickers if E.loc[d, t] and pd.notna(mom.loc[d, t])]
        if len(ok) < 2 * n_leg:
            continue
        s = mom.loc[d, ok].sort_values()
        w = pd.Series(0.0, index=tickers)
        w[s.index[-n_leg:]] = 1.0 / n_leg
        w[s.index[:n_leg]] = -1.0 / n_leg
        rows[d] = w
    return pd.DataFrame(rows).T.reindex(columns=tickers) if rows else pd.DataFrame(columns=tickers, dtype=float)


class SectorMom(Sleeve):
    name, label = "sector_mom", "Industry momentum, SPDR sectors (12-1, long 3 / short 3, monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = [t for t in C.SECTORS if t in mkt.adj.columns]
        P, R = mkt.adj[u], mkt.rets[u]
        W = _xs_rank_ls(P, R, eligible(P), u, 3, month_ends(P.index))
        return cov_scale(W, R, 0.10, 3.0)


class CmdtyMom(Sleeve):
    name, label = "cmdty_mom", "Commodity momentum, public ETFs (12-1, long 2 / short 2, monthly)"
    T = ["GLD", "SLV", "USO", "UNG", "DBA", "DBB"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = [t for t in self.T if t in mkt.adj.columns]
        P, R = mkt.adj[u], mkt.rets[u]
        W = _xs_rank_ls(P, R, eligible(P), u, 2, month_ends(P.index))
        return cov_scale(W, R, 0.10, 3.0)


class LowBeta(Sleeve):
    name, label = "low_beta", "Betting against beta: long USMV+SPLV, short SPHB, beta-neutral (monthly)"

    def targets(self, mkt: Market) -> pd.DataFrame:
        t = ["USMV", "SPLV", "SPHB"]
        if not all(x in mkt.adj.columns for x in t + ["SPY"]):
            return pd.DataFrame(columns=t, dtype=float)
        P, R = mkt.adj[t + ["SPY"]], mkt.rets[t + ["SPY"]]
        E = eligible(P[t])
        m = R["SPY"]
        var = m.rolling(252, min_periods=200).var()
        beta = pd.DataFrame({x: R[x].rolling(252, min_periods=200).cov(m) / var for x in t})
        beta = 0.5 * beta + 0.5                      # Vasicek-style shrink toward 1
        rows = {}
        for d in month_ends(P.index):
            if not E.loc[d].all() or beta.loc[d].isna().any():
                continue
            b = beta.loc[d]
            lo = 0.5 / b[["USMV", "SPLV"]]           # long leg: unit beta in total
            w = pd.Series(0.0, index=t)
            w[["USMV", "SPLV"]] = lo  # type: ignore[assignment,list-item]  # pandas-stubs: Series setitem with str list key
            w["SPHB"] = -1.0 / b["SPHB"]             # short leg: unit beta
            rows[d] = w
        W = pd.DataFrame(rows).T.reindex(columns=t) if rows else pd.DataFrame(columns=t, dtype=float)
        return cov_scale(W, R[t], 0.10, 3.0)


class TomSeasonality(Sleeve):
    name, label = "tom_seasonality", "Turn-of-the-month: long SPY on trading days -1..+3 around month end"
    # Convention: a decision at close d earns the return of day d+2 (see engine). Sessions come from `sessions_of`: the real
    # bars, plus the holiday calendar beyond the last bar. The last session p of the month is day -1 and the first three
    # sessions of the next month are days +1..+3, so the book is decided on p-2 .. p+1.

    def targets(self, mkt: Market) -> pd.DataFrame:
        idx = mkt.adj.index[mkt.adj["SPY"].notna()]
        S = sessions_of(idx)
        ym = S.year.to_numpy() * 12 + S.month.to_numpy()
        first = np.r_[True, ym[1:] != ym[:-1]]                       # first session of each month
        k = np.cumsum(first)                                         # month counter
        pos_in_month = np.arange(len(S)) - np.maximum.accumulate(np.where(first, np.arange(len(S)), 0)) + 1
        last = np.r_[ym[1:] != ym[:-1], True]                        # last session of each month
        earn = (pos_in_month <= 3) | last                            # days +1..+3 and -1
        earn_s = pd.Series(earn, index=S)
        decide = earn_s.shift(-2, fill_value=False)                  # the book decided at d earns session d+2
        del k
        return pd.DataFrame({"SPY": decide.reindex(idx).astype(float)}, index=idx)


class CryptoTrend(Sleeve):
    name, label = "crypto_trend", "Crypto trend, BTC/ETH long/flat, blended signal, small risk budget (weekly)"
    COINS = ["BTC-USD", "ETH-USD"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = [t for t in self.COINS if t in mkt.adj.columns]
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P) & P.rolling(253, min_periods=253).count().ge(253)
        sig = blended_signal(P, R).where(E).clip(lower=0.0)
        vol = (R.rolling(63, min_periods=50).std() * np.sqrt(ANN)).clip(lower=0.2)
        raw = (sig * 0.05 / vol).clip(upper=0.25)
        raw = raw.loc[raw.index.isin(weekly_dates(P.index))].dropna(how="all").fillna(0.0)
        return raw


class BondCarry(Sleeve):
    name, label = "bond_carry", "Treasury carry and roll-down, cross-section of duration (monthly)"
    T = ["SHY", "IEI", "IEF", "TLT"]

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = [t for t in self.T if t in mkt.adj.columns]
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        carry = F.carry_raw(mkt.adj[u], mkt.adj[u], pd.DataFrame(0.0, index=P.index, columns=u), mkt.macro)
        dur = pd.Series({t: C.BY_TICKER[t].p2 for t in u})
        sig = carry / dur
        vol = vol_ann(R, 126)
        rows = {}
        for d in month_ends(P.index):
            ok = [t for t in u if E.loc[d, t] and pd.notna(sig.loc[d, t]) and pd.notna(vol.loc[d, t])]
            if len(ok) < 4:
                continue
            s = sig.loc[d, ok].sort_values()  # type: ignore[index,union-attr]  # pandas-stubs: .loc[label, list] typed as a scalar union
            w = pd.Series(0.0, index=u)
            top, bot = list(s.index[-2:]), list(s.index[:2])
            iv = 1.0 / vol.loc[d]
            w[top] = iv[top] / iv[top].sum()  # type: ignore[assignment]  # pandas-stubs: Series setitem with list key
            w[bot] = -iv[bot] / iv[bot].sum()  # type: ignore[assignment]  # pandas-stubs: Series setitem with list key
            rows[d] = w
        W = pd.DataFrame(rows).T.reindex(columns=u) if rows else pd.DataFrame(columns=u, dtype=float)
        return cov_scale(W, R, 0.10, 3.0)


def round2_sleeves() -> list[Sleeve]:
    return [TsTrendV2(), SectorMom(), LowBeta(), TomSeasonality(), CryptoTrend(), BondCarry(), CmdtyMom()]
