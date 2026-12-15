# risk_parity: defensive risk parity across asset classes
Written and committed before the backtest was run.
Hypothesis: equal risk allocation across equities, nominal bonds and real assets, levered to a fixed vol,
earns a positive Sharpe because leverage-averse investors under-price low-vol assets.
Literature: Qian 2005; Asness-Frazzini-Pedersen 2012 "Leverage aversion and risk parity";
Maillard-Roncalli-Teiletche 2010 (equal risk contribution).
Spec (fixed): equity {SPY, EFA, EEM, VNQ}, nominal bonds {IEF, TLT, LQD}, real assets {TIP, GLD, DBC};
weight within class proportional to 1/vol (126d), equal risk budget across the 3 classes (class risk estimated
from within-class weighted vol), scaled to 8% vol (126d shrunk covariance), gross cap 2.5; long-only,
excess of cash. Monthly rebalance, execution next close. Expected failure mode: 2022 stock-bond correlation
shock; sensitivity to rates drift.
