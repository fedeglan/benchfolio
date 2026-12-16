# Round 5 amendment (written before the re-run)

The first round-5 pass was reviewed independently. The review found engine timing sound and the results reproducible, and found the points below.
This amendment is committed before the full-history walk-forward is re-run. Nothing in it was chosen after seeing the re-run; where a choice remained
open (the leverage caps), the value was fixed by a vol-target experiment on the equal-weight fund and three single strategies, listed here.
The catalogue (59 strategies), the 16 combiners, the window rule, the costs and the flagship rule are unchanged.

## What changes

1. **Model Confidence Set on volatility-matched returns.** The first pass ran the MCS on raw returns. Because the strategies and combiners run at
   different realised volatility, the set mostly ranked leverage. The MCS now uses the loss `-(r x risk_scale)`, where `risk_scale = 10% / realised
   annual volatility`. The raw-return MCS is still reported, as a diagnostic (`mcs_raw_returns`).
   Specification otherwise unchanged: Hansen-Lunde-Nason T_R, stationary bootstrap, mean block 6, 5000 draws, alpha 0.10, seed 42.
   Finite-sample size is measured and disclosed in `docs/stats.md`: with five exchangeable models the false-rejection rate is above the nominal 10%.
2. **Deflated Sharpe, one family at a time.** Strategies and combiners are never mixed. For a family the benchmark `SR0` is the expected maximum
   Sharpe of N trials with the cross-trial variance of that same array, N = array length. The combiner family is the Sharpe ratios of all combiners
   in rounds 1-4 plus this round's 16; the strategy family is those of every strategy evaluated in rounds 1-4 plus the 59. The DSR of the 16 combiners alone
   is reported as `dsr_round_only`.
3. **Leverage caps.** The ex-ante 10% volatility target was not reached because the scale cap (2.0) and gross cap (3.0) bound. They are now 6.0 and 5.0.
   The net, per-asset and class limits still bind for some books, so realised volatility is also below 10% for those. Every comparison of return,
   drawdown, turnover and cost is therefore also reported at equal ex-post risk (the net return stream, costs included, scaled to 10% annual volatility).
   Sharpe is invariant to that scaling. The score used by the flagship rule is `Sharpe - 0.02 x turnover` with turnover taken at equal risk.
   Caps experiment (equal-weight fund over the 59, realised volatility): (2, 3) 5.9%, (6, 8) 8.9%, (10, 12) 9.0%. (6, 5) was chosen to stay conservative
   on gross exposure; the achieved volatility is reported per row.
4. **Costs with drift.** Positions drift with prices between rebalances. The engine now simulates the drifting weights and charges the trade back to
   the target on each rebalance day. The cost drag (annual, from costs and borrow) is reported per strategy and combiner.
5. **One effective-number-of-bets definition.** Meucci entropy of the principal-component risk shares of the shrunk, positive-semidefinite covariance
   (`allocators3.estimate_cov`). The catalogue ENB is the same function at equal weights over the 59 strategies.
6. **Calendar strategies.** `TomSeasonality`, `PreHoliday` and `SantaClaus` earn exactly the sessions their rule names, on the NYSE calendar
   (a unit test lists the earned days for each).
7. **Smaller engine fixes.** `month_ends` on the NYSE calendar; sub-periods start at the first walk-forward month; bars fetched before the close
   are dropped; time-series momentum is measured on excess-of-cash returns; the empty crypto cross-sectional frame is float, not object.
8. **Purge wording.** The first-pass text said GBM and E2E refit "with a 2-month purge". No such purge is implemented. What is implemented: a refit
   at date d uses only labels realised strictly before the decision month. This amendment replaces the sentence in the round-5 protocol above.
9. **Live ledger.** The paper NAV is on the same excess-of-cash basis as the backtest, weights drift between decisions, and trades back to target are
   charged only on decision dates. An equality test runs the ledger day by day against the backtest engine.

## What is not changed

Catalogue, parameters, combiners and their hyperparameters, the window rule (at least 20 strategies with 36 months), the cost buckets, seed 42,
the flagship rule (default ERC; switch if score >= ERC + 0.10 and paired p < 0.10 versus ERC). The trial count for the amendment is recomputed from the
families above and printed with the results.
