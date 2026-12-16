"""Live multi-ledger tracking: every strategy and every combiner has its own append-only paper ledger.

track_record/strategies/<name>/ and track_record/combiners/<name>/ each hold the ledger files of live_run
(nav.csv, positions.csv, trades.csv, decisions.csv, ...). Shared inputs are computed once per run on the full market;
each ledger row depends only on data up to its own date. Existing rows are never rewritten.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .. import config as C
from . import live_run as L
from . import portfolio as PF
from . import sleeves as S


def entities(cfg: dict) -> list[tuple[str, str, dict]]:
    base = {"limits": cfg.get("limits", PF.LIMITS)}
    out = [("strategies", n, {**base, "sleeves": [n], "allocator": "SOLO"}) for n in cfg["strategies"]]
    out += [("combiners", c.split(":", 1)[1], {**base, "sleeves": cfg["strategies"], "allocator": c}) for c in cfg["combiners"]]
    return out


def _current(root: Path, kind: str, name: str, asof: pd.Timestamp) -> bool:
    p = root / kind / name / "nav.csv"
    if not p.exists():
        return False
    last = pd.read_csv(p, usecols=["date"])["date"].iloc[-1]
    return pd.Timestamp(last) >= pd.Timestamp(asof)


def run_all(mkt, cfg: dict, asof: pd.Timestamp, root: Path | None = None, log=print, only: list[str] | None = None) -> dict:
    root = root or C.track_record_dir()
    ents = [(k, n) for k, n, _ in entities(cfg) if not only or n in only]
    if ents and all(_current(root, k, n, asof) for k, n in ents):   # nothing to append: skip the heavy rebuild
        log("all ledgers already up to date")
        return {f"{k}/{n}": [] for k, n in ents}
    from . import combiners as CB
    CB.CACHE_DIR = root.parent / ".benchfolio_cache"         # daily path only: reuse unchanged walk-forward weights
    try:
        return _run_entities(mkt, cfg, asof, root, log, only)
    finally:
        CB.CACHE_DIR = None


def _run_entities(mkt, cfg: dict, asof: pd.Timestamp, root: Path, log, only) -> dict:
    targets = {n: S.by_name(n).targets(mkt) for n in cfg["strategies"]}
    done: dict = {}
    cache: dict = {}
    for kind, name, ecfg in entities(cfg):
        if only and name not in only:
            continue
        fr = PF.build_fund(mkt, ecfg["sleeves"], ecfg["allocator"], sleeve_targets={n: targets[n] for n in ecfg["sleeves"]}, sim_cache=cache)
        done[f"{kind}/{name}"] = L.run(mkt, {**ecfg, "_fr": fr}, asof, root=root / kind / name, log=lambda *a: None)["processed"]
    log(f"ledgers updated: {sum(1 for v in done.values() if v)} of {len(done)}")
    return done
