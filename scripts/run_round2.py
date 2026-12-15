"""Round 2: gate v2 on the in-sample window (<= 2022-12-31) -> admitted sleeves -> allocator rule -> fund.
Holdout (2023+) is NOT touched here; scripts/run_round2_holdout.py reads the frozen config once."""
import json

import pandas as pd

from spl import config as C
from spl import metrics as M
from spl.fund import allocators as A
from spl.fund import engine as E
from spl.fund import gate2 as G
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from spl.fund.market import load_market

OUT = C.ROOT / "reports" / "round2"
CANDS = ["ts_trend_v2", "sector_mom", "low_beta", "vix_carry", "risk_parity", "tom_seasonality", "crypto_trend",
         "bond_carry", "cmdty_mom"]
NEW = [c for c in CANDS if c not in ("vix_carry", "risk_parity")]

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    mkt = load_market()
    mis = mkt.truncate(G.IS_END)                    # in-sample market: the holdout rows do not exist for any decision
    targets = {n: S.by_name(n).targets(mis) for n in CANDS}
    reps = {n: G.sleeve_in_sample(n, targets[n], mis) for n in CANDS}
    pool = [n for n in CANDS if reps[n].get("passed_S1_S4")]
    mret = pd.DataFrame({n: E.monthly(E.active_window(E.simulate(targets[n], mis))["net"]) for n in pool})
    loo = G.leave_one_out(mret) if len(pool) >= 2 else {"marginal": {}}
    admitted = [n for n in pool if loo["marginal"].get(n, -1) > 0]
    for n in CANDS:
        reps[n]["in_pool_S1_S4"] = n in pool
        reps[n]["marginal_sharpe"] = loo["marginal"].get(n)
        reps[n]["admitted"] = n in admitted
    # trials / DSR
    v1 = [json.load(open(C.ROOT / "reports" / "gate" / f"{n}.json")).get("sharpe") for n in
          ["xasset_baseline", "xasset_ml", "ts_trend", "vix_carry", "st_reversal", "risk_parity", "fx_carry_value"]]
    trial_srs = [x for x in v1 if x is not None] + [reps[n]["sharpe"] for n in NEW if "sharpe" in reps[n]]
    n_trials = 7 + len(NEW) + (len(pd.read_csv(C.ROOT / "prereg" / "trial_log.csv")))
    # correlation matrix of all candidates' in-sample monthly net returns (pairwise)
    allm = pd.DataFrame({n: E.monthly(E.active_window(E.simulate(targets[n], mis))["net"]) for n in CANDS})
    corr = allm.corr(min_periods=36)
    corr.round(2).to_csv(OUT / "sleeve_corr_in_sample.csv")
    json.dump({"loo": loo, "pool": pool, "admitted": admitted, "n_trials": n_trials}, open(OUT / "admission.json", "w"), indent=1, default=float)
    for n in CANDS:
        json.dump(reps[n], open(OUT / f"gate_{n}.json", "w"), indent=1, default=float)
    print(pd.DataFrame({n: {k: reps[n].get(k) for k in ("start", "sharpe", "tstat", "sharpe_2x_cost", "in_pool_S1_S4", "marginal_sharpe", "admitted")}
                        for n in CANDS}).T.to_string(float_format=lambda x: f"{x:.2f}"))
    print({n: reps[n].get("criteria") for n in CANDS if not reps[n].get("passed_S1_S4")})
    print("admitted", admitted, "n_trials", n_trials)
    if len(admitted) < 2:
        raise SystemExit("fewer than 2 admitted")
    # allocator rule (prereg/ALLOCATOR.md), in-sample, window = all admitted sleeves have >= 24 months
    res, sims = {}, {}
    tg = {n: targets[n] for n in admitted}
    for a in A.ALLOCATORS:
        fr = PF.build_fund(mis, admitted, a, sleeve_targets=tg)
        sim, spnl, info = PF.simulate_fund(mis, fr)
        sims[a] = (fr, sim)
    start_common = max(E.active_window(E.simulate(tg[n], mis)).index[0] for n in admitted) + pd.DateOffset(months=A.MIN_MONTHS)
    rm = {a: E.monthly(sims[a][1].loc[start_common:]["net"]) for a in A.ALLOCATORS}
    chosen, pv = "IV", {}
    qual = []
    for a in A.ALLOCATORS:
        res[a] = {"sharpe_common_window": M.sharpe(rm[a])}
        if a != "IV":
            d, ci, p = M.paired_bootstrap_sharpe_diff(rm[a].values, rm["IV"].values, seed=C.SEED)
            pv[a] = {"diff": d, "p": p}
            if d >= 0.10 and p < 0.10:
                qual.append(a)
    if len(admitted) >= 3 and qual:
        chosen = max(qual, key=lambda a: res[a]["sharpe_common_window"])
    json.dump({"window_start": str(start_common.date()), "window_end": str(G.IS_END.date()), "results": res, "paired_vs_IV": pv,
               "chosen": chosen, "admitted": admitted}, open(OUT / "allocators_in_sample.json", "w"), indent=1, default=float)
    print("allocator", {a: round(v["sharpe_common_window"], 2) for a, v in res.items()}, "chosen", chosen, "window", start_common.date())
    cfg = {"round": 2, "sleeves": admitted, "allocator": chosen, "limits": PF.LIMITS, "frozen_on": "after in-sample admission",
           "gate": "prereg/round2/gate_v2.json", "n_trials": n_trials}
    json.dump(cfg, open(OUT / "frozen_config.json", "w"), indent=1)
    print("DSR inputs", len(trial_srs))
