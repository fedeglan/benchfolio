"""Round 5: ONE walk-forward over the full history. Catalogue standalone funds + 16 combiners at catalogue size.
Outputs reports/round5/*.json, corr csv, heatmap/dendrogram. Parallel over strategies/combiners (fork)."""
import json
import multiprocessing as mp
import pickle
import sys

import numpy as np
import pandas as pd

from spl import config as C
from spl import metrics as M
from spl.fund import allocators3 as A3
from spl.fund import combiners as CB
from spl.fund import engine as E
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from spl.fund.catalogue import CATALOGUE, FAMILY, PARENT
from spl.fund.market import load_market
from spl.fund.mcs import mcs

OUT = C.ROOT / "reports" / "round5"
CACHE = OUT / "_cache.pkl"
N_TRIALS, N_TRIALS_LOW = 95, 79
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


def stats(sim, a, b=None, sim2=None):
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
    MKT = load_market()
    TG = {n: S.by_name(n).targets(MKT) for n in CATALOGUE}
    ctx = mp.get_context("fork")
    with ctx.Pool(7) as pool:
        solo = dict(pool.map(_solo, CATALOGUE))
    sact = {n: E.active_window(s) for n, s in solo.items()}
    mret = pd.DataFrame({n: E.monthly(sact[n]["net"]) for n in CATALOGUE})
    live36 = mret.notna().rolling(36).sum().ge(36)
    start = live36.sum(axis=1).ge(20).idxmax()
    START, END = start, MKT.adj.index[-1]
    print("window", START.date(), END.date(), flush=True)
    strat = {n: {"family": FAMILY[n], "variant_of": PARENT[n], "start": str(sact[n].index[0].date()),
                 **stats(solo[n], max(START, sact[n].index[0]), END)} for n in CATALOGUE}
    json.dump(strat, open(OUT / "strategies.json", "w"), indent=1, default=float)
    mret.loc[START:].corr(min_periods=36).round(3).to_csv(OUT / "strategy_corr.csv")
    with ctx.Pool(7) as pool:
        out = pool.map(_comb, CB.ALL_COMBINERS)
    sims = {n: (s1, s2) for n, s1, s2, _ in out}
    W = {n: a for n, _, _, a in out}
    pickle.dump({"sims": sims, "W": W, "solo": solo}, open(CACHE, "wb"))
    res = {}
    for n in CB.ALL_COMBINERS:
        st = stats(sims[n][0], START, END, sims[n][1])
        st["score"] = st["sharpe"] - 0.02 * st["turnover"]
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
    # DSR over all configurations tried
    prior = []
    for rd, names in [("gate", ["xasset_baseline", "xasset_ml", "ts_trend", "vix_carry", "st_reversal", "risk_parity", "fx_carry_value"]),
                      ("round2", ["ts_trend_v2", "sector_mom", "low_beta", "tom_seasonality", "crypto_trend", "bond_carry", "cmdty_mom"]),
                      ("round3", ["dual_mom", "faber_gtaa", "quality_spread", "size_trend", "value_trend", "em_dm_mom", "gold_real", "curve_slope",
                                  "credit_trend", "crypto_xs", "vix_volscaled", "pairs_rev"])]:
        for n in names:
            p_ = C.ROOT / "reports" / rd / (f"{n}.json" if rd == "gate" else f"gate_{n}.json")
            if p_.exists():
                prior.append(json.load(open(p_)).get("sharpe"))
    trial = np.array([t for t in prior + [strat[n]["sharpe"] for n in CATALOGUE] + [res[n]["sharpe"] for n in res] if t is not None and np.isfinite(t)])
    for n in res:
        for key, nt in (("dsr", N_TRIALS), ("dsr_n79", N_TRIALS_LOW)):
            res[n][key] = M.deflated_sharpe(r[n].values, trial / np.sqrt(12), n_trials=nt)["dsr"]
    names = list(res)
    L = -np.column_stack([r[n].values for n in names])
    pv, keep = mcs(L, alpha=0.10, seed=C.SEED)
    for i, n in enumerate(names):
        res[n]["mcs_p"], res[n]["in_mcs90"] = float(pv[i]), bool(keep[i])
    qual = [n for n in res if n != "ERC" and res[n]["score"] >= res["ERC"]["score"] + 0.10 and res[n]["p_vs_ERC"] < 0.10]
    flagship = max(qual, key=lambda n: res[n]["score"]) if qual else "ERC"
    # subperiods (descriptive robustness): 5-year blocks and 2023+
    edges = list(pd.date_range(START, END, freq="5YS"))
    blocks = [(a, min(a + pd.DateOffset(years=5) - pd.Timedelta(days=1), END)) for a in edges] + [(pd.Timestamp("2023-01-01"), END)]
    sub = {}
    for a, b in blocks:
        lab = f"{a.year}-{b.year}" if a.year != 2023 or b != END or a != edges[-1] else "2023+"
        if a == pd.Timestamp("2023-01-01"):
            lab = "recent 2023+"
        sub[lab] = {n: M.sharpe(E.monthly(sims[n][0].loc[a:b, "net"])) for n in names}
        sub[lab]["_strategies_median"] = float(np.nanmedian([M.sharpe(E.monthly(sact[s]["net"].loc[a:b])) for s in CATALOGUE
                                                              if len(sact[s].loc[a:b]) > 126]))
    json.dump({"window": [str(START.date()), str(END.date())], "n_trials": N_TRIALS, "n_strategies": len(CATALOGUE), "results": res,
               "qualifiers": qual, "flagship": flagship, "subperiods": sub}, open(OUT / "leaderboard.json", "w"), indent=1, default=float)
    json.dump({"round": 5, "strategies": CATALOGUE, "flagship": "x:" + flagship, "combiners": ["x:" + n for n in CB.ALL_COMBINERS],
               "n_trials": N_TRIALS, "limits": PF.LIMITS}, open(OUT / "frozen_config.json", "w"), indent=1)
    print(pd.DataFrame(res).T[["sharpe", "max_dd", "turnover", "enb", "p_vs_EW", "dsr", "mcs_p", "in_mcs90", "score"]].to_string(float_format=lambda x: f"{x:.2f}"))
    print("flagship", flagship, qual)
