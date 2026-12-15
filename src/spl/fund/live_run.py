"""Daily paper-trading step. Append-only, idempotent, causal.

For each trading day T not yet in track_record/nav.csv (in order):
  1. positions held after close of T-1 earn the T return (excess of cash) plus cash on NAV;
  2. the fund target decided at close of T-1 (read from decisions.csv, never recomputed) is filled
     at the close of T; costs are charged on the NETTED trade, borrow on short notional;
  3. a new target is computed from data <= T and appended to decisions.csv for fill at T+1.
Rows already written are never modified: files are only appended to, and a date already present is skipped.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
from .. import config as C
from . import engine as E
from . import portfolio as PF
from . import sleeves as S
from .market import Market, cost_bps

TR = C.ROOT / "track_record"
FILES = {
    "nav": ["date", "nav", "ret", "overlay_pnl", "cash_ret", "cost", "borrow", "turnover", "gross_lev", "net_lev"],
    "positions": ["date", "ticker", "weight"],
    "trades": ["date", "ticker", "delta_weight", "cost_bps", "cost"],
    "sleeve_pnl": ["date", "sleeve", "pnl"],
    "decisions": ["decision_date", "ticker", "weight"],
    "decisions_sleeves": ["decision_date", "sleeve", "ticker", "weight"],
}


def _path(name: str, root: Path = TR) -> Path:
    return root / f"{name}.csv"


def read(name: str, root: Path = TR) -> pd.DataFrame:
    p = _path(name, root)
    return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=FILES[name])


def append_rows(name: str, rows: pd.DataFrame, key: str, root: Path = TR) -> int:
    """Append rows whose key date is not already stored. Existing bytes are never rewritten."""
    root.mkdir(parents=True, exist_ok=True)
    p = _path(name, root)
    rows = rows[FILES[name]].copy()
    if rows.empty:
        return 0
    if p.exists():
        have = set(pd.read_csv(p, usecols=[key])[key].astype(str))
        rows = rows[~rows[key].astype(str).isin(have)]
        if rows.empty:
            return 0
        rows.to_csv(p, mode="a", header=False, index=False, float_format="%.10g")
    else:
        rows.to_csv(p, index=False, float_format="%.10g")
    return len(rows)


def completed_asof(mkt: Market, now: pd.Timestamp | None = None) -> pd.Timestamp:
    """Latest date with a complete bar in prices and both VIX series (US close 16:00 ET + buffer)."""
    now = pd.Timestamp.now(tz="America/New_York") if now is None else pd.Timestamp(now)
    last = min(mkt.adj["SPY"].dropna().index[-1], mkt.vix.dropna().index[-1], mkt.vix3m.dropna().index[-1])
    if last.normalize() == now.tz_localize(None).normalize() and (now.hour, now.minute) < (16, 45):
        prior = mkt.adj.index[mkt.adj.index < last.normalize()]
        last = prior[-1]
    return pd.Timestamp(last)


def decide(mkt: Market, cfg: dict, T: pd.Timestamp) -> tuple[pd.Series, dict]:
    """Fund target and per-sleeve contribution weights from data <= T (latest decision row <= T)."""
    for n in cfg["sleeves"]:
        if isinstance(S.by_name(n), S.FileSleeve):
            raise NotImplementedError(f"{n}: live decisions for research sleeves go through spl.live")
    # "_fr": a fund built once on the full market by the observatory (causal: every row depends on data <= its date)
    fr = cfg.get("_fr")
    if fr is None:
        m = mkt.truncate(T)
        fr = PF.build_fund(m, cfg["sleeves"], cfg["allocator"])
    D = fr.decisions.loc[:T]
    if D.empty:
        return pd.Series(dtype=float), {n: pd.Series(dtype=float) for n in cfg["sleeves"]}
    last = D.index[-1]
    return D.iloc[-1], {n: fr.components[n].loc[last] for n in cfg["sleeves"]}


def _log_decision(T, tgt: pd.Series, comp: dict, root: Path):
    d = pd.DataFrame({"decision_date": T.date(), "ticker": tgt.index, "weight": tgt.values})
    append_rows("decisions", d[d["weight"].abs() > 1e-12], "decision_date", root)
    rows = [pd.DataFrame({"decision_date": T.date(), "sleeve": n, "ticker": c.index, "weight": c.values})
            for n, c in comp.items()]
    if rows:
        ds = pd.concat(rows)
        append_rows("decisions_sleeves", ds[ds["weight"].abs() > 1e-12], "decision_date", root)


def _load_decision(T, root: Path, name="decisions"):
    df = read(name, root)
    df = df[df["decision_date"].astype(str) == str(pd.Timestamp(T).date())]
    return df


def run(mkt: Market, cfg: dict, asof: pd.Timestamp, root: Path = TR, log=print) -> dict:
    nav = read("nav", root)
    idx = mkt.adj.index
    if nav.empty:
        T = asof
        tgt, comp = decide(mkt, cfg, T)
        append_rows("nav", pd.DataFrame([{"date": T.date(), "nav": 100.0, "ret": 0.0, "overlay_pnl": 0.0,
                                          "cash_ret": 0.0, "cost": 0.0, "borrow": 0.0, "turnover": 0.0,
                                          "gross_lev": 0.0, "net_lev": 0.0}]), "date", root)
        _log_decision(T, tgt, comp, root)
        meta = {"inception_date": str(T.date()), "inception_nav": 100.0, "sleeves": cfg["sleeves"],
                "allocator": cfg["allocator"], "limits": cfg.get("limits"),
                "note": "Paper trading proof of concept. Backtest history ends at inception; live rows start the next trading day."}
        (root / "meta.json").write_text(json.dumps(meta, indent=1))
        log(f"initialised track record at {T.date()}")
        return {"processed": [str(T.date())]}
    last = pd.Timestamp(nav["date"].iloc[-1])
    todo = idx[(idx > last) & (idx <= asof)]
    done = []
    rf = mkt.rf_daily
    R = mkt.rets
    for T in todo:
        prev = idx[idx.get_loc(T) - 1]
        dec_prev = _load_decision(prev, root)
        tgt_prev_decision = dec_prev.set_index("ticker")["weight"]
        # carry the last decision forward if the previous day had no logged decision row
        pos = read("positions", root)
        held_prev = (pos[pos["date"].astype(str) == str(prev.date())].set_index("ticker")["weight"]
                     if not pos.empty else pd.Series(dtype=float))
        if dec_prev.empty:
            # decision for `prev` missing (catch-up gap): compute it causally from data <= prev
            tg, comp = decide(mkt, cfg, prev)
            _log_decision(prev, tg, comp, root)
            tgt_prev_decision = tg[tg.abs() > 1e-12]
        r = (R.loc[T].reindex(held_prev.index).fillna(0.0) - rf.loc[T])
        overlay = float((held_prev * r).sum())
        cash = float(rf.loc[T])
        tgt = tgt_prev_decision
        allk = held_prev.index.union(tgt.index)
        dw = tgt.reindex(allk).fillna(0.0) - held_prev.reindex(allk).fillna(0.0)
        cbps = pd.Series({k: cost_bps(k) for k in allk})
        cost = float((dw.abs() * cbps / 1e4).sum())
        borrow = float(max(-held_prev[held_prev < 0].sum(), 0.0) * C.BORROW_BPS_PER_YEAR / 1e4 / 252.0)
        ret = overlay + cash - cost - borrow
        nav_prev = float(read("nav", root)["nav"].iloc[-1])
        nav_new = nav_prev * (1 + ret)
        # sleeve attribution: contribution weights held (from the decision in force) and allocated cost
        comp_prev = _load_decision(prev, root, "decisions_sleeves")
        spnl = []
        for n, g in comp_prev.groupby("sleeve"):
            w = g.set_index("ticker")["weight"]
            spnl.append([n, float((w * (R.loc[T].reindex(w.index).fillna(0.0) - rf.loc[T])).sum())])
        # allocate netted cost+borrow pro rata to standalone |trade| cost of each sleeve's contribution change
        sleeve_prev_held = _sleeve_held(root, prev)
        stand = {}
        for n, g in comp_prev.groupby("sleeve"):
            wn = g.set_index("ticker")["weight"]
            wo = sleeve_prev_held.get(n, pd.Series(dtype=float))
            kk = wn.index.union(wo.index)
            d = wn.reindex(kk).fillna(0.0) - wo.reindex(kk).fillna(0.0)
            stand[n] = float((d.abs() * pd.Series({k: cost_bps(k) for k in kk}) / 1e4).sum()
                             + (-wn[wn < 0].sum()) * C.BORROW_BPS_PER_YEAR / 1e4 / 252.0)
        tot = sum(stand.values())
        out_s = []
        for n, p in spnl:
            share = stand.get(n, 0.0) / tot if tot > 0 else 0.0
            out_s.append({"date": T.date(), "sleeve": n, "pnl": p - share * (cost + borrow)})
        # write (append-only)
        append_rows("nav", pd.DataFrame([{"date": T.date(), "nav": nav_new, "ret": ret, "overlay_pnl": overlay,
                                          "cash_ret": cash, "cost": cost, "borrow": borrow,
                                          "turnover": float(dw.abs().sum()), "gross_lev": float(tgt.abs().sum()),
                                          "net_lev": float(tgt.sum())}]), "date", root)
        append_rows("positions", pd.DataFrame({"date": T.date(), "ticker": tgt.index, "weight": tgt.values}), "date", root)
        tr = pd.DataFrame({"date": T.date(), "ticker": dw.index, "delta_weight": dw.values,
                           "cost_bps": cbps.reindex(dw.index).values,
                           "cost": (dw.abs() * cbps / 1e4).values})
        append_rows("trades", tr[tr["delta_weight"].abs() > 1e-12], "date", root)
        append_rows("sleeve_pnl", pd.DataFrame(out_s), "date", root)
        # new decision from data <= T (fills at T+1 close)
        tg, comp = decide(mkt, cfg, T)
        _log_decision(T, tg, comp, root)
        done.append(str(T.date()))
        log(f"{T.date()}  nav {nav_new:.4f}  ret {ret:+.4%}  turnover {dw.abs().sum():.3f}")
    return {"processed": done}


def _sleeve_held(root: Path, T) -> dict:
    """Sleeve contribution weights held after the close of the day before T's decision was filled."""
    ds = read("decisions_sleeves", root)
    if ds.empty:
        return {}
    dates = sorted(ds["decision_date"].astype(str).unique())
    t = str(pd.Timestamp(T).date())
    prior = [d for d in dates if d < t]
    if not prior:
        return {}
    g = ds[ds["decision_date"].astype(str) == prior[-1]]
    return {n: x.set_index("ticker")["weight"] for n, x in g.groupby("sleeve")}
