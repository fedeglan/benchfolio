"""Run configuration from a TOML file: costs, volatility target, caps, universe window."""
from __future__ import annotations

import importlib
import threading
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from benchfolio._engine import config as _c
from benchfolio._engine.fund import combiners as _cb
from benchfolio._engine.fund import portfolio as _pf

DEFAULT_TOML = """\
# benchFolio configuration. Every key is optional; these are the defaults used for the published results.
[run]
start = "2004-01-30"        # first month of the evaluation window
end = ""                    # empty = all available data
seed = 42

[risk]
vol_target = 0.10           # ex-ante annualised volatility target (trailing 63 days)
scale_max = 6.0             # leverage cap on the volatility scale
gross_max = 5.0
net_min = -0.5
net_max = 1.5
asset_max = 0.5

[costs]
borrow_bps_per_year = 50.0  # short financing
# one-way bps by bucket, e.g. eq_us = 2.0 (see src/benchfolio/_engine/config.py for the bucket names)

[universe]
# the ETF/FX/crypto universe is defined in src/benchfolio/_engine/config.py (UNIVERSE); data come from Yahoo Finance and FRED
modules = []                # python modules imported before running, to register strategies and combiners
"""


@dataclass
class Config:
    start: str = "2004-01-30"
    end: str = ""
    seed: int = 42
    risk: dict = field(default_factory=dict)
    costs: dict = field(default_factory=dict)
    modules: list = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path | None = None) -> Config:
        if path is None or not Path(path).exists():
            return cls()
        d = tomllib.loads(Path(path).read_text())
        run = d.get("run", {})
        return cls(start=run.get("start", "2004-01-30"), end=run.get("end", ""), seed=int(run.get("seed", 42)),
                   risk=d.get("risk", {}), costs=d.get("costs", {}), modules=d.get("universe", {}).get("modules", []))

    @contextmanager
    def using(self) -> Iterator[Config]:
        """Apply the settings to the engine for the duration of the block and restore the previous values on exit.

        The engine reads its limits, costs and seeds from module-level constants (``portfolio.LIMITS``,
        ``config.COST_BPS`` / ``BORROW_BPS_PER_YEAR`` / ``SEED`` and ``combiners.SEED``). This context manager is the
        only code that changes them and it always puts them back. It is **not thread-safe**: a second ``using()`` entered
        while one is active (another thread, or nested) raises ``RuntimeError`` instead of silently mixing settings.
        """
        if not _ACTIVE.acquire(blocking=False):
            raise RuntimeError("Config.using() is not re-entrant or thread-safe: another configuration is already applied")
        saved = (dict(_pf.LIMITS), _c.BORROW_BPS_PER_YEAR, dict(_c.COST_BPS), _c.SEED, _cb.SEED)
        try:
            r = self.risk
            for k in ("vol_target", "scale_max", "gross_max", "net_min", "net_max", "asset_max"):
                if k in r:
                    _pf.LIMITS[k] = float(r[k])
            for k, v in self.costs.items():
                if k == "borrow_bps_per_year":
                    _c.BORROW_BPS_PER_YEAR = float(v)
                elif k in _c.COST_BPS:
                    _c.COST_BPS[k] = float(v)
            _c.SEED = _cb.SEED = self.seed
            for m in self.modules:
                importlib.import_module(m)
            yield self
        finally:
            _pf.LIMITS.clear()
            _pf.LIMITS.update(saved[0])
            _c.BORROW_BPS_PER_YEAR, _c.SEED, _cb.SEED = saved[1], saved[3], saved[4]
            _c.COST_BPS.clear()
            _c.COST_BPS.update(saved[2])
            _ACTIVE.release()


_ACTIVE = threading.Lock()
