"""Auto-generated tearsheet (reports/tearsheet.md) and JSON summary for the website."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from .. import config as C
from .. import metrics as M
from . import engine as E

REP = C.ROOT / "reports"
FIG = REP / "figures"
LABEL = "Proof of concept: paper trading, no capital, not investment advice"
MIN_LIVE_DAYS_FOR_STATS = 60


def _live(root: Path):
    nav = pd.read_csv(root / "nav.csv", parse_dates=["date"]).set_index("date") if (root / "nav.csv").exists() else None
    return nav


def _bt():
    p = REP / "backtest"
    if not (p / "fund_daily.csv").exists():
        return None
    f = pd.read_csv(p / "fund_daily.csv", index_col=0, parse_dates=True)
    sp = pd.read_csv(p / "sleeve_pnl_daily.csv", index_col=0, parse_dates=True)
    b = pd.read_csv(p / "bench_6040_daily.csv", index_col=0, parse_dates=True).iloc[:, 0]
    ex = pd.read_csv(p / "exposure_class_daily.csv", index_col=0, parse_dates=True) if (p / "exposure_class_daily.csv").exists() else None
    return f, sp, b, ex


def _stats(daily_net: pd.Series) -> dict:
    m = E.monthly(daily_net)
    out = {"n_months": int(len(m))}
    if len(m) >= 24:
        lo, hi = M.bootstrap_sharpe_ci(m.values, seed=C.SEED)
        out.update({"sharpe": M.sharpe(m), "sharpe_ci": [lo, hi], "ann_return_excess": M.ann_return(m),
                    "ann_vol": M.ann_vol(m), "max_dd": M.max_drawdown(m)})
    return out


def _table(df: pd.DataFrame, fmt="{:.1%}") -> str:
    cols = list(df.columns)
    head = "| " + " | ".join([df.index.name or ""] + [str(c) for c in cols]) + " |\n|" + "---|" * (len(cols) + 1) + "\n"
    rows = ""
    for i, r in df.iterrows():
        rows += "| " + " | ".join([str(i)] + ["" if pd.isna(v) else fmt.format(v) for v in r]) + " |\n"
    return head + rows


def _monthly_table(r_daily: pd.Series) -> pd.DataFrame:
    m = E.monthly(r_daily)
    t = pd.DataFrame({"y": m.index.year, "m": m.index.month, "r": m.values}).pivot(index="y", columns="m", values="r")
    t["Year"] = (1 + t.fillna(0)).prod(axis=1) - 1
    t.columns = [("Year" if c == "Year" else pd.Timestamp(2000, int(c), 1).strftime("%b")) for c in t.columns]
    t.index.name = "Year"
    return t


def write_summary(root: Path) -> dict:
    nav = _live(root)
    bt = _bt()
    cfg = json.load(open(C.ROOT / "fund" / "config.json"))
    alloc = json.load(open(REP / "allocators.json")) if (REP / "allocators.json").exists() else {}
    out = {"label": LABEL, "status": "paper trading, live record counts from inception_date only",
           "sleeves": [{"name": n, "gate_tier": cfg["gate_status"].get(n)} for n in cfg["sleeves"]],
           "gate_summary": cfg["gate_status"], "allocator": cfg.get("allocator")}
    if nav is not None and len(nav):
        meta = json.load(open(root / "meta.json"))
        n = len(nav) - 1
        r = nav["ret"].iloc[1:]
        exc = (nav["ret"] - nav["cash_ret"]).iloc[1:]
        live = {"inception_date": meta["inception_date"], "last_date": str(nav.index[-1].date()),
                "n_trading_days": int(n), "nav": float(nav["nav"].iloc[-1]),
                "total_return": float(nav["nav"].iloc[-1] / 100.0 - 1)}
        dd = (nav["nav"] / nav["nav"].cummax() - 1).min()
        live["max_drawdown"] = float(dd)
        if n >= MIN_LIVE_DAYS_FOR_STATS:
            live["ann_vol"] = float(exc.std(ddof=1) * np.sqrt(252))
            live["sharpe_excess"] = float(exc.mean() / exc.std(ddof=1) * np.sqrt(252)) if exc.std() > 0 else None
        else:
            live["note"] = f"fewer than {MIN_LIVE_DAYS_FOR_STATS} trading days: volatility and Sharpe not reported"
        live["nav_series"] = [[str(d.date()), round(float(v), 4)] for d, v in nav["nav"].tail(750).items()]
        out["live"] = live
    if bt is not None:
        f, sp, b, ex = bt
        st = _stats(f["net"])
        out["backtest"] = {"label": "Backtest (in-sample for the gate; not live)", "start": str(f.index[0].date()),
                           "end": str(f.index[-1].date()), **{k: v for k, v in st.items()},
                           "benchmark_6040": _stats(b),
                           "ann_turnover": float(f["turnover"].mean() * 252)}
    out["disclaimer"] = "Simulated fills at next close with assumed costs. Not investment advice. No capital is traded."
    (root / "summary.json").write_text(json.dumps(out, indent=1, default=float))
    return out


def write_tearsheet(root: Path) -> Path:
    FIG.mkdir(parents=True, exist_ok=True)
    nav = _live(root)
    bt = _bt()
    cfg = json.load(open(C.ROOT / "fund" / "config.json"))
    alloc = json.load(open(REP / "allocators.json"))
    L = [f"# Systematic Paper Lab: fund tearsheet", "", f"**{LABEL}.**", "",
         f"Sleeves in the fund: {', '.join(cfg['sleeves'])} (tier: provisional, see README). Allocator: {cfg['allocator']}.",
         "Backtest and live results are shown in separate sections and must not be added together.", ""]
    # ---------------- live
    L += ["## 1. Live paper record", ""]
    if nav is None or len(nav) < 2:
        L += ["The live record starts at the first daily run. No live returns yet.", ""]
    else:
        n = len(nav) - 1
        L += [f"Inception {nav.index[0].date()}, last date {nav.index[-1].date()}, {n} trading days. "
              f"NAV {nav['nav'].iloc[-1]:.2f} (inception = 100), total return {nav['nav'].iloc[-1] / 100 - 1:+.2%}.", ""]
        if n < MIN_LIVE_DAYS_FOR_STATS:
            L += [f"Fewer than {MIN_LIVE_DAYS_FOR_STATS} trading days: no volatility or Sharpe is reported; it would be noise.", ""]
        fig, ax = plt.subplots(figsize=(7, 3)); nav["nav"].plot(ax=ax); ax.set_title("Live NAV"); ax.grid(alpha=.3)
        fig.tight_layout(); fig.savefig(FIG / "live_nav.png", dpi=110); plt.close(fig)
        L += ["![live nav](figures/live_nav.png)", ""]
        sp = pd.read_csv(root / "sleeve_pnl.csv", parse_dates=["date"]) if (root / "sleeve_pnl.csv").exists() else pd.DataFrame()
        if len(sp):
            a = sp.groupby("sleeve")["pnl"].sum()
            L += ["Live sleeve attribution (cumulative, share of NAV, net of allocated costs):", "",
                  "| Sleeve | P&L |\n|---|---|\n" + "\n".join(f"| {k} | {v:+.3%} |" for k, v in a.items()), ""]
        L += [f"Costs charged since inception: {nav['cost'].sum():.4%} of NAV; average turnover per day "
              f"{nav['turnover'].mean():.3f}.", ""]
    # ---------------- backtest
    L += ["## 2. Backtest (simulated history, in-sample for the gate)", ""]
    if bt is not None:
        f, sp, b, ex = bt
        st, bs = _stats(f["net"]), _stats(b)
        L += [f"Window {f.index[0].date()} to {f.index[-1].date()}; fills at next close; costs 2 to 10 bps per side by asset "
              f"bucket plus 50 bps/yr on shorts, charged on netted trades. Returns are in excess of cash.", "",
              "| | Fund | 60/40 (SPY/AGG) |\n|---|---|---|",
              f"| Net Sharpe | {st['sharpe']:.2f} (95% CI {st['sharpe_ci'][0]:.2f} to {st['sharpe_ci'][1]:.2f}) | {bs['sharpe']:.2f} |",
              f"| Ann. excess return | {st['ann_return_excess']:.2%} | {bs['ann_return_excess']:.2%} |",
              f"| Ann. volatility | {st['ann_vol']:.2%} | {bs['ann_vol']:.2%} |",
              f"| Max drawdown | {st['max_dd']:.1%} | {bs['max_dd']:.1%} |", "",
              f"Annual turnover {f['turnover'].mean() * 252:.1f}x NAV; cost + borrow drag "
              f"{(f['cost'] + f['borrow']).mean() * 252:.2%} per year; average gross {f['gross_lev'].mean():.2f}, "
              f"net {f['net_lev'].mean():.2f}.", ""]
        eq = (1 + f["net"]).cumprod(); eqb = (1 + b).cumprod()
        fig, axs = plt.subplots(2, 1, figsize=(7, 5), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
        eq.plot(ax=axs[0], label="Fund (excess)"); eqb.plot(ax=axs[0], label="60/40 (excess)"); axs[0].legend(); axs[0].grid(alpha=.3)
        axs[0].set_title("Backtest NAV (excess of cash, start = 1)")
        (eq / eq.cummax() - 1).plot(ax=axs[1], color="tab:red"); axs[1].set_title("Fund drawdown"); axs[1].grid(alpha=.3)
        fig.tight_layout(); fig.savefig(FIG / "backtest_nav.png", dpi=110); plt.close(fig)
        L += ["![backtest nav](figures/backtest_nav.png)", "", "### Monthly returns (fund, net of costs)", "",
              _table(_monthly_table(f["net"])), ""]
        ann = sp.groupby(sp.index.year).sum()
        ann["Fund"] = f["net"].groupby(f.index.year).sum()
        ann.index.name = "Year"
        L += ["### Sleeve attribution (sum of daily P&L per year, net of allocated costs)", "", _table(ann), ""]
        cm = sp.corr()
        cm["60/40"] = pd.Series({c: sp[c].corr(b.reindex(sp.index)) for c in sp.columns})
        L += ["### Correlations (daily)", "", _table(pd.concat([sp, b.reindex(sp.index).rename("60/40")], axis=1).corr(), "{:.2f}"), ""]
        if ex is not None:
            avg = ex.mean().rename("avg").to_frame()
            L += ["### Average exposure by asset class (share of NAV)", "", _table(avg.T, "{:.2f}"), ""]
        L += [f"Netting: standalone sleeve cost vs fund cost after netting differ by "
              f"{alloc['results'][cfg['allocator']]['netting_saving_ann']:.4%} per year (the sleeves trade different assets, so little overlaps).", ""]
    # ---------------- allocators
    L += ["## 3. Allocator comparison (walk-forward, same window)", "",
          "| Allocator | Net Sharpe | Ann. vol | Max DD | Turnover |\n|---|---|---|---|---|"]
    for k, v in alloc["results"].items():
        L.append(f"| {k} | {v['sharpe']:.2f} | {v['ann_vol']:.1%} | {v['max_dd']:.1%} | {v.get('ann_turnover', float('nan')):.1f} |")
    L += ["", f"Chosen by the pre-registered rule: {alloc['chosen']}. With two sleeves capped at 50% each, "
          "all allocators reduce to 50/50, so the comparison is uninformative. See `reports/allocators_all_candidates.json` for the exploratory run on all seven candidates.",
          "", "## 4. Gate summary", "",
          "| Sleeve | Tier |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in cfg["gate_status"].items()), ""]
    path = REP / "tearsheet.md"
    path.write_text("\n".join(L))
    return path
