"""Pre-registration gate (criteria and thresholds read from prereg/gate.json)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .. import config as C
from .. import metrics as M
from . import engine as E
from .market import Market

GATE = json.load(open(C.ROOT / "prereg" / "gate.json"))


def n_trials() -> int:
    log = C.ROOT / "prereg" / "trial_log.csv"
    extra = max(len(pd.read_csv(log)), 0) if log.exists() else 0
    return len(GATE["trials_registered"]) + extra


def sleeve_monthly(D: pd.DataFrame, mkt: Market, **kw) -> tuple[pd.Series, pd.DataFrame]:
    sim = E.active_window(E.simulate(D, mkt, **kw))
    return E.monthly(sim["net"]), sim


def evaluate(name: str, D: pd.DataFrame, mkt: Market, trial_srs: list[float]) -> dict:
    rep: dict = {"sleeve": name}
    H = E.held_from_decisions(D, mkt.adj.index)
    sim = E.active_window(E.simulate_held(H, mkt))
    if len(sim) < 500:
        return {**rep, "passed": False, "error": "insufficient history", "n_days": int(len(sim))}
    r = E.monthly(sim["net"])
    rep.update({"start": str(sim.index[0].date()), "end": str(sim.index[-1].date()), "n_months": int(len(r)),
                "ann_return": M.ann_return(r), "ann_vol": M.ann_vol(r), "sharpe": M.sharpe(r),
                "max_dd": M.max_drawdown(r), "skew": float(r.skew()),
                "worst_day": float(sim["net"].min()),
                "ann_turnover": float(sim["turnover"].mean() * 252),
                "avg_gross": float(sim["gross_lev"].mean()), "avg_net": float(sim["net_lev"].mean()),
                "cost_drag_ann": float((sim["cost"] + sim["borrow"]).mean() * 252),
                "gross_sharpe": M.sharpe(E.monthly(sim["gross"]))})
    b = GATE["G2_bootstrap"]
    lo, hi = M.bootstrap_sharpe_ci(r.values, n_boot=b["n_boot"], mean_block=b["mean_block_months"],
                                   seed=b["seed"], alpha=1 - GATE["G2_ci_level"])
    rep["sharpe_ci"] = [lo, hi]
    N = n_trials()
    tr = np.asarray(trial_srs, float) / np.sqrt(12)             # per-period
    ds = M.deflated_sharpe(r.values, tr, n_trials=N)
    rep["dsr"] = ds
    sim2 = E.simulate_held(H.loc[sim.index], mkt, cost_mult=GATE["G4_cost_multiplier"],
                           borrow_mult=GATE["G4_cost_multiplier"])
    rep["sharpe_2x_cost"] = M.sharpe(E.monthly(sim2["net"]))
    k = GATE["G5_n_subperiods"]
    parts = np.array_split(r.values, k)
    rep["subperiod_sharpes"] = [M.sharpe(p) for p in parts]
    # placebo: circular time shifts of the held-weight panel against the true returns
    pl = GATE["G6_placebo"]
    rng = np.random.default_rng(pl["seed"])
    Hw = H.loc[sim.index]
    R = E.excess_returns(mkt, Hw.index, Hw.columns)
    n = len(Hw)
    srs = []
    for _ in range(pl["n"]):
        s = int(rng.integers(pl["min_shift_days"], n - pl["min_shift_days"]))
        Hs = pd.DataFrame(np.roll(Hw.to_numpy(), s, axis=0), index=Hw.index, columns=Hw.columns)
        srs.append(M.sharpe(E.monthly(E.simulate_held(Hs, mkt, R=R)["net"])))
    q = float(np.nanquantile(srs, pl["real_sharpe_must_exceed_quantile"]))
    rep["placebo"] = {"q95": q, "mean": float(np.nanmean(srs)), "pct_rank_real": float(np.mean(np.array(srs) < rep["sharpe"]))}
    crit = {
        "G1_sharpe": rep["sharpe"] >= GATE["G1_min_net_sharpe"],
        "G2_ci_lower": lo > GATE["G2_ci_lower_bound_gt"],
        "G3_dsr": ds["dsr"] >= GATE["G3_min_dsr_prob"],
        "G4_cost_2x": rep["sharpe_2x_cost"] >= GATE["G4_min_net_sharpe_at_2x"],
        "G5_subperiods": (sum(s > 0 for s in rep["subperiod_sharpes"]) >= GATE["G5_min_positive_subperiods"]
                          and min(rep["subperiod_sharpes"]) >= GATE["G5_min_subperiod_sharpe"]),
        "G6_placebo": rep["sharpe"] > q,
    }
    rep["criteria"] = {k: bool(v) for k, v in crit.items()}
    rep["passed"] = bool(all(crit.values()))
    return rep
