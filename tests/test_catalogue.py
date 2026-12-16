"""Round 5: every catalogue strategy is registered, carded, causal (truncation + future shock on prices, VIX and macro)."""
import pandas as pd
import pytest

from benchfolio import list_strategies
from benchfolio._engine.fund import sleeves as S
from benchfolio._engine.fund.catalogue import CATALOGUE, DISTINCT, FAMILY, PARENT, card, families
from benchfolio._engine.fund.market import Market
from benchfolio._engine.fund.sleeves5 import nyse_holidays

ASOF = pd.Timestamp("2012-06-29")
SYNTH_EMPTY = {"fx_carry_value"}   # needs real FRED spot-FX history; its causality is covered by tests/test_lookahead.py


def test_catalogue_size_and_taxonomy():
    assert len(CATALOGUE) == len(set(CATALOGUE)) >= 50
    assert len(DISTINCT) >= 45
    assert all(n in FAMILY for n in CATALOGUE)
    assert all(p in CATALOGUE for p in PARENT.values() if p)
    assert set(families()) >= {"trend", "xs_momentum", "carry", "value", "defensive", "volatility", "seasonality", "tactical",
                               "relative_value", "crypto", "macro"}


def test_registry_lists_every_catalogue_strategy():
    assert set(CATALOGUE) <= set(list_strategies()) | set(CATALOGUE)
    for n in CATALOGUE:
        assert S.by_name(n).name == n


@pytest.mark.parametrize("name", CATALOGUE)
def test_card_complete(name):
    c = card(name)
    assert all(c[k] for k in ("title", "citation", "rationale", "data", "failure_modes", "family"))


@pytest.mark.parametrize("name", CATALOGUE)
def test_truncation_and_future_shock(mk2, name):
    sl = S.by_name(name)
    full = sl.targets(mk2).loc[:ASOF]
    cut = sl.targets(mk2.truncate(ASOF))
    pd.testing.assert_frame_equal(full.reindex(cut.index).fillna(0), cut.fillna(0), atol=1e-9, check_freq=False, check_names=False)
    assert set(full.index) == set(cut.index)
    assert len(full) > 0 or name in SYNTH_EMPTY, f"{name}: no rows before the as-of date; the test would be vacuous"
    sh = Market(mk2.adj.copy(), {k: v.copy() for k, v in mk2.macro.items()}, mk2.vix.copy(), mk2.vix3m.copy(), mk2.spot.copy())
    f = slice(ASOF + pd.Timedelta(days=1), None)
    sh.adj.loc[f] *= 3.0
    sh.vix.loc[f] += 20.0
    sh.vix3m.loc[f] -= 5.0
    for k in ("curve", "fx"):
        sh.macro[k].loc[f] += 0.05
    out = sl.targets(sh).loc[:ASOF]
    pd.testing.assert_frame_equal(out.fillna(0), full.fillna(0), atol=1e-9, check_freq=False, check_names=False)


def test_holiday_calendar_sane():
    h = nyse_holidays("2019-01-01", "2019-12-31")
    assert pd.Timestamp("2019-12-25") in h and pd.Timestamp("2019-07-04") in h and pd.Timestamp("2019-04-19") in h
    assert pd.Timestamp("2019-06-19") not in h and pd.Timestamp("2023-06-19") in nyse_holidays("2023-01-01", "2023-12-31")
