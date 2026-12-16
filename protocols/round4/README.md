# Round 4 frozen protocol: strategies observatory

Committed before any round-4 backtest. The repo is reframed as an observatory: 15 classic systematic strategies tracked separately,
plus a leaderboard of 16 portfolio-construction methods ("combiners") benchmarked against 1/N (DeMiguel, Garlappi, Uppal 2009).
All hyperparameters are in `combiners.json` and are not tuned. Every combiner is a trial. A negative result (1/N or ERC not beaten) is reported as is.
The 2023+ window is a final window already examined in earlier rounds. The real out-of-sample is the live paper record. Nothing is pushed.
Not built, by prior: a full distributionally-robust CVaR (the DRO combiner is the Wasserstein expected-loss form), drawdown-constrained optimisation, nonlinear shrinkage.
