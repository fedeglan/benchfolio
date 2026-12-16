"""Daily paper-trading step. Append-only, idempotent, causal.

For each trading day T not yet in track_record/nav.csv (in order):
  1. the weights held after the close of T-1 earn the excess-of-cash return of T; the NAV in this ledger is on the
     same excess-of-cash basis as the backtest (``cash_ret`` is logged for reference and not added to NAV);
  2. positions drift with prices; if T-1 was a decision date the book is traded back to that target at the close of T
     (the trade is target minus the drifted weights, charged at the bucket costs), otherwise nothing is traded;
  3. when T is a decision date the new target (computed from data <= T only) is appended to decisions.csv, to be
     filled at the close of T+1.
Rows already written are never modified: files are only appended to, and a date already present is skipped.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

from .. import config as C
from . import portfolio as PF
from .market import Market, cost_bps

FILES = {
    "nav": ["date", "nav", "ret", "overlay_pnl", "cash_ret", "cost", "borrow", "turnover", "gross_lev", "net_lev",
            "n_pos", "n_pos_sleeves"],
    "positions": ["date", "ticker", "weight"],
    "positions_sleeves": ["date", "sleeve", "ticker", "weight"],
    "trades": ["date", "ticker", "delta_weight", "cost_bps", "cost"],
    "sleeve_pnl": ["date", "sleeve", "pnl"],
    "decision_dates": ["decision_date"],
    "decisions": ["decision_date", "ticker", "weight"],
    "decisions_sleeves": ["decision_date", "sleeve", "ticker", "weight"],
}


def _path(name: str, root: Path | None = None) -> Path:
    return (root or C.track_record_dir()) / f"{name}.csv"


def read(name: str, root: Path | None = None) -> pd.DataFrame:
    p = _path(name, root)
    return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=FILES[name])


def _key(name: str) -> str:
    return "decision_date" if name.startswith("decision") else "date"


def _atomic_write(p: Path, data: bytes) -> None:
    """Write via a temporary file in the same directory, fsync and rename: a reader or a crash sees the old file or the new one."""
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


def append_rows(name: str, rows: pd.DataFrame, key: str, root: Path | None = None) -> int:
    """Append rows whose key date is not already stored. The previous bytes are kept as they are; the file is replaced atomically."""
    root = root or C.track_record_dir()
    root.mkdir(parents=True, exist_ok=True)
    p = _path(name, root)
    if rows.empty:
        return 0
    rows = rows[FILES[name]]
    if p.exists():
        have = set(pd.read_csv(p, usecols=[key])[key].astype(str))
        rows = rows[~rows[key].astype(str).isin(have)]
        if rows.empty:
            return 0
        body = rows.to_csv(header=False, index=False, float_format="%.10g").encode()
        old = p.read_bytes()
        _atomic_write(p, old + (b"" if old.endswith(b"\n") or not old else b"\n") + body)
    else:
        _atomic_write(p, rows.to_csv(index=False, float_format="%.10g").encode())
    return len(rows)


def recover(root: Path) -> list[str]:
    """Drop the rows of a day that was started but never committed.

    ``nav.csv`` is written last, so its final date is the last committed day. Any other ledger holding rows dated after
    it belongs to an interrupted run and is cut back (atomically) to the committed state; nothing committed is touched.
    With no nav file at all, files holding at most one date are the leftovers of an interrupted initialisation and are
    removed; anything larger is refused, because it looks like a lost nav file and not like an interrupted run."""
    notes: list[str] = []
    nav_p = _path("nav", root)
    committed = str(pd.read_csv(nav_p, usecols=["date"])["date"].astype(str).iloc[-1]) if nav_p.exists() and nav_p.stat().st_size else None
    for name in FILES:
        p = _path(name, root)
        if name == "nav" or not p.exists():
            continue
        df = pd.read_csv(p)
        k = df[_key(name)].astype(str)
        if committed is None:
            if k.nunique() > 1:
                raise RuntimeError(f"{p} has several dates but nav.csv is missing: restore nav.csv, do not rebuild")
            p.unlink()
            notes.append(f"{name}: removed (uncommitted initialisation)")
        elif (k > committed).any():
            _atomic_write(p, df[k <= committed].to_csv(index=False, float_format="%.10g").encode())
            notes.append(f"{name}: dropped {int((k > committed).sum())} uncommitted row(s) after {committed}")
    return notes


def commit_day(T: pd.Timestamp, frames: dict[str, pd.DataFrame], root: Path, hook=None) -> None:
    """Write one day. Detail ledgers first, ``nav`` last (the commit marker), then read the day back and check the counts.

    ``hook(name)`` is called before each file is written (the tests use it to inject a crash)."""
    order = [n for n in frames if n != "nav"] + ["nav"]
    for n in order:
        if hook:
            hook(n)
        append_rows(n, frames[n], _key(n), root)
    nav = read("nav", root)
    row = nav[nav["date"].astype(str) == str(T.date())]
    d = str(T.date())
    got_pos = int((read("positions", root)["date"].astype(str) == d).sum())
    got_sl = int((read("positions_sleeves", root)["date"].astype(str) == d).sum())
    if len(row) != 1 or got_pos != int(row["n_pos"].iloc[0]) or got_sl != int(row["n_pos_sleeves"].iloc[0]):
        raise RuntimeError(f"ledger read-back mismatch on {d}: nav rows {len(row)}, positions {got_pos}, sleeve positions {got_sl}")


def _check_book(root: Path, prev: pd.Timestamp) -> None:
    """The positions stored for the last committed day must match what the nav row says was held (no silent flat book)."""
    nav = read("nav", root)
    row = nav[nav["date"].astype(str) == str(prev.date())]
    if row.empty or pd.isna(row["n_pos"].iloc[0]):
        return
    d = str(prev.date())
    got = int((read("positions", root)["date"].astype(str) == d).sum())
    if got != int(row["n_pos"].iloc[0]):
        raise RuntimeError(f"positions of {d}: {got} rows stored, nav says {int(row['n_pos'].iloc[0])}")


def completed_asof(mkt: Market, now: pd.Timestamp | None = None) -> pd.Timestamp:
    """Latest date with a complete bar in prices and both VIX series (US close 16:00 ET + buffer), judged at the time
    the data were fetched (the oldest file stamp), or at ``now`` when no stamp exists."""
    if now is None:
        from benchfolio._engine.data import fetched_at
        stamps = [t for t in (fetched_at(f) for f in ("adj_close.csv", "cboe_VIX.csv", "cboe_VIX3M.csv")) if t is not None]
        now = min(stamps) if stamps else pd.Timestamp.now(tz="America/New_York")
    now = pd.Timestamp(now)
    now = now.tz_localize("America/New_York") if now.tzinfo is None else now.tz_convert("America/New_York")
    last = min(mkt.adj["SPY"].dropna().index[-1], mkt.vix.dropna().index[-1], mkt.vix3m.dropna().index[-1])
    # A day is booked only when every bar it needs is final. Crypto bars close at 00:00 UTC, after the US session, so a
    # run before that sees today's crypto bar blanked: stop at the previous session instead of booking a zero return
    # that would never be revisited (the daily job runs after 00:30 UTC for the same reason).
    for tk in C.CRYPTO[:1]:
        if tk in mkt.adj.columns and mkt.adj[tk].notna().any():
            last = min(last, mkt.adj[tk].dropna().index[-1])
    if last.normalize() == now.tz_localize(None).normalize() and (now.hour, now.minute) < (16, 45):
        prior = mkt.adj.index[mkt.adj.index < last.normalize()]
        last = prior[-1]
    return pd.Timestamp(last)


def decide(mkt: Market, cfg: dict, T: pd.Timestamp) -> tuple[pd.Series, dict, bool]:
    """Fund target and per-sleeve contribution weights from data <= T (latest decision row <= T).

    The flag says whether T itself is a decision date (a row exists at T), as opposed to carrying an older decision."""
    # "_fr": a fund built once on the full market by the observatory (causal: every row depends on data <= its date)
    fr = cfg.get("_fr")
    if fr is None:
        m = mkt.truncate(T)
        fr = PF.build_fund(m, cfg["sleeves"], cfg["allocator"])
    D = fr.decisions.loc[:T]
    if D.empty:
        return pd.Series(dtype=float), {n: pd.Series(dtype=float) for n in cfg["sleeves"]}, False
    last = D.index[-1]
    return D.iloc[-1], {n: fr.components[n].loc[last] for n in cfg["sleeves"]}, bool(last == T)


def _decision_frames(T, tgt: pd.Series, comp: dict) -> dict[str, pd.DataFrame]:
    d = pd.DataFrame({"decision_date": T.date(), "ticker": tgt.index, "weight": tgt.values})
    rows = [pd.DataFrame({"decision_date": T.date(), "sleeve": n, "ticker": c.index, "weight": c.values}) for n, c in comp.items()]
    ds = pd.concat(rows) if rows else pd.DataFrame(columns=FILES["decisions_sleeves"])
    return {"decision_dates": pd.DataFrame({"decision_date": [T.date()]}),          # also marks flat targets
            "decisions": d[d["weight"].abs() > 1e-12], "decisions_sleeves": ds[ds["weight"].abs() > 1e-12]}


def _load_decision(T, root: Path, name="decisions"):
    df = read(name, root)
    df = df[df["decision_date"].astype(str) == str(pd.Timestamp(T).date())]
    return df


def _weights_at(df: pd.DataFrame, date) -> pd.Series:
    g = df[df["date"].astype(str) == str(pd.Timestamp(date).date())]
    return g.set_index("ticker")["weight"].astype(float) if not g.empty else pd.Series(dtype=float)


def _drift(w: pd.Series, x: pd.Series, rf: float, g: float) -> pd.Series:
    """Weights after one day of price moves: w_i (1 + rf + x_i) / g with g the NAV growth factor."""
    return w * (1.0 + rf + x.reindex(w.index).fillna(0.0)) / g if g > 0 else w


def _short_borrow(w: pd.Series) -> float:
    return float(max(-w[w < 0].sum(), 0.0) * C.BORROW_BPS_PER_YEAR / 1e4 / 252.0)


def run(mkt: Market, cfg: dict, asof: pd.Timestamp, root: Path | None = None, log=print, hook=None) -> dict:
    root = root or C.track_record_dir()
    nav = read("nav", root)
    idx = mkt.adj.index
    for note in recover(root):
        log(f"recovered: {note}")
    nav = read("nav", root)
    if nav.empty:
        T = asof
        tgt, comp, _ = decide(mkt, cfg, T)
        frames = _decision_frames(T, tgt, comp)
        frames["positions"] = pd.DataFrame(columns=FILES["positions"])
        frames["positions_sleeves"] = pd.DataFrame(columns=FILES["positions_sleeves"])
        frames["nav"] = pd.DataFrame([{"date": T.date(), "nav": 100.0, "ret": 0.0, "overlay_pnl": 0.0, "cash_ret": 0.0, "cost": 0.0,
                                       "borrow": 0.0, "turnover": 0.0, "gross_lev": 0.0, "net_lev": 0.0, "n_pos": 0, "n_pos_sleeves": 0}])
        commit_day(T, frames, root, hook)
        meta = {"inception_date": str(T.date()), "inception_nav": 100.0, "sleeves": cfg["sleeves"],
                "allocator": cfg["allocator"], "limits": cfg.get("limits"), "nav_basis": "excess of cash (same as the backtest)",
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
        prev = pd.Timestamp(idx[int(idx.searchsorted(T)) - 1])
        x = R.loc[T] - rf.loc[T]                                     # excess returns of the day
        cash = float(rf.loc[T])
        _check_book(root, prev)
        held_prev = _weights_at(read("positions", root), prev)
        overlay = float((held_prev * x.reindex(held_prev.index).fillna(0.0)).sum())
        g = 1.0 + cash + overlay                                     # NAV growth factor shared by every book
        drifted = _drift(held_prev, x, cash, g)
        rebalance = str(prev.date()) in set(read("decision_dates", root)["decision_date"].astype(str))
        tgt = _load_decision(prev, root).set_index("ticker")["weight"].astype(float) if rebalance else pd.Series(dtype=float)
        held_new = tgt if rebalance else drifted
        allk = drifted.index.union(held_new.index)
        dw = held_new.reindex(allk).fillna(0.0) - drifted.reindex(allk).fillna(0.0) if rebalance else pd.Series(0.0, index=allk)
        cbps = pd.Series({k: cost_bps(k) for k in allk}, dtype=float)
        cost = float((dw.abs() * cbps / 1e4).sum())
        borrow = _short_borrow(held_prev)
        ret = overlay - cost - borrow
        nav_prev = float(read("nav", root)["nav"].iloc[-1])
        nav_new = nav_prev * (1 + ret)
        # sleeve books drift on the same NAV growth factor, so their P&L adds up to the fund's
        sp_all = read("positions_sleeves", root)
        sp = sp_all[sp_all["date"].astype(str) == str(prev.date())]
        cd_all = read("decisions_sleeves", root)
        comp_dec = cd_all[cd_all["decision_date"].astype(str) == str(prev.date())]
        spnl, stand, sleeve_new = {}, {}, {}
        for n in cfg["sleeves"]:
            wo = sp[sp["sleeve"] == n].set_index("ticker")["weight"].astype(float)
            dr = _drift(wo, x, cash, g)
            wn = comp_dec[comp_dec["sleeve"] == n].set_index("ticker")["weight"].astype(float) if rebalance else dr
            kk = wn.index.union(dr.index)
            d = wn.reindex(kk).fillna(0.0) - dr.reindex(kk).fillna(0.0)
            spnl[n] = float((wo * x.reindex(wo.index).fillna(0.0)).sum())
            stand[n] = float((d.abs() * pd.Series({k: cost_bps(k) for k in kk}, dtype=float) / 1e4).sum() + _short_borrow(wo))
            sleeve_new[n] = wn
        tot = sum(stand.values())
        out_s = [{"date": T.date(), "sleeve": n, "pnl": spnl[n] - (stand[n] / tot if tot > 0 else 0.0) * (cost + borrow)}
                 for n in cfg["sleeves"]]
        keep = held_new[held_new.abs() > 1e-12]
        rows_s = [pd.DataFrame({"date": T.date(), "sleeve": n, "ticker": w.index, "weight": w.values})
                  for n, w in sleeve_new.items() if len(w)]
        ps = pd.concat(rows_s) if rows_s else pd.DataFrame(columns=FILES["positions_sleeves"])
        ps = ps[ps["weight"].abs() > 1e-12]
        tr = pd.DataFrame({"date": T.date(), "ticker": dw.index, "delta_weight": dw.values,
                           "cost_bps": cbps.reindex(dw.index).values, "cost": (dw.abs() * cbps / 1e4).values})
        frames = {"positions": pd.DataFrame({"date": T.date(), "ticker": keep.index, "weight": keep.values}),
                  "positions_sleeves": ps, "trades": tr[tr["delta_weight"].abs() > 1e-12], "sleeve_pnl": pd.DataFrame(out_s)}
        # new decision from data <= T, only on an actual decision date (fills at the close of T+1)
        tg, comp, is_dec = decide(mkt, cfg, T)
        if is_dec:
            frames.update(_decision_frames(T, tg, comp))
        frames["nav"] = pd.DataFrame([{"date": T.date(), "nav": nav_new, "ret": ret, "overlay_pnl": overlay, "cash_ret": cash,
                                       "cost": cost, "borrow": borrow, "turnover": float(dw.abs().sum()),
                                       "gross_lev": float(held_prev.abs().sum()), "net_lev": float(held_prev.sum()),
                                       "n_pos": len(keep), "n_pos_sleeves": len(ps)}])
        commit_day(T, frames, root, hook)
        done.append(str(T.date()))
        log(f"{T.date()}  nav {nav_new:.4f}  ret {ret:+.4%}  turnover {dw.abs().sum():.3f}")
    return {"processed": done}
