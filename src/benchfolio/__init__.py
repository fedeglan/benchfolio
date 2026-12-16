"""benchFolio (Benchmark Portfolio): classic systematic strategies on a paper tracker, and many ways to combine them.

Proof of concept. Paper trading only, no capital, not investment advice.
"""
from .backtest import Backtest, BacktestResult
from .config import Config
from .leaderboard import Leaderboard
from .registry import Combiner, Strategy, list_combiners, list_strategies, register_combiner, register_strategy, strategy_card
from .tracker import Tracker

__version__ = "0.1.0"
__all__ = ["Backtest", "BacktestResult", "Combiner", "Config", "Leaderboard", "Strategy", "Tracker", "list_combiners",
           "list_strategies", "register_combiner", "register_strategy", "strategy_card", "__version__"]
