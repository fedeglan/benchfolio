import numpy as np
import pandas as pd
import pytest
from spl import config as C

SYN_TICKERS = ["SPY", "QQQ", "EFA", "EEM", "EWJ", "EWG", "IEF", "TLT", "SHY", "LQD",
               "GLD", "USO", "FXE", "FXY", "UUP", "DBC"]


@pytest.fixture(scope="session")
def synth():
    """Synthetic daily prices/dividends/macro on a business-day index (no network, no data/)."""
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2004-01-01", "2012-12-31")
    n = len(idx)
    vol = rng.uniform(0.005, 0.02, len(SYN_TICKERS))
    rets = rng.standard_normal((n, len(SYN_TICKERS))) * vol + 0.0002
    adj = pd.DataFrame(100 * np.exp(np.cumsum(rets, 0)), index=idx, columns=SYN_TICKERS)
    adj.loc[:idx[400], "USO"] = np.nan          # late starter
    close = adj * 1.0
    divs = pd.DataFrame(0.0, index=idx, columns=SYN_TICKERS)
    divs.iloc[::63] = 0.3
    mats = sorted(C.FRED_DAILY.values())
    base = 0.02 + 0.01 * np.sin(np.arange(n) / 500.0)
    curve = pd.DataFrame({m: base + 0.002 * np.log1p(m) + 0.0005 * rng.standard_normal(n).cumsum() / 50
                          for m in mats}, index=idx)
    fx = pd.DataFrame({c: base + rng.normal(0, 0.003) + 0.002 * np.cos(np.arange(n) / 300.0)
                       for c in C.FRED_FX_RATES}, index=idx)
    macro = {"curve": curve, "rf": curve[0.25], "baa": pd.Series(0.02 + 0 * base, index=idx), "fx": fx}
    return adj, close, divs, macro, idx
