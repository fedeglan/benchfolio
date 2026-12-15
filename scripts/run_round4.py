"""Round 4, in-sample only (<= 2022-12-31): strategy book standalone funds, 16 combiners, leaderboard, MCS, flagship rule.
The holdout is read only by scripts/run_round4_holdout.py after the freeze commit."""
import json

import numpy as np
import pandas as pd

from spl import config as C
from spl import metrics as M
from spl.fund import allocators3 as A3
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
N_TRIALS = 43


def monthly_stats(sim, a, b, sim2=None):
    r = sim.loc[a:b]
    m = E.monthly(r["net"])
    lo, hi = M.bootstrap_sharpe_ci(m.values, seed=C.SEED)
    out = {"sharpe": M.sharpe(m), "ci": [lo, hi], "ann_return": M.ann_return(m), "ann_vol": M.ann_vol(m), "max_dd": M.max_drawdown(m),
           "turnover": float(r["turnover"].mean() * 252), "n_months": int(len(m))}
    if sim2 is not None:
        out["sharpe_2x_cost"] = M.sharpe(E.monthly(sim2.loc[a:b, "net"]))
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    mkt = load_market()
    mis = mkt.truncate(G.IS_END)
    tg = {n: S.by_name(n).targets(mis) for n in BOOK}
    # ---- strategy book: standalone funds
    strat, strat_sims = {}, {}
    for n in BOOK:
        fr = PF.build_fund(mis, [n], "SOLO", sleeve_targets={n: tg[n]})
        sim, spnl, info = PF.simulate_fund(mis, fr)
        a = E.active_window(sim).index[0]
        strat_sims[n] = sim
        strat[n] = {"start": str(a.date()), **monthly_stats(sim, a, G.IS_END)}
        gp = C.ROOT / "reports" / "round3" / f"gate_{n}.json"
        strat[n]["gate_v3"] = ("passed" if json.load(open(gp)).get("passed") else "failed") if gp.exists() else None
    gt = G.evaluate("tail_hedge", tg["tail_hedge"], mis)
    strat["tail_hedge"]["gate_v3"] = "passed" if gt["passed"] else "failed"
    json.dump(strat, open(OUT / "strategies_in_sample.json", "w"), indent=1, default=float)
    print(pd.DataFrame(strat).T[["start", "sharpe", "ann_vol", "max_dd", "gate_v3"]].to_string(float_format=lambda x: f"{x:.2f}"))
    # ---- standalone monthly returns of strategies (for ENB and correlation)
    mret = pd.DataFrame({n: E.monthly(E.active_window(E.simulate(tg[n], mis))["net"]) for n in BOOK})
    mret.corr(min_periods=36).round(2).to_csv(OUT / "strategy_corr_in_sample.csv")
    # ---- combiners
    res, sims, W = {}, {}, {}
    for name in CB.ALL_COMBINERS:
        fr = PF.build_fund(mis, BOOK, "x:" + name, sleeve_targets=tg)
        sim, spnl, info = PF.simulate_fund(mis, fr)
        sim2, _, _ = PF.simulate_fund(mis, fr, cost_mult=2.0)
        sims[name], W[name] = (sim, sim2), fr.alloc.loc[START:G.IS_END]
        st = monthly_stats(sim, START, G.IS_END, sim2)
        wm = W[name].mean()
        st["score"] = st["sharpe"] - 0.02 * st["turnover"]
        st.update(A3.enb_and_dr(wm[wm > 0], mret.loc[:G.IS_END]))
        res[name] = st
        print(name, round(st["sharpe"], 2), round(st["max_dd"], 3), round(st["turnover"], 1), round(st["enb"], 1), flush=True)
    r_ew = E.monthly(sims["EW"][0].loc[START:G.IS_END, "net"])
    for name in res:
        r = E.monthly(sims[name][0].loc[START:G.IS_END, "net"])
        if name != "EW":
            d, ci, p = M.paired_bootstrap_sharpe_diff(r.values, r_ew.values, seed=C.SEED)
            res[name].update({"diff_vs_EW": d, "diff_ci": list(ci), "p_vs_EW": p})
    # ---- DSR over all trials
    trial = [json.load(open(C.ROOT / "reports" / "gate" / f"{n}.json"))["sharpe"] for n in
             ["xasset_baseline", "xasset_ml", "ts_trend", "vix_carry", "st_reversal", "risk_parity", "fx_carry_value"]]
    trial += [json.load(open(C.ROOT / "reports" / "round2" / f"gate_{n}.json"))["sharpe"] for n in
              ["ts_trend_v2", "sector_mom", "low_beta", "tom_seasonality", "crypto_trend", "bond_carry", "cmdty_mom"]]
    trial += [json.load(open(C.ROOT / "reports" / "round3" / f"gate_{n}.json")).get("sharpe") for n in
              ["dual_mom", "faber_gtaa", "quality_spread", "size_trend", "value_trend", "em_dm_mom", "gold_real", "curve_slope",
               "credit_trend", "crypto_xs", "vix_volscaled", "pairs_rev"]]
    trial += [strat["tail_hedge"]["sharpe"]] + [res[n]["sharpe"] for n in res]
    trial = np.array([t for t in trial if t is not None and np.isfinite(t)])
    for name in res:
        r = E.monthly(sims[name][0].loc[START:G.IS_END, "net"])
        res[name]["dsr"] = M.deflated_sharpe(r.values, trial / np.sqrt(12), n_trials=N_TRIALS)["dsr"]
    # ---- MCS
    names = list(res)
    L = -np.column_stack([E.monthly(sims[n][0].loc[START:G.IS_END, "net"]).values for n in names])
    pv, keep = mcs(L, alpha=0.10, seed=C.SEED)
    for i, n in enumerate(names):
        res[n]["mcs_p"], res[n]["in_mcs90"] = float(pv[i]), bool(keep[i])
    # ---- flagship rule
    flagship, qual = "ERC", []
    for n in res:
        if n == "ERC":
            continue
        r = E.monthly(sims[n][0].loc[START:G.IS_END, "net"])
        r0 = E.monthly(sims["ERC"][0].loc[START:G.IS_END, "net"])
        d, ci, p = M.paired_bootstrap_sharpe_diff(r.values, r0.values, seed=C.SEED)
        res[n]["diff_vs_ERC"], res[n]["p_vs_ERC"] = d, p
        if res[n]["score"] >= res["ERC"]["score"] + 0.10 and p < 0.10:
            qual.append(n)
    if qual:
        flagship = max(qual, key=lambda n: res[n]["score"])
    print(pd.DataFrame(res).T[["sharpe", "max_dd", "turnover", "enb", "sharpe_2x_cost", "p_vs_EW", "dsr", "mcs_p", "in_mcs90", "score"]].to_string(float_format=lambda x: f"{x:.2f}"))
    print("qualifiers", qual, "flagship", flagship)
    # ---- GBM explanation + purged-CV rank IC on the last in-sample fit
    from sklearn.ensemble import GradientBoostingRegressor
    ctx = CB.macro_ctx(mis, mret.index)
    R = mret.loc[:G.IS_END]
    X, y, _, mask = CB.panel(R, ctx.loc[:G.IS_END])
    rows = [(j, i) for j in range(len(R) - 2) for i in range(R.shape[1]) if mask[j, i] and np.isfinite(y[j, i])]
    Xt, yt = np.array([X[j, i] for j, i in rows]), np.clip(np.array([y[j, i] for j, i in rows]), -5, 5)
    mk = lambda: GradientBoostingRegressor(n_estimators=100, max_depth=3, learning_rate=0.05, subsample=0.8, min_samples_leaf=40, random_state=C.SEED)
    ics = []
    order = np.argsort([j for j, _ in rows], kind="stable")
    for tr, te in CB.purged_kfold(len(rows), 5, 1):
        pr = mk().fit(Xt[tr], yt[tr]).predict(Xt[te])
        ics.append(float(pd.Series(pr).corr(pd.Series(yt[te]), method="spearman")))
    gm = mk().fit(Xt, yt)
    try:
        import shap
        sv = np.abs(shap.TreeExplainer(gm).shap_values(Xt)).mean(0)
        how = "mean |SHAP| (TreeExplainer)"
    except Exception:
        sv, how = gm.feature_importances_, "impurity importance"
    imp = {f: float(v) for f, v in sorted(zip(CB.FEATURES, sv), key=lambda z: -z[1])}
    print("GBM purged-CV rank IC", np.round(ics, 3), "importance", {k: round(v, 3) for k, v in list(imp.items())[:4]})
    json.dump({"window": [str(START.date()), str(G.IS_END.date())], "n_trials": N_TRIALS, "results": res, "qualifiers": qual,
               "flagship": flagship, "gbm_purged_cv_rank_ic": ics, "gbm_importance": imp, "gbm_importance_method": how,
               "flagship_rule": json.load(open(C.ROOT / "prereg" / "round4" / "combiners.json"))["evaluation"]["flagship_rule"]},
              open(OUT / "leaderboard_in_sample.json", "w"), indent=1, default=float)
    json.dump({"round": 4, "strategies": BOOK, "flagship": "x:" + flagship, "combiners": ["x:" + n for n in CB.ALL_COMBINERS],
               "n_trials": N_TRIALS, "limits": PF.LIMITS}, open(OUT / "frozen_config.json", "w"), indent=1)
