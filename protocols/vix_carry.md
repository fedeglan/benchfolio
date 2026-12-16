# vix_carry: VIX term-structure short-vol with tail protection
Written and committed before the backtest was run.
Hypothesis: when VIX is below VIX3M (contango, ratio < 0.92) the variance risk premium is harvestable by
holding the short-VIX ETP SVXY; stepping aside in backwardation and high-vol regimes keeps the left tail bounded.
Literature: Carr-Wu 2009 (variance risk premium); Simon-Campasano 2014 (VIX futures basis); Whaley 2013
(VIX ETP products); Alexander-Korovilas 2012 on ETP roll decay; Bollerslev-Tauchen-Zhou 2009.
Data: CBOE public VIX and VIX3M daily history; SVXY total return from yfinance (starts Oct 2011).
Spec (fixed): long SVXY at 20% of NAV when VIX/VIX3M < 0.92 AND VIX < 25 AND SVXY 5-day return > -10%;
otherwise flat; after any exit stay flat 10 trading days. Daily evaluation, execution next close, cost 10 bps
one-way (ETP spread), excess of cash.
Tail protection: hard size cap, regime exit filters and re-entry delay. No option hedge (no free option data).
Stated risks: ETP decay (negative roll yield and fees ~1%/yr are inside the ETP price); the product is
leveraged inverse (-1x until Feb 2018, -0.5x after the Feb 2018 collapse, which is in the sample); gap risk
(Feb 5 2018, Mar 2020) cannot be filtered with daily closes; history is only ~15 years, so tail events are
under-sampled and any Sharpe overstates safety.
