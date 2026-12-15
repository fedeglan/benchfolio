"""summary.json and tearsheet for the observatory (strategies and combiners, backtest | holdout | live)."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from .. import config as C
from .book import BOOK, CARDS
from . import observatory as OB

REP = C.ROOT / "reports"
R4 = REP / "round4"
FIG = REP / "figures"
LABEL = "Proof of concept: paper trading, no capital, not investment advice"
MIN_DAYS = 60


def _live(root: Path, kind: str, name: str) -> dict:
    p = root / kind / name / "nav.csv"
    if not p.exists():
        return {"status": "not started"}
    nav = pd.read_csv(p, parse_dates=["date"]).set_index("date")
    n = len(nav) - 1
    out = {"inception_date": str(nav.index[0].date()), "last_date": str(nav.index[-1].date()), "n_trading_days": int(n),
           "nav": float(nav["nav"].iloc[-1]), "total_return": float(nav["nav"].iloc[-1] / 100 - 1)}
    if n >= MIN_DAYS:
        exc = (nav["ret"] - nav["cash_ret"]).iloc[1:]
        out["sharpe_excess"] = float(exc.mean() / exc.std(ddof=1) * np.sqrt(252)) if exc.std() > 0 else None
        out["max_drawdown"] = float((nav["nav"] / nav["nav"].cummax() - 1).min())
    else:
        out["note"] = f"fewer than {MIN_DAYS} trading days: Sharpe not reported"
    return out


def _load():
    ins = json.load(open(R4 / "leaderboard_in_sample.json"))
    ho = json.load(open(R4 / "holdout_result.json")) if (R4 / "holdout_result.json").exists() else None
    st_is = json.load(open(R4 / "strategies_in_sample.json"))
    fz = json.load(open(R4 / "frozen_config.json"))
    return ins, ho, st_is, fz


def write_summary(root: Path) -> dict:
    ins, ho, st_is, fz = _load()
    out = {"label": LABEL, "status": "paper trading; live record counts from each ledger's inception_date only",
           "flagship": fz["flagship"], "n_trials_counted": fz["n_trials"], "strategies": [], "combiners": []}
    for n in BOOK:
        h = ho["strategies"][n] if ho else {}
        out["strategies"].append({"name": n, "title": CARDS[n][0], "gate_v3_label": st_is[n].get("gate_v3"),
                                  "backtest_in_sample": {k: st_is[n][k] for k in ("start", "sharpe", "ci", "max_dd", "ann_vol")},
                                  "holdout_2023plus_partially_contaminated": h.get("holdout"), "live": _live(root, "strategies", n)})
    for n, r in ins["results"].items():
        h = ho["combiners"][n] if ho else {}
        out["combiners"].append({"name": n, "backtest_in_sample": {k: r.get(k) for k in ("sharpe", "ci", "max_dd", "turnover", "enb", "sharpe_2x_cost", "p_vs_EW", "dsr", "mcs_p", "in_mcs90")},
                                 "holdout_2023plus_partially_contaminated": h.get("holdout"), "live": _live(root, "combiners", n),
                                 "flagship": ("x:" + n) == fz["flagship"]})
    out["disclaimer"] = "Simulated fills at next close with assumed costs. Not investment advice. No capital is traded."
    (root / "summary.json").write_text(json.dumps(out, indent=1, default=float))
    return out


def _f(x, fmt="{:.2f}"):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else fmt.format(x)


def write_tearsheet(root: Path) -> Path:
    ins, ho, st_is, fz = _load()
    FIG.mkdir(parents=True, exist_ok=True)
    L = ["# Systematic strategies observatory: tearsheet", "", f"**{LABEL}.**", "",
         f"Flagship combiner (chosen by a rule fixed before the holdout): **{fz['flagship']}**. {fz['n_trials']} trials counted in every Deflated Sharpe.",
         "Backtest, holdout and live columns are separate evidence and are never added together. The 2023+ holdout is partially contaminated (seen in rounds 2 and 3).", ""]
    L += ["## 1. Strategy cards", "", "| Strategy | Backtest Sharpe (95% CI) | Holdout 2023+ | Live | Gate v3 label | Reference |", "|---|---|---|---|---|---|"]
    for n in BOOK:
        s, c = st_is[n], CARDS[n]
        h = ho["strategies"][n]["holdout"]["sharpe"] if ho else None
        lv = _live(root, "strategies", n)
        L.append(f"| **{c[0]}** (`{n}`) | {_f(s['sharpe'])} ({_f(s['ci'][0])} to {_f(s['ci'][1])}) | {_f(h)} | "
                 f"{_f(lv.get('total_return'), '{:+.2%}')} ({lv.get('n_trading_days', 0)}d) | {s.get('gate_v3')} | {c[1]} |")
    L += ["", "Each strategy is run alone through the same fund overlay (10% volatility target, same limits and costs). Rationale, data and failure modes are in the README cards.", ""]
    L += ["## 2. Combiner leaderboard (walk-forward, 2008-2022 in-sample | 2023+ holdout | live)", "",
          "| Combiner | Sharpe (95% CI) | vs 1/N (p) | DSR | MCS 90% | Max DD | Turnover | Eff. bets | Sharpe at 2x cost | Holdout Sharpe | Live |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    order = sorted(ins["results"], key=lambda k: -ins["results"][k]["sharpe"])
    for n in order:
        r = ins["results"][n]
        h = ho["combiners"][n]["holdout"]["sharpe"] if ho else None
        lv = _live(root, "combiners", n)
        star = " (flagship)" if ("x:" + n) == fz["flagship"] else ""
        L.append(f"| {n}{star} | {_f(r['sharpe'])} ({_f(r['ci'][0])} to {_f(r['ci'][1])}) | "
                 f"{'-' if n == 'EW' else _f(r.get('diff_vs_EW'), '{:+.2f}') + ' (' + _f(r.get('p_vs_EW')) + ')'} | {_f(r.get('dsr'))} | "
                 f"{'yes' if r.get('in_mcs90') else 'no'} | {r['max_dd']:.1%} | {r['turnover']:.1f} | {_f(r.get('enb'), '{:.1f}')} | "
                 f"{_f(r.get('sharpe_2x_cost'))} | {_f(h)} | {_f(lv.get('total_return'), '{:+.2%}')} ({lv.get('n_trading_days', 0)}d) |")
    if ho:
        b = ho["bench_6040"]
        L += ["", f"60/40 (SPY/AGG) Sharpe: {_f(b['in_sample']['sharpe'])} in 2008-2022, {_f(b['holdout']['sharpe'])} in 2023+.", ""]
    L += ["GBM purged-CV rank IC by fold: " + ", ".join(f"{x:.3f}" for x in ins["gbm_purged_cv_rank_ic"]) +
          f". Top GBM features by {ins['gbm_importance_method']}: " + ", ".join(f"{k} ({v:.3f})" for k, v in list(ins["gbm_importance"].items())[:5]) + ".", ""]
    # figures
    cm = pd.read_csv(R4 / "strategy_corr_in_sample.csv", index_col=0)
    fig, ax = plt.subplots(figsize=(7, 6))
    im = ax.imshow(cm.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cm))); ax.set_xticklabels(cm.columns, rotation=75, fontsize=7)
    ax.set_yticks(range(len(cm))); ax.set_yticklabels(cm.index, fontsize=7)
    fig.colorbar(im, ax=ax, shrink=0.8); ax.set_title("Strategy correlations (monthly, in-sample)")
    fig.tight_layout(); fig.savefig(FIG / "strategy_corr.png", dpi=110); plt.close(fig)
    L += ["## 3. Correlation heatmap", "", "![corr](figures/strategy_corr.png)", ""]
    if (R4 / "backtest" / "daily_net.csv").exists():
        d = pd.read_csv(R4 / "backtest" / "daily_net.csv", index_col=0, parse_dates=True)
        fl = "C:" + fz["flagship"].split(":")[1]
        fig, ax = plt.subplots(figsize=(7, 3.2))
        for col, lab in [(fl, f"flagship {fz['flagship']}"), ("C:EW", "1/N"), ("BENCH_6040", "60/40")]:
            (1 + d[col].dropna()).cumprod().plot(ax=ax, label=lab)
        ax.axvline(pd.Timestamp("2023-01-01"), color="gray", ls="--"); ax.legend(); ax.grid(alpha=.3)
        ax.set_title("Backtest NAV (excess of cash; dashed line = start of the contaminated holdout)")
        fig.tight_layout(); fig.savefig(FIG / "backtest_nav.png", dpi=110); plt.close(fig)
        L += ["## 4. Flagship vs 1/N vs 60/40", "", "![nav](figures/backtest_nav.png)", ""]
    path = REP / "tearsheet.md"
    path.write_text("\n".join(L))
    return path
