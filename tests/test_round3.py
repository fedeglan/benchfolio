"""Round 3: sleeve causality, allocator constraints, no look-ahead in the covariance, alpha residualisation, live wiring."""
import numpy as np
import pandas as pd
import pytest

from benchfolio._engine import config as C
from benchfolio._engine.fund import allocators3 as A3
from benchfolio._engine.fund import portfolio as PF
from benchfolio._engine.fund import sleeves3 as S3
from benchfolio._engine.fund.market import Market
from test_round2 import mk2 as _mk2  # noqa: F401  (fixture reuse)

mk2 = _mk2


@pytest.fixture(scope="module")
def mk3(mk2):
    rng = np.random.default_rng(3)
    adj = mk2.adj.copy()
    for t in C.CRYPTO3 + C.FACTOR_ETFS:
        adj[t] = 100 * np.exp(np.cumsum(rng.standard_normal(len(adj)) * 0.015 + 0.0003))
    mac = dict(mk2.macro)
    mac["real10"] = pd.Series(0.01 + 0.002 * np.sin(np.arange(len(adj)) / 90.0), index=adj.index)
    return Market(adj, mac, mk2.vix, mk2.vix3m, mk2.spot)


@pytest.mark.parametrize("sl", S3.round3_sleeves(), ids=[s.name for s in S3.round3_sleeves()])
def test_truncation_and_future_shock(mk3, sl):
    asof = pd.Timestamp("2012-06-29")
    full, cut = sl.targets(mk3), sl.targets(mk3.truncate(asof))
    f = full.loc[:asof]
    pd.testing.assert_frame_equal(f.reindex(cut.index).fillna(0), cut.fillna(0), atol=1e-9, check_freq=False, check_names=False)
    sh = Market(mk3.adj.copy(), {k: v.copy() for k, v in mk3.macro.items()}, mk3.vix, mk3.vix3m, mk3.spot)
    sh.adj.loc[asof + pd.Timedelta(days=1):] *= 3.0
    sh.macro["real10"].loc[asof + pd.Timedelta(days=1):] += 0.05
    pd.testing.assert_frame_equal(sl.targets(sh).loc[:asof].fillna(0), f.fillna(0), atol=1e-9, check_freq=False, check_names=False)


def _R(n_months=96, k=12, seed=0, nan_head=0):
    rng = np.random.default_rng(seed)
    f = rng.standard_normal((n_months, 1)) * 0.02
    X = 0.4 * f + rng.standard_normal((n_months, k)) * rng.uniform(0.01, 0.04, k) + 0.003
    R = pd.DataFrame(X, index=pd.date_range("2010-01-31", periods=n_months, freq="ME"), columns=[f"s{i}" for i in range(k)])
    if nan_head:
        R.iloc[:nan_head, -1] = np.nan
    return R


@pytest.mark.parametrize("name", list(A3.ALLOCATORS3))
def test_allocator_constraints(name):
    R = _R(nan_head=30)
    w = A3.weights_at(R, name)
    elig = R.notna().sum() >= A3.MIN_OWN
    assert abs(w.sum() - 1) < 1e-8 and (w >= -1e-12).all()
    assert (w[~elig] == 0).all() and (w <= A3.cap_for(int(elig.sum())) + 1e-8).all()


def test_cap_binds_when_enough_sleeves():
    w = A3.weights_at(_R(k=20), "IV")
    assert w.max() <= 0.15 + 1e-8 and abs(w.sum() - 1) < 1e-8


@pytest.mark.parametrize("name", ["ERC", "HRP", "MV", "MDP"])
def test_walk_forward_has_no_lookahead(name):
    R = _R(n_months=84)
    d = R.index[60]
    a = A3.walk_forward_weights3(R, name, [d]).iloc[0]
    R2 = R.copy()
    R2.iloc[61:] = R2.iloc[61:] * 5 + 0.2          # shock the future
    b = A3.walk_forward_weights3(R2, name, [d]).iloc[0]
    pd.testing.assert_series_equal(a, b)


def test_cov_uses_only_given_rows():
    R = _R()
    s1 = A3.estimate_cov(R.iloc[:70])[2]
    R2 = R.copy()
    R2.iloc[70:] = 9.0
    assert np.allclose(s1, A3.estimate_cov(R2.iloc[:70])[2])


def test_enb_bounds():
    R = _R(k=10)
    w = A3.weights_at(R, "EW")
    d = A3.enb_and_dr(w, R)
    assert 1.0 <= d["enb"] <= 10.0 + 1e-6 and d["div_ratio"] >= 1.0


def test_fund_accepts_r3_allocator(mk3):
    names = ["dual_mom", "faber_gtaa", "em_dm_mom"]
    from benchfolio._engine.fund import sleeves as S
    tg = {n: S.by_name(n).targets(mk3) for n in names}
    fr = PF.build_fund(mk3, names, "r3:ERC", sleeve_targets=tg)
    assert not fr.decisions.empty and np.allclose(fr.alloc.sum(axis=1).iloc[-1], 1.0)


def test_minimum_torsion_enb_known_cases():
    """Uncorrelated equal-risk assets give N bets; a common factor collapses the PCA version but not the torsion one."""
    rng = np.random.default_rng(0)
    n, T = 8, 4000
    idx = pd.date_range("2000-01-31", periods=T, freq="ME")
    cols = list("abcdefgh")
    ind = pd.DataFrame(rng.normal(0, 0.02, (T, n)), index=idx, columns=cols)
    w = pd.Series(1.0 / n, index=cols)
    d0 = A3.enb_and_dr(w, ind)
    assert d0["enb"] == pytest.approx(n, rel=0.05) and d0["div_ratio"] == pytest.approx(np.sqrt(n), rel=0.05)
    common = rng.normal(0, 0.02, (T, 1))
    corr = pd.DataFrame(0.5 * common + 0.5 * rng.normal(0, 0.02, (T, n)), index=idx, columns=cols)     # one shared factor
    d1 = A3.enb_and_dr(w, corr)
    assert d1["enb_pca"] < 0.6 * d1["enb"]                       # the PCA reading collapses, the torsion one stays high
    assert 1.0 <= d1["enb_pca"] <= d1["enb"] <= n + 1e-6
    one = pd.Series([1.0, 0, 0, 0, 0, 0, 0, 0], index=cols)
    assert A3.enb_and_dr(one, ind)["enb"] == pytest.approx(1.0)
