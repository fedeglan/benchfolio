"""One-shot evaluation of the frozen round-4 book and combiners on the 2023+ window (PARTIALLY CONTAMINATED: seen in rounds 2-3).
Also writes the daily backtest series used by the tearsheet."""
import json

import numpy as np
import pandas as pd

from spl import config as C
from spl import metrics as M
from spl.fund import combiners as CB
from spl.fund import engine as E
from spl.fund import gate3 as G
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from spl.fund.book import BOOK
from spl.fund.market import load_market
from spl.fund.mcs import mcs

OUT = C.ROOT / "reports" / "round4"
START = pd.Timestamp("2008-01-01")


def st(sim, a, b, sim2=None):
    r = sim.loc[a:b]
    m = E.monthly(r["net"])
    lo, hi = M.bootstrap_sharpe_ci(m.values, seed=C.SEED) if len(m) >= 12 else (np.nan, np.nan)
    o = {"sharpe": M.sharpe(m), "ci": [lo, hi], "ann_return": M.ann_return(m), "ann_vol": M.ann_vol(m), "max_dd": M.max_drawdown(m),
         "turnover": float(r["turnover"].mean() * 252), "n_months": int(len(m))}
    if sim2 is not None:
        o["sharpe_2x_cost"] = M.sharpe(E.monthly(sim2.loc[a:b, "net"]))
    return o


if __name__ == "__main__":
    fz = json.load(open(OUT / "frozen_config.json"))
    mkt = load_market()
    tg = {n: S.by_name(n).targets(mkt) for n in BOOK}
    last = mkt.adj.index[-1]
    bench = (mkt.adj["SPY"].pct_change(fill_method=None) * 0.6 + mkt.adj["AGG"].pct_change(fill_method=None) * 0.4) - mkt.rf_daily
    (OUT / "backtest").mkdir(exist_ok=True)
    res = {"strategies": {}, "combiners": {}, "flagship": fz["flagship"]}
    daily = {}
    for n in BOOK:
        fr = PF.build_fund(mkt, [n], "SOLO", sleeve_targets={n: tg[n]})
        sim, _, _ = PF.simulate_fund(mkt, fr)
        a = E.active_window(sim).index[0]
        daily["S:" + n] = sim["net"].loc[a:]
        res["strategies"][n] = {"start": str(a.date()), "in_sample": st(sim, a, G.IS_END), "holdout": st(sim, G.HO_START, last), "full": st(sim, a, last)}
    sims = {}
    for name in CB.ALL_COMBINERS:
        fr = PF.build_fund(mkt, BOOK, "x:" + name, sleeve_targets=tg)
        sim, _, _ = PF.simulate_fund(mkt, fr)
        sim2, _, _ = PF.simulate_fund(mkt, fr, cost_mult=2.0)
        sims[name] = (sim, sim2)
        daily["C:" + name] = sim["net"].loc[START:]
        res["combiners"][name] = {"in_sample": st(sim, START, G.IS_END, sim2), "holdout": st(sim, G.HO_START, last, sim2),
                                  "avg_gross": float(sim.loc[G.HO_START:, "gross_lev"].mean())}
        print(name, round(res["combiners"][name]["in_sample"]["sharpe"], 2), round(res["combiners"][name]["holdout"]["sharpe"], 2), flush=True)
    r_ew = E.monthly(sims["EW"][0].loc[G.HO_START:last, "net"])
    for n in sims:
        r = E.monthly(sims[n][0].loc[G.HO_START:last, "net"])
        if n != "EW":
            d, ci, p = M.paired_bootstrap_sharpe_diff(r.values, r_ew.values, seed=C.SEED)
            res["combiners"][n]["holdout"].update({"diff_vs_EW": d, "p_vs_EW": p})
    names = list(sims)
    L = -np.column_stack([E.monthly(sims[n][0].loc[G.HO_START:last, "net"]).values for n in names])
    pv, keep = mcs(L, alpha=0.10, seed=C.SEED)
    for i, n in enumerate(names):
        res["combiners"][n]["holdout"]["mcs_p"], res["combiners"][n]["holdout"]["in_mcs90"] = float(pv[i]), bool(keep[i])
    res["bench_6040"] = {"in_sample": st(pd.DataFrame({"net": bench, "turnover": 0.0}), START, G.IS_END),
                         "holdout": st(pd.DataFrame({"net": bench, "turnover": 0.0}), G.HO_START, last)}
    res["holdout_label"] = "partially contaminated (seen in rounds 2 and 3); the real out-of-sample is the live paper record"
    daily["BENCH_6040"] = bench.loc[START:]
    pd.DataFrame(daily).to_csv(OUT / "backtest" / "daily_net.csv")
    json.dump(res, open(OUT / "holdout_result.json", "w"), indent=1, default=float)
    f = fz["flagship"].split(":")[1]
    print("FLAGSHIP", f, {k: round(res["combiners"][f][k]["sharpe"], 2) for k in ("in_sample", "holdout")}, "60/40", round(res["bench_6040"]["holdout"]["sharpe"], 2))
    print(sorted(((round(v["holdout"]["sharpe"], 2), k) for k, v in res["combiners"].items()), reverse=True)[:6])
