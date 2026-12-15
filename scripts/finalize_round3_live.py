"""Point the live fund at the frozen round-3 fund (regardless of the holdout outcome, as pre-registered),
and write the backtest series used by the tearsheet. Deterministic re-run of the frozen config."""
import json

import pandas as pd

from spl import config as C
from spl.fund import engine as E
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from spl.fund.market import asset_class, load_market

R3 = C.ROOT / "reports" / "round3"
if __name__ == "__main__":
    fz = json.load(open(R3 / "frozen_config.json"))
    ins = json.load(open(R3 / "allocators_in_sample.json"))
    mkt = load_market()
    names, alloc = fz["sleeves"], fz["allocator"]
    tg = {n: S.by_name(n).targets(mkt) for n in names}
    fr = PF.build_fund(mkt, names, alloc, sleeve_targets=tg)
    sim, spnl, info = PF.simulate_fund(mkt, fr)
    start = pd.Timestamp(fz["fund_start"])
    bt = C.ROOT / "reports" / "backtest"
    bt.mkdir(exist_ok=True, parents=True)
    sim.loc[start:].to_csv(bt / "fund_daily.csv")
    spnl.loc[start:].to_csv(bt / "sleeve_pnl_daily.csv")
    H = E.held_from_decisions(fr.decisions, mkt.adj.index).loc[start:]
    cls = pd.Series({t: asset_class(t) for t in H.columns})
    exp = pd.concat({"net": H.T.groupby(cls).sum().T, "gross": H.abs().T.groupby(cls).sum().T}, axis=1)
    exp.columns = [f"{a}_{b}" for a, b in exp.columns]
    exp.to_csv(bt / "exposure_class_daily.csv")
    bench = (mkt.adj["SPY"].pct_change(fill_method=None) * 0.6 + mkt.adj["AGG"].pct_change(fill_method=None) * 0.4) - mkt.rf_daily
    bench.loc[start:].rename("60/40").to_csv(bt / "bench_6040_daily.csv")
    res = {"r3:" + a: {**{k: v for k, v in r.items() if k != "weights_end_in_sample"}} for a, r in ins["results"].items()}
    json.dump({"eval_start": ins["eval_window"][0], "eval_end": ins["eval_window"][1], "n_sleeves": len(names), "sleeves": names,
               "chosen": alloc, "rule": ins["rule"], "results": res, "paired_vs_ERC": ins["paired_vs_ERC"]},
              open(C.ROOT / "reports" / "allocators.json", "w"), indent=1, default=float)
    json.dump({"round": 3, "sleeves": names, "gate_status": fz["gate_status"], "allocator": alloc, "limits": PF.LIMITS},
              open(C.ROOT / "fund" / "config.json", "w"), indent=1)
    print("live config ->", alloc, len(names), "sleeves")
