"""Walk-forward comparison of the five allocators on the gate-passing sleeves, then selection by the
rule fixed in prereg/ALLOCATOR.md. Writes reports/allocators.json and fund/config.json."""
import json
import sys

import pandas as pd

from spl import config as C
from spl import metrics as M
from spl.fund import allocators as A
from spl.fund import engine as E
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from spl.fund.market import load_market

if __name__ == "__main__":
    mkt = load_market()
    cfg_p = C.ROOT / "fund" / "config.json"
    cfg = json.load(open(cfg_p))
    exploratory = "--all-candidates" in sys.argv     # supplementary: allocators on all 7 sleeves, NOT the fund
    names = [x.name for x in S.all_sleeves()] if exploratory else cfg["sleeves"]
    targets = {n: S.by_name(n).targets(mkt) for n in names}
    res, sims = {}, {}
    for a in A.ALLOCATORS:
        fr = PF.build_fund(mkt, names, a, sleeve_targets=targets)
        sim, spnl, info = PF.simulate_fund(mkt, fr)
        sims[a] = (fr, sim, spnl, info)
    # common evaluation window: all sleeves have >= 24 months of history, applied to every allocator
    start = max(E.active_window(E.simulate(targets[n], mkt)).index[0] for n in names) + pd.DateOffset(months=A.MIN_MONTHS)
    bench = mkt.adj["SPY"].pct_change(fill_method=None) * 0.6 + mkt.adj["AGG"].pct_change(fill_method=None) * 0.4
    bench = bench - mkt.rf_daily
    for a, (fr, sim, spnl, info) in sims.items():
        r = sim.loc[start:]["net"]
        rm = E.monthly(r)
        lo, hi = M.bootstrap_sharpe_ci(rm.values, seed=C.SEED)
        res[a] = {"sharpe": M.sharpe(rm), "sharpe_ci": [lo, hi], "ann_return": M.ann_return(rm), "ann_vol": M.ann_vol(rm),
                  "max_dd": M.max_drawdown(rm), "ann_turnover": float(sim.loc[start:]["turnover"].mean() * 252),
                  "avg_gross": float(sim.loc[start:]["gross_lev"].mean()),
                  "netting_saving_ann": float((info["standalone_cost"] - info["netted_cost"]).loc[start:].mean() * 252),
                  "cost_drag_ann": float((sim.loc[start:]["cost"] + sim.loc[start:]["borrow"]).mean() * 252)}
    b = E.monthly(bench.loc[start:])
    res["60/40"] = {"sharpe": M.sharpe(b), "ann_return": M.ann_return(b), "ann_vol": M.ann_vol(b), "max_dd": M.max_drawdown(b)}
    # selection rule
    rm = {a: E.monthly(sims[a][1].loc[start:]["net"]) for a in A.ALLOCATORS}
    chosen, pvals = "IV", {}
    if len(names) >= 3:
        qual = []
        for a in A.ALLOCATORS:
            if a == "IV":
                continue
            d, ci, p = M.paired_bootstrap_sharpe_diff(rm[a].values, rm["IV"].values, seed=C.SEED)
            pvals[a] = {"diff": d, "p": p}
            if d >= 0.10 and p < 0.10:
                qual.append(a)
        if qual:
            chosen = max(qual, key=lambda a: res[a]["sharpe"])
    else:
        for a in A.ALLOCATORS:
            if a != "IV":
                d, ci, p = M.paired_bootstrap_sharpe_diff(rm[a].values, rm["IV"].values, seed=C.SEED)
                pvals[a] = {"diff": d, "p": p}
    out = {"eval_start": str(start.date()), "eval_end": str(mkt.adj.index[-1].date()), "n_sleeves": len(names),
           "sleeves": names, "chosen": chosen,
           "rule": "default IV; switch only if net Sharpe >= IV+0.10 and paired bootstrap p<0.10; default kept if <3 sleeves",
           "results": res, "paired_vs_IV": pvals}
    (C.ROOT / "reports").mkdir(exist_ok=True)
    if exploratory:
        out["note"] = "Exploratory only: all 7 candidate sleeves incl. graveyard ones. Not the fund, not used for selection."
        json.dump(out, open(C.ROOT / "reports" / "allocators_all_candidates.json", "w"), indent=1, default=float)
        print(json.dumps({k: round(v["sharpe"], 3) for k, v in res.items()}), pvals)
        sys.exit(0)
    json.dump(out, open(C.ROOT / "reports" / "allocators.json", "w"), indent=1, default=float)
    cfg["allocator"] = chosen
    cfg["limits"] = PF.LIMITS
    json.dump(cfg, open(cfg_p, "w"), indent=1)
    # save the chosen allocator's backtest daily series
    fr, sim, spnl, info = sims[chosen]
    (C.ROOT / "reports" / "backtest").mkdir(exist_ok=True, parents=True)
    sim.loc[start:].to_csv(C.ROOT / "reports" / "backtest" / "fund_daily.csv")
    spnl.loc[start:].to_csv(C.ROOT / "reports" / "backtest" / "sleeve_pnl_daily.csv")
    H = E.held_from_decisions(fr.decisions, mkt.adj.index).loc[start:]
    from spl.fund.market import asset_class
    cls = pd.Series({t: asset_class(t) for t in H.columns})
    exp = pd.concat({"net": H.T.groupby(cls).sum().T, "gross": H.abs().T.groupby(cls).sum().T}, axis=1)
    exp.columns = [f"{a}_{b}" for a, b in exp.columns]
    exp.to_csv(C.ROOT / "reports" / "backtest" / "exposure_class_daily.csv")
    bench.loc[start:].rename("60/40").to_csv(C.ROOT / "reports" / "backtest" / "bench_6040_daily.csv")
    print(json.dumps({k: {kk: round(vv, 3) if isinstance(vv, float) else vv for kk, vv in v.items() if kk in ("sharpe", "ann_return", "ann_vol", "max_dd", "ann_turnover")} for k, v in res.items()}, indent=0))
    print("chosen", chosen, "start", start.date(), pvals)
