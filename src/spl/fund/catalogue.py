"""Round-5 catalogue: family -> strategy -> variant. Variants are declared against one parent and are NOT counted as distinct ideas."""
from __future__ import annotations

from .book import BOOK, CARDS

# name -> (family, parent strategy or None, citation, rationale, universe/data, failure modes)
_NEW: dict[str, tuple] = {
 "tsmom_12m": ("trend", None, "Moskowitz-Ooi-Pedersen 2012", "Own-asset 12-month return sign predicts the next month.", "43 liquid ETFs (equity, bond, commodity, FX), equal risk per asset.", "Whipsaw at trend reversals."),
 "trend_equity": ("trend", "tsmom_12m", "Moskowitz-Ooi-Pedersen 2012", "Variant: the same rule on equities only.", "Equity ETFs.", "Equity-only trend misses diversification."),
 "trend_bonds": ("trend", "tsmom_12m", "Moskowitz-Ooi-Pedersen 2012", "Variant: bonds only.", "Bond ETFs.", "Rate-regime flips (2022)."),
 "trend_commodity": ("trend", "tsmom_12m", "Moskowitz-Ooi-Pedersen 2012", "Variant: commodities only.", "Commodity ETFs.", "Sharp reversals."),
 "trend_fx": ("trend", "tsmom_12m", "Moskowitz-Ooi-Pedersen 2012", "Variant: currencies only.", "Currency ETFs.", "Range-bound FX."),
 "donchian_breakout": ("trend", None, "Donchian 1960s; Faith 2007 (Turtle rules)", "A break of the 100-day channel marks a persistent move.", "43 ETFs.", "False breakouts."),
 "ma_crossover": ("trend", None, "Brock-Lakonishok-LeBaron 1992", "SMA(50) over SMA(200) identifies the medium-term trend.", "43 ETFs.", "Slow exits."),
 "macd_trend": ("trend", None, "Baz et al. 2015 (Man AHL)", "Average sign of three EMA-difference pairs spreads horizon risk.", "43 ETFs.", "Correlated with the other trend rules."),
 "country_mom": ("xs_momentum", None, "Asness-Moskowitz-Pedersen 2013; Rouwenhorst 1998", "Winning countries keep winning (slow capital flows).", "22 country ETFs (no backfill).", "Momentum crashes."),
 "asset_class_mom": ("xs_momentum", None, "Asness-Moskowitz-Pedersen 2013", "Momentum ranks within each asset class, then equal-risk across classes.", "43 ETFs.", "Crashes at rebounds."),
 "factor_mom": ("xs_momentum", None, "Ehsani-Linnainmaa 2022; Arnott et al. 2023", "Factors that did well keep doing well.", "12 style ETFs.", "Short history of several ETFs."),
 "residual_mom": ("xs_momentum", None, "Blitz-Huij-Martens 2011", "Momentum in market-beta-adjusted returns is steadier.", "SPDR sectors.", "Beta estimation noise."),
 "bond_mom": ("xs_momentum", None, "Asness-Moskowitz-Pedersen 2013", "Momentum across government and credit bond ETFs.", "11 bond ETFs.", "Duration regime shifts."),
 "fx_mom": ("xs_momentum", None, "Menkhoff-Sarno-Schmeling-Schrimpf 2012", "Currency momentum earns a premium.", "6 currency ETFs.", "Currency crashes."),
 "country_value": ("value", None, "De Bondt-Thaler 1985; Asness-Moskowitz-Pedersen 2013 (5y reversal proxy)", "Long-run losers mean-revert; 5y reversal is a price-only value proxy (no CAPE data).", "22 country ETFs.", "Proxy is not true valuation."),
 "fx_value": ("value", None, "Asness-Moskowitz-Pedersen 2013", "Currencies far from their 5y level revert (PPP proxy).", "6 currency ETFs.", "Short history."),
 "cmdty_value": ("value", None, "Asness-Moskowitz-Pedersen 2013", "5y reversal as commodity value proxy.", "8 commodity ETFs.", "Short history."),
 "sector_value": ("value", None, "De Bondt-Thaler 1985", "Sector 5y reversal.", "SPDR sectors.", "Structural decline sectors."),
 "min_variance": ("defensive", None, "Clarke-de Silva-Thorley 2006", "Long-only minimum variance with 20% diagonal shrinkage.", "10 broad ETFs.", "Concentrates in bonds; rate risk."),
 "bab_country": ("defensive", None, "Frazzini-Pedersen 2014", "Betting against beta across countries, beta-neutral.", "22 country ETFs.", "Long-rate sensitivity."),
 "low_vol_sector": ("defensive", None, "Ang-Hodrick-Xing-Zhang 2006; Baker-Bradley-Wurgler 2011", "Low-volatility sectors earn more per unit of risk.", "SPDR sectors.", "Crowded defensive sectors."),
 "vol_managed_spy": ("volatility", None, "Moreira-Muir 2017", "Scale equity by inverse trailing variance; volatility is more predictable than returns.", "SPY.", "Fast vol spikes."),
 "vrp_term_structure": ("volatility", None, "Carr-Wu 2009; Simon-Campasano 2014", "VIX in contango signals a positive variance risk premium.", "SPY, CBOE VIX and VIX3M.", "Late in sudden spikes."),
 "halloween": ("seasonality", None, "Bouman-Jacobsen 2002", "Equity returns concentrate between November and April.", "SPY.", "Anomaly decay."),
 "pre_holiday": ("seasonality", None, "Ariel 1990; Lakonishok-Smidt 1988", "Equities rise the day before holidays.", "SPY, rule-based NYSE calendar.", "Tiny edge versus costs."),
 "january_size": ("seasonality", None, "Keim 1983", "Small caps outperform in January.", "IWM minus SPY.", "Weak since the 1980s."),
 "sell_in_may_sectors": ("seasonality", None, "Jacobsen-Visaltanachoti 2009", "Cyclical-minus-defensive sector spread in winter months.", "SPDR sectors.", "Anomaly decay."),
 "santa_claus": ("seasonality", None, "Hirsch (Stock Trader's Almanac); Ariel 1987", "Year-end rally over 7 trading days.", "SPY.", "Few observations per year."),
 "paa": ("tactical", None, "Keller-Keuning 2016", "Protective asset allocation moves to bonds as breadth deteriorates.", "12 ETFs.", "Whipsaw."),
 "daa": ("tactical", None, "Keller-Keuning 2018", "Canary assets signal when to defend.", "15 ETFs.", "Canary false alarms."),
 "vaa": ("tactical", None, "Keller-Keuning 2017", "Vigilant allocation: any weak offensive asset triggers defence.", "7 ETFs.", "Concentration in one asset."),
 "permanent_portfolio": ("tactical", None, "Browne 1981", "Four equal assets cover four macro regimes.", "SPY, TLT, GLD, SHY.", "Cash drag."),
 "all_weather": ("tactical", None, "Published retail all-seasons allocation (Dalio-style)", "Fixed 30/40/15/7.5/7.5 across growth, rates, inflation.", "SPY, TLT, IEF, GLD, DBC.", "Long-bond drawdowns (2022)."),
 "classic_6040": ("tactical", None, "Static benchmark", "60% equities and 40% bonds, monthly rebalanced.", "SPY, AGG.", "Positive stock-bond correlation."),
 "sector_pairs": ("relative_value", None, "Gatev-Goetzmann-Rouwenhorst 2006", "Five economically paired sector ETFs mean-revert in relative price.", "SPDR sectors.", "Structural breaks."),
 "yc_equity_timing": ("macro", None, "Estrella-Mishkin 1998", "An inverted 10y-3m curve precedes recessions.", "SPY, IEF, FRED Treasury curve.", "Few signals; long lead time."),
}
_OLD = {  # earlier-round strategies promoted into the catalogue (family, parent)
 "dual_mom": ("tactical", None), "em_dm_mom": ("xs_momentum", None), "quality_spread": ("defensive", None), "gold_real": ("macro", None),
 "curve_slope": ("carry", None), "credit_trend": ("macro", None), "crypto_xs": ("crypto", None), "st_reversal": ("relative_value", None),
 "xasset_baseline": ("trend", None),
}
_OLD_FAMILY = {"ts_trend_v2": "trend", "sector_mom": "xs_momentum", "fx_carry_value": "carry", "bond_carry": "carry", "cmdty_mom": "xs_momentum",
               "low_beta": "defensive", "value_trend": "value", "size_trend": "value", "vix_carry": "volatility", "tail_hedge": "volatility",
               "risk_parity": "defensive", "faber_gtaa": "tactical", "tom_seasonality": "seasonality", "crypto_trend": "crypto", "pairs_rev": "relative_value"}

CATALOGUE: list[str] = list(BOOK) + [n for n in _OLD if n not in BOOK] + list(_NEW)
FAMILY: dict[str, str] = {**_OLD_FAMILY, **{k: v[0] for k, v in _OLD.items()}, **{k: v[0] for k, v in _NEW.items()}}
PARENT: dict[str, str | None] = {**{n: None for n in CATALOGUE}, **{k: v[1] for k, v in _NEW.items() if v[1]}}
DISTINCT: list[str] = [n for n in CATALOGUE if PARENT[n] is None]


def card(name: str) -> dict:
    """Auto-generated card from the registry metadata and the strategy class label."""
    from . import sleeves as S
    sl = S.by_name(name)
    if name in CARDS:
        t, ref, why, data, fail = CARDS[name]
    elif name in _NEW:
        _, _, ref, why, data, fail = _NEW[name]
        t = sl.label
    else:
        t, ref, why, data, fail = sl.label, "Round 1-3 research strategy (see docs/research-log.md)", sl.label, "ETF universe", "See research log."
    return {"name": name, "family": FAMILY[name], "variant_of": PARENT[name], "title": t, "citation": ref, "rationale": why, "data": data,
            "failure_modes": fail, "rule": sl.label}


def families() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for n in CATALOGUE:
        out.setdefault(FAMILY[n], []).append(n)
    return out
