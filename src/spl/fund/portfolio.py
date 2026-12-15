"""Fund construction: allocate across sleeves, vol-target, apply limits, net positions across sleeves."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .. import config as C
from . import allocators as A
from . import engine as E
from . import sleeves as S
from .market import Market, asset_class

LIMITS = {"vol_target": 0.10, "scale_min": 0.25, "scale_max": 2.0, "gross_max": 3.0,
          "net_min": -0.5, "net_max": 1.5, "asset_max": 0.5, "class_net_max": 1.0, "vol_class_net_max": 0.25,
          "crypto_class_net_max": 0.25}


def apply_limits(F: pd.Series, lim: dict = LIMITS) -> pd.Series:
    """Return per-asset multiplicative factors f in (0, 1] so that F*f satisfies every limit.
    Factors are purely multiplicative, which keeps sleeve attribution exact (C_s = f * base_s)."""
    f = pd.Series(1.0, index=F.index)
    cls = pd.Series({t: asset_class(t) for t in F.index})
    for _ in range(5):
        G = F * f
        over = G.abs() > lim["asset_max"]
        f[over] *= lim["asset_max"] / G.abs()[over]
        G = F * f
        for c, idx in cls.groupby(cls):
            cap = (lim["vol_class_net_max"] if c == "vol" else lim.get("crypto_class_net_max", 0.25) if c == "crypto"
                   else lim["class_net_max"])
            net = abs(G[idx.index].sum())
            if net > cap:
                f[idx.index] *= cap / net
        G = F * f
        gross = G.abs().sum()
        if gross > lim["gross_max"]:
            f *= lim["gross_max"] / gross
        G = F * f
        if G.sum() > lim["net_max"]:
            f *= lim["net_max"] / G.sum()
        elif G.sum() < lim["net_min"]:
            f *= lim["net_min"] / G.sum()
    return f


@dataclass
class FundResult:
    decisions: pd.DataFrame                   # fund target weights at decision rows (post limits, post netting)
    components: dict                          # sleeve -> DataFrame of contribution weights (same rows)
    alloc: pd.DataFrame                       # allocator weights per decision row
    scale: pd.Series
    sleeve_decisions: dict = field(default_factory=dict)


def build_fund(mkt: Market, sleeve_names: list[str], allocator: str, lim: dict = LIMITS,
               sleeve_targets: dict | None = None, alloc_override: pd.DataFrame | None = None,
               sim_cache: dict | None = None) -> FundResult:
    idx = mkt.adj.index
    sleeve_targets = sleeve_targets or {n: S.by_name(n).targets(mkt) for n in sleeve_names}
    cols = sorted(set().union(*[set(sleeve_targets[n].columns) for n in sleeve_names]))
    # standalone sleeve net returns (own costs) -> monthly, for walk-forward allocation
    Hs = {n: E.held_from_decisions(sleeve_targets[n].reindex(columns=cols).fillna(0.0), idx) for n in sleeve_names}
    if sim_cache is None:
        sims = {n: E.simulate_held(Hs[n], mkt) for n in sleeve_names}
    else:   # standalone sleeve simulations are identical across funds that share the market and the sleeve targets
        sims = {n: sim_cache.setdefault(n, E.simulate_held(Hs[n], mkt)) if n not in sim_cache else sim_cache[n] for n in sleeve_names}
    started = {n: E.active_window(sims[n]).index[0] if len(E.active_window(sims[n])) else None for n in sleeve_names}
    mret = pd.DataFrame({n: E.monthly(E.active_window(sims[n])["net"]) for n in sleeve_names})
    # month-end decision dates
    me = S.month_ends(idx)
    if alloc_override is not None:
        aw = alloc_override
    elif allocator == "SOLO":
        aw = pd.DataFrame(1.0, index=me, columns=sleeve_names)
    elif allocator.startswith("x:"):
        from . import combiners as CB
        aw = CB.walk_forward(allocator[2:], mret, CB.macro_ctx(mkt, mret.index), me)
    elif allocator.startswith("r3:"):
        from . import allocators3 as A3
        aw = A3.walk_forward_weights3(mret, allocator[3:], me)
    else:
        aw = A.walk_forward_weights(mret, allocator, me)
    # decision dates = union of sleeve decision dates and allocation updates
    dd = sorted(set(me) | set().union(*[set(sleeve_targets[n].index) for n in sleeve_names]))
    dd = pd.DatetimeIndex([d for d in dd if d in idx])
    Wd = {n: sleeve_targets[n].reindex(columns=cols).fillna(0.0).reindex(idx).ffill().fillna(0.0).loc[dd]
          for n in sleeve_names}
    a = aw.reindex(idx).ffill().reindex(columns=sleeve_names).fillna(0.0).loc[dd]
    base = {n: Wd[n].mul(a[n], axis=0) for n in sleeve_names}
    pre = sum(base.values())
    # fund vol scale from the trailing realised vol of the un-scaled, un-limited book
    Hp = E.held_from_decisions(pre.fillna(0.0), idx)
    Rx = E.excess_returns(mkt, idx, Hp.columns)
    pnl = pd.Series((np.vstack([np.zeros((1, Hp.shape[1])), Hp.to_numpy()[:-1]]) * Rx).sum(1), index=idx)
    rv = pnl.rolling(63, min_periods=40).std() * np.sqrt(252)
    # the vol scale is re-estimated at month-ends only (daily re-scaling would trade every day)
    sm = (lim["vol_target"] / rv).clip(lim["scale_min"], lim["scale_max"]).where(rv.notna(), 0.0).fillna(0.0)
    scale = sm.loc[sm.index.isin(me)].reindex(idx).ffill().fillna(0.0).reindex(dd)
    fin, comp = {}, {n: {} for n in sleeve_names}
    prev_raw, f = None, None
    for d in dd:
        raw = pre.loc[d] * scale.loc[d]
        if prev_raw is None or not np.allclose(raw.to_numpy(), prev_raw):
            f = apply_limits(raw, lim) if (raw != 0).any() else pd.Series(1.0, index=raw.index)
            prev_raw = raw.to_numpy()
        fin[d] = raw * f
        for n in sleeve_names:
            comp[n][d] = base[n].loc[d] * scale.loc[d] * f
    D = pd.DataFrame(fin).T
    components = {n: pd.DataFrame(comp[n]).T for n in sleeve_names}
    return FundResult(D, components, a, scale, sleeve_targets)


def simulate_fund(mkt: Market, fr: FundResult, cost_mult: float = 1.0) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Fund P&L with costs on NETTED trades, plus per-sleeve attribution (gross pnl, allocated cost)."""
    idx = mkt.adj.index
    H = E.held_from_decisions(fr.decisions, idx)
    sim = E.simulate_held(H, mkt, cost_mult=cost_mult)
    Rx = E.excess_returns(mkt, idx, H.columns)
    c = E.cost_vector(H.columns) * cost_mult
    attr, standalone = {}, {}
    for n, Cn in fr.components.items():
        Hn = E.held_from_decisions(Cn.reindex(columns=H.columns).fillna(0.0), idx)
        hp = np.vstack([np.zeros((1, Hn.shape[1])), Hn.to_numpy()[:-1]])
        g = (hp * Rx).sum(1)
        cs = (np.abs(Hn.to_numpy() - hp) * c).sum(1)
        bs = np.clip(-hp, 0, None).sum(1) * C.BORROW_BPS_PER_YEAR / 1e4 / 252.0
        attr[n] = pd.Series(g, index=idx)
        standalone[n] = pd.Series(cs + bs, index=idx)
    tot_standalone = sum(standalone.values())
    netted_total = sim["cost"] + sim["borrow"]
    share = {n: (standalone[n] / tot_standalone.replace(0, np.nan)).fillna(0.0) for n in standalone}
    sleeve_pnl = pd.DataFrame({n: attr[n] - share[n] * netted_total for n in attr})
    info = {"standalone_cost": tot_standalone, "netted_cost": netted_total}
    return sim, sleeve_pnl, info
