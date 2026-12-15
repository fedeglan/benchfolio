"""Gate v2 (prereg/round2): sleeve-level evaluation on the in-sample window only, leave-one-out marginal test."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .. import config as C
from .. import metrics as M
from . import allocators as A
from . import engine as E
from .market import Market

G2 = json.load(open(C.ROOT / "prereg" / "round2" / "gate_v2.json"))
IS_END = pd.Timestamp(G2["split"]["in_sample_end"])
HO_START = pd.Timestamp(G2["split"]["holdout_start"])


def tstat(r) -> float:
    r = np.asarray(r, float)
    return float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r))))


def sleeve_in_sample(name: str, D: pd.DataFrame, mkt: Market) -> dict:
    g = G2["sleeve_gate"]
    H = E.held_from_decisions(D, mkt.adj.index)
    simf = E.active_window(E.simulate_held(H, mkt))
    sim = simf.loc[:IS_END]
    rep = {"sleeve": name}
    if len(sim) < 750:
        return {**rep, "error": "insufficient in-sample history", "passed_S1_S4": False, "n_days": len(sim)}
    r = E.monthly(sim["net"])
    rep.update({"start": str(sim.index[0].date()), "end": str(sim.index[-1].date()), "n_months": len(r),
                "sharpe": M.sharpe(r), "ann_return": M.ann_return(r), "ann_vol": M.ann_vol(r), "max_dd": M.max_drawdown(r),
                "tstat": tstat(r), "ann_turnover": float(sim["turnover"].mean() * 252),
                "gross_sharpe": M.sharpe(E.monthly(sim["gross"]))})
    c = g["S1_ci"]
    lo, hi = M.bootstrap_sharpe_ci(r.values, n_boot=c["n_boot"], mean_block=c["mean_block_months"], seed=c["seed"],
                                   alpha=1 - c["level"])
    rep["sharpe_ci"] = [lo, hi]
    H_is = H.loc[sim.index]
    sim2 = E.simulate_held(H_is, mkt, cost_mult=2.0, borrow_mult=2.0)
    rep["sharpe_2x_cost"] = M.sharpe(E.monthly(sim2["net"]))
    parts = np.array_split(r.values, g["S3_n_subperiods"])
    rep["subperiod_sharpes"] = [M.sharpe(p) for p in parts]
    pl = g["S4_placebo"]
    rng = np.random.default_rng(pl["seed"])
    R = E.excess_returns(mkt, H_is.index, H_is.columns)
    n, srs = len(H_is), []
    for _ in range(pl["n"]):
        s = int(rng.integers(pl["min_shift_days"], n - pl["min_shift_days"]))
        Hs = pd.DataFrame(np.roll(H_is.to_numpy(), s, axis=0), index=H_is.index, columns=H_is.columns)
        srs.append(M.sharpe(E.monthly(E.simulate_held(Hs, mkt, R=R)["net"])))
    q = float(np.nanquantile(srs, pl["real_sharpe_must_exceed_quantile"]))
    rep["placebo"] = {"q90": q, "mean": float(np.nanmean(srs)), "pct_rank_real": float(np.mean(np.array(srs) < rep["sharpe"]))}
    crit = {"S1_sharpe_t_or_ci": rep["sharpe"] > g["S1_sharpe_gt"] and (rep["tstat"] >= g["S1_tstat_min"] or lo > g["S1_or_ci_lower_gt"]),
            "S2_cost_2x": rep["sharpe_2x_cost"] > g["S2_sharpe_at_2x_cost_gt"],
            "S3_subperiods": sum(s > 0 for s in rep["subperiod_sharpes"]) >= g["S3_min_positive"],
            "S4_placebo": rep["sharpe"] > q}
    rep["criteria"] = {k: bool(v) for k, v in crit.items()}
    rep["passed_S1_S4"] = bool(all(crit.values()))
    return rep


def fund_returns_from_sleeves(mret: pd.DataFrame, allocator: str = "IV") -> pd.Series:
    """Walk-forward allocation on monthly sleeve returns (simplified fund return, used only for the S5 test)."""
    w = A.walk_forward_weights(mret, allocator, mret.index).reindex(mret.index).fillna(0.0).shift(1).fillna(0.0)
    r = (w * mret.fillna(0.0)).sum(axis=1)
    return r[w.abs().sum(axis=1) > 0]


def leave_one_out(mret: pd.DataFrame) -> dict:
    full = fund_returns_from_sleeves(mret)
    start = full.index[0]
    out = {"window_start": str(start.date()), "full_sharpe": M.sharpe(full), "marginal": {}}
    for c in mret.columns:
        sub = mret.drop(columns=c)
        if sub.shape[1] == 0:
            continue
        r = fund_returns_from_sleeves(sub).loc[start:]
        out["marginal"][c] = M.sharpe(full) - M.sharpe(r)
    return out
