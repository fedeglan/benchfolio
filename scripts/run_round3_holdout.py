"""One-shot evaluation of the FROZEN round-3 fund. Holdout 2023+ is PARTIALLY CONTAMINATED (seen in round 2)."""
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


def stats(r: pd.Series) -> dict:
    m = E.monthly(r)
    lo, hi = M.bootstrap_sharpe_ci(m.values, seed=C.SEED) if len(m) >= 12 else (np.nan, np.nan)
    return {"start": str(r.index[0].date()), "end": str(r.index[-1].date()), "n_months": int(len(m)), "sharpe": M.sharpe(m),
            "sharpe_ci95": [lo, hi], "ann_return": M.ann_return(m), "ann_vol": M.ann_vol(m), "max_dd": M.max_drawdown(m)}


if __name__ == "__main__":
    cfg = json.load(open(OUT / "frozen_config.json"))
    mkt = load_market()
    names, alloc = cfg["sleeves"], cfg["allocator"]
    tg = {n: S.by_name(n).targets(mkt) for n in names}
    sims = {}
    for a in A3.ALLOCATORS3:
        fr = PF.build_fund(mkt, names, "r3:" + a, sleeve_targets=tg)
        sims[a] = (fr,) + PF.simulate_fund(mkt, fr)
    fr, sim, spnl, info = sims[alloc[3:]]
    sim2, _, _ = PF.simulate_fund(mkt, fr, cost_mult=2.0)
    fs = pd.Timestamp(cfg["fund_start"])
    bench = (mkt.adj["SPY"].pct_change(fill_method=None) * 0.6 + mkt.adj["AGG"].pct_change(fill_method=None) * 0.4) - mkt.rf_daily
    last = sim.index[-1]
    w = {"in_sample": (fs, G.IS_END), "holdout_partially_contaminated": (G.HO_START, last), "full": (fs, last)}
    res = {"allocator": alloc, "sleeves": names, "n_sleeves": len(names), "fund_start": cfg["fund_start"], "dsr_in_sample": cfg["dsr_in_sample"]}
    for k, (a, b) in w.items():
        res[k] = {"fund": stats(sim.loc[a:b, "net"]), "fund_2x_cost": stats(sim2.loc[a:b, "net"]), "bench_6040": stats(bench.loc[a:b]),
                  "ann_turnover": float(sim.loc[a:b, "turnover"].mean() * 252), "avg_gross": float(sim.loc[a:b, "gross_lev"].mean())}
    res["allocators_holdout_info_only"] = {a: stats(s[1].loc[G.HO_START:last, "net"]) for a, s in sims.items()}
    res["allocators_full_info"] = {a: {"in_sample_2008_2022_sharpe": M.sharpe(E.monthly(s[1].loc["2008-01-01":G.IS_END, "net"]))} for a, s in sims.items()}
    mret = pd.DataFrame({n: E.monthly(E.active_window(E.simulate(tg[n], mkt))["net"]) for n in names})
    res["sleeve_sharpes"] = {n: {"in_sample": M.sharpe(mret[n].loc[:G.IS_END].dropna()),
                                 "holdout": M.sharpe(mret[n].loc[G.HO_START:].dropna())} for n in names}
    res["corr_holdout"] = mret.loc[G.HO_START:].corr().round(2).to_dict()
    ho_w = A3.weights_at(mret, alloc[3:])
    res["enb_full_history_weights"] = A3.enb_and_dr(ho_w, mret)
    res["sleeve_contrib_ann_net_pnl_in_sample"] = {n: float(spnl.loc[fs:G.IS_END, n].mean() * 252) for n in names}
    res["sleeve_contrib_ann_net_pnl_holdout"] = {n: float(spnl.loc[G.HO_START:, n].mean() * 252) for n in names}
    exp = E.held_from_decisions(fr.decisions, mkt.adj.index)
    (OUT / "backtest").mkdir(exist_ok=True)
    sim.loc[fs:].to_csv(OUT / "backtest" / "fund_daily.csv")
    spnl.loc[fs:].to_csv(OUT / "backtest" / "sleeve_pnl_daily.csv")
    bench.loc[fs:].rename("60/40").to_csv(OUT / "backtest" / "bench_6040_daily.csv")
    json.dump(res, open(OUT / "holdout_result.json", "w"), indent=1, default=float)
    for k in w:
        f, b = res[k]["fund"], res[k]["bench_6040"]
        print(f"{k:32s} {f['start']}..{f['end']} SR {f['sharpe']:.2f} [{f['sharpe_ci95'][0]:.2f},{f['sharpe_ci95'][1]:.2f}] ret {f['ann_return']:.3f} vol {f['ann_vol']:.3f} dd {f['max_dd']:.3f} 2x {res[k]['fund_2x_cost']['sharpe']:.2f} to {res[k]['ann_turnover']:.1f} | 60/40 SR {b['sharpe']:.2f} ret {b['ann_return']:.3f} dd {b['max_dd']:.3f}")
    print({a: round(v["sharpe"], 2) for a, v in res["allocators_holdout_info_only"].items()})
    print({n: (round(v["in_sample"], 2), round(v["holdout"], 2)) for n, v in res["sleeve_sharpes"].items()})
