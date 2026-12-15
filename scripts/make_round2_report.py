"""Render reports/round2/REPORT.md from the JSON/CSV outputs of run_round2.py and run_round2_holdout.py."""
import json

import pandas as pd

O = "reports/round2/"
h = json.load(open(O + "holdout_result.json"))
rows = []
for n in ["ts_trend_v2", "sector_mom", "low_beta", "vix_carry", "risk_parity", "tom_seasonality", "crypto_trend", "bond_carry", "cmdty_mom"]:
    g = json.load(open(O + f"gate_{n}.json")); c = h["candidates"][n]
    fails = ",".join(k.split("_")[0] for k, v in g.get("criteria", {}).items() if not v) or "-"
    mg = f"{g['marginal_sharpe']:+.2f}" if g.get("marginal_sharpe") is not None else "n/a"
    rows.append(f"| {n} | {g['start'][:4]} | {g['sharpe']:.2f} | {g['tstat']:.1f} | {g['sharpe_2x_cost']:.2f} | {fails} | {mg} | "
                f"{'**admitted**' if g['admitted'] else 'rejected'} | {c['holdout_sharpe']:.2f} |")
tab = ("| sleeve | from | IS Sharpe | t | Sharpe 2x cost | failed | marginal (LOO) | verdict | holdout Sharpe (info only) |\n"
       "|---|---|---|---|---|---|---|---|---|\n" + "\n".join(rows))
corr = pd.read_csv(O + "sleeve_corr_in_sample.csv", index_col=0).round(2)
ct = "| | " + " | ".join(corr.columns) + " |\n|" + "---|" * (len(corr.columns) + 1) + "\n" + "\n".join(
    f"| {i} | " + " | ".join(f"{v:.2f}" for v in r) + " |" for i, r in corr.iterrows())


def line(k):
    f, b = h[k]["fund"], h[k]["bench_6040"]
    return (f"| {k} | {f['start']} to {f['end']} | {f['sharpe']:.2f} ({f['sharpe_ci95'][0]:.2f} to {f['sharpe_ci95'][1]:.2f}) | "
            f"{h[k]['fund_2x_cost']['sharpe']:.2f} | {f['ann_return']*100:.1f}% | {f['ann_vol']*100:.1f}% | {f['max_dd']*100:.1f}% | "
            f"{b['sharpe']:.2f} | {b['ann_return']*100:.1f}% | {b['max_dd']*100:.1f}% |")


fund = ("| window | dates | fund net Sharpe (95% CI) | at 2x costs | return/yr | vol | max DD | 60/40 Sharpe | 60/40 return | 60/40 DD |\n"
        "|---|---|---|---|---|---|---|---|---|---|\n" + "\n".join(line(k) for k in ("in_sample", "holdout", "full")))
d = h["dsr_in_sample"]
md = f"""# Round 2 report (gate v2, frozen before the holdout was read)

Pre-registration: `prereg/round2/`. Fund = {', '.join(h['sleeves'])}; allocator {h['allocator']} (the pre-registered default: no allocator beat it by 0.10 with p < 0.10);
fund vol target 10%. In-sample = through 2022-12-31; holdout = 2023-01-03 to {h['holdout']['fund']['end']}, evaluated once.

## Sleeves (in-sample gate; the holdout column was not used for any decision)
{tab}

Failed-criterion codes: S1 Sharpe/t-stat/CI, S2 cost at 2x, S3 subperiods (3 of 4 positive), S4 placebo (90th percentile).
`vix_carry`, `risk_parity` and `tom_seasonality` fail only the placebo: a circular time-shift of a long-biased panel keeps the
equity/bond beta, so the placebo is hard to beat for such sleeves. That is the pre-registered rule and it was not relaxed.

## Fund
{fund}

Deflated Sharpe of the in-sample fund (N = {d['n_trials']} trials across v1 and v2): benchmark SR0 = {d['sr0_annual']:.2f}/yr, DSR probability = {d['dsr']:.2f}.
Average pairwise in-sample correlation across the 9 candidates: {h['avg_pairwise_corr_in_sample_all9']:.2f}.

## Sleeve correlation matrix (in-sample, monthly net returns)
{ct}

## Reading
- The in-sample fund Sharpe is in the target range, but it is selected in-sample (3 of 9 candidates kept) and its DSR is below 0.5.
- The holdout is negative. The main drag is `ts_trend_v2` (positive in-sample, negative in 2023-2026); the other two sleeves were small positives.
- Only 3 sleeves were admitted, not 6-9, so the diversification arithmetic did not materialise: the placebo test removed the long-biased sleeves.
- The holdout is clean for the six new sleeves (parameters frozen before running) but NOT for vix_carry and risk_parity (selected in round 1 on the full history).
- Not iterated.
"""
open(O + "REPORT.md", "w").write(md)
