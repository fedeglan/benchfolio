"""Signals and models: (a) fit-free equal-weight baseline, (b) LightGBM cross-sectional ranker."""
from __future__ import annotations

import itertools

import lightgbm as lgb
import numpy as np
import pandas as pd

from . import config as C
from . import metrics as M
from . import validation as V


# ----------------------------------------------------------------------------- baseline
def baseline_score(X: pd.DataFrame) -> pd.Series:
    """Equal-weight of trend and carry, no fitting.

    trend = mean z of vol-normalised 3/6/12-1m returns (MOP 2012); carry = within-class z (KMPV 2018).
    Score = average of the available components (carry unavailable -> trend only).
    """
    trend = X[C.TREND_FEATURES].mean(axis=1)
    comp = pd.concat([trend.rename("trend"), X["carry"].rename("carry")], axis=1)
    return comp.mean(axis=1, skipna=True).rename("score_base")


# ----------------------------------------------------------------------------- ML
GRID = [dict(num_leaves=nl, n_estimators=ne, min_child_samples=mc)
        for nl, ne, mc in itertools.product([4, 8], [100, 300], [50, 150])]


def make_model(params: dict, seed: int = C.SEED):
    return lgb.LGBMRegressor(
        objective="regression", learning_rate=0.03, subsample=0.7, subsample_freq=1,
        colsample_bytree=0.7, reg_lambda=5.0, random_state=seed, n_jobs=1,
        deterministic=True, force_row_wise=True, verbose=-1, **params)


def _mean_ic(df: pd.DataFrame, pred: np.ndarray) -> float:
    d = df[["target"]].copy()
    d["pred"] = pred
    ics = [M.rank_ic(g["pred"], g["target"]) for _, g in d.groupby(level=0)]
    return float(np.nanmean(ics))


def tune(train: pd.DataFrame, features: list[str], embargo: pd.Timedelta, seed: int = C.SEED,
         log: list | None = None, fold_tag=None) -> dict:
    """Pick hyperparameters using ONLY the training window: 3 inner expanding purged folds."""
    dates = train.index.get_level_values(0).unique().sort_values()
    chunks = V.inner_chunks(dates, 6)
    scores = {i: [] for i in range(len(GRID))}
    for j in (3, 4, 5):
        val_dates = chunks[j]
        val = train[train.index.get_level_values(0).isin(val_dates)]
        t0, t1 = val["label_start"].min(), val["label_end"].max()
        cand = train[train.index.get_level_values(0).isin(dates[dates < val_dates[0]])]
        keep = V.purged_train_mask(cand["label_start"], cand["label_end"], t0, t1, embargo)
        tr = cand[keep]
        for i, p in enumerate(GRID):
            m = make_model(p, seed).fit(tr[features], tr["target"])
            scores[i].append(_mean_ic(val, m.predict(val[features])))
    mean = {i: float(np.nanmean(v)) for i, v in scores.items()}
    best = max(mean, key=lambda i: (mean[i], -i))
    if log is not None:
        for i, p in enumerate(GRID):
            log.append({"fold": fold_tag, "config_id": i, **p, "inner_ic_folds": scores[i],
                        "inner_ic_mean": mean[i], "selected": i == best})
    return GRID[best]


def walk_forward(panel: pd.DataFrame, features: list[str], first_test_year: int, last_year: int,
                 embargo_days: int = 30, min_train_dates: int = 84, params: dict | None = None,
                 seed: int = C.SEED, log: list | None = None, keep_models: list | None = None
                 ) -> pd.Series:
    """Expanding-window, annually refit, purged + embargoed walk-forward.

    params=None -> tune the grid inside each training window; otherwise a fixed configuration.
    Returns out-of-sample predictions indexed like the panel rows of the test blocks.
    """
    embargo = pd.Timedelta(days=embargo_days)
    all_dates = panel.index.get_level_values(0).unique().sort_values()
    out = []
    for y, td in V.outer_folds(all_dates, first_test_year, last_year):
        test = panel[panel.index.get_level_values(0).isin(td)]
        t0 = test["label_start"].min()
        t1 = test["label_end"].max() if test["label_end"].notna().all() else td.max() + pd.Timedelta(days=35)
        cand = panel[(panel.index.get_level_values(0) < td.min()) & panel["target"].notna()]
        tr = cand[V.purged_train_mask(cand["label_start"], cand["label_end"], t0, t1, embargo)]
        if tr.index.get_level_values(0).nunique() < min_train_dates:
            continue
        p = params if params is not None else tune(tr, features, embargo, seed, log, y)
        m = make_model(p, seed).fit(tr[features], tr["target"])
        if keep_models is not None:
            keep_models.append({"year": y, "model": m, "params": p, "test_index": test.index,
                                "n_train": len(tr)})
        out.append(pd.Series(m.predict(test[features]), index=test.index, name="score"))
    return pd.concat(out)
