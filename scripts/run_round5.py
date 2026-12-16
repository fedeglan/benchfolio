"""Round 5: ONE walk-forward over the full history. Catalogue standalone funds + 16 combiners at catalogue size.
Outputs reports/round5/*.json, corr csv, heatmap/dendrogram. Parallel over strategies/combiners (fork)."""
import json
import multiprocessing as mp
import pickle
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd

from benchfolio._engine import config as C
from benchfolio._engine import metrics as M
from benchfolio._engine.fund import allocators3 as A3
from benchfolio._engine.fund import combiners as CB
from benchfolio._engine.fund import engine as E
from benchfolio._engine.fund import portfolio as PF
from benchfolio._engine.fund import sleeves as S
from benchfolio._engine.fund.catalogue import CATALOGUE, FAMILY, PARENT
from benchfolio._engine.fund.market import load_market
from benchfolio._engine.fund.mcs import mcs

OUT = C.reports_dir() / "round5"
CACHE = OUT / "_cache.pkl"
MKT = TG = None


def _solo(n):
    fr = PF.build_fund(MKT, [n], "SOLO", sleeve_targets={n: TG[n]})
    sim, _, _ = PF.simulate_fund(MKT, fr)
    return n, sim


def _comb(name):
    fr = PF.build_fund(MKT, CATALOGUE, "x:" + name, sleeve_targets=TG)
    sim, _, _ = PF.simulate_fund(MKT, fr)
    sim2, _, _ = PF.simulate_fund(MKT, fr, cost_mult=2.0)
    return name, sim, sim2, fr.alloc


VM_TARGET = 0.10          # common annual volatility used to compare strategies at equal risk (ex post)


def stats(sim, a, b=None, sim2=None):
    """Net statistics over [a, b]. ``vm`` restates return, drawdown, turnover and cost drag at a common 10% volatility
    (the whole net return stream, costs included, scaled by 10% / realised volatility), so rankings compare equal risk."""
    r = sim.loc[a:b]
    m = E.monthly(r["net"])
    lo, hi = M.bootstrap_sharpe_ci(m.values, seed=C.SEED)
    vol = M.ann_vol(m)
    k = VM_TARGET / vol if vol > 0 else 0.0
    turnover = float(r["turnover"].mean() * 252)
    cost = float((r["cost"] + r["borrow"]).mean() * 252)
    out = {"sharpe": M.sharpe(m), "ci": [lo, hi], "ann_return": M.ann_return(m), "ann_vol": vol, "max_dd": M.max_drawdown(m),
           "turnover": turnover, "cost_drag": cost, "n_months": int(len(m)), "risk_scale": float(k),
           "vm": {"ann_return": M.ann_return(m * k), "max_dd": M.max_drawdown(m * k), "turnover": turnover * k, "cost_drag": cost * k}}
    if sim2 is not None:
        out["sharpe_2x_cost"] = M.sharpe(E.monthly(sim2.loc[a:b, "net"]))
    return out


def prior_trials() -> tuple[list[float], list[float]]:
    """Annual Sharpe ratios of every strategy and every combiner evaluated in rounds 1-4 (other windows; see docs/research-log.md).
    Each file is one evaluation; repeated evaluations of the same strategy on another window count as separate trials."""
    rep = C.reports_dir()

    def load(rel):
        p_ = rep / rel
        if not p_.exists():
            raise FileNotFoundError(f"prior trial record missing: {p_} (the trial count of the Deflated Sharpe depends on it)")
        return json.loads(p_.read_text())
    strat = [load(f"gate/{n}.json").get("sharpe") for n in ("xasset_baseline", "xasset_ml", "ts_trend", "vix_carry", "st_reversal",
                                                          "risk_parity", "fx_carry_value")]
    for rd in ("round2", "round3"):
        files = sorted((rep / rd).glob("gate_*.json"))
        if not files:
            raise FileNotFoundError(f"no gate_*.json under {rep / rd}")
        strat += [json.loads(f_.read_text()).get("sharpe") for f_ in files]
    strat += [v.get("sharpe") for v in load("round4/strategies_selection_window.json").values()]
    comb = [v.get("sharpe") for v in load("allocators_all_candidates.json").get("results", {}).values()]
    comb += [v.get("sharpe_common_window") for v in load("round2/allocators_selection_window.json").get("results", {}).values()]
    comb += [v.get("sharpe") for v in load("round3/allocators_selection_window.json").get("results", {}).values()]
    comb += [v.get("sharpe") for v in load("round4/leaderboard_selection_window.json").get("results", {}).values()]
    def keep(xs):
        return [float(x) for x in xs if x is not None and np.isfinite(x)]

    return keep(strat), keep(comb)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    MKT = load_market()
    TG = {n: S.by_name(n).targets(MKT) for n in CATALOGUE}
    ctx = mp.get_context("fork")
    with ctx.Pool(7) as pool:
        solo = dict(pool.map(_solo, CATALOGUE))
    sact = {n: E.active_window(s) for n, s in solo.items()}
    mret = pd.DataFrame({n: E.monthly(sact[n]["net"]) for n in CATALOGUE})
    live36 = mret.notna().rolling(36).sum().ge(36)
    start = live36.sum(axis=1).ge(20).idxmax()
    START, END = cast("pd.Timestamp", start), cast("pd.Timestamp", MKT.adj.index[-1])
    print("window", START.date(), END.date(), flush=True)
    strat = {n: {"family": FAMILY[n], "variant_of": PARENT[n], "start": str(sact[n].index[0].date()),
                 **stats(solo[n], max(START, sact[n].index[0]), END)} for n in CATALOGUE}
    Path(OUT / "strategies.json").write_text(json.dumps(strat, indent=1, default=float))
    mret.loc[START:].corr(min_periods=36).round(3).to_csv(OUT / "strategy_corr.csv")
    with ctx.Pool(7) as pool:
        out = pool.map(_comb, CB.ALL_COMBINERS)
    sims = {n: (s1, s2) for n, s1, s2, _ in out}
    W = {n: a for n, _, _, a in out}
    Path(CACHE).write_bytes(pickle.dumps({"sims": sims, "W": W, "solo": solo}))
    res = {}
    for n in CB.ALL_COMBINERS:
        st = stats(sims[n][0], START, END, sims[n][1])
        st["score"] = st["sharpe"] - 0.02 * st["vm"]["turnover"]       # turnover compared at equal risk
        wm = W[n].loc[START:].mean()
        st.update(A3.enb_and_dr(wm[wm > 0], mret.loc[START:]))
        res[n] = st
    r = {n: E.monthly(sims[n][0].loc[START:END, "net"]) for n in res}
    for n in res:
        if n != "EW":
            d, ci, p = M.paired_bootstrap_sharpe_diff(r[n].values, r["EW"].values, seed=C.SEED)
            res[n].update({"diff_vs_EW": d, "diff_ci": list(ci), "p_vs_EW": p})
        if n != "ERC":
            d, ci, p = M.paired_bootstrap_sharpe_diff(r[n].values, r["ERC"].values, seed=C.SEED)
            res[n].update({"diff_vs_ERC": d, "p_vs_ERC": p})
    names = list(res)
    # Deflated Sharpe, one family at a time. The benchmark SR0 is the expected maximum Sharpe over the N trials of the family
    # that was actually searched, with the cross-trial variance of that family only (strategies and combiners are never mixed).
    prior_s, prior_c = prior_trials()
    comb_trials = np.array(prior_c + [res[n]["sharpe"] for n in names])
    strat_trials = np.array(prior_s + [strat[n]["sharpe"] for n in CATALOGUE])
    for n in names:
        d = M.deflated_sharpe(r[n].values, comb_trials / np.sqrt(12), n_trials=len(comb_trials))
        d16 = M.deflated_sharpe(r[n].values, np.array([res[k]["sharpe"] for k in names]) / np.sqrt(12), n_trials=len(names))
        res[n].update({"dsr": d["dsr"], "sr0_annual": d["sr0_annual"], "dsr_round_only": d16["dsr"], "sr0_round_only_annual": d16["sr0_annual"]})
    for n in CATALOGUE:
        mm = mret[n].loc[max(START, sact[n].index[0]):].dropna()
        d = M.deflated_sharpe(mm.values, strat_trials / np.sqrt(12), n_trials=len(strat_trials))
        strat[n].update({"dsr": d["dsr"], "sr0_annual": d["sr0_annual"]})
    Path(OUT / "strategies.json").write_text(json.dumps(strat, indent=1, default=float))
    dsr_spec = {"combiner_family": {"n_trials": len(comb_trials), "of_which_this_round": len(names), "sharpe_std_annual": float(np.std(comb_trials, ddof=1)),
                                    "sr0_annual": res[names[0]]["sr0_annual"]},
                "strategy_family": {"n_trials": len(strat_trials), "of_which_this_round": len(CATALOGUE),
                                    "sharpe_std_annual": float(np.std(strat_trials, ddof=1)), "sr0_annual": strat[CATALOGUE[0]]["sr0_annual"]}}
    # Model Confidence Set on volatility-matched returns: raw returns would rank leverage, not skill.
    Rvm = np.column_stack([r[n].values * res[n]["risk_scale"] for n in names])
    pv, keep = mcs(-Rvm, alpha=0.10, seed=C.SEED)
    for i, n in enumerate(names):
        res[n]["mcs_p"], res[n]["in_mcs90"] = float(pv[i]), bool(keep[i])
    pv_raw, keep_raw = mcs(-np.column_stack([r[n].to_numpy() for n in names]), alpha=0.10, seed=C.SEED)
    mcs_raw = {"retained": int(keep_raw.sum()), "retained_names": [n for n, k_ in zip(names, keep_raw, strict=True) if k_],
               "corr_vol_mean": float(np.corrcoef([res[n]["ann_vol"] for n in names], [res[n]["ann_return"] for n in names])[0, 1])}
    # A switch needs a Sharpe that is better than ERC's, not merely different: the paired p-value is two-sided, so without the sign
    # condition a combiner that is significantly WORSE than ERC could qualify through the turnover term of the score.
    qual_two_sided = [n for n in res if n != "ERC" and res[n]["score"] >= res["ERC"]["score"] + 0.10 and res[n]["p_vs_ERC"] < 0.10]
    qual = [n for n in qual_two_sided if res[n]["diff_vs_ERC"] > 0]
    flagship = max(qual, key=lambda n: res[n]["score"]) if qual else "ERC"
    # effective number of bets: ONE definition (minimum torsion on the shrunk, PSD covariance; allocators3.enb_and_dr)
    cat_w = pd.Series(1.0 / len(CATALOGUE), index=CATALOGUE)
    catalogue_enb = A3.enb_and_dr(cat_w, mret.loc[START:])
    # subperiods (descriptive robustness): consecutive, non-overlapping blocks of about five years whose edges are snapped to
    # month-end sessions; the last block is whatever remains. Each label is the first and last date actually in the block.
    days_all = sims["EW"][0].loc[START:END].index
    mends = days_all.to_series().groupby([days_all.year, days_all.month]).max()                       # last session of every month
    cuts = [mends[mends >= START + pd.DateOffset(years=5 * k)].iloc[0] for k in range(1, 10)
            if (mends >= START + pd.DateOffset(years=5 * k)).any() and START + pd.DateOffset(years=5 * k) <= END]
    cuts = [c for c in dict.fromkeys(cuts) if c < days_all[-1]]
    blocks, a = [], days_all[0]
    for c in [*cuts, days_all[-1]]:                                                                    # every block ends on a month-end session
        blocks.append((a, c))
        a = days_all[days_all.searchsorted(c, side="right")] if days_all.searchsorted(c, side="right") < len(days_all) else c
    sub = {}
    for a, b in blocks:
        days = sims["EW"][0].loc[a:b].index
        lab = f"{days[0].date()} to {days[-1].date()}"
        sub[lab] = {n: M.sharpe(E.monthly(sims[n][0].loc[a:b, "net"])) for n in names}
        sub[lab]["_strategies_median"] = float(np.nanmedian([M.sharpe(E.monthly(sact[s]["net"].loc[a:b])) for s in CATALOGUE
                                                              if len(sact[s].loc[a:b]) > 126]))
    pd.DataFrame({"flagship": sims[flagship][0].loc[START:, "net"], "EW": sims["EW"][0].loc[START:, "net"]}).rename_axis("date").to_csv(
        OUT / "nav_flagship_vs_ew.csv", float_format="%.10g")                                          # what docs5 plots (small, committed)
    Path(OUT / "leaderboard.json").write_text(json.dumps({"window": [str(START.date()), str(END.date())], "n_strategies": len(CATALOGUE), "results": res, "dsr_spec": dsr_spec,
               "mcs_raw_returns": mcs_raw, "catalogue_enb": catalogue_enb, "vol_target_matched": VM_TARGET, "limits": PF.LIMITS,
               "qualifiers": qual, "qualifiers_without_sign_condition": qual_two_sided, "flagship": flagship, "subperiods": sub}, indent=1, default=float))
    Path(OUT / "frozen_config.json").write_text(json.dumps({"round": 5, "strategies": CATALOGUE, "flagship": "x:" + flagship, "combiners": ["x:" + n for n in CB.ALL_COMBINERS],
               "limits": PF.LIMITS}, indent=1))
    print(pd.DataFrame(res).T[["sharpe", "ann_vol", "max_dd", "turnover", "enb", "p_vs_EW", "dsr", "mcs_p", "in_mcs90", "score"]].to_string(float_format=lambda x: f"{x:.2f}"))
    print("flagship", flagship, qual, "| MCS on raw returns retains", mcs_raw["retained"])
