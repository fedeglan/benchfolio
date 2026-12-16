"""Daily simulation engine shared by every sleeve and the fund.

Timing: a decision made with data up to the close of day d is executed at the close of d+1 and earns
returns from d+1 close onward. H[t] is the weight vector held AFTER the close of day t, so
H = decisions.ffill().shift(1); the P&L on day t is sum(H[t-1] * excess_return[t]).
Between decisions positions drift with prices (see drift_path) and every rebalance trades back to the target, so
the cost of correcting drift is charged.
Returns are in excess of cash (financing at the 3m T-bill), costs are one-way bps on traded notional,
borrow is a flat 50 bps/yr on short notional.
"""
from __future__ import annotations

from typing import cast

import numpy as np
import pandas as pd

from .. import config as C
from .market import Market, cost_bps


def cost_vector(columns) -> np.ndarray:
    return np.array([cost_bps(c) for c in columns]) / 1e4


def align_decisions(D: pd.DataFrame, index: pd.Index) -> pd.DataFrame:
    """Decision rows keyed by sessions of ``index``.

    A decision dated on a day that is not a bar (an exchange closure the strategy's calendar did not know) is executed at
    the next session instead of being dropped, and a warning says so. Rows after the last bar are not executable yet and
    rows before the first bar never were; both are left out silently.
    """
    D = D.fillna(0.0)
    inside = (D.index >= index[0]) & (D.index <= index[-1])
    D = D[inside]
    off = ~D.index.isin(index)
    if off.any():
        import warnings
        warnings.warn(f"{int(off.sum())} decision date(s) are not sessions and were moved to the next session: "
                      f"{[str(d.date()) for d in D.index[off][:5]]}", stacklevel=2)
        pos = index.searchsorted(D.index, side="left")
        D = D.set_axis(index[pos], axis=0)
        D = D[~D.index.duplicated(keep="last")]
    return D


def held_from_decisions(D: pd.DataFrame, index: pd.Index) -> pd.DataFrame:
    """Decision rows (date d, weights) -> weights held after each close."""
    D = align_decisions(D, index)
    return D.reindex(index).ffill().shift(1).fillna(0.0)


def excess_returns(mkt: Market, index, columns) -> np.ndarray:
    return mkt.rets.sub(mkt.rf_daily, axis=0).reindex(index=index, columns=columns).fillna(0.0).to_numpy()


def rebalance_days(D: pd.DataFrame, index: pd.Index) -> np.ndarray:
    """Boolean array over ``index``: True on the close at which a decision row is executed (decision day + 1)."""
    dec = pd.Series(index.isin(align_decisions(D, index).index), index=index)
    return dec.shift(1, fill_value=False).to_numpy(dtype=bool)


def drift_path(h: np.ndarray, R: np.ndarray, rf: np.ndarray, rebal: np.ndarray,
               denom: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Weights actually held through each day when positions drift with prices between rebalances.

    ``h[t]`` is the target in force after the close of day t. On a rebalance close the book is traded back to
    ``h[t]``; otherwise it keeps drifting: w_i <- w_i (1 + rf + x_i) / (1 + rf + sum_j w_j x_j), x = excess return,
    the remainder of NAV sitting in cash at ``rf``. Returns (held during day t, trade executed at the close of t).
    ``denom`` overrides the NAV growth factor so that sleeve components of one fund stay additive.
    """
    n, k = h.shape
    held = np.zeros((n, k))
    trade = np.zeros((n, k))
    p = np.zeros(k)
    for t in range(n):
        held[t] = p
        g = denom[t] if denom is not None else 1.0 + rf[t] + float(p @ R[t])
        pd_ = p * (1.0 + rf[t] + R[t]) / g if g > 0 else p
        if rebal[t]:
            trade[t] = np.abs(h[t] - pd_)
            p = h[t].copy()
        else:
            p = pd_
    return held, trade


def simulate_held(H: pd.DataFrame, mkt: Market, cost_mult: float = 1.0, borrow_mult: float = 1.0,
                  R: np.ndarray | None = None, rebal: np.ndarray | None = None) -> pd.DataFrame:
    """P&L of the held-weight path ``H`` with drift between rebalances (trades back to target are charged).

    ``rebal`` flags the rebalance closes; by default the rows where ``H`` changes.
    """
    idx = H.index
    if R is None:
        R = excess_returns(mkt, idx, H.columns)
    h = H.to_numpy()
    if rebal is None:
        rebal = np.r_[False, np.any(h[1:] != h[:-1], axis=1)] if len(h) else np.zeros(0, dtype=bool)
    rf = mkt.rf_daily.reindex(idx).fillna(0.0).to_numpy()
    hp, turn = drift_path(h, R, rf, rebal)
    gross = (hp * R).sum(1)
    c = cost_vector(H.columns) * cost_mult
    cost = (turn * c).sum(1)
    borrow = np.clip(-hp, 0, None).sum(1) * C.BORROW_BPS_PER_YEAR / 1e4 / 252.0 * borrow_mult
    out = pd.DataFrame({"gross": gross, "cost": cost, "borrow": borrow,
                        "turnover": turn.sum(1), "gross_lev": np.abs(hp).sum(1), "net_lev": hp.sum(1)}, index=idx)
    out["net"] = out["gross"] - out["cost"] - out["borrow"]
    return out


def simulate(D: pd.DataFrame, mkt: Market, **kw) -> pd.DataFrame:
    return simulate_held(held_from_decisions(D, mkt.adj.index), mkt, rebal=rebalance_days(D, mkt.adj.index), **kw)


def monthly(r: pd.Series) -> pd.Series:
    """Compound daily returns to calendar months (index = last trading day of the month)."""
    ix = cast("pd.DatetimeIndex", r.index)
    key = [ix.year, ix.month]
    m = (1 + r).groupby(key).prod() - 1
    n = r.groupby(key).size()
    m.index = pd.DatetimeIndex(r.index.to_series().groupby(key).max().values)
    n.index = m.index
    keep = n >= 15                       # drop partial first/last months
    return m[keep]


def active_window(sim: pd.DataFrame) -> pd.DataFrame:
    """Trim to the span from first position to end (no leading flat period)."""
    nz = sim.index[(sim["gross_lev"] > 0)]
    return sim.loc[nz[0]:] if len(nz) else sim.iloc[0:0]
