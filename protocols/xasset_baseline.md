# xasset_baseline: equal-weight trend + carry cross-sectional long-short  [RETROACTIVE]
Status: retroactive. Backtested in commit 9b707c7 / f25b66a, before this gate. Results are kept as run.
Hypothesis: blending vol-normalised time-series momentum and carry across 43 ETFs earns a positive
net Sharpe. Literature: Moskowitz-Ooi-Pedersen 2012; Koijen-Moskowitz-Pedersen-Vrugt 2018; Jegadeesh-Titman 1993.
Spec: monthly, top/bottom tercile, inverse-vol legs, 10% vol target, as in the cross-asset backtest of rounds 1-3 (removed from the package; see git history) (unchanged).
Prior: low. The earlier run reported net Sharpe 0.15 on 2009-2026.
