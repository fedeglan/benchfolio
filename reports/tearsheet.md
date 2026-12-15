# Systematic Paper Lab: fund tearsheet

**Proof of concept: paper trading, no capital, not investment advice.**

Sleeves in the fund: vix_carry, risk_parity (tier: provisional, see README). Allocator: IV.
Backtest and live results are shown in separate sections and must not be added together.

## 1. Live paper record

The live record starts at the first daily run. No live returns yet.

## 2. Backtest (simulated history, in-sample for the gate)

Window 2013-12-20 to 2026-12-15; fills at next close; costs 2 to 10 bps per side by asset bucket plus 50 bps/yr on shorts, charged on netted trades. Returns are in excess of cash.

| | Fund | 60/40 (SPY/AGG) |
|---|---|---|
| Net Sharpe | 0.33 (95% CI -0.17 to 0.82) | 0.74 |
| Ann. excess return | 2.70% | 6.75% |
| Ann. volatility | 9.51% | 9.41% |
| Max drawdown | -18.9% | -20.7% |

Annual turnover 4.9x NAV; cost + borrow drag 0.35% per year; average gross 1.29, net 1.29.

![backtest nav](figures/backtest_nav.png)

### Monthly returns (fund, net of costs)

| Year | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec | Year |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2014 | -1.3% | 2.8% | -1.7% | 1.4% | 3.3% | 3.9% | -1.9% | 2.5% | -5.4% | 2.0% | 0.3% | -4.9% | 0.4% |
| 2015 | 3.8% | 0.3% | -0.0% | 2.3% | 0.7% | -3.6% | -0.8% | -3.3% | -0.5% | 4.9% | -4.7% | -4.2% | -5.4% |
| 2016 | 0.3% | 0.7% | 6.4% | 2.1% | 2.3% | 1.3% | 5.2% | 0.7% | 0.1% | -2.6% | -2.3% | 1.5% | 16.6% |
| 2017 | 5.8% | 2.4% | 2.2% | -1.0% | 0.0% | 0.2% | 3.6% | -1.0% | 1.4% | 2.6% | 1.3% | 3.4% | 23.1% |
| 2018 | -0.3% | -4.1% | 0.1% | -0.9% | 1.6% | -1.0% | -0.4% | 0.5% | -0.2% | -4.7% | -0.1% | -0.2% | -9.5% |
| 2019 | 5.0% | -0.2% | 1.9% | 1.0% | -1.8% | 4.6% | -0.4% | 3.5% | -0.7% | 0.8% | 1.1% | 2.3% | 18.0% |
| 2020 | 1.1% | -2.1% | -7.7% | -1.0% | 0.4% | 0.2% | 2.5% | -0.3% | -1.0% | -2.1% | 4.5% | 2.0% | -3.8% |
| 2021 | -2.9% | -1.3% | 0.0% | 3.5% | 0.8% | 1.9% | 1.8% | 1.5% | -3.8% | 4.0% | -1.6% | 3.7% | 7.4% |
| 2022 | -4.2% | -0.9% | -0.2% | -4.6% | -0.3% | -2.5% | 1.9% | -3.4% | -6.3% | 0.2% | 3.9% | -1.2% | -16.6% |
| 2023 | 4.4% | -3.6% | 2.4% | 1.1% | -1.6% | 3.9% | 2.4% | -2.4% | -4.5% | -2.5% | 7.3% | 4.0% | 10.7% |
| 2024 | -0.8% | -0.2% | 2.2% | -3.6% | 1.7% | 0.8% | 1.7% | 1.6% | -0.5% | -3.4% | 0.0% | -6.7% | -7.3% |
| 2025 | 2.2% | 1.8% | -0.1% | -0.7% | -0.9% | 1.2% | 0.5% | 2.2% | 3.3% | -0.1% | -0.1% | 0.4% | 10.0% |
| 2026 | 3.3% | 3.3% | -3.9% | 3.0% | 1.2% | -1.9% | -1.5% | 1.8% | -4.1% | 1.9% | -3.0% |  | -0.2% |


### Sleeve attribution (sum of daily P&L per year, net of allocated costs)

| Year | vix_carry | risk_parity | Fund |
|---|---|---|---|
| 2013 | 0.0% | 0.9% | 0.9% |
| 2014 | -2.2% | 2.9% | 0.7% |
| 2015 | -1.3% | -3.7% | -5.0% |
| 2016 | 7.6% | 8.3% | 15.9% |
| 2017 | 10.0% | 11.1% | 21.1% |
| 2018 | -1.3% | -8.4% | -9.7% |
| 2019 | -0.5% | 17.4% | 16.8% |
| 2020 | -1.3% | -1.4% | -2.8% |
| 2021 | 0.9% | 6.7% | 7.6% |
| 2022 | -3.5% | -14.2% | -17.7% |
| 2023 | 8.1% | 2.4% | 10.6% |
| 2024 | -8.3% | 1.1% | -7.2% |
| 2025 | 0.4% | 9.5% | 10.0% |
| 2026 | 0.7% | -2.6% | -1.9% |


### Correlations (daily)

|  | vix_carry | risk_parity | 60/40 |
|---|---|---|---|
| vix_carry | 1.00 | 0.18 | 0.32 |
| risk_parity | 0.18 | 1.00 | 0.65 |
| 60/40 | 0.32 | 0.65 | 1.00 |


### Average exposure by asset class (share of NAV)

|  | net_bond | net_commodity | net_equity | net_vol | gross_bond | gross_commodity | gross_equity | gross_vol |
|---|---|---|---|---|---|---|---|---|
| avg | 0.74 | 0.21 | 0.25 | 0.08 | 0.74 | 0.21 | 0.25 | 0.08 |


Netting: standalone sleeve cost vs fund cost after netting differ by 0.0000% per year (the sleeves trade different assets, so little overlaps).

## 3. Allocator comparison (walk-forward, same window)

| Allocator | Net Sharpe | Ann. vol | Max DD | Turnover |
|---|---|---|---|---|
| EW | 0.33 | 9.5% | -18.9% | 4.9 |
| IV | 0.33 | 9.5% | -18.9% | 4.9 |
| RP | 0.33 | 9.5% | -18.9% | 4.9 |
| HRP | 0.33 | 9.5% | -18.9% | 4.9 |
| MV | 0.33 | 9.5% | -18.9% | 4.9 |
| 60/40 | 0.74 | 9.4% | -20.7% | nan |

Chosen by the pre-registered rule: IV. With two sleeves capped at 50% each, all allocators reduce to 50/50, so the comparison is uninformative. See `reports/allocators_all_candidates.json` for the exploratory run on all seven candidates.

## 4. Gate summary

| Sleeve | Tier |
|---|---|
| xasset_baseline | fail |
| xasset_ml | fail |
| ts_trend | fail |
| vix_carry | provisional |
| st_reversal | fail |
| risk_parity | provisional |
| fx_carry_value | fail |
