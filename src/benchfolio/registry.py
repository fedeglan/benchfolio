"""Strategy and Combiner base classes and registries.

A Strategy turns market data into target weights (one row per decision date, computed only from data up to that date).
A Combiner turns the history of strategy returns into portfolio weights across strategies (past data only).
Both are registered by name and then flow through Backtest, Leaderboard and Tracker like the built-in ones.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import cast

import numpy as np
import pandas as pd

from benchfolio._engine.fund import combiners as _cb
from benchfolio._engine.fund import sleeves as _sl
from benchfolio._engine.fund.catalogue import CATALOGUE
from benchfolio._engine.fund.catalogue import card as _card
from benchfolio._engine.fund.market import Market

BUILTIN_STRATEGIES: list[str] = list(CATALOGUE)
BUILTIN_COMBINERS: list[str] = list(_cb.ALL_COMBINERS)


class Strategy(_sl.Sleeve):
    """Subclass, set ``name`` (and optionally ``label``/``reference``), implement ``targets``.

    ``targets(mkt)`` returns a DataFrame: index = decision dates, columns = tickers, values = target weights
    as a fraction of the strategy's own risk budget. Row d may use only data dated <= d (tests check this by truncation).
    """

    reference: str = ""

    def targets(self, mkt: Market) -> pd.DataFrame:  # pragma: no cover - interface
        """Return the target-weight frame (dates x assets) using data up to each date only."""
        raise NotImplementedError


class Combiner:
    """Subclass, set ``name``, implement ``weights``. Stateless: it sees the full history every call.

    ``weights(R)``: R = DataFrame of monthly net strategy returns (rows <= decision date, columns = eligible strategies).
    Return non-negative weights, one per column; they are normalised and capped by the engine.
    """

    name: str = ""
    reference: str = ""

    def weights(self, R: pd.DataFrame) -> np.ndarray:  # pragma: no cover - interface
        """Return non-negative weights over the columns of ``R`` (monthly strategy returns up to the allocation date)."""
        raise NotImplementedError


def register_strategy(obj: type[Strategy] | Strategy) -> type[Strategy] | Strategy:
    """Register a Strategy class or instance. Usable as a decorator."""
    inst = obj() if isinstance(obj, type) else obj
    if not inst.name:
        raise ValueError("a strategy needs a non-empty name")
    if inst.name in BUILTIN_STRATEGIES:
        raise ValueError(f"{inst.name!r} is a built-in strategy")
    _sl.EXTRA[inst.name] = inst
    return obj


def register_combiner(obj: type[Combiner] | Combiner | Callable[[pd.DataFrame], np.ndarray], name: str | None = None):
    """Register a Combiner class/instance, or a plain function ``f(R) -> weights`` (give ``name``). Usable as a decorator."""
    inst = obj() if isinstance(obj, type) else obj
    nm: str
    fn: Callable[[pd.DataFrame], np.ndarray]
    if isinstance(inst, Combiner):
        nm, fn = inst.name, inst.weights
    else:
        nm, fn = name or str(getattr(inst, "__name__", "")), cast("Callable[[pd.DataFrame], np.ndarray]", inst)
    if not nm:
        raise ValueError("a combiner needs a non-empty name")
    if nm in BUILTIN_COMBINERS:
        raise ValueError(f"{nm!r} is a built-in combiner")
    _cb.STATIC[nm] = lambda R, _fn=fn: np.asarray(_fn(R), float)  # type: ignore[assignment,misc]  # STATIC value type is inferred from its first def; lambda is not inferable
    return obj


def list_strategies() -> list[str]:
    """Names of all registered strategies (built-in catalogue first, then user-registered)."""
    return BUILTIN_STRATEGIES + sorted(_sl.EXTRA)


def list_combiners() -> list[str]:
    """Names of all registered combiners (built-in first, then user-registered)."""
    return BUILTIN_COMBINERS + sorted(k for k in _cb.STATIC if k not in BUILTIN_COMBINERS)


def strategy_card(name: str) -> dict | None:
    """Card (family, citation, rationale, data, failure modes) of a catalogue strategy, or None for user strategies."""
    return _card(name) if name in CATALOGUE else None
