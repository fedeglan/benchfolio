"""Features at date t must depend only on data dated <= t."""
import numpy as np
import pandas as pd
from spl import features as F
from spl import panel as P
from spl import config as C


def _trunc(adj, close, divs, macro, t):
    cut = lambda d: d.loc[:t]
    m = {"curve": cut(macro["curve"]), "rf": cut(macro["rf"]), "baa": cut(macro["baa"]), "fx": cut(macro["fx"])}
    return cut(adj), cut(close), cut(divs), m


def test_daily_features_truncation_invariant(synth):
    adj, close, divs, macro, idx = synth
    full = F.daily_features(adj, close, divs, macro)
    for t in [idx[700], idx[1200], idx[-300]]:
        part = F.daily_features(*_trunc(adj, close, divs, macro, t))
        for k in full:
            a, b = full[k].loc[t], part[k].loc[t]
            pd.testing.assert_series_equal(a, b, check_names=False, check_exact=False, atol=1e-12)


def test_cross_sectional_panel_truncation_invariant(synth):
    adj, close, divs, macro, idx = synth
    t = F.month_end_dates(idx)[60]
    full = P.build_panel(adj, close, divs, macro, dates=pd.DatetimeIndex([t]), with_labels=False)
    part = P.build_panel(*_trunc(adj, close, divs, macro, t), dates=pd.DatetimeIndex([t]), with_labels=False)
    cols = C.FEATURES + ["vol_63_raw"]
    pd.testing.assert_frame_equal(full[cols], part[cols], check_exact=False, atol=1e-12)


def test_future_shock_does_not_move_past_features(synth):
    """Wildly perturb every price after t; features at t must not change."""
    adj, close, divs, macro, idx = synth
    t = idx[900]
    base = F.daily_features(adj, close, divs, macro)
    adj2, close2, divs2 = adj.copy(), close.copy(), divs.copy()
    adj2.loc[idx[901]:] *= 7.0
    close2.loc[idx[901]:] *= 7.0
    divs2.loc[idx[901]:] += 5.0
    shocked = F.daily_features(adj2, close2, divs2, macro)
    for k in base:
        pd.testing.assert_series_equal(base[k].loc[t], shocked[k].loc[t], check_names=False,
                                       check_exact=False, atol=1e-12)


def test_labels_start_after_signal_date(synth):
    adj, close, divs, macro, idx = synth
    X = P.build_panel(adj, close, divs, macro)
    d = X.index.get_level_values(0)
    ok = X["label_start"].notna()
    assert (pd.to_datetime(X["label_start"][ok]) > d[ok.values]).all()
    both = X["label_start"].notna() & X["label_end"].notna()
    assert (X["label_end"][both] > X["label_start"][both]).all()


def test_no_backfill_before_inception(synth):
    adj, close, divs, macro, idx = synth
    X = P.build_panel(adj, close, divs, macro, with_labels=False)
    first = adj["USO"].first_valid_index()
    uso = X.xs("USO", level=1)
    assert (uso.index >= first + pd.Timedelta(days=300)).all()   # needs 252 own trading days
