"""benchfolio command line: fetch, backtest, leaderboard, daily, report, list."""
from __future__ import annotations

import argparse
from pathlib import Path

from .config import Config


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="benchfolio", description="benchFolio: classic strategies tracked live, N ways to combine them. "
                                 "Paper trading only, not investment advice.")
    ap.add_argument("--config", default="benchfolio.toml", help="TOML config (default: ./benchfolio.toml if present)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch", help="download prices and macro series")
    b = sub.add_parser("backtest", help="walk-forward backtest of strategies and combiners")
    b.add_argument("--strategies", nargs="*"); b.add_argument("--combiners", nargs="*")
    b.add_argument("--out", default="reports/benchfolio/results.json")
    lb = sub.add_parser("leaderboard", help="print the leaderboard (a backtest result file, or the published round-5 results)")
    lb.add_argument("--results"); lb.add_argument("--kind", default="combiner", choices=["combiner", "strategy"])
    lb.add_argument("--plot", help="write a PNG snapshot")
    d = sub.add_parser("daily", help="append one paper-trading day to every ledger")
    d.add_argument("--root"); d.add_argument("--asof")
    sub.add_parser("report", help="regenerate summary.json and the tearsheet from ledgers and published results")
    v = sub.add_parser("verify", help="check that committed ledger history is unchanged (append-only manifest)")
    v.add_argument("--root")
    sub.add_parser("list", help="list registered strategies and combiners")
    a = ap.parse_args(argv)
    cfg = Config.load(a.config).apply()

    if a.cmd == "list":
        from .registry import list_combiners, list_strategies
        print("strategies:", ", ".join(list_strategies()))
        print("combiners: ", ", ".join(list_combiners()))
    elif a.cmd == "fetch":
        from spl.data import fetch_all
        from spl.fund.market import fetch_aux

        from .ops import retry
        retry(lambda: fetch_all(force=True)); retry(fetch_aux)
    elif a.cmd == "backtest":
        from .backtest import Backtest
        res = Backtest(cfg).run(a.strategies, a.combiners)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        res.save(a.out)
        print(res.combiners()[["sharpe", "max_dd", "turnover"]].astype(float).round(2).to_string())
        print("saved", a.out)
    elif a.cmd == "leaderboard":
        import pandas as pd

        from .leaderboard import Leaderboard
        lbd = Leaderboard(pd.read_json(a.results, orient="index")) if a.results else Leaderboard.published()
        print(lbd.to_markdown(a.kind))
        if a.plot:
            print("wrote", lbd.plot(a.plot))
    elif a.cmd == "daily":
        from .tracker import Tracker
        out = Tracker(a.root).daily(a.asof)
        print(f"daily: {out['status']} ({out['rows']} rows)")
    elif a.cmd == "verify":
        from spl import config as C

        from .ops import verify_history
        print("ledger files verified:", verify_history(a.root or C.ROOT / "track_record"))
    elif a.cmd == "report":
        from spl import config as C
        from spl.fund import obs_reporting as RP
        RP.write_summary(C.ROOT / "track_record")
        print("wrote", RP.write_tearsheet(C.ROOT / "track_record"))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
