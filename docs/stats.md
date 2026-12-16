# Statistics used in the leaderboard

Every statistic is computed from code with seed 42. Monthly net returns (excess of cash, after costs and borrow) are the unit of analysis.

## Risk matching

Strategies and combiners run through the same overlay, whose ex-ante target is 10% annual volatility. The target is capped by the scale limit
(`scale_max`), the gross limit (`gross_max`), net exposure, per-asset and class limits, so realised volatility differs by row. Sharpe does not depend on
leverage. Return, maximum drawdown, turnover and cost drag do, so every comparison of those columns is given at an equal ex-post volatility of 10%:
the whole net return stream (costs included) is multiplied by `risk_scale = 10% / realised annual volatility`. Columns marked "@10% vol" use this.
Realised volatility is shown next to them. Leverage is not "free": scaling a stream does not change its Sharpe, and costs scale with it.

## Effective number of bets (ENB)

One definition everywhere. Take the shrunk, positive-semidefinite covariance of strategy returns from `allocators3.estimate_cov` (own volatilities,
pairwise correlations, PSD clip, 30% shrinkage). Rotate to its principal components, compute each component's share of portfolio variance
`p_k = w_k^2 lambda_k / sum(...)` for the weights `w`, and report `ENB = exp(-sum p_k ln p_k)` (Meucci 2009, entropy of principal-component risk shares).
For a portfolio of one asset ENB is 1; for K uncorrelated equal-risk assets it is K. The catalogue ENB is the same function at equal weights over the 59 strategies.

## Deflated Sharpe ratio (DSR)

Bailey and Lopez de Prado (2014). The benchmark `SR0` is the expected maximum Sharpe of N independent trials,
`SR0 = sqrt(V) ((1 - g) Phi^-1(1 - 1/N) + g Phi^-1(1 - 1/(N e)))`, with `g` Euler's constant, and the DSR is the probability that the true Sharpe exceeds `SR0`
given skewness and kurtosis of the evaluated return stream.

* One DSR per selection family, never mixing families. The **combiner family** is the Sharpe ratio of every combiner evaluated in rounds 1-4 plus this
  round's 16. The **strategy family** is the Sharpe ratio of every strategy evaluated in rounds 1-4 plus the 59. Each evaluation of the same method on a
  different window counts as a separate trial.
* `V` is the sample variance of the Sharpe ratios in that family's array, and `N` is that array's length. Nothing else enters `V`.
* The DSR of the 16 combiners against only this round's 16 trials is also stored (`dsr_round_only`).
* N is an honest lower bound on the real search: ideas that were tried and not recorded are not counted.

## Model Confidence Set (MCS)

Hansen, Lunde and Nason (2011): range statistic T_R, stationary bootstrap (Politis-Romano; mean block 6 months, 5000 draws, seed 42), alpha 0.10,
elimination of the model with the worst relative loss until the null of equal predictive ability is not rejected. P-values are the running maximum of the
bootstrap p-values along the elimination order; the last survivor has p = 1.

* **Loss.** `-(r x risk_scale)`, the vol-matched return. On raw returns the loss ranks leverage: the set keeps the high-volatility combiners. The raw
  version is stored as a diagnostic (`mcs_raw_returns`).
* **Size.** The test is mildly liberal in samples of this length. Measured by simulation with five exchangeable models, the share of runs that eliminate at least one
  model is about 12-19% for T = 240 months and 13% for T = 1000, at a nominal 10%; with two models it is 8%. Read an exclusion as weak evidence, not proof.
* The MCS says which models the data cannot tell apart. A model inside the set is not "best".

## Paired Sharpe difference

Stationary-bootstrap difference of Sharpe ratios between two combiners on the same months (mean block 4, 5000 draws, seed 42). The p-value is two-sided, from the centred bootstrap distribution. Confidence intervals of the Sharpe ratio use the same bootstrap.

## Costs and drift

Weights drift with prices between rebalances. The engine simulates the drifting weights and, on a rebalance day, charges one-way bps on the trade back to the
new target, plus 50 bps/yr borrow on shorts. The cost drag in the tables is the annualised sum of those charges. Rebalances happen at the day after the
decision (decision at close d, fill at close d + 1).
