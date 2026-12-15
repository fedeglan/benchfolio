"""One-shot evaluation of the FROZEN round-2 fund (reports/round2/frozen_config.json) on in-sample vs holdout.
Run once, after the freeze commit. Everything written here is reported whatever it says."""
import json

import numpy as np
import pandas as pd

from spl import config as C
from spl import metrics as M
from spl.fund import engine as E
from spl.fund import gate2 as G
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from spl.fund.market import load_market

OUT = C.ROOT / "reports" / "round2"


def stats(r_daily: pd.Series) -> dict:
    m = E.monthly(r_daily)
    lo, hi = M.bootstrap_sharpe_ci(m.values, seed=C.SEED) if len(m) >= 12 else (np.nan, np.nan)
    return {"start": str(r_daily.index[0].date()), "end": str(r_daily.index[-1].date()), "n_months": int(len(m)),
            "sharpe": M.sharpe(m), "sharpe_ci95": [lo, hi], "ann_return": M.ann_return(m), "ann_vol": M.ann_vol(m),
            "max_dd": M.max_drawdown(m)}


if __name__ == "__main__":
    cfg = json.load(open(OUT / "frozen_config.json"))
    mkt = load_market()
    names, alloc = cfg["sleeves"], cfg["allocator"]
    fr = PF.build_fund(mkt, names, alloc)
    sim, spnl, info = PF.simulate_fund(mkt, fr)
    sim2, _, _ = PF.simulate_fund(mkt, fr, cost_mult=2.0)
    act = E.active_window(sim)
    fs = act.index[0]
    bench = (mkt.adj["SPY"].pct_change(fill_method=None) * 0.6 + mkt.adj["AGG"].pct_change(fill_method=None) * 0.4) - mkt.rf_daily
    w = {"in_sample": (fs, G.IS_END), "holdout": (G.HO_START, sim.index[-1]), "full": (fs, sim.index[-1])}
    res = {"allocator": alloc, "sleeves": names, "fund_start": str(fs.date())}
    for k, (a, b) in w.items():
        res[k] = {"fund": stats(sim.loc[a:b, "net"]), "fund_2x_cost": stats(sim2.loc[a:b, "net"]),
                  "bench_6040": stats(bench.loc[a:b]),
                  "ann_turnover": float(sim.loc[a:b, "turnover"].mean() * 252), "avg_gross": float(sim.loc[a:b, "gross_lev"].mean())}
    # in-sample deflated Sharpe, N = all trials
    r_is = E.monthly(sim.loc[fs:G.IS_END, "net"])
    adm = json.load(open(OUT / "admission.json"))
    v1 = [json.load(open(C.ROOT / "reports" / "gate" / f"{n}.json"))["sharpe"] for n in
          ["xasset_baseline", "xasset_ml", "ts_trend", "vix_carry", "st_reversal", "risk_parity", "fx_carry_value"]]
    v2 = [json.load(open(OUT / f"gate_{n}.json"))["sharpe"] for n in
          ["ts_trend_v2", "sector_mom", "low_beta", "tom_seasonality", "crypto_trend", "bond_carry", "cmdty_mom"]]
    res["dsr_in_sample"] = M.deflated_sharpe(r_is.values, np.array(v1 + v2) / np.sqrt(12), n_trials=adm["n_trials"])
    # every candidate, stand-alone, in-sample vs holdout (informational: no decision uses the holdout column)
    cand = {}
    mret = {}
    for n in ["ts_trend_v2", "sector_mom", "low_beta", "vix_carry", "risk_parity", "tom_seasonality", "crypto_trend", "bond_carry", "cmdty_mom"]:
        s = E.active_window(E.simulate(S.by_name(n).targets(mkt), mkt))["net"]
        mret[n] = E.monthly(s)
        ho = s.loc[G.HO_START:]
        cand[n] = {"in_sample_sharpe": M.sharpe(E.monthly(s.loc[:G.IS_END])), "holdout_sharpe": M.sharpe(E.monthly(ho)),
                   "admitted": n in names}
    res["candidates"] = cand
    mm = pd.DataFrame(mret)
    res["corr_holdout"] = mm.loc[G.HO_START:].corr().round(2).to_dict()
    res["corr_fund_sleeves_in_sample"] = mm.loc[:G.IS_END, names].corr().round(2).to_dict()
    res["avg_pairwise_corr_in_sample_all9"] = float(pd.read_csv(OUT / "sleeve_corr_in_sample.csv", index_col=0).where(
        ~np.eye(9, dtype=bool)).stack().mean())
    res["sleeve_contrib_ann_net_pnl_in_sample"] = {n: float(spnl.loc[fs:G.IS_END, n].mean() * 252) for n in names}
    res["sleeve_contrib_ann_net_pnl_holdout"] = {n: float(spnl.loc[G.HO_START:, n].mean() * 252) for n in names}
    (OUT / "backtest").mkdir(exist_ok=True)
    sim.loc[fs:].to_csv(OUT / "backtest" / "fund_daily.csv")
    spnl.loc[fs:].to_csv(OUT / "backtest" / "sleeve_pnl_daily.csv")
    bench.loc[fs:].rename("60/40").to_csv(OUT / "backtest" / "bench_6040_daily.csv")
    json.dump(res, open(OUT / "holdout_result.json", "w"), indent=1, default=float)
    for k in w:
        f, b = res[k]["fund"], res[k]["bench_6040"]
        print(f"{k:10s} {f['start']}..{f['end']} fund SR {f['sharpe']:.2f} ci[{f['sharpe_ci95'][0]:.2f},{f['sharpe_ci95'][1]:.2f}] ret {f['ann_return']:.3f} vol {f['ann_vol']:.3f} dd {f['max_dd']:.3f} | 2x {res[k]['fund_2x_cost']['sharpe']:.2f} | 60/40 SR {b['sharpe']:.2f} ret {b['ann_return']:.3f} dd {b['max_dd']:.3f}")
    print("DSR", {k: round(v, 3) for k, v in res["dsr_in_sample"].items()})
    print({n: (round(c["in_sample_sharpe"], 2), round(c["holdout_sharpe"], 2)) for n, c in cand.items()})
    print("avg corr is", round(res["avg_pairwise_corr_in_sample_all9"], 3), "contrib IS", {k: round(v, 3) for k, v in res["sleeve_contrib_ann_net_pnl_in_sample"].items()}, "HO", {k: round(v, 3) for k, v in res["sleeve_contrib_ann_net_pnl_holdout"].items()})
