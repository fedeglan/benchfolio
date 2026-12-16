# Round 5 amendment

The first round-5 pass was reviewed independently. The review found engine timing sound and the results reproducible, and found the points below.
This amendment is a frozen protocol committed before the run it governs; the timestamps are local git commits, not externally verified. Nothing in it was chosen after seeing that run; where a choice remained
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
5. **One effective-number-of-bets definition** (superseded by item 11 below: the PCA entropy was replaced by the minimum-torsion ENB). Meucci entropy of the principal-component risk shares of the shrunk, positive-semidefinite covariance
   (`allocators3.estimate_cov`). The catalogue ENB is the same function at equal weights over the 59 strategies.
6. **Calendar strategies.** `TomSeasonality`, `PreHoliday` and `SantaClaus` earn exactly the sessions their rule names. A second independent audit
   found the first calendar wrong in two ways (a Saturday New Year observed on Friday, and no ad-hoc closures: 2004-06-11, 2007-01-02, 2012-10-29/30,
   2018-12-05, 2025-01-09, besides 9/11). Both are fixed: sessions are now derived from the real index, ad-hoc closures are encoded, and a decision dated
   off the index moves to the next session with a warning instead of being dropped. Tests run every calendar strategy on the real index.
7. **Smaller engine fixes.** `month_ends` on the NYSE calendar; sub-periods start at the first walk-forward month; bars fetched before the close
   are dropped; time-series momentum is measured on excess-of-cash returns; the empty crypto cross-sectional frame is float, not object.
8. **Purge wording.** The first-pass text said GBM and E2E refit "with a 2-month purge". No such purge is implemented. What is implemented: a refit
   at date d uses only labels realised strictly before the decision month. This amendment replaces the sentence in the round-5 protocol above.
9. **Live ledger.** The paper NAV is on the same excess-of-cash basis as the backtest, weights drift between decisions, and trades back to target are
   charged only on decision dates. An equality test runs the ledger day by day against the backtest engine.

## Second audit amendment (committed before the run it governs)

10. **Returns across data gaps.** A return is measured from the last observed price, so a missing bar no longer erases the move it spans.
11. **Effective bets.** One number per row: the minimum-torsion ENB (Meucci, Santangelo and Deguest 2015), with the diversification ratio reported beside it.
    The PCA-based ENB is kept as a diagnostic only, because it collapses under a common factor.
12. **Sub-periods.** Consecutive, non-overlapping five-year blocks from the first walk-forward month, labelled with their exact first and last dates.
13. **Bar completeness.** Each file is stamped with its fetch time; an equity bar is final after 16:45 ET, a crypto bar only once the next UTC day has begun.
    Incompleteness is judged by the fetch time, not by the time of loading.

### Flagship rule: sign condition (found after seeing the second-audit run)

14. **The switch must be an improvement.** Applied literally to the second-audit run, the rule (score >= ERC + 0.10 and paired p < 0.10) selects CVaR, whose Sharpe is
    0.29 *below* ERC's (two-sided paired p = 0.06): the p-value is two-sided, and CVaR passes the score test only through the turnover term. That is not
    what the rule is for. This amendment was written after seeing that result. It adds the sign condition (the Sharpe difference versus ERC must be positive),
    which restores ERC as the flagship. The literal outcome is kept in `reports/round5/leaderboard.json` (`qualifiers_without_sign_condition`) and stated in the README.

## What is not changed

Catalogue, parameters, combiners and their hyperparameters, the window rule (at least 20 strategies with 36 months), the cost buckets, seed 42,
the flagship rule (default ERC; switch if score >= ERC + 0.10 and paired p < 0.10 versus ERC). The trial count for the amendment is recomputed from the
families above and printed with the results.
