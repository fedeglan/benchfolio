"""End-to-end research run: panel -> walk-forward models -> backtests -> inference tables.

Everything written to results/ comes from this function; seeds are fixed in config.SEED.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import backtest as B
from . import config as C
from . import metrics as M
from . import models as MD
from . import panel as P

NOISE = ["noise_1", "noise_2", "noise_3"]
SIGNAL_ONLY = C.TREND_FEATURES + ["mom_3", "mom_6", "mom_12_1", "mom_12_1_cls", "carry"]
COST_MULTS = [0.5, 1.0, 2.0]


def benchmarks(adj: pd.DataFrame, rf: pd.Series, dates, execd) -> pd.DataFrame:
    """Monthly 60/40 (SPY/AGG, rebalanced monthly) and SPY, as excess of cash, exec-to-exec."""
    rows = {}
    for i in range(len(dates) - 1):
        e0, e1 = execd[dates[i]], execd[dates[i + 1]]
        r = adj.loc[e1] / adj.loc[e0] - 1
        cash = rf.loc[e0] * (e1 - e0).days / 365.0
        rows[dates[i]] = {"SPY": r["SPY"] - cash, "60/40": 0.6 * r["SPY"] + 0.4 * r["AGG"] - cash}
    return pd.DataFrame(rows).T


def summarize(r: pd.Series, bench: pd.DataFrame) -> dict:
    lo, hi = M.bootstrap_sharpe_ci(r.values, seed=C.SEED)
    return {"ann_return": M.ann_return(r), "ann_vol": M.ann_vol(r), "sharpe": M.sharpe(r),
            "sharpe_ci_lo": lo, "sharpe_ci_hi": hi, "max_dd": M.max_drawdown(r),
            "corr_spy": float(r.corr(bench["SPY"])), "corr_6040": float(r.corr(bench["60/40"])),
            "skew": float(r.skew()), "n_months": int(len(r))}


def run_all(save: bool = True, n_boot: int = 5000) -> dict:
    adj, close, divs, macro = P.load_inputs()
    X = P.build_panel(adj, close, divs, macro)
    rng = np.random.default_rng(C.SEED)
    for n in NOISE:
        X[n] = rng.standard_normal(len(X))
    # drop a trailing partial-month date (live as-of row); keep the last true month-end unlabelled
    last = X.index.get_level_values(0).max()
    if (last + pd.offsets.BDay(1)).month == last.month:
        X = X[X.index.get_level_values(0) < last]
    last_year = int(X.index.get_level_values(0).max().year)

    # ---------------- models
    log: list = []
    kept: list = []
    s_ml = MD.walk_forward(X, C.FEATURES, 2005, last_year, log=log, keep_models=kept)
    oos_dates = s_ml.index.get_level_values(0).unique().sort_values()
    s_base = MD.baseline_score(X).loc[s_ml.index]
    fixed_scores = {}
    for i, p in enumerate(MD.GRID):
        fixed_scores[i] = MD.walk_forward(X, C.FEATURES, 2005, last_year, params=p)
    s_noise = MD.walk_forward(X, NOISE, 2005, last_year, params=MD.GRID[0])
    s_sig = MD.walk_forward(X, SIGNAL_ONLY, 2005, last_year, log=None)

    # ---------------- backtests (identical construction, costs, dates)
    runs = {"baseline": s_base, "ml": s_ml, "ml_signal_only": s_sig, "placebo_noise": s_noise}
    runs.update({f"ml_fixed_{i}": s for i, s in fixed_scores.items()})
    res = {k: B.run_backtest(v, adj, X) for k, v in runs.items()}
    dates = list(res["ml"]["monthly"].index)
    # benchmark exec map
    idx = adj.index
    execd = {d: idx[idx.get_indexer([d])[0] + 1] for d in X.index.get_level_values(0).unique()
             if idx.get_indexer([d])[0] + 1 < len(idx)}
    all_dates = sorted(execd)
    bench_full = benchmarks(adj, macro["rf"], all_dates, execd)
    bench = bench_full.reindex(dates)

    def net(k, m=1.0):
        d = res[k]["monthly"]
        return d["gross"] - m * (d["cost"] + d["borrow"])

    summary = {"oos_start": str(dates[0].date()), "oos_end": str(dates[-1].date()),
               "n_months": len(dates), "universe_n": len(C.TICKERS), "strategies": {}, "benchmarks": {}}
    for k in ("baseline", "ml", "ml_signal_only", "placebo_noise"):
        d = res[k]["monthly"]
        summary["strategies"][k] = summarize(net(k), bench)
        summary["strategies"][k].update({
            "turnover_per_month": float(d["turnover"].mean()),
            "ann_turnover": float(d["turnover"].mean() * 12),
            "cost_drag_ann": float((d["cost"] + d["borrow"]).mean() * 12),
            "gross_sharpe": M.sharpe(d["gross"]), "avg_gross_lev": float(d["gross_lev"].mean())})
    for k in ("SPY", "60/40"):
        summary["benchmarks"][k] = summarize(bench[k], bench)
    # cost sensitivity
    summary["cost_sensitivity"] = {k: {str(m): M.sharpe(net(k, m)) for m in COST_MULTS}
                                   for k in ("baseline", "ml")}
    # ML vs baseline: paired bootstrap
    a, b = net("ml").values, net("baseline").values
    obs, ci, p = M.paired_bootstrap_sharpe_diff(a, b, n_boot=n_boot, seed=C.SEED)
    summary["ml_vs_baseline"] = {"sharpe_diff": obs, "ci95": ci, "p_two_sided": p,
                                 "return_corr": float(np.corrcoef(a, b)[0, 1])}
    for ref in ("60/40",):
        o, c, pp = M.paired_bootstrap_sharpe_diff(a, bench[ref].values, n_boot=n_boot, seed=C.SEED)
        summary[f"ml_vs_{ref}"] = {"sharpe_diff": o, "ci95": c, "p_two_sided": pp}
        o, c, pp = M.paired_bootstrap_sharpe_diff(b, bench[ref].values, n_boot=n_boot, seed=C.SEED)
        summary[f"baseline_vs_{ref}"] = {"sharpe_diff": o, "ci95": c, "p_two_sided": pp}
    # deflated Sharpe: trial set = 8 fixed grid configs + baseline
    trial_keys = [f"ml_fixed_{i}" for i in range(len(MD.GRID))] + ["baseline"]
    trial_srs = np.array([net(k).mean() / net(k).std(ddof=1) for k in trial_keys])
    summary["trial_sharpes_annual"] = {k: float(s * np.sqrt(12)) for k, s in zip(trial_keys, trial_srs)}
    summary["dsr"] = {}
    for k in ("baseline", "ml"):
        summary["dsr"][k] = {str(n): M.deflated_sharpe(net(k).values, trial_srs, n_trials=n)
                             for n in (1, len(trial_keys), 25, 100)}
        summary["dsr"][k]["psr_vs_0"] = M.prob_sharpe(net(k).values, 0.0)
    # information coefficients
    tgt = X.loc[s_ml.index, "target"]
    ic = lambda s: pd.DataFrame({"p": s, "t": tgt}).groupby(level=0).apply(
        lambda g: M.rank_ic(g["p"], g["t"]))
    ic_ml, ic_b = ic(s_ml), ic(s_base)
    summary["ic"] = {"ml_mean": float(ic_ml.mean()), "ml_t": float(ic_ml.mean() / ic_ml.std() * np.sqrt(len(ic_ml))),
                     "base_mean": float(ic_b.mean()), "base_t": float(ic_b.mean() / ic_b.std() * np.sqrt(len(ic_b))),
                     "noise_mean": float(ic(s_noise).mean()), "signal_only_mean": float(ic(s_sig).mean())}
    # subperiods
    yrs = pd.DatetimeIndex(dates).year
    edges = [(2009, 2013), (2014, 2018), (2019, 2023), (2024, 2030)]
    sub = {}
    for lo, hi in edges:
        m = (yrs >= lo) & (yrs <= hi)
        if m.sum() >= 12:
            sub[f"{lo}-{min(hi, yrs.max())}"] = {
                "baseline": M.sharpe(net("baseline").values[m]), "ml": M.sharpe(net("ml").values[m]),
                "60/40": M.sharpe(bench["60/40"].values[m]), "n": int(m.sum())}
    summary["subperiods"] = sub
    # selected hyperparameters
    lg = pd.DataFrame(log)
    sel = lg[lg.selected]
    summary["selected_configs"] = {int(r.fold): {"num_leaves": int(r.num_leaves), "n_estimators": int(r.n_estimators),
                                                 "min_child_samples": int(r.min_child_samples)}
                                   for r in sel.itertuples()}
    # ---------------- importance: SHAP + permutation on OOS, canary model
    imp = importance(X, kept, C.FEATURES, MD, summary)
    # canary model (3 noise features added) with the modal selected config
    modal = sel.groupby("config_id").size().idxmax()
    ck: list = []
    MD.walk_forward(X, C.FEATURES + NOISE, 2005, last_year, params=MD.GRID[int(modal)], keep_models=ck)
    imp_c = importance(X, ck, C.FEATURES + NOISE, MD, None)
    summary["modal_config_id"] = int(modal)

    if save:
        C.RESULTS_DIR.mkdir(exist_ok=True)
        monthly = pd.concat({k: pd.concat([v["monthly"], net(k).rename("net_x1")], axis=1)
                             for k, v in res.items()}, axis=1)
        monthly.to_csv(C.RESULTS_DIR / "monthly_all.csv")
        out = pd.DataFrame({"baseline": net("baseline"), "ml": net("ml"),
                            "baseline_gross": res["baseline"]["monthly"]["gross"],
                            "ml_gross": res["ml"]["monthly"]["gross"],
                            "baseline_turnover": res["baseline"]["monthly"]["turnover"],
                            "ml_turnover": res["ml"]["monthly"]["turnover"],
                            "SPY": bench["SPY"], "60/40": bench["60/40"]})
        for m in COST_MULTS:
            out[f"baseline_cost{m}"] = net("baseline", m)
            out[f"ml_cost{m}"] = net("ml", m)
        out.to_csv(C.RESULTS_DIR / "monthly_returns.csv")
        lg.to_csv(C.RESULTS_DIR / "hyperparameter_log.csv", index=False)
        imp.to_csv(C.RESULTS_DIR / "importance_real.csv")
        imp_c.to_csv(C.RESULTS_DIR / "importance_canary.csv")
        pd.DataFrame({"ml": s_ml, "baseline": s_base}).to_csv(C.RESULTS_DIR / "oos_scores.csv")
        pd.DataFrame({"ml": ic_ml, "baseline": ic_b}).to_csv(C.RESULTS_DIR / "ic_by_month.csv")
        res["ml"]["weights"].to_csv(C.RESULTS_DIR / "weights_ml.csv")
        res["baseline"]["weights"].to_csv(C.RESULTS_DIR / "weights_baseline.csv")
        (C.RESULTS_DIR / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    return summary


def importance(X, kept, feats, MD, summary, n_perm: int = 5) -> pd.DataFrame:
    """Mean |SHAP| and OOS permutation importance (drop in mean monthly rank IC), per fold."""
    import shap
    rng = np.random.default_rng(C.SEED)
    rows = []
    for k in kept:
        test = X.loc[k["test_index"]]
        m = k["model"]
        sv = shap.TreeExplainer(m).shap_values(test[feats])
        shap_abs = np.abs(sv).mean(0)
        base = MD._mean_ic(test, m.predict(test[feats]))
        perm = {}
        for f in feats:
            drops = []
            for _ in range(n_perm):
                t2 = test[feats].copy()
                t2[f] = rng.permutation(t2[f].values)
                drops.append(base - MD._mean_ic(test, m.predict(t2)))
            perm[f] = float(np.mean(drops))
        for f, s in zip(feats, shap_abs):
            rows.append({"year": k["year"], "feature": f, "shap_abs": float(s), "perm_ic_drop": perm[f]})
    df = pd.DataFrame(rows)
    return df.groupby("feature")[["shap_abs", "perm_ic_drop"]].mean().sort_values("shap_abs", ascending=False)
