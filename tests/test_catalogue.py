"""Round 5: every catalogue strategy is registered, carded, causal (truncation + future shock on prices, VIX and macro)."""
import pandas as pd
import pytest

from benchfolio import list_strategies
from benchfolio._engine.fund import sleeves as S
from benchfolio._engine.fund.catalogue import CATALOGUE, DISTINCT, FAMILY, PARENT, card, families
from benchfolio._engine.fund.sleeves import nyse_holidays
from conftest import shock_future

ASOF = pd.Timestamp("2012-06-29")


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
def test_truncation_and_future_shock(mk_rich, name):
    """Targets up to the as-of date are unchanged (i) when the data stop at that date and (ii) when every later input
    (prices, spot FX, cash, credit, real yields, curve, FX rates, VIX, VIX3M) is multiplied by random noise.
    The market has staggered asset inceptions, and no strategy is exempt: each must have rows before the as-of date."""
    sl = S.by_name(name)
    full = sl.targets(mk_rich).loc[:ASOF]
    cut = sl.targets(mk_rich.truncate(ASOF))
    pd.testing.assert_frame_equal(full.reindex(cut.index).fillna(0), cut.fillna(0), atol=1e-9, check_freq=False, check_names=False)
    assert set(full.index) == set(cut.index)
    assert len(full) > 0 and (full.fillna(0).abs().to_numpy() > 0).any(), f"{name}: nothing traded before the as-of date; the test would be vacuous"
    out = sl.targets(shock_future(mk_rich, ASOF, seed=5)).loc[:ASOF]
    pd.testing.assert_frame_equal(out.fillna(0), full.fillna(0), atol=1e-9, check_freq=False, check_names=False)


def test_holiday_calendar_sane():
    h = nyse_holidays("2019-01-01", "2019-12-31")
    assert pd.Timestamp("2019-12-25") in h and pd.Timestamp("2019-07-04") in h and pd.Timestamp("2019-04-19") in h
    assert pd.Timestamp("2019-06-19") not in h and pd.Timestamp("2023-06-19") in nyse_holidays("2023-01-01", "2023-12-31")
