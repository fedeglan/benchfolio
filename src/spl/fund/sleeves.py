"""Strategy sleeves. Common interface:

    sleeve.targets(mkt) -> DataFrame of DECISION rows (index = signal dates d, columns = tickers),
    each row computed only from data dated <= d (tested by truncation). Rows are vol-scaled to the
    sleeve's own risk target. Execution/costs are handled by `engine`.

Parameters are fixed in prereg/<sleeve>.md and are not tuned.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config as C
from .market import Market

ANN = 252


# ---------------------------------------------------------------- helpers
def weekly_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Fridays present in the index. Calendar rule, so it is identical on truncated (live) and full data."""
    return index[index.day_of_week == 4]


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Last trading day of each month by calendar rule: the next business day falls in another month.
    A data-driven 'last date of the month in the index' would wrongly flag any mid-month date as a
    month-end when the data are truncated there (live), so it is not used."""
    nxt = index + pd.offsets.BDay(1)
    d = index[nxt.month != index.month]
    return pd.DatetimeIndex(d)


def eligible(adj: pd.DataFrame) -> pd.DataFrame:
    return (adj.notna().cumsum() >= C.MIN_HISTORY_DAYS) & adj.notna()


def vol_ann(rets: pd.DataFrame, window: int = 63) -> pd.DataFrame:
    return (rets.rolling(window, min_periods=int(window * 0.8)).std() * np.sqrt(ANN)).clip(lower=C.VOL_FLOOR)


def cov_scale(W: pd.DataFrame, rets: pd.DataFrame, target: float, gross_cap: float,
              window: int = 126, shrink: float = 0.2, min_obs: int = 100) -> pd.DataFrame:
    """Scale each decision row to `target` ann. vol (covariance of trailing returns <= d, shrunk to
    its diagonal), then cap gross. Rows without enough history are zeroed."""
    out = W.copy() * 0.0
    for d, w in W.iterrows():
        w = w[w.abs() > 1e-12]
        if w.empty:
            continue
        R = rets.loc[:d, w.index].tail(window)
        if R.notna().all(axis=1).sum() < min_obs:
            continue
        S = R.fillna(0.0).cov().to_numpy() * ANN
        S = (1 - shrink) * S + shrink * np.diag(np.diag(S))
        pv = float(np.sqrt(max(w.to_numpy() @ S @ w.to_numpy(), 0.0)))
        if pv <= 0:
            continue
        k = min(target / pv, gross_cap / w.abs().sum())
        out.loc[d, w.index] = w * k
    return out


class Sleeve:
    name: str = ""
    label: str = ""

    def targets(self, mkt: Market) -> pd.DataFrame:  # pragma: no cover - interface
        raise NotImplementedError


def _universe(mkt: Market) -> list[str]:
    return [t for t in C.TICKERS if t in mkt.adj.columns]


# ---------------------------------------------------------------- existing research sleeves
class FileSleeve(Sleeve):
    """Weights from the walk-forward research run (results/weights_*.csv), month-end decisions.

    History comes from the research pipeline (purged walk-forward). Live decisions come from
    spl.live.target_weights on month-end days (see scripts/daily_run.py)."""
    def __init__(self, name: str, column: str, label: str = ""):
        self.name, self.column, self.label = name, column, label

    def targets(self, mkt: Market) -> pd.DataFrame:
        w = pd.read_csv(C.RESULTS_DIR / f"weights_{self.column}.csv", parse_dates=["date"])
        D = w.pivot(index="date", columns="ticker", values="w").reindex(columns=_universe(mkt)).fillna(0.0)
        return D.loc[D.index <= mkt.adj.index[-1]]


# ---------------------------------------------------------------- new sleeves
class TsTrend(Sleeve):
    name, label = "ts_trend", "Multi-horizon vol-scaled time-series trend"
    HORIZONS = (21, 63, 126, 252)

    def targets(self, mkt: Market) -> pd.DataFrame:
        u = _universe(mkt)
        P, R = mkt.adj[u], mkt.rets[u]
        E = eligible(P)
        sig = sum(np.sign(P / P.shift(h) - 1) for h in self.HORIZONS) / len(self.HORIZONS)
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
            for g, tk in cls.groupby(cls):
                tk = [t for t in tk.index if t in s.index]
                if len(tk) < 4:
                    continue
                x = s[tk] - s[tk].mean()
                x = x / v[tk]
                if x.abs().sum() <= 0:
                    continue
                w[tk] = x / x.abs().sum()
                used += 1
            if used:
                rows[d] = w / used
        W = pd.DataFrame(rows).T.reindex(columns=u) if rows else pd.DataFrame(columns=u)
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
            for g, tk in self.CLASSES.items():
                tk = [t for t in tk if t in u and E.loc[d, t]]
                if not tk or vol.loc[d, tk].isna().any():
                    continue
                iv = 1.0 / vol.loc[d, tk]
                wc = iv / iv.sum()
                Rc = R.loc[:d, tk].tail(126).fillna(0.0)
                cv = Rc.cov().to_numpy() * ANN
                sc = float(np.sqrt(max(wc.to_numpy() @ cv @ wc.to_numpy(), 1e-12)))
                w[tk] = wc / sc          # equal risk budget per class (class vol normalised to 1)
            if (w != 0).any():
                rows[d] = w
        W = pd.DataFrame(rows).T.reindex(columns=u) if rows else pd.DataFrame(columns=u)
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
        z = lambda x: (x - x.mean()) / x.std() if x.notna().sum() >= 4 and x.std() > 0 else x * np.nan
        rows = {}
        for d in dates:
            sc = 0.5 * z(carry.loc[d]) + 0.5 * z(value.loc[d])
            ok = [c for c in ccys if E.loc[d, etf[c]] and np.isfinite(sc.get(c, np.nan))]
            if len(ok) < 4:
                continue
            s = sc[ok] - sc[ok].mean()
            w = pd.Series(0.0, index=u)
            x = s.rename(etf) / vol.loc[d, [etf[c] for c in ok]]
            w[x.index] = x / x.abs().sum()
            rows[d] = w
        W = pd.DataFrame(rows).T.reindex(columns=u) if rows else pd.DataFrame(columns=u)
        return cov_scale(W, R, 0.08, 2.0)


class VixCarry(Sleeve):
    name, label = "vix_carry", "VIX term-structure short-vol (SVXY) with regime filters"
    SIZE, RATIO, VIXMAX, DD5, DELAY = 0.20, 0.92, 25.0, -0.10, 10

    def targets(self, mkt: Market) -> pd.DataFrame:
        if "SVXY" not in mkt.adj.columns:
            return pd.DataFrame(columns=["SVXY"])
        px = mkt.adj["SVXY"]
        ratio = mkt.vix / mkt.vix3m
        ret5 = px / px.shift(5) - 1
        ok = (ratio < self.RATIO) & (mkt.vix < self.VIXMAX) & (ret5 > self.DD5) & px.notna()
        have = ratio.notna() & ret5.notna()
        w, on, wait, rows = {}, False, 0, {}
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
    return [FileSleeve("xasset_baseline", "baseline", "Trend + carry equal-weight long-short (research)"),
            FileSleeve("xasset_ml", "ml", "Trend + carry + LightGBM layer (research)"),
            TsTrend(), VixCarry(), StReversal(), RiskParity(), FxCarryValue()]


EXTRA: dict[str, Sleeve] = {}   # user strategies registered through benchfolio.register_strategy


def by_name(name: str) -> Sleeve:
    if name in EXTRA:
        return EXTRA[name]
    from .sleeves2 import round2_sleeves
    from .sleeves3 import round3_sleeves, round4_sleeves
    from .sleeves5 import round5_sleeves
    return {s.name: s for s in all_sleeves() + round2_sleeves() + round3_sleeves() + round4_sleeves() + round5_sleeves()}[name]
