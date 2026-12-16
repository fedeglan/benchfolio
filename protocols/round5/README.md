# Round 5 frozen protocol

Frozen protocol, committed before the run it governs. The timestamps are local git commits, not externally verified (no third-party registry or signed timestamp).

## Evaluation design
- One walk-forward over the full available history. No train/test split. Strategies have no fitted parameters; every learning combiner
  (EG, ONS, GBM, E2E, HMM, BL, NCO, shrinkage, DRO) estimates only from data available at each rebalance (expanding window, GBM/E2E refit every 12
  months; the first-pass text said "2-month purge", which was not implemented: training labels end strictly before the decision month, see AMENDMENT.md).
- Window start: the first month-end at which at least 20 catalogue strategies have 36 months of history. End: last available bar.
- Costs, overlay and limits: unchanged from round 4 (`benchfolio.toml`). Seed 42.

## Catalogue (frozen)
`src/benchfolio/_engine/fund/catalogue.py` lists the strategies, family, and variant parent. Parameters are the literature defaults written in `sleeves5.py`.
No parameter is tuned after seeing any result. A strategy is not removed or changed after the backtest; failures are reported.
Not built, and disclosed: overnight drift and FOMC drift (need open prices / a verified FOMC calendar), country CAPE and PPP (no free point-in-time
data), equity dividend-yield carry (no point-in-time yields), FX forward carry from futures.

## Combiners
The same 16 as round 4, run at the catalogue size. Eligibility 36 months; cap max(15%, 1/n_eligible).

## Flagship rule (unchanged, applied to the full window)
Default ERC. Switch to the highest-score combiner only if score >= ERC score + 0.10 and the paired-bootstrap p-value versus ERC is < 0.10 (as amended after the second-audit run, the Sharpe difference versus ERC must also be positive; see AMENDMENT item 14).
Score = net Sharpe - 0.02 x annual turnover.

## Statistics
Sharpe with bootstrap CI, paired bootstrap p-value versus 1/N, MCS (HLN, stationary bootstrap, mean block 6, 5000 draws, alpha 0.10, seed 42),
deflated Sharpe with N = 43 (rounds 1-4) + 36 new strategies + 16 combiners re-run at the catalogue size = 95 trials (conservative; 79 also reported).
Robustness view: 5-year blocks and 2023+ as a recent-period block; descriptive only.
