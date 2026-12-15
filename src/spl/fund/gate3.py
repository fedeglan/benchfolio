"""Gate v3 (prereg/round3/gate_v3.json): light filter with an alpha (beta-residualised) placebo."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .. import config as C
from .. import metrics as M
from . import engine as E
from .market import Market

G3 = json.load(open(C.ROOT / "prereg" / "round3" / "gate_v3.json"))
IS_END = pd.Timestamp(G3["split"]["in_sample_end"])
HO_START = pd.Timestamp(G3["split"]["holdout_start"])


def alpha_series(net: pd.Series, spy_x: pd.Series, window=252, minp=126) -> pd.Series:
    """net - beta_{t-1} * spy, beta = rolling OLS slope of net on SPY excess return, lagged one day (causal)."""
    cov = net.rolling(window, min_periods=minp).cov(spy_x)
    beta = (cov / spy_x.rolling(window, min_periods=minp).var()).shift(1).fillna(0.0)
    return net - beta * spy_x


def evaluate(name: str, D: pd.DataFrame, mkt: Market) -> dict:
    g = G3["sleeve_filter"]
    rep = {"sleeve": name}
    H = E.held_from_decisions(D, mkt.adj.index)
    sim = E.active_window(E.simulate_held(H, mkt)).loc[:IS_END]
    r = E.monthly(sim["net"]) if len(sim) else pd.Series(dtype=float)
    if len(r) < g["F0_min_in_sample_months"]:
        return {**rep, "n_months": int(len(r)), "passed": False, "reason": "F0: fewer than 60 in-sample months"}
    spy_x = (mkt.rets["SPY"] - mkt.rf_daily)
    ap = g["F2_alpha_placebo"]
    alpha = alpha_series(sim["net"], spy_x.reindex(sim.index).fillna(0.0), ap["beta_window"], ap["beta_min"])
    real = M.sharpe(E.monthly(alpha))
    rep.update({"start": str(sim.index[0].date()), "n_months": int(len(r)), "sharpe": M.sharpe(r), "ann_vol": M.ann_vol(r),
                "alpha_sharpe": real, "ann_turnover": float(sim["turnover"].mean() * 252)})
    Hs0 = H.loc[sim.index]
    R = E.excess_returns(mkt, Hs0.index, Hs0.columns)
    rng = np.random.default_rng(ap["seed"])
    n, plc = len(Hs0), []
    sx = spy_x.reindex(Hs0.index).fillna(0.0)
    for _ in range(ap["n"]):
        s = int(rng.integers(ap["min_shift_days"], n - ap["min_shift_days"]))
        Hs = pd.DataFrame(np.roll(Hs0.to_numpy(), s, axis=0), index=Hs0.index, columns=Hs0.columns)
        net = E.simulate_held(Hs, mkt, R=R)["net"]
        plc.append(M.sharpe(E.monthly(alpha_series(net, sx, ap["beta_window"], ap["beta_min"]))))
    q = float(np.nanquantile(plc, ap["real_alpha_sharpe_must_exceed_quantile"]))
    rep["placebo_alpha"] = {"q75": q, "mean": float(np.nanmean(plc)), "pct_rank_real": float(np.mean(np.array(plc) < real))}
    rep["criteria"] = {"F1_sharpe_pos": bool(rep["sharpe"] > g["F1_net_sharpe_in_sample_gt"]), "F2_alpha_placebo": bool(real > q)}
    rep["passed"] = bool(all(rep["criteria"].values()))
    return rep
