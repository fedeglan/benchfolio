"""Purged walk-forward validation (Lopez de Prado, Advances in Financial Machine Learning, ch. 7).

A training sample is dropped when its label window [label_start, label_end] comes within
`embargo` of the test window [test_start, test_end] (i.e. overlaps it or sits too close to it).
With an expanding window the test set is always after the train set, so purging removes the
last training label(s) that straddle the test start and the embargo removes the gap after.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def purged_train_mask(label_start: pd.Series, label_end: pd.Series,
                      test_start, test_end, embargo: pd.Timedelta) -> np.ndarray:
    """Boolean mask of training samples that are safe to use against one test window."""
    ls, le = pd.DatetimeIndex(label_start), pd.DatetimeIndex(label_end)
    overlaps = (le >= pd.Timestamp(test_start) - embargo) & (ls <= pd.Timestamp(test_end) + embargo)
    return ~np.asarray(overlaps)


def outer_folds(dates: pd.DatetimeIndex, first_test_year: int, last_year: int):
    """Calendar-year test blocks; yields (test_dates)."""
    for y in range(first_test_year, last_year + 1):
        td = dates[dates.year == y]
        if len(td):
            yield y, td


def inner_chunks(train_dates: pd.DatetimeIndex, n_chunks: int = 6):
    """Split sorted unique training dates into equal chunks; validate on the last ones."""
    chunks = np.array_split(np.asarray(train_dates), n_chunks)
    return [pd.DatetimeIndex(c) for c in chunks]
