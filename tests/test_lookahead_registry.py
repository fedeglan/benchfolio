"""Registry-wide causality: perturbing data after a cut date must not change any weight decided on or before it."""
import numpy as np
import pandas as pd
import pytest

from benchfolio._engine.fund import combiners as CB
from benchfolio._engine.fund import portfolio as PF
from benchfolio._engine.fund.market import Market

CUT = 78          # months of history before the cut (E2E/GBM need > 36 own months and refit every 12)
N_MONTHS = 108
DATA_INDEPENDENT = {"EW"}     # 1/N ignores the data by construction, so its weights cannot move


def _panel(seed: int = 3):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2005-01-31", periods=N_MONTHS, freq="ME")
    R = pd.DataFrame(rng.standard_normal((N_MONTHS, 14)) * rng.uniform(0.01, 0.05, 14) + 0.004, index=idx, columns=[f"s{i}" for i in range(14)])
    ctx = pd.DataFrame(rng.standard_normal((N_MONTHS, 6)), index=idx, columns=["logvix", "vix_slope", "curve", "spy_r12", "spy_vol3", "spy_r1"])
    return R, ctx


@pytest.mark.parametrize("name", CB.ALL_COMBINERS)
def test_combiner_weights_ignore_future_data(name):
    R, ctx = _panel()
    dates = R.index
    cut = dates[CUT]
    base = CB.walk_forward(name, R, ctx, dates)
    R2, ctx2 = R.copy(), ctx.copy()
    R2.loc[R2.index > cut] = R2.loc[R2.index > cut] * -7.0 + 0.3      # violent regime change after the cut
    ctx2.loc[ctx2.index > cut] += 50.0
    shocked = CB.walk_forward(name, R2, ctx2, dates)                    # the FULL shocked series, not a truncated one
    assert (shocked.index > cut).sum() > 0 and (base.index <= cut).sum() >= 30
    a, b = base.loc[:cut], shocked.loc[:cut]
    pd.testing.assert_frame_equal(a, b, atol=1e-9, check_freq=False)
    if name not in DATA_INDEPENDENT:
        assert not np.allclose(base.loc[base.index > cut].to_numpy(), shocked.loc[shocked.index > cut].to_numpy()), \
            f"{name}: the shock did not reach later weights, the test would be vacuous"


def test_fund_decisions_ignore_future_data(fmkt):
    names = ["tsmom_12m", "faber_gtaa", "min_variance"]
    cut = fmkt.adj.index[1300]
    fr_full = PF.build_fund(fmkt, names, "x:ERC")
    after = fmkt.adj.index > cut
    adj = fmkt.adj.copy(); adj.loc[after] = adj.loc[after] * 0.4
    vix = fmkt.vix.copy(); vix[after] = 70.0
    shocked = Market(adj, fmkt.macro, vix, fmkt.vix3m, fmkt.spot)
    fr_shock = PF.build_fund(shocked, names, "x:ERC")
    a, b = fr_full.decisions.loc[:cut].fillna(0), fr_shock.decisions.loc[:cut].fillna(0)
    assert len(a) > 5
    pd.testing.assert_frame_equal(a, b, atol=1e-9, check_freq=False)
