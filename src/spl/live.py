"""Target weights as of a given date, using only data dated <= asof (hook for paper trading)."""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import config as C
from . import panel as P
from . import features as F
from . import models as MD
from . import backtest as B
from . import validation as V


def last_completed_date(index: pd.DatetimeIndex, today: pd.Timestamp | None = None) -> pd.Timestamp:
    """Latest trading date strictly before `today` (today's bar may be incomplete)."""
    today = pd.Timestamp.today().normalize() if today is None else pd.Timestamp(today).normalize()
    return index[index < today][-1]


def target_weights(asof: pd.Timestamp | None = None, embargo_days: int = 30) -> dict:
    adj, close, divs, macro = P.load_inputs()
    asof = last_completed_date(adj.index) if asof is None else pd.Timestamp(asof)
    # hard cut: nothing after asof enters features, labels, tuning or covariance
    cut = lambda d: d.loc[:asof]
    adj, close, divs = cut(adj), cut(close), cut(divs)
    macro = {k: cut(v) for k, v in macro.items()}
    asof = adj.index[-1]
    dates = F.month_end_dates(adj.index)
    dates = dates[dates < asof]
    # training panel: complete month-ends with a known label by asof
    Xtr = P.build_panel(adj, close, divs, macro, dates=pd.DatetimeIndex(dates))
    Xtr = Xtr[Xtr["target"].notna()]
    embargo = pd.Timedelta(days=embargo_days)
    keep = V.purged_train_mask(Xtr["label_start"], Xtr["label_end"], asof, asof, embargo)
    Xtr = Xtr[keep]
    cur = P.build_panel(adj, close, divs, macro, dates=pd.DatetimeIndex([asof]), with_labels=False)
    params = MD.tune(Xtr, C.FEATURES, embargo)
    model = MD.make_model(params).fit(Xtr[C.FEATURES], Xtr["target"])
    s_ml = pd.Series(model.predict(cur[C.FEATURES]), index=cur.index.get_level_values(1))
    s_base = MD.baseline_score(cur).droplevel(0)
    vol = cur["vol_63_raw"].droplevel(0)
    rets = adj.pct_change(fill_method=None)
    w_ml = B.construct_weights(s_ml, vol, rets)
    w_base = B.construct_weights(s_base, vol, rets)
    nxt = adj.index[-1] + pd.offsets.BDay(1)
    return {"asof": asof, "is_month_end": bool((asof + pd.offsets.BDay(1)).month != asof.month),
            "n_eligible": int(len(cur)), "n_train_rows": int(len(Xtr)), "params": params,
            "weights_ml": w_ml, "weights_baseline": w_base,
            "train_last_label_end": Xtr["label_end"].max(), "next_bday": nxt}
