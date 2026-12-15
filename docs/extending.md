# Extending benchFolio

Anything you register flows through `Backtest`, `Leaderboard` and `Tracker` exactly like the built-ins: same overlay
(volatility target, caps, costs), same walk-forward discipline, same live ledgers.

## Add a strategy (about 20 lines)

A strategy returns target weights per decision date. Row `d` may use only data dated `<= d`; the engine fills at the next close.

```python
# my_strategies.py
import pandas as pd
from benchfolio import Strategy, register_strategy


@register_strategy
class SpyTrend200(Strategy):
    name = "spy_trend_200"
    label = "Long SPY when above its 200-day average (Faber 2007)"
    reference = "Faber (2007), A Quantitative Approach to Tactical Asset Allocation"

    def targets(self, mkt) -> pd.DataFrame:
        px = mkt.adj["SPY"].dropna()
        on = (px > px.rolling(200).mean()).astype(float)
        fridays = on.index[on.index.day_of_week == 4]      # decide weekly, calendar rule
        return pd.DataFrame({"SPY": on.loc[fridays]})
```

Use it:

```python
import my_strategies
from benchfolio import Backtest
res = Backtest().run(strategies=["spy_trend_200"], combiners=[])
print(res.strategies())
```

Or from the CLI, listing the module in `benchfolio.toml` (`[universe] modules = ["my_strategies"]`) and running
`benchfolio backtest --strategies spy_trend_200 --combiners EW`. To put it into the combiners' book and the live
ledgers pass it in `book=[...]` (Backtest) or `strategies=[...]` (Tracker).

Test for look-ahead: truncate the market at date `d`, recompute `targets`, and check the row for `d` is unchanged.

## Add a combiner (about 10 lines)

A combiner sees the monthly net returns of the strategies up to the decision date (columns = strategies with at least 36
months of history) and returns non-negative weights. The engine normalises them and applies the cap `max(15%, 1/n)`.

```python
# my_combiners.py
import numpy as np
from benchfolio import register_combiner


@register_combiner
def sharpe_tilt(R):
    """Weights proportional to the positive part of each strategy's trailing 36-month Sharpe, floored at a small constant."""
    r = R.tail(36)
    sr = (r.mean() / r.std(ddof=1)).clip(lower=0).fillna(0).to_numpy()
    return np.maximum(sr, 0.05)
```

`@register_combiner` on a plain function uses the function name. For a class, subclass `Combiner`, set `name`, implement
`weights(R)`. Then:

```python
import my_combiners
from benchfolio import Backtest, Leaderboard
res = Backtest().run(strategies=[], combiners=["EW", "ERC", "sharpe_tilt"])
print(Leaderboard.from_result(res).to_markdown())
```

Rules the engine enforces for you: past data only (a test in `tests/test_round4.py` shows the shock check you can copy),
weights sum to 1, cap respected. Every new combiner you try is one more trial: count it when you read a Deflated Sharpe.
