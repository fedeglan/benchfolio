# Pre-registration: portfolio constructor and allocator selection rule

Written before any allocator was evaluated.

Candidates (five, all long-only across sleeves, weights sum to 1, max 50% per sleeve): equal weight (EW),
inverse volatility (IV), risk parity / equal risk contribution (RP), hierarchical risk parity (HRP, Lopez de Prado 2016),
shrunk mean-variance (MV: Ledoit-Wolf covariance, mean returns shrunk 75% toward their cross-sectional mean).

Walk-forward: allocation weights are re-estimated at each month-end from the trailing 36 months of sleeve
net returns (minimum 24; equal weight before that), using only data <= that date, and apply from the next
trading day. The evaluation window starts when all passing sleeves have 24 months of history.

Fund overlay (identical for all allocators): sleeve target weights are multiplied by allocator weights and
summed; overlapping positions are netted before trading and costs are charged on netted trades. Then:
fund vol target 10% (scale = 10% / trailing 63-day realised vol of the pre-limit fund return, scale in [0.25, 2.0]);
gross <= 3.0; net in [-0.5, 1.5]; |w| per asset <= 0.5; |net| per asset class <= 1.0 (volatility ETPs <= 0.25).
Limits only scale positions down, so realised vol can be below target.

Selection rule (fixed in advance): the default allocator is IV. Another allocator replaces it only if its
walk-forward net Sharpe exceeds IV's by at least 0.10 AND the paired stationary bootstrap p-value for the
Sharpe difference vs IV is below 0.10. If several qualify, take the highest net Sharpe. With fewer than
3 passing sleeves the default is kept. Trials at fund level: 5 allocators.
