"""summary.json and tearsheet for the observatory: one full-history walk-forward backtest, plus the live ledgers (kept separate)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .. import config as C
from .catalogue import FAMILY, PARENT, card

REP = C.ROOT / "reports"
R5 = REP / "round5"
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


def _load() -> tuple[dict, dict, dict]:
    lb = json.load(open(R5 / "leaderboard.json"))
    st = json.load(open(R5 / "strategies.json"))
    fz = json.load(open(R5 / "frozen_config.json"))
    return lb, st, fz


def write_summary(root: Path) -> dict:
    lb, st, fz = _load()
    out = {"label": LABEL, "status": "paper trading; the live record counts from each ledger's inception_date only",
           "walk_forward_window": lb["window"], "flagship": fz["flagship"], "n_trials_counted": fz["n_trials"],
           "n_strategies": len(fz["strategies"]), "strategies": [], "combiners": []}
    for n in fz["strategies"]:
        c = card(n)
        out["strategies"].append({"name": n, "family": FAMILY[n], "variant_of": PARENT[n], "title": c["title"], "citation": c["citation"],
                                  "walk_forward": {"first_bar": st[n]["start"], **{k: st[n][k] for k in ("sharpe", "ci", "max_dd", "ann_vol", "turnover")}},
                                  "live": _live(root, "strategies", n)})
    for n, r in lb["results"].items():
        out["combiners"].append({"name": n, "walk_forward": {k: r.get(k) for k in ("sharpe", "ci", "max_dd", "turnover", "enb", "sharpe_2x_cost",
                                                                                 "p_vs_EW", "dsr", "mcs_p", "in_mcs90")},
                                 "live": _live(root, "combiners", n), "flagship": ("x:" + n) == fz["flagship"]})
    out["subperiods_sharpe"] = lb["subperiods"]
    out["disclaimer"] = "Simulated fills at next close with assumed costs. Not investment advice. No capital is traded."
    (root / "summary.json").write_text(json.dumps(out, indent=1, default=float))
    return out


def _f(x, fmt="{:.2f}"):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else fmt.format(x)


def write_tearsheet(root: Path) -> Path:
    lb, st, fz = _load()
    res = lb["results"]
    L = ["# benchFolio tearsheet", "", f"**{LABEL}.**", "",
         f"One walk-forward over the full history ({lb['window'][0]} to {lb['window'][1]}). Flagship combiner (rule fixed before any round-5 backtest): "
         f"**{fz['flagship']}**. {fz['n_trials']} trials are counted in every Deflated Sharpe. Backtest and live columns are separate evidence and "
         "are never added together.", ""]
    L += [f"## 1. Strategy catalogue ({len(fz['strategies'])})", "", "| Family | Strategy | Sharpe (95% CI) | Max DD | Live |", "|---|---|---|---|---|"]
    for n in sorted(fz["strategies"], key=lambda k: (FAMILY[k], -st[k]["sharpe"])):
        s, lv = st[n], _live(root, "strategies", n)
        tag = f" (variant of `{PARENT[n]}`)" if PARENT[n] else ""
        L.append(f"| {FAMILY[n]} | `{n}`{tag} | {_f(s['sharpe'])} ({_f(s['ci'][0])} to {_f(s['ci'][1])}) | {s['max_dd']:.1%} | "
                 f"{_f(lv.get('total_return'), '{:+.2%}')} ({lv.get('n_trading_days', 0)}d) |")
    L += ["", "Each strategy runs alone through the same overlay (10% volatility target, same limits and costs).", ""]
    L += ["## 2. Combiner leaderboard", "",
          "| Combiner | Sharpe (95% CI) | vs 1/N (p) | DSR | MCS 90% | Max DD | Turnover | Eff. bets | Sharpe at 2x cost | Live |", "|---|---|---|---|---|---|---|---|---|---|"]
    for n in sorted(res, key=lambda k: -res[k]["sharpe"]):
        r, lv = res[n], _live(root, "combiners", n)
        star = " (flagship)" if ("x:" + n) == fz["flagship"] else ""
        L.append(f"| {n}{star} | {_f(r['sharpe'])} ({_f(r['ci'][0])} to {_f(r['ci'][1])}) | "
                 f"{'-' if n == 'EW' else _f(r.get('diff_vs_EW'), '{:+.2f}') + ' (' + _f(r.get('p_vs_EW')) + ')'} | {_f(r.get('dsr'))} | "
                 f"{'yes' if r.get('in_mcs90') else 'no'} | {r['max_dd']:.1%} | {r['turnover']:.1f} | {_f(r.get('enb'), '{:.1f}')} | "
                 f"{_f(r.get('sharpe_2x_cost'))} | {_f(lv.get('total_return'), '{:+.2%}')} ({lv.get('n_trading_days', 0)}d) |")
    sp = lb["subperiods"]
    cols = ["EW", "ERC", fz["flagship"].split(":")[1]]
    cols = list(dict.fromkeys(cols))
    L += ["", "## 3. Robustness by subperiod (descriptive, same walk-forward, nothing re-fitted)", "",
          "| Period | " + " | ".join(cols) + " | median strategy |", "|---|" + "---|" * (len(cols) + 1)]
    for lab, d in sp.items():
        L.append(f"| {lab} | " + " | ".join(_f(d.get(c)) for c in cols) + f" | {_f(d.get('_strategies_median'))} |")
    L += ["", "## 4. Correlations and diversification", "", "![corr](figures/strategy_corr_clustered.png)", "",
          "![dendrogram](figures/strategy_dendrogram.png)", ""]
    if (REP / "figures" / "backtest_nav.png").exists():
        L += ["## 5. Flagship vs 1/N", "", "![nav](figures/backtest_nav.png)", ""]
    path = REP / "tearsheet.md"
    path.write_text("\n".join(L))
    return path
