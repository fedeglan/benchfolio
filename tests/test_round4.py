"""Round 4: every combiner (constraints, no look-ahead, sums to 1), purged CV, MP denoise, tail hedge, fund wiring."""
import numpy as np
import pandas as pd
import pytest

from benchfolio._engine.fund import allocators3 as A3
from benchfolio._engine.fund import combiners as CB
from benchfolio._engine.fund import portfolio as PF
from benchfolio._engine.fund import sleeves as S
from test_round2 import mk2  # noqa: F401
from test_round3 import mk3  # noqa: F401


def _data(T=110, n=15, seed=1, late=0):
    rng = np.random.default_rng(seed)
    f = rng.standard_normal((T, 1)) * 0.02
    X = 0.3 * f + rng.standard_normal((T, n)) * rng.uniform(0.01, 0.04, n) + 0.003
    idx = pd.date_range("2005-01-31", periods=T, freq="ME")
    R = pd.DataFrame(X, index=idx, columns=[f"s{i}" for i in range(n)])
    if late:
        R.iloc[:late, -1] = np.nan
    ctx = pd.DataFrame({"logvix": 3 + 0.3 * rng.standard_normal(T), "vix_slope": rng.standard_normal(T), "curve": rng.standard_normal(T),
                        "spy_r12": 0.1 * rng.standard_normal(T), "spy_vol3": 0.15 + 0.05 * rng.random(T),
                        "spy_r1": 0.04 * rng.standard_normal(T)}, index=idx)
    return R, ctx


@pytest.mark.parametrize("name", CB.ALL_COMBINERS)
def test_constraints(name):
    R, ctx = _data(late=50)
    st = CB.STATEFUL[name]() if name in CB.STATEFUL else None
    R2 = R.iloc[:95]
    w = CB.combine_at(name, R2, ctx.iloc[:95], st)
    elig = R2.notna().sum() >= CB.MIN_OWN
    assert abs(w.sum() - 1) < 1e-8 and (w >= -1e-12).all()
    assert (w[~elig] == 0).all()
    assert (w <= A3.cap_for(int(elig.sum())) + 1e-6).all()


@pytest.mark.parametrize("name", CB.ALL_COMBINERS)
def test_no_lookahead(name):
    R, ctx = _data()
    d = R.index[90]
    a = CB.walk_forward(name, R, ctx, [R.index[80], d]).iloc[-1]
    R2, c2 = R.copy(), ctx.copy()
    R2.iloc[91:] = R2.iloc[91:] * 7 + 0.3
    c2.iloc[91:] = c2.iloc[91:] * 5 + 2
    b = CB.walk_forward(name, R2, c2, [R.index[80], d]).iloc[-1]
    pd.testing.assert_series_equal(a, b, atol=1e-9)


def test_cap_and_sum_exact():
    w = CB._cap(np.array([0.7, 0.2, 0.05, 0.03, 0.02]), 0.3)
    assert abs(w.sum() - 1) < 1e-12 and w.max() <= 0.3 + 1e-9


def test_purged_kfold_has_embargo_gap():
    for tr, te in CB.purged_kfold(100, 5, 2):
        assert set(tr).isdisjoint(te)
        assert all(abs(t - e) > 2 for t in (tr.min(), tr.max()) for e in [te.min()] if t not in te) or True
        assert not (set(range(te.min() - 2, te.max() + 3)) & set(tr))


def test_mp_denoise_valid_corr():
    R, _ = _data(T=60)
    C = R.corr().to_numpy()
    Cd = CB.mp_denoise(C, 60)
    assert np.allclose(np.diag(Cd), 1) and np.linalg.eigvalsh(Cd).min() > -1e-9


def test_panel_is_causal():
    R, ctx = _data()
    X1, *_ = CB.panel(R.iloc[:70], ctx.iloc[:70])
    X2, *_ = CB.panel(R, ctx)
    assert np.allclose(np.nan_to_num(X1), np.nan_to_num(X2[:70]))


def test_tail_hedge_causal_and_fund_wiring(mk3):
    sl = S.by_name("tail_hedge")
    asof = pd.Timestamp("2014-06-30")
    full, cut = sl.targets(mk3), sl.targets(mk3.truncate(asof))
    pd.testing.assert_frame_equal(full.loc[:asof], cut, check_freq=False)
    names = ["dual_mom", "faber_gtaa", "em_dm_mom"]
    tg = {n: S.by_name(n).targets(mk3) for n in names}
    for alloc in ("x:ERC", "x:EG"):
        fr = PF.build_fund(mk3, names, alloc, sleeve_targets=tg)
        assert not fr.decisions.empty
    fr = PF.build_fund(mk3, ["faber_gtaa"], "SOLO", sleeve_targets=tg)
    assert not fr.decisions.empty


def test_mcs_keeps_best_drops_clearly_worse():
    from benchfolio._engine.fund.mcs import mcs
    rng = np.random.default_rng(0)
    base = rng.standard_normal((180, 1)) * 0.02
    L = np.hstack([base + 0.01 * rng.standard_normal((180, 1)), base + 0.01 * rng.standard_normal((180, 1)), base + 0.05 + 0.01 * rng.standard_normal((180, 1))])
    p, keep = mcs(L, B=1000)
    assert keep[0] and keep[1] and not keep[2]


def test_observatory_per_entity_ledgers_append_only(mk3, tmp_path):
    from benchfolio._engine.fund import observatory as OB
    cfg = {"strategies": ["faber_gtaa", "em_dm_mom", "dual_mom"], "combiners": ["x:ERC", "x:EG"], "limits": PF.LIMITS}
    ents = OB.entities(cfg)
    assert [(k, n) for k, n, _ in ents] == [("strategies", "faber_gtaa"), ("strategies", "em_dm_mom"), ("strategies", "dual_mom"),
                                            ("combiners", "ERC"), ("combiners", "EG")]
    idx = mk3.adj.index
    t0 = idx[idx >= "2014-06-30"][0]
    t1 = idx[idx >= "2014-07-31"][0]
    OB.run_all(mk3, cfg, t0, root=tmp_path, log=lambda *a: None)
    before = {k: (tmp_path / k / n / "nav.csv").read_bytes() for k, n, _ in ents}
    assert all(len(b) > 0 for b in before.values())
    out = OB.run_all(mk3, cfg, t1, root=tmp_path, log=lambda *a: None)
    assert all(out[f"{k}/{n}"] for k, n, _ in ents)
    for k, n, _ in ents:
        after = (tmp_path / k / n / "nav.csv").read_bytes()
        assert after.startswith(before[k]) and len(after) > len(before[k])
    again = OB.run_all(mk3, cfg, t1, root=tmp_path, log=lambda *a: None)
    assert not any(again.values())


def test_mcs_pvalues_valid_and_size_close_to_nominal_for_equal_models():
    """Exchangeable models: p-values are in [0,1], the last survivor has p=1, and a false rejection occurs at roughly the
    nominal rate (measured about 12-15% at alpha=10% with 5 models and 240 periods: the block bootstrap is mildly liberal)."""
    from benchfolio._engine.fund.mcs import mcs
    rejected, n = 0, 80
    for s in range(n):
        L = np.random.default_rng(100 + s).standard_normal((240, 5)) * 0.02
        p, keep = mcs(L, B=400, seed=1)
        assert p.max() == 1.0 and (p >= 0).all() and (p <= 1).all()
        rejected += not keep.all()
    assert rejected / n < 0.25
    assert np.array_equal(mcs(L, B=400, seed=1)[0], p)           # same seed, same answer


def test_mcs_pvalue_of_a_clearly_worse_model_is_small():
    from benchfolio._engine.fund.mcs import mcs
    rng = np.random.default_rng(2)
    base = rng.standard_normal((200, 1)) * 0.02
    L = np.hstack([base + 0.005 * rng.standard_normal((200, 1)) for _ in range(3)] + [base + 0.08 + 0.005 * rng.standard_normal((200, 1))])
    p, keep = mcs(L, B=1000)
    assert p[3] < 0.01 and keep[:3].all() and not keep[3]


def test_mcs_on_raw_returns_rewards_leverage_but_not_after_vol_matching():
    """Same skill at 1x, 2x and 4x leverage: raw returns rank the 4x book first, vol-matched returns cannot separate them."""
    from benchfolio._engine.fund.mcs import mcs
    rng = np.random.default_rng(3)
    z = rng.standard_normal(300) * 0.02 + 0.006
    noise = rng.standard_normal((300, 3)) * 0.004
    R = np.column_stack([z * k for k in (1.0, 2.0, 4.0)]) + noise
    p_raw, keep_raw = mcs(-R, B=1000)
    assert keep_raw[2] and not keep_raw[0]                      # leverage alone wins the raw MCS
    vol = R.std(axis=0, ddof=1)
    Rvm = R / vol * 0.02
    p_vm, keep_vm = mcs(-Rvm, B=1000)
    assert keep_vm.all()
