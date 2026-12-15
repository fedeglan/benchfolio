"""Build notebooks/research.ipynb from results/ (run scripts/run_backtest.py first), then execute it."""
import nbformat as nbf
from nbconvert.preprocessors import ExecutePreprocessor

from spl import config as C

md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("""# Cross-asset trend + carry: does a tree-based ML layer add anything?

Proof of concept, research and paper trading only, not investment advice. Every number below is read
from `results/` written by `scripts/run_backtest.py` (seed 42). Nothing is typed in by hand."""),
code("""import json, numpy as np, pandas as pd, matplotlib.pyplot as plt
from pathlib import Path
from spl import config as C, metrics as M
plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": .25, "axes.spines.top": False, "axes.spines.right": False})
R = C.RESULTS_DIR; FIG = R / "figures"; FIG.mkdir(exist_ok=True)
S = json.loads((R / "summary.json").read_text())
ret = pd.read_csv(R / "monthly_returns.csv", index_col=0, parse_dates=True)
print("OOS", S["oos_start"], "->", S["oos_end"], "|", S["n_months"], "monthly observations | universe:", S["universe_n"], "ETFs")"""),
md("## 1. Universe and inception dates (late starters are not backfilled)"),
code("""inc = pd.read_csv(C.DATA_DIR / "inception.csv") if (C.DATA_DIR / "inception.csv").exists() else None
if inc is not None:
    display(inc.groupby("group").agg(n=("ticker", "count")).T)
    inc["inception"] = pd.to_datetime(inc["inception"])
    fig, ax = plt.subplots(figsize=(9, 4))
    s = inc.sort_values("inception")
    ax.barh(s["ticker"], (pd.Timestamp(S["oos_end"]) - s["inception"]).dt.days / 365.25, color="#4c78a8")
    ax.set_xlabel("years of history in the data"); ax.invert_yaxis(); ax.set_title("History per ETF (left-censored at 2000-01 for the oldest)")
    plt.tight_layout(); plt.savefig(FIG / "history.png"); plt.show()"""),
md("## 2. Headline results (net of costs, out-of-sample)"),
code("""rows = []
for k, lab in [("baseline", "Baseline (equal-weight trend+carry)"), ("ml", "LightGBM (tuned in-fold)")]:
    v = S["strategies"][k]; rows.append((lab, v))
for k in ("60/40", "SPY"):
    rows.append((k + " (excess of cash)", S["benchmarks"][k]))
T = pd.DataFrame({lab: {"Sharpe": f"{v['sharpe']:.2f}", "95% CI": f"[{v['sharpe_ci_lo']:.2f}, {v['sharpe_ci_hi']:.2f}]",
                        "Ann. return": f"{v['ann_return']:.1%}", "Ann. vol": f"{v['ann_vol']:.1%}", "Max DD": f"{v['max_dd']:.1%}",
                        "Corr SPY": f"{v['corr_spy']:.2f}", "Corr 60/40": f"{v['corr_6040']:.2f}",
                        "Turnover (x NAV / yr)": f"{v.get('ann_turnover', float('nan')):.1f}",
                        "Cost drag / yr": f"{v.get('cost_drag_ann', float('nan')):.2%}"} for lab, v in rows}).T
display(T)"""),
md("## 3. Does ML add anything over the baseline? Paired bootstrap and deflated Sharpe"),
code("""d = S["ml_vs_baseline"]
print(f"Sharpe(ML) - Sharpe(baseline) = {d['sharpe_diff']:.2f}, 95% CI [{d['ci95'][0]:.2f}, {d['ci95'][1]:.2f}], two-sided p = {d['p_two_sided']:.2f}, return correlation {d['return_corr']:.2f}")
dd = pd.DataFrame({k: {f"DSR, N={n}": v[str(n)]["dsr"] for n in (1, 9, 25, 100)} | {"PSR vs 0": v["psr_vs_0"]} for k, v in S["dsr"].items()})
display(dd.round(3))
print("Trials used for the variance of Sharpe across configurations (annualised SR):")
display(pd.Series(S["trial_sharpes_annual"]).round(2).to_frame("SR"))
print("Mean monthly rank IC vs next-month risk-adjusted-return rank:", {k: round(v, 4) for k, v in S["ic"].items()})"""),
md("## 4. Equity curves, drawdowns, rolling Sharpe"),
code("""fig, axes = plt.subplots(3, 1, figsize=(10, 11), sharex=True)
cols = {"ml": ("#d62728", "ML (LightGBM)"), "baseline": ("#1f77b4", "Baseline"), "60/40": ("#7f7f7f", "60/40 (SPY/AGG)")}
for k, (c, l) in cols.items():
    eq = (1 + ret[k]).cumprod(); axes[0].plot(eq.index, eq, color=c, label=l)
    axes[1].plot(eq.index, eq / eq.cummax() - 1, color=c)
    rs = ret[k].rolling(36).apply(lambda x: M.sharpe(x), raw=True); axes[2].plot(rs.index, rs, color=c)
axes[0].set_yscale("log"); axes[0].set_title("Growth of 1 (net of costs; strategies are dollar-neutral excess returns)"); axes[0].legend()
axes[1].set_title("Drawdown"); axes[2].set_title("Rolling 36-month Sharpe"); axes[2].axhline(0, color="k", lw=.8)
plt.tight_layout(); plt.savefig(FIG / "equity_curves.png"); plt.show()"""),
md("## 5. Subperiod stability and cost sensitivity"),
code("""display(pd.DataFrame(S["subperiods"]).T.round(2))
cs = pd.DataFrame(S["cost_sensitivity"]).round(2); cs.index = [f"{i}x costs" for i in cs.index]; display(cs)"""),
md("## 6. What did the model learn? SHAP, permutation importance, noise canaries"),
code("""imp = pd.read_csv(R / "importance_real.csv", index_col=0)
can = pd.read_csv(R / "importance_canary.csv", index_col=0)
fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
imp["shap_abs"].sort_values().plot.barh(ax=axes[0], color="#4c78a8"); axes[0].set_title("Mean |SHAP| (OOS, avg over folds)")
imp["perm_ic_drop"].sort_values().plot.barh(ax=axes[1], color="#f58518"); axes[1].set_title("Permutation: drop in OOS rank IC")
colors = ["#e45756" if i.startswith("noise") else "#4c78a8" for i in can["shap_abs"].sort_values().index]
can["shap_abs"].sort_values().plot.barh(ax=axes[2], color=colors); axes[2].set_title("Canary run: red = pure noise features")
plt.tight_layout(); plt.savefig(FIG / "feature_importance.png"); plt.show()
print("Noise-only placebo model: mean OOS IC =", round(S["ic"]["noise_mean"], 4), "| Sharpe =", round(S["strategies"]["placebo_noise"]["sharpe"], 2))
print("Momentum+carry-only ML: mean OOS IC =", round(S["ic"]["signal_only_mean"], 4), "| Sharpe =", round(S["strategies"]["ml_signal_only"]["sharpe"], 2))"""),
md("## 7. Hyperparameter search log (all configurations tried, inside training folds only)"),
code("""lg = pd.read_csv(R / "hyperparameter_log.csv")
print(len(lg), "rows =", lg["fold"].nunique(), "outer folds x", lg["config_id"].nunique(), "configurations")
display(lg.groupby(["config_id", "num_leaves", "n_estimators", "min_child_samples"]).agg(mean_inner_ic=("inner_ic_mean", "mean"), times_selected=("selected", "sum")).round(4))"""),
md("""## 8. Reading the results

See the README for the written conclusion. The tables above are the evidence: the paired bootstrap of the Sharpe
difference, the deflated Sharpe ratios and the confidence intervals all use the same out-of-sample months."""),
]
nb = nbf.v4.new_notebook(); nb.cells = cells
nb.metadata["kernelspec"] = {"name": "spl", "display_name": "spl", "language": "python"}
ExecutePreprocessor(timeout=900, kernel_name="spl").preprocess(nb, {"metadata": {"path": str(C.ROOT / "notebooks")}})
nbf.write(nb, str(C.ROOT / "notebooks" / "research.ipynb"))
print("notebook written")
