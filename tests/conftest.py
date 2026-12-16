import numpy as np
import pandas as pd
import pytest

from benchfolio._engine import config as C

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


@pytest.fixture(scope="session")
def fmkt():
    """Synthetic full-universe Market (all ETFs + SVXY, VIX, VIX3M, FX spot, rates), no network."""
    from benchfolio._engine.fund.market import Market
    rng = np.random.default_rng(1)
    idx = pd.bdate_range("2008-01-01", "2013-12-31")
    n = len(idx)
    tk = C.TICKERS + ["SVXY"]
    vol = rng.uniform(0.006, 0.02, len(tk))
    rets = rng.standard_normal((n, len(tk))) * vol + 0.0002
    adj = pd.DataFrame(100 * np.exp(np.cumsum(rets, 0)), index=idx, columns=tk)
    vix = pd.Series(18 + 4 * np.sin(np.arange(n) / 80.0) + rng.standard_normal(n), index=idx).clip(9, 60)
    vix3m = vix.rolling(20, min_periods=1).mean() + 1.5
    rf = pd.Series(0.02, index=idx)
    fx = pd.DataFrame({c: 0.02 + 0.01 * rng.standard_normal() + 0.005 * np.sin(np.arange(n) / 200.0 + i)
                       for i, c in enumerate(C.FRED_FX_RATES)}, index=idx)
    spot = pd.DataFrame({c: 1.0 * np.exp(np.cumsum(rng.standard_normal(n) * 0.004)) for c in C.FRED_SPOT}, index=idx)
    macro = {"curve": pd.DataFrame(0.02, index=idx, columns=[0.25]), "rf": rf, "baa": rf * 0, "fx": fx}
    return Market(adj, macro, vix, vix3m, spot)


def build_market(index: pd.DatetimeIndex, seed: int = 7):
    """Synthetic market on ``index`` (all ETFs, auxiliary tickers, rates); no network, no data files."""
    from benchfolio._engine.fund.market import Market
    rng = np.random.default_rng(seed)
    n = len(index)
    tk = C.TICKERS + C.AUX_TICKERS
    vol = rng.uniform(0.006, 0.02, len(tk))
    adj = pd.DataFrame(100 * np.exp(np.cumsum(rng.standard_normal((n, len(tk))) * vol + 0.0003, 0)), index=index, columns=tk)
    adj.loc[:"2009-12-31", ["BTC-USD", "ETH-USD"]] = np.nan
    curve = pd.DataFrame({m: 0.01 + 0.002 * i for i, m in enumerate(sorted(C.FRED_DAILY.values()))}, index=index)
    rf = curve[0.25]
    macro = {"curve": curve, "rf": rf, "baa": rf * 0, "fx": pd.DataFrame(0.01, index=index, columns=list(C.FRED_FX_RATES)),
             "real10": pd.Series(0.01 + 0.002 * np.sin(np.arange(n) / 90.0), index=index)}
    z = pd.Series(18.0, index=index)
    return Market(adj, macro, z, z + 1, pd.DataFrame(1.0, index=index, columns=list(C.FRED_SPOT)))


@pytest.fixture(scope="session")
def mk2():
    """Synthetic market 2002-2014 on plain business days (long enough for the 5-year reversal strategies)."""
    return build_market(pd.bdate_range("2002-01-01", "2014-12-31"))


@pytest.fixture(scope="session")
def mk_nyse():
    """Synthetic market 2002-2014 whose trading days are exactly the NYSE sessions (holidays removed)."""
    from benchfolio._engine.fund.sleeves import nyse_holidays
    idx = pd.bdate_range("2002-01-01", "2014-12-31")
    return build_market(idx.difference(nyse_holidays("2001-01-01", "2015-12-31")))
