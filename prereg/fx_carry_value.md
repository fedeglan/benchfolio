# fx_carry_value: FX carry and value, long-short, six ETFs vs USD (typo fixed after commit 95b1c50, no other change)
Written and committed before the backtest was run.
Hypothesis: long currencies with high short rates and cheap valuation versus low-rate, expensive ones earns a
premium. Literature: Lustig-Roussanov-Verdelhan 2011; Menkhoff-Sarno-Schmeling-Schrimpf 2012; Asness-Moskowitz-Pedersen 2013
(value and momentum everywhere); Koijen et al. 2018.
Data: FRED OECD 3m interbank rates (in repo, 2-month publication lag), FRED daily spot USD crosses
(DEXUSEU, DEXJPUS, DEXUSUK, DEXUSAL, DEXCAUS, DEXSZUS) for value; ETFs FXE, FXY, FXB, FXA, FXC, FXF for trading.
PPP: a CPI-based PPP measure needs revised national CPI vintages that are not point-in-time on FRED, so it
is NOT used. Value proxy = minus the 5-year log change of the real-rate-free spot rate, the construction
used for FX value by Asness-Moskowitz-Pedersen 2013. This is a proxy, stated as such.
Spec (fixed): signal = 0.5 z(carry) + 0.5 z(value), z cross-sectional across the 6 currencies, weights
proportional to signal / vol, dollar-neutral, scaled to 8% vol, gross cap 2, monthly, execute next close.
Expected failure mode: 6 currencies only, carry crashes (2008, 2015), ETF costs.
