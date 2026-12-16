"""Round-2 sleeves: causality (truncation + future shock), calendar logic of the turn-of-month sleeve,
crypto/limit constraints, leave-one-out marginal test, """
import numpy as np
import pandas as pd
import pytest

from benchfolio._engine import config as C
from benchfolio._engine.fund import engine as E
from benchfolio._engine.fund import portfolio as PF
from benchfolio._engine.fund import sleeves2 as S2
from benchfolio._engine.fund.market import Market, asset_class, cost_bps


@pytest.fixture(scope="module")
def mk2():
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2009-01-01", "2014-12-31")
    n = len(idx)
    tk = C.TICKERS + C.AUX_TICKERS
    vol = rng.uniform(0.006, 0.02, len(tk))
    adj = pd.DataFrame(100 * np.exp(np.cumsum(rng.standard_normal((n, len(tk))) * vol + 0.0003, 0)), index=idx, columns=tk)
    adj.loc[:"2009-12-31", ["BTC-USD", "ETH-USD"]] = np.nan
    adj["SPHB"] = adj["SPY"] ** 1.0 * 0 + adj["SPY"] * (1 + 0.3 * rng.standard_normal(n).cumsum() * 0.001)
    curve = pd.DataFrame({m: 0.01 + 0.002 * i for i, m in enumerate(sorted(C.FRED_DAILY.values()))}, index=idx)
    rf = curve[0.25]
    macro = {"curve": curve, "rf": rf, "baa": rf * 0, "fx": pd.DataFrame(0.01, index=idx, columns=list(C.FRED_FX_RATES))}
    z = pd.Series(18.0, index=idx)
    return Market(adj, macro, z, z + 1, pd.DataFrame(1.0, index=idx, columns=list(C.FRED_SPOT)))


NEW = [s for s in S2.round2_sleeves()]


@pytest.mark.parametrize("sl", NEW, ids=[s.name for s in NEW])
def test_truncation_and_future_shock(mk2, sl):
    asof = pd.Timestamp("2012-06-29")
    full = sl.targets(mk2)
    cut = sl.targets(mk2.truncate(asof))
    f = full.loc[:asof]
    pd.testing.assert_frame_equal(f.reindex(cut.index).fillna(0), cut.fillna(0), atol=1e-9, check_freq=False, check_names=False)
    assert set(f.index) == set(cut.index)
    shocked = Market(mk2.adj.copy(), mk2.macro, mk2.vix, mk2.vix3m, mk2.spot)
    shocked.adj.loc[asof + pd.Timedelta(days=1):] *= 3.0
    sh = sl.targets(shocked).loc[:asof]
    pd.testing.assert_frame_equal(sh.fillna(0), f.fillna(0), atol=1e-9, check_freq=False, check_names=False)


def test_tom_window_is_days_minus1_to_plus3(mk2):
    D = S2.TomSeasonality().targets(mk2)
    H = E.held_from_decisions(D, mk2.adj.index)
    held_on_day = H.shift(1).fillna(0)["SPY"]          # position carried into day t earns the return of day t
    days = held_on_day[held_on_day > 0].loc["2012-03-06":"2012-04-26"].index
    assert [d.strftime("%m-%d") for d in days] == ["03-30", "04-02", "04-03", "04-04"]


def test_tom_fraction_of_days(mk2):
    D = S2.TomSeasonality().targets(mk2)
    assert 0.17 < D["SPY"].mean() < 0.21


def test_crypto_long_only_and_capped(mk2):
    W = S2.CryptoTrend().targets(mk2)
    assert (W >= 0).all().all() and (W <= 0.25 + 1e-12).all().all()
    assert W.loc[:"2010-10-31"].abs().sum().sum() == 0          # needs 252d of own history


def test_low_beta_legs(mk2):
    W = S2.LowBeta().targets(mk2).dropna()
    assert (W[["USMV", "SPLV"]] >= 0).all().all() and (W["SPHB"] <= 0).all()


def test_crypto_costs_and_class_limit():
    assert cost_bps("BTC-USD") == 25.0 and asset_class("ETH-USD") == "crypto" and asset_class("XLK") == "equity"
    F = pd.Series({"BTC-USD": 0.4, "ETH-USD": 0.4, "SPY": 0.3})
    f = PF.apply_limits(F)
    assert abs((F * f)[["BTC-USD", "ETH-USD"]].sum()) <= PF.LIMITS["crypto_class_net_max"] + 1e-9
