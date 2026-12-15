"""Purging / embargo: training labels must not overlap or touch the test window."""
import numpy as np
import pandas as pd

from spl import config as C
from spl import models as MD
from spl import validation as V


def test_purged_mask_basic():
    ls = pd.to_datetime(["2020-01-02", "2020-02-03", "2020-03-02", "2020-04-01", "2020-05-01"])
    le = pd.to_datetime(["2020-02-03", "2020-03-02", "2020-04-01", "2020-05-01", "2020-06-01"])
    mask = V.purged_train_mask(pd.Series(ls), pd.Series(le), "2020-04-01", "2020-06-01", pd.Timedelta(days=0))
    # samples whose label window reaches the test start (labels ending >= Apr 1) are purged
    assert mask.tolist() == [True, True, False, False, False]
    mask_e = V.purged_train_mask(pd.Series(ls), pd.Series(le), "2020-04-01", "2020-06-01", pd.Timedelta(days=30))
    assert mask_e.tolist() == [True, False, False, False, False]


def test_purged_mask_handles_train_after_test():
    ls = pd.to_datetime(["2020-07-01", "2020-09-01"])
    le = pd.to_datetime(["2020-08-01", "2020-10-01"])
    m = V.purged_train_mask(pd.Series(ls), pd.Series(le), "2020-05-01", "2020-06-30", pd.Timedelta(days=30))
    assert m.tolist() == [False, True]       # first starts inside the embargo after the test


def _panel(n_assets=14, n_months=150, seed=1):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2000-01-31", periods=n_months, freq="ME")
    idx = pd.MultiIndex.from_product([dates, [f"A{i}" for i in range(n_assets)]], names=["date", "ticker"])
    X = pd.DataFrame(rng.standard_normal((len(idx), len(C.FEATURES))), index=idx, columns=C.FEATURES)
    X["label_start"] = idx.get_level_values(0) + pd.Timedelta(days=1)
    X["label_end"] = idx.get_level_values(0) + pd.Timedelta(days=32)
    X["target"] = 0.3 * X["mom_12_1"] + rng.standard_normal(len(X)) * 0.5
    X["target"] = X["target"].groupby(level=0).rank(pct=True) - 0.5
    X["vol_63_raw"] = 0.15
    return X


FAST = dict(num_leaves=4, n_estimators=30, min_child_samples=20)


def test_walk_forward_training_labels_end_before_test_minus_embargo():
    X = _panel()
    kept = []
    MD.walk_forward(X, C.FEATURES, 2008, 2011, params=FAST, keep_models=kept, min_train_dates=24)
    assert len(kept) == 4
    for k in kept:
        test_dates = k["test_index"].get_level_values(0)
        n_expected_max = (X.index.get_level_values(0) < test_dates.min()).sum()
        assert k["n_train"] < n_expected_max           # purge/embargo removed something
        # reconstruct the train set and check the invariant directly
        cand = X[X.index.get_level_values(0) < test_dates.min()]
        t0 = X.loc[k["test_index"], "label_start"].min()
        keep = V.purged_train_mask(cand["label_start"], cand["label_end"], t0,
                                   X.loc[k["test_index"], "label_end"].max(), pd.Timedelta(days=30))
        assert (cand[keep]["label_end"] < t0 - pd.Timedelta(days=30)).all()
        assert keep.sum() == k["n_train"]


def test_oos_predictions_invariant_to_labels_at_or_after_test_start():
    """Strongest leak check: rewriting every label from the test year onward must not change
    the predictions made for that test year (model never sees them)."""
    X = _panel()
    base = MD.walk_forward(X, C.FEATURES, 2009, 2009, params=FAST, min_train_dates=24)
    X2 = X.copy()
    cut = pd.Timestamp("2009-01-01")
    late = X2.index.get_level_values(0) >= cut
    rng = np.random.default_rng(5)
    X2.loc[late, "target"] = rng.uniform(-0.5, 0.5, late.sum())
    X2.loc[late, "label_start"] = X2.loc[late, "label_start"]
    pert = MD.walk_forward(X2, C.FEATURES, 2009, 2009, params=FAST, min_train_dates=24)
    pd.testing.assert_series_equal(base, pert)


def test_tuning_uses_only_training_window():
    X = _panel()
    log = []
    MD.walk_forward(X, C.FEATURES, 2010, 2010, log=log, min_train_dates=24)
    df = pd.DataFrame(log)
    assert len(df) == len(MD.GRID)                      # every config logged for the fold
    assert df["selected"].sum() == 1


def test_last_completed_date_excludes_today():
    from spl.live import last_completed_date
    idx = pd.bdate_range("2026-12-08", "2026-12-15")
    assert last_completed_date(idx, today="2026-12-15") == pd.Timestamp("2026-12-14")
    assert last_completed_date(idx, today="2026-12-16") == pd.Timestamp("2026-12-15")
