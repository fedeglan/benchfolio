# Combiner cards (16)

All combiners are walk-forward (past data only), share the same caps (max(15%, 1/n)), volatility target and cost model, and are frozen in advance in `protocols/round4/combiners.json` (unchanged in round 5). Every combiner counts as a trial in the Deflated Sharpe (N=95 with the catalogue).

| Name | Method | Reference |
|---|---|---|
| EW | 1/N equal weight | DeMiguel-Garlappi-Uppal 2009 |
| IV | Inverse volatility | Standard risk-based baseline |
| ERC | Equal risk contribution | Maillard-Roncalli-Teiletche 2010 |
| HRP | Hierarchical risk parity | Lopez de Prado 2016 |
| NCO | Nested clustered optimisation, Marchenko-Pastur denoising | Lopez de Prado 2019; Marchenko-Pastur 1967 |
| LW_MV | Mean-variance with Ledoit-Wolf shrinkage | Ledoit-Wolf 2004 |
| MV | Round-3 shrunk mean-variance | Markowitz 1952, shrinkage as in LW_MV |
| BL | Black-Litterman with trailing-12m momentum views | Black-Litterman 1992 |
| CVAR | CVaR(95%) minimisation, LP over 120 monthly scenarios | Rockafellar-Uryasev 2000 |
| MDP | Maximum diversification | Choueifaty-Coignard 2008 |
| DRO | Wasserstein-robust expected-loss form (not full DRO-CVaR) | Mohajerin Esfahani-Kuhn 2018 |
| EG | Exponentiated gradient (online learning) | Helmbold-Schapire-Singer-Warmuth 1998 |
| ONS | Online Newton step | Agarwal-Hazan-Kale-Schapire 2006 |
| GBM | Gradient-boosting meta-allocator, annual refit with a one-month label gap, tilts ERC | Lopez de Prado 2018 (purged CV); Friedman 2001 |
| E2E | End-to-end Sharpe-trained linear softmax policy (numpy Adam) | Zhang-Zohren-Roberts 2020 |
| HMM | Two-component Gaussian-mixture regime allocator | Hamilton 1989; Ang-Bekaert 2002 |
