"""Run every registered sleeve through the pre-registration gate. Deterministic (seed 42).

Writes reports/gate/<sleeve>.json|.md and fund/config.json (passing sleeves). Failed sleeves are
copied to graveyard/<sleeve>/ with their report. Re-running overwrites the same files.
"""
import json
import shutil
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from spl import config as C
from spl import metrics as M
from spl.fund import engine as E, gate as G, sleeves as S
from spl.fund.market import load_market

OUT = C.ROOT / "reports" / "gate"
GRAVE = C.ROOT / "graveyard"


def md(rep: dict, label: str, ref: str) -> str:
    if "criteria" not in rep:
        return f"# {rep['sleeve']}\n\nNot evaluable: {rep.get('error')}\n"
    c = rep["criteria"]
    rows = "\n".join(f"| {k} | {'PASS' if v else 'FAIL'} |" for k, v in c.items())
    return f"""# {rep['sleeve']}: gate v1 {'PASSED' if rep['passed'] else 'FAILED'}; tier: {rep.get('status', 'n/a')}

{label}. Pre-registration: `prereg/{rep['sleeve']}.md` ({ref}).
Window {rep['start']} to {rep['end']} ({rep['n_months']} months), net of costs, excess of cash.

| Metric | Value |
|---|---|
| Net Sharpe | {rep['sharpe']:.2f} (90% CI {rep['sharpe_ci'][0]:.2f} to {rep['sharpe_ci'][1]:.2f}) |
| Gross Sharpe | {rep['gross_sharpe']:.2f} |
| Net Sharpe at 2x costs | {rep['sharpe_2x_cost']:.2f} |
| Deflated Sharpe prob. (N={rep['dsr']['n_trials']}, SR0={rep['dsr']['sr0_annual']:.2f}) | {rep['dsr']['dsr']:.2f} |
| Subperiod Sharpes | {', '.join(f'{s:.2f}' for s in rep['subperiod_sharpes'])} |
| Placebo 95th pct / mean | {rep['placebo']['q95']:.2f} / {rep['placebo']['mean']:.2f} (real beats {rep['placebo']['pct_rank_real']:.0%}) |
| Ann. return / vol | {rep['ann_return']:.2%} / {rep['ann_vol']:.2%} |
| Max drawdown / worst day | {rep['max_dd']:.1%} / {rep['worst_day']:.1%} |
| Ann. turnover / cost+borrow drag | {rep['ann_turnover']:.1f}x / {rep['cost_drag_ann']:.2%} |
| Avg gross / net exposure | {rep['avg_gross']:.2f} / {rep['avg_net']:.2f} |

| Criterion | Result |
|---|---|
{rows}
"""


if __name__ == "__main__":
    mkt = load_market()
    sl = S.all_sleeves()
    D = {s.name: s.targets(mkt) for s in sl}
    # pass 1: monthly Sharpes of ALL trials for the deflated-Sharpe variance
    trial = []
    for s in sl:
        r, sim = G.sleeve_monthly(D[s.name], mkt)
        trial.append(M.sharpe(r) if len(r) > 24 else np.nan)
    trial = [x for x in trial if np.isfinite(x)]
    OUT.mkdir(parents=True, exist_ok=True)
    passed, statuses = [], {}
    for s in sl:
        rep = G.evaluate(s.name, D[s.name], mkt, trial)
        cr = rep.get("criteria", {})
        rep["status"] = ("pass" if rep["passed"] else
                         "provisional" if cr and all(cr[k] for k in ("G1_sharpe", "G2_ci_lower", "G4_cost_2x", "G5_subperiods"))
                         else "fail")
        retro = "retroactive" if s.name.startswith("xasset") else "written before the backtest"
        json.dump(rep, open(OUT / f"{s.name}.json", "w"), indent=1, default=float)
        (OUT / f"{s.name}.md").write_text(md(rep, s.label, retro))
        if "criteria" in rep:
            r, sim = G.sleeve_monthly(D[s.name], mkt)
            fig, ax = plt.subplots(figsize=(6, 2.8))
            (1 + r).cumprod().plot(ax=ax, lw=1)
            ax.set_title(f"{s.name} cumulative net excess return"); ax.grid(alpha=.3)
            fig.tight_layout(); fig.savefig(OUT / f"{s.name}.png", dpi=110); plt.close(fig)
        print(f"{s.name:16s} status={rep['status']} sharpe={rep.get('sharpe', float('nan')):.2f} crit={rep.get('criteria')}")
        statuses[s.name] = rep["status"]
        g = GRAVE / s.name
        if rep["status"] == "fail":
            g.mkdir(parents=True, exist_ok=True)
            for ext in ("json", "md", "png"):
                if (OUT / f"{s.name}.{ext}").exists():
                    shutil.copy(OUT / f"{s.name}.{ext}", g / f"report.{ext}")
            shutil.copy(C.ROOT / "prereg" / f"{s.name}.md", g / "prereg.md")
        else:
            passed.append(s.name)
            shutil.rmtree(g, ignore_errors=True)
    (C.ROOT / "fund").mkdir(exist_ok=True)
    cfg_p = C.ROOT / "fund" / "config.json"
    cfg = json.load(open(cfg_p)) if cfg_p.exists() else {}
    cfg["sleeves"] = passed
    cfg["gate_status"] = statuses
    json.dump(cfg, open(cfg_p, "w"), indent=1)
    print("PASSED:", passed)
