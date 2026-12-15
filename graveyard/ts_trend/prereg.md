# ts_trend: multi-horizon, vol-scaled time-series trend
Written and committed before the backtest was run.
Hypothesis: each asset's own past return sign over 1, 3, 6 and 12 months predicts its next-week return;
a diversified, risk-scaled book earns a positive net Sharpe. Literature: Moskowitz-Ooi-Pedersen 2012,
"Time series momentum"; Hurst-Ooi-Pedersen 2017, "A century of evidence on trend-following"; Baltas-Kosowski 2013.
Spec (fixed, no tuning): universe = all 43 ETFs once eligible (252 days history). Signal s_i = mean over
h in {21, 63, 126, 252} days of sign(P_t / P_{t-h} - 1), in [-1, 1]. Raw weight = s_i * (10% / sigma_i) / N_eligible,
sigma_i = 63-day realised vol (floor 4%). Whole book scaled to 10% annual vol using a shrunk (20% to diagonal)
126-day covariance, gross cap 3. Rebalance weekly (last trading day of week), execution next close.
Costs: COST_BPS by bucket + 50 bps/yr on short notional. Expected failure mode: 2009-2020 trend drought
and ETF-level cost drag; carries equity beta (long bias).
