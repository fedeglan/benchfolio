"""Run the full walk-forward research pipeline and write results/. Usage: python scripts/run_backtest.py"""
import json

from spl.pipeline import run_all

if __name__ == "__main__":
    s = run_all()
    print(json.dumps({k: s[k] for k in ("oos_start", "oos_end", "n_months")}, indent=1))
    for k, v in {**s["strategies"], **s["benchmarks"]}.items():
        print(f"{k:16s} SR {v['sharpe']:5.2f} [{v['sharpe_ci_lo']:5.2f},{v['sharpe_ci_hi']:5.2f}] "
              f"ret {v['ann_return']:6.1%} vol {v['ann_vol']:5.1%} dd {v['max_dd']:6.1%}")
    print("ML - baseline:", s["ml_vs_baseline"])
