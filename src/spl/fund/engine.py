"""Daily simulation engine shared by every sleeve and the fund.

Timing: a decision made with data up to the close of day d is executed at the close of d+1 and earns
returns from d+1 close onward. H[t] is the weight vector held AFTER the close of day t, so
H = decisions.ffill().shift(1); the P&L on day t is sum(H[t-1] * excess_return[t]).
Weights are held constant between decisions (no drift rebalancing, stated simplification).
Returns are in excess of cash (financing at the 3m T-bill), costs are one-way bps on traded notional,
borrow is a flat 50 bps/yr on short notional.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import config as C
from .market import Market, cost_bps


def cost_vector(columns) -> np.ndarray:
    return np.array([cost_bps(c) for c in columns]) / 1e4


def held_from_decisions(D: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Decision rows (date d, weights) -> weights held after each close."""
    D = D.fillna(0.0)
    D = D[D.index.isin(index)]
    return D.reindex(index).ffill().shift(1).fillna(0.0)


def excess_returns(mkt: Market, index, columns) -> np.ndarray:
    return mkt.rets.sub(mkt.rf_daily, axis=0).reindex(index=index, columns=columns).fillna(0.0).to_numpy()


def simulate_held(H: pd.DataFrame, mkt: Market, cost_mult: float = 1.0, borrow_mult: float = 1.0,
                  R: np.ndarray | None = None) -> pd.DataFrame:
    idx = H.index
    if R is None:
        R = excess_returns(mkt, idx, H.columns)
    h = H.to_numpy()
    hp = np.vstack([np.zeros((1, h.shape[1])), h[:-1]])           # held during day t = H[t-1]
    gross = (hp * R).sum(1)
    c = cost_vector(H.columns) * cost_mult
    turn = np.abs(h - hp)
    cost = (turn * c).sum(1)
    borrow = np.clip(-hp, 0, None).sum(1) * C.BORROW_BPS_PER_YEAR / 1e4 / 252.0 * borrow_mult
    out = pd.DataFrame({"gross": gross, "cost": cost, "borrow": borrow,
                        "turnover": turn.sum(1), "gross_lev": np.abs(hp).sum(1), "net_lev": hp.sum(1)}, index=idx)
    out["net"] = out["gross"] - out["cost"] - out["borrow"]
    return out


def simulate(D: pd.DataFrame, mkt: Market, **kw) -> pd.DataFrame:
    return simulate_held(held_from_decisions(D, mkt.adj.index), mkt, **kw)


def monthly(r: pd.Series) -> pd.Series:
    """Compound daily returns to calendar months (index = last trading day of the month)."""
    key = [r.index.year, r.index.month]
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
