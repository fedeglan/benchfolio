"""Market container (prices, macro, VIX, FX spot) with an explicit causal truncation, plus aux data fetch."""
from __future__ import annotations

import io
from dataclasses import dataclass

import pandas as pd
import requests

from .. import config as C
from .. import data as D
from ..features import price_returns


@dataclass
class Market:
    adj: pd.DataFrame            # adjusted close, universe + aux tickers
    macro: dict                  # curve, rf, baa, fx (see data.load_macro)
    vix: pd.Series
    vix3m: pd.Series
    spot: pd.DataFrame           # USD per unit of foreign currency, daily, lagged one day

    @property
    def rets(self) -> pd.DataFrame:
        return price_returns(self.adj)

    @property
    def rf_daily(self) -> pd.Series:
        return (self.macro["rf"].ffill().fillna(0.0) / 252.0).reindex(self.adj.index).fillna(0.0)

    def truncate(self, asof) -> Market:
        a = pd.Timestamp(asof)
        def cut(x):
            return x.loc[:a]

        return Market(cut(self.adj), {k: cut(v) for k, v in self.macro.items()},
                      cut(self.vix), cut(self.vix3m), cut(self.spot))


def cost_bps(ticker: str) -> float:
    if ticker in C.BY_TICKER:
        return C.COST_BPS[C.BY_TICKER[ticker].sub]
    return C.AUX_META.get(ticker, ("vol", C.COST_BPS["vol_etp"]))[1]


def asset_class(ticker: str) -> str:
    return C.BY_TICKER[ticker].group if ticker in C.BY_TICKER else C.AUX_META.get(ticker, ("vol", 0))[0]


def _cboe(name: str) -> pd.Series:
    r = requests.get(C.CBOE_URLS[name], timeout=60, allow_redirects=True)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = [c.strip().upper() for c in df.columns]
    s = pd.Series(df["CLOSE"].values, index=pd.to_datetime(df["DATE"], format="%m/%d/%Y"), name=name)
    return s.sort_index().astype(float)


def fetch_aux(force: bool = True) -> None:
    """Download SVXY, CBOE VIX/VIX3M and FRED spot FX into data/ (gitignored)."""
    import yfinance as yf
    C.data_dir().mkdir(exist_ok=True)
    started = pd.Timestamp.now(tz="UTC")
    d = yf.download(C.AUX_TICKERS, start=C.START_DATE, auto_adjust=False, progress=False)["Adj Close"]
    if isinstance(d, pd.Series):
        d = d.to_frame(C.AUX_TICKERS[0])
    d.index = pd.to_datetime(d.index).tz_localize(None)
    D.drop_incomplete_bars(d, started).dropna(how="all").to_csv(C.data_dir() / "aux_adj_close.csv")
    D.stamp_fetch("aux_adj_close.csv", when=started)
    for n in C.CBOE_URLS:
        started = pd.Timestamp.now(tz="UTC")
        D.drop_incomplete_bars(_cboe(n).to_frame(), started).iloc[:, 0].to_csv(C.data_dir() / f"cboe_{n}.csv", header=True)
        D.stamp_fetch(f"cboe_{n}.csv", when=started)
    for sid, _ in C.FRED_SPOT.values():
        D._fred(sid).to_csv(C.data_dir() / f"fred_{sid}.csv", header=True)
    D._fred(C.FRED_REAL10).to_csv(C.data_dir() / f"fred_{C.FRED_REAL10}.csv", header=True)


def load_market() -> Market:
    adj = D.drop_incomplete_bars(D.load_prices()[0], D.fetched_at("adj_close.csv"))      # fetch time, not read time
    aux = pd.read_csv(C.data_dir() / "aux_adj_close.csv", index_col=0, parse_dates=True).sort_index()
    adj = adj.join(aux, how="outer")
    adj = adj.loc[adj[C.TICKERS].notna().any(axis=1)]
    macro = D.load_macro(adj.index)
    r10 = D._read_fred(C.FRED_REAL10) / 100.0
    macro["real10"] = r10.reindex(adj.index.union(r10.index)).ffill().shift(1).reindex(adj.index)
    def rd(n):
        return pd.read_csv(C.data_dir() / f"cboe_{n}.csv", index_col=0, parse_dates=True).iloc[:, 0].sort_index()

    spot = {}
    for ccy, (sid, inv) in C.FRED_SPOT.items():
        s = D._read_fred(sid)
        s = (1.0 / s) if inv else s
        spot[ccy] = s.reindex(adj.index.union(s.index)).ffill().shift(1).reindex(adj.index)
    return Market(adj, macro, rd("VIX").reindex(adj.index).ffill(), rd("VIX3M").reindex(adj.index).ffill(),
                  pd.DataFrame(spot))
