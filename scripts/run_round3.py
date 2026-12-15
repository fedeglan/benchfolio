"""Round 3, in-sample only: gate v3 filter -> six walk-forward allocators -> selection rule -> frozen config.
The holdout (2023+) is read only by scripts/run_round3_holdout.py after the freeze commit."""
import json

import numpy as np
import pandas as pd

from spl import config as C
from spl import metrics as M
from spl.fund import allocators3 as A3
from spl.fund import engine as E
from spl.fund import gate3 as G
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from spl.fund.market import load_market

OUT = C.ROOT / "reports" / "round3"
OLD = ["ts_trend", "vix_carry", "st_reversal", "risk_parity", "fx_carry_value", "ts_trend_v2", "sector_mom", "low_beta",
       "tom_seasonality", "crypto_trend", "bond_carry", "cmdty_mom"]
NEW = ["dual_mom", "faber_gtaa", "quality_spread", "size_trend", "value_trend", "em_dm_mom", "gold_real", "curve_slope",
       "credit_trend", "crypto_xs", "vix_volscaled", "pairs_rev"]
POOL = OLD + NEW
EVAL_START = pd.Timestamp("2008-01-01")

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    mkt = load_market()
    mis = mkt.truncate(G.IS_END)
    targets = {n: S.by_name(n).targets(mis) for n in POOL}
    reps = {n: G.evaluate(n, targets[n], mis) for n in POOL}
    for n in POOL:
        json.dump(reps[n], open(OUT / f"gate_{n}.json", "w"), indent=1, default=float)
    adm = [n for n in POOL if reps[n]["passed"]]
    print(pd.DataFrame({n: {k: reps[n].get(k) for k in ("start", "n_months", "sharpe", "alpha_sharpe", "passed")} for n in POOL}).T.to_string(float_format=lambda x: f"{x:.2f}"))
    print("admitted", len(adm), adm)
    tg = {n: targets[n] for n in adm}
    mret = pd.DataFrame({n: E.monthly(E.active_window(E.simulate(tg[n], mis))["net"]) for n in adm})
    corr = mret.corr(min_periods=36)
    corr.round(2).to_csv(OUT / "sleeve_corr_in_sample.csv")
    res, sims = {}, {}
    for a in A3.ALLOCATORS3:
        fr = PF.build_fund(mis, adm, "r3:" + a, sleeve_targets=tg)
        sim, spnl, info = PF.simulate_fund(mis, fr)
        sims[a] = (fr, sim, info)
        r = sim.loc[EVAL_START:G.IS_END]
        rm = E.monthly(r["net"])
        to = float(r["turnover"].mean() * 252)
        w_end = A3.weights_at(mret.loc[:G.IS_END], a)
        res[a] = {"sharpe": M.sharpe(rm), "ann_return": M.ann_return(rm), "ann_vol": M.ann_vol(rm), "max_dd": M.max_drawdown(rm),
                  "ann_turnover": to, "score": M.sharpe(rm) - 0.02 * to, "cost_drag_ann": float((r["cost"] + r["borrow"]).mean() * 252),
                  "netting_saving_ann": float((info["standalone_cost"] - info["netted_cost"]).loc[EVAL_START:G.IS_END].mean() * 252),
                  "weights_end_in_sample": {k: float(v) for k, v in w_end[w_end > 0].items()},
                  **A3.enb_and_dr(w_end, mret.loc[:G.IS_END])}
    chosen, pv, qual = "ERC", {}, []
    rmd = {a: E.monthly(sims[a][1].loc[EVAL_START:G.IS_END]["net"]) for a in sims}
    for a in sims:
        if a == "ERC":
            continue
        d, ci, p = M.paired_bootstrap_sharpe_diff(rmd[a].values, rmd["ERC"].values, seed=C.SEED)
        pv[a] = {"diff": d, "p": p}
        if res[a]["score"] >= res["ERC"]["score"] + 0.10 and p < 0.10:
            qual.append(a)
    if qual:
        chosen = max(qual, key=lambda a: res[a]["score"])
    print(pd.DataFrame({a: {k: v for k, v in r.items() if k in ("sharpe", "ann_vol", "max_dd", "ann_turnover", "score", "n_sleeves", "enb", "div_ratio", "avg_pair_corr")} for a, r in res.items()}).T.to_string(float_format=lambda x: f"{x:.2f}"))
    print("paired vs ERC", {a: (round(v["diff"], 2), round(v["p"], 2)) for a, v in pv.items()}, "chosen", chosen)
    json.dump({"eval_window": [str(EVAL_START.date()), str(G.IS_END.date())], "results": res, "paired_vs_ERC": pv, "chosen": chosen,
               "admitted": adm, "rule": "default ERC; switch if score >= ERC+0.10 and paired bootstrap p < 0.10; score = Sharpe - 0.02*turnover"},
              open(OUT / "allocators_in_sample.json", "w"), indent=1, default=float)
    # fund-level DSR (N = 26 trials)
    v1 = [json.load(open(C.ROOT / "reports" / "gate" / f"{n}.json"))["sharpe"] for n in
          ["xasset_baseline", "xasset_ml", "ts_trend", "vix_carry", "st_reversal", "risk_parity", "fx_carry_value"]]
    v2 = [json.load(open(C.ROOT / "reports" / "round2" / f"gate_{n}.json"))["sharpe"] for n in
          ["ts_trend_v2", "sector_mom", "low_beta", "tom_seasonality", "crypto_trend", "bond_carry", "cmdty_mom"]]
    v3 = [reps[n]["sharpe"] for n in NEW if "sharpe" in reps[n]]
    fr, sim, info = sims[chosen]
    fs = E.active_window(sim).index[0]
    r_is = E.monthly(sim.loc[fs:G.IS_END, "net"])
    dsr = M.deflated_sharpe(r_is.values, np.array(v1 + v2 + v3) / np.sqrt(12), n_trials=26)
    print("fund in-sample from", fs.date(), "SR", round(M.sharpe(r_is), 2), "DSR", {k: round(float(v), 3) for k, v in dsr.items()})
    json.dump({"round": 3, "sleeves": adm, "allocator": "r3:" + chosen, "limits": PF.LIMITS, "n_trials": 26,
               "gate_status": {n: ("admitted_v3" if n in adm else "rejected_v3") for n in POOL}, "dsr_in_sample": dsr,
               "fund_start": str(fs.date())}, open(OUT / "frozen_config.json", "w"), indent=1, default=float)
