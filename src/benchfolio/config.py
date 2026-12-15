"""Run configuration from a TOML file: costs, volatility target, caps, universe window."""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

from spl import config as _c
from spl.fund import portfolio as _pf

DEFAULT_TOML = """\
# benchFolio configuration. Every key is optional; these are the defaults used for the published results.
[run]
start = "2008-01-01"        # first month of the evaluation window
end = ""                    # empty = all available data
seed = 42

[risk]
vol_target = 0.10           # annualised portfolio volatility target
gross_max = 3.0
net_min = -0.5
net_max = 1.5
asset_max = 0.5

[costs]
borrow_bps_per_year = 50.0  # short financing
# one-way bps by bucket, e.g. eq_us = 2.0 (see src/spl/config.py for the bucket names)

[universe]
# the ETF/FX/crypto universe is defined in src/spl/config.py (UNIVERSE); data come from Yahoo Finance and FRED
extra_strategies = []       # names registered by your own module
modules = []                # python modules imported before running, to register strategies and combiners
"""


@dataclass
class Config:
    start: str = "2008-01-01"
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
        return cls(start=run.get("start", "2008-01-01"), end=run.get("end", ""), seed=int(run.get("seed", 42)),
                   risk=d.get("risk", {}), costs=d.get("costs", {}), modules=d.get("universe", {}).get("modules", []))

    def apply(self) -> Config:
        """Push the settings into the engine's module-level constants (process-wide)."""
        r = self.risk
        if "vol_target" in r:
            _pf.LIMITS["vol_target"] = float(r["vol_target"])
        for k in ("gross_max", "net_min", "net_max", "asset_max"):
            if k in r:
                _pf.LIMITS[k] = float(r[k])
        for k, v in self.costs.items():
            if k == "borrow_bps_per_year":
                _c.BORROW_BPS_PER_YEAR = float(v)
            elif k in _c.COST_BPS:
                _c.COST_BPS[k] = float(v)
        _c.SEED = self.seed
        import importlib
        for m in self.modules:
            importlib.import_module(m)
        return self
