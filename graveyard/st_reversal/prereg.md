# st_reversal: short-term cross-asset reversal
Written and committed before the backtest was run.
Hypothesis: within each asset class, last week's relative losers outperform last week's winners next week
(liquidity provision premium). Literature: Jegadeesh 1990; Lehmann 1990; Lo-MacKinlay 1990; Nagel 2012
(reversal as compensation for liquidity provision).
Spec (fixed): classes = equity, bond, commodity, fx; signal = -(5-day return)/(63-day vol), demeaned within
class, require >= 4 eligible assets per class; weights proportional to signal / vol, dollar-neutral per class,
equal risk across classes, scaled to 10% vol, gross cap 3. Rebalance weekly, execute next close.
Costs as for all sleeves. Expected failure mode: turnover (whole book weekly) eats the premium at ETF spreads.
