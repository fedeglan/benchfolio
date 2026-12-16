"""Universe, cost assumptions and global constants. Single source of truth."""
from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path

_HOME: ContextVar[Path | None] = ContextVar("benchfolio_home", default=None)


def home() -> Path:
    """Working root for data/, reports/ and track_record/: explicit override, then $BENCHFOLIO_HOME, then the current directory."""
    h = _HOME.get()
    if h is not None:
        return h
    env = os.environ.get("BENCHFOLIO_HOME")
    return Path(env).expanduser().resolve() if env else Path.cwd()


@contextmanager
def using_home(path: str | Path | None) -> Iterator[Path]:
    """Temporarily point every data/report/ledger path at ``path`` (None keeps the default resolution)."""
    tok = _HOME.set(Path(path).expanduser().resolve() if path else _HOME.get())
    try:
        yield home()
    finally:
        _HOME.reset(tok)


def data_dir() -> Path:
    """Directory holding downloaded prices and macro series."""
    return home() / "data"


def track_record_dir() -> Path:
    """Directory holding the append-only ledgers."""
    return home() / "track_record"


def reports_dir() -> Path:
    """Directory holding published results and the tearsheet."""
    return home() / "reports"

SEED = 42
START_DATE = "2000-01-01"          # download start; ETFs enter when they exist (no backfill)
MIN_HISTORY_DAYS = 252             # an asset is tradable only after 1y of its own history
TARGET_VOL = 0.10                  # annualised portfolio volatility target
MAX_GROSS = 3.0                    # leverage cap (sum |w|)
VOL_FLOOR = 0.04                   # floor on asset vol in inverse-vol weights
COV_WINDOW = 252
MIN_ASSETS = 9                     # need >= 9 eligible assets for terciles of >= 3
BORROW_BPS_PER_YEAR = 50.0         # flat short-financing assumption on short notional

# one-way trading cost assumptions, basis points of traded notional (half-spread + commission)
COST_BPS = {
    "eq_us": 2.0, "eq_dm": 4.0, "eq_em": 8.0, "bond_gov": 2.0,
    "credit": 5.0, "commodity": 8.0, "fx": 3.0,
}


@dataclass(frozen=True)
class Asset:
    ticker: str
    name: str
    group: str        # coarse class used for within-class standardisation: equity/bond/commodity/fx
    sub: str          # cost bucket (key of COST_BPS)
    carry: str        # 'div' | 'bond' | 'fx' | 'none'
    p1: float = 0.0   # bond: maturity (yrs) ; fx: unused
    p2: float = 0.0   # bond: effective duration
    ccy: str = ""     # fx currency code or 'USD'
    spread: bool = False  # add Baa-10y spread (IG credit proxy)


UNIVERSE: list[Asset] = [
    # equity: US, developed, emerging, REIT
    Asset("SPY", "S&P 500", "equity", "eq_us", "div"),
    Asset("QQQ", "Nasdaq 100", "equity", "eq_us", "div"),
    Asset("IWM", "Russell 2000", "equity", "eq_us", "div"),
    Asset("VNQ", "US REITs", "equity", "eq_us", "div"),
    Asset("EFA", "EAFE", "equity", "eq_dm", "div"),
    Asset("EZU", "Eurozone", "equity", "eq_dm", "div"),
    Asset("EWJ", "Japan", "equity", "eq_dm", "div"),
    Asset("EWG", "Germany", "equity", "eq_dm", "div"),
    Asset("EWU", "United Kingdom", "equity", "eq_dm", "div"),
    Asset("EWA", "Australia", "equity", "eq_dm", "div"),
    Asset("EWC", "Canada", "equity", "eq_dm", "div"),
    Asset("EWH", "Hong Kong", "equity", "eq_dm", "div"),
    Asset("EEM", "Emerging markets", "equity", "eq_em", "div"),
    Asset("EWZ", "Brazil", "equity", "eq_em", "div"),
    Asset("EWY", "South Korea", "equity", "eq_em", "div"),
    Asset("EWT", "Taiwan", "equity", "eq_em", "div"),
    Asset("FXI", "China large cap", "equity", "eq_em", "div"),
    Asset("INDA", "India", "equity", "eq_em", "div"),
    Asset("EWW", "Mexico", "equity", "eq_em", "div"),
    # government bonds by duration, TIPS, aggregate, IG/HY/EM credit, intl govt
    Asset("SHY", "UST 1-3y", "bond", "bond_gov", "bond", 2.0, 1.9),
    Asset("IEI", "UST 3-7y", "bond", "bond_gov", "bond", 4.5, 4.3),
    Asset("IEF", "UST 7-10y", "bond", "bond_gov", "bond", 8.0, 7.5),
    Asset("TLT", "UST 20y+", "bond", "bond_gov", "bond", 25.0, 17.0),
    Asset("TIP", "TIPS", "bond", "bond_gov", "bond", 7.0, 6.5),
    Asset("AGG", "US aggregate", "bond", "bond_gov", "bond", 6.0, 6.0),
    Asset("BWX", "Intl govt bonds", "bond", "bond_gov", "none"),
    Asset("LQD", "US IG credit", "bond", "credit", "bond", 11.0, 8.5, spread=True),
    Asset("HYG", "US high yield", "bond", "credit", "none"),
    Asset("EMB", "EM USD sovereign", "bond", "credit", "none"),
    # commodities (no free curve data: carry unavailable)
    Asset("GLD", "Gold", "commodity", "commodity", "none"),
    Asset("SLV", "Silver", "commodity", "commodity", "none"),
    Asset("USO", "WTI crude", "commodity", "commodity", "none"),
    Asset("UNG", "Natural gas", "commodity", "commodity", "none"),
    Asset("DBA", "Agriculture", "commodity", "commodity", "none"),
    Asset("DBB", "Base metals", "commodity", "commodity", "none"),
    Asset("DBC", "Broad commodities", "commodity", "commodity", "none"),
    # FX vs USD
    Asset("UUP", "USD index (long USD)", "fx", "fx", "fx", ccy="USD"),
    Asset("FXE", "EUR", "fx", "fx", "fx", ccy="EUR"),
    Asset("FXY", "JPY", "fx", "fx", "fx", ccy="JPY"),
    Asset("FXB", "GBP", "fx", "fx", "fx", ccy="GBP"),
    Asset("FXA", "AUD", "fx", "fx", "fx", ccy="AUD"),
    Asset("FXC", "CAD", "fx", "fx", "fx", ccy="CAD"),
    Asset("FXF", "CHF", "fx", "fx", "fx", ccy="CHF"),
]
TICKERS = [a.ticker for a in UNIVERSE]
BY_TICKER = {a.ticker: a for a in UNIVERSE}

# FRED series (public CSV endpoint, no key)
FRED_DAILY = {"DGS3MO": 0.25, "DGS1": 1, "DGS2": 2, "DGS3": 3, "DGS5": 5,
              "DGS7": 7, "DGS10": 10, "DGS20": 20, "DGS30": 30}
FRED_BAA = "BAA10Y"
FRED_FX_RATES = {  # 3m interbank rates, OECD monthly, via FRED
    "EUR": "IR3TIB01EZM156N", "JPY": "IR3TIB01JPM156N", "GBP": "IR3TIB01GBM156N",
    "AUD": "IR3TIB01AUM156N", "CAD": "IR3TIB01CAM156N", "CHF": "IR3TIB01CHM156N",
}
USD_BASKET = {"EUR": 0.576, "JPY": 0.136, "GBP": 0.119, "CAD": 0.091, "CHF": 0.036}

FEATURES = [
    "rev_1w", "rev_1m", "mom_3", "mom_6", "mom_12_1", "tsm_3", "tsm_6", "tsm_12_1",
    "mom_12_1_cls", "vol_63", "vol_trend", "carry",
]
TREND_FEATURES = ["tsm_3", "tsm_6", "tsm_12_1"]

# ---- multi-strategy fund extension (fund) ----
SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
LOWBETA = ["USMV", "SPLV", "SPHB"]
CRYPTO = ["BTC-USD", "ETH-USD"]
FACTOR_ETFS = ["IWD", "IWF", "QUAL"]
CRYPTO3 = ["LTC-USD", "XRP-USD", "DOGE-USD", "ADA-USD", "BNB-USD"]
AUX_TICKERS = ["SVXY", "VIXY"] + SECTORS + LOWBETA + CRYPTO + FACTOR_ETFS + CRYPTO3   # traded by specific sleeves only (not in the v1 universe)
# round-2 aux metadata: ticker -> (asset class, one-way cost bps)
AUX_META = {"SVXY": ("vol", 10.0), "VIXY": ("vol", 12.0), **{t: ("equity", 2.0) for t in SECTORS},
            "USMV": ("equity", 3.0), "SPLV": ("equity", 3.0), "SPHB": ("equity", 5.0),
            "BTC-USD": ("crypto", 25.0), "ETH-USD": ("crypto", 25.0),
            **{t: ("equity", 3.0) for t in FACTOR_ETFS}, **{t: ("crypto", 25.0) for t in CRYPTO3}}
# round-5 catalogue universe: no backfill, each ETF enters on its own inception date (docs/universe.md)
COUNTRIES5 = ["EWI", "EWP", "EWQ", "EWS", "EWL", "EWD", "EWN", "EZA", "EWM", "THD"]
STYLES5 = ["MTUM", "VLUE", "IWN", "IWO", "IWS", "IWP", "VYM"]
OTHER5 = ["XLRE", "GDX", "MBB", "SHV"]
AUX_TICKERS += COUNTRIES5 + STYLES5 + OTHER5
AUX_META.update({**{t: ("equity", 4.0) for t in COUNTRIES5}, **{t: ("equity", 3.0) for t in STYLES5},
                 "XLRE": ("equity", 2.0), "GDX": ("commodity", 8.0), "MBB": ("bond", 3.0), "SHV": ("bond", 1.0)})
FRED_REAL10 = "DFII10"                      # 10y TIPS yield, used by the gold_real sleeve
COST_BPS["vol_etp"] = 10.0                  # one-way, ETP spread + commission
CBOE_URLS = {"VIX": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
             "VIX3M": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX3M_History.csv"}
FRED_SPOT = {"EUR": ("DEXUSEU", False), "JPY": ("DEXJPUS", True), "GBP": ("DEXUSUK", False),
             "AUD": ("DEXUSAL", False), "CAD": ("DEXCAUS", True), "CHF": ("DEXSZUS", True)}  # (series, quoted FCU per USD)
