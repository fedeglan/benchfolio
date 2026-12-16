# xasset_ml: LightGBM layer on the same features  [RETROACTIVE]
Status: retroactive; same run as xasset_baseline. Hypothesis: non-linear interactions add Sharpe.
Literature: Gu-Kelly-Xiu 2020 (ML in asset pricing, equity); Lopez de Prado 2018 (purged CV).
Spec: unchanged walk-forward with purging and embargo in the cross-asset pipeline of rounds 1-3 (removed from the package; see git history). Prior: very low
(paired bootstrap earlier gave p=0.87 versus baseline; turnover doubles).
