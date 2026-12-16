"""Operational safeguards for the daily shadow run: retries, staleness, holiday calendar, append-only manifest, run log.

Nothing here changes a strategy or a number. It decides whether a day may be appended and proves that history was not edited.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from datetime import UTC, datetime  # type: ignore[attr-defined]  # mypy run on Python <3.11 (datetime.UTC is 3.11+)
from pathlib import Path

import pandas as pd

MANIFEST = "_manifest.json"
RUN_LOG = "run_log.csv"


class HistoryChanged(RuntimeError):
    """A committed ledger no longer starts with the bytes recorded in the manifest."""


class StaleData(RuntimeError):
    """The data provider is more than one trading day behind: fail loudly instead of writing a fake row."""


def retry(fn: Callable, tries: int = 4, base: float = 5.0, sleep: Callable[[float], None] = time.sleep, log=print):
    """Call ``fn`` until it returns, with exponential backoff (base, 2*base, 4*base, ...). Re-raises the last error."""
    for i in range(tries):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 - provider errors are heterogeneous
            if i == tries - 1:
                raise
            log(f"fetch failed ({type(e).__name__}: {str(e)[:80]}); retry {i + 1}/{tries - 1} in {base * 2 ** i:.0f}s")
            sleep(base * 2 ** i)


def trading_days(start, end) -> pd.DatetimeIndex:
    """NYSE sessions between two dates (rule-based holiday calendar; no early-close handling)."""
    from benchfolio._engine.fund.sleeves import nyse_holidays
    d = pd.bdate_range(pd.Timestamp(start), pd.Timestamp(end))
    return d.difference(nyse_holidays(d[0] - pd.Timedelta(days=7), d[-1] + pd.Timedelta(days=7))) if len(d) else d


def expected_last_bar(now: pd.Timestamp | None = None) -> pd.Timestamp:
    """Latest session whose data should be published: today after 17:00 New York time, else the previous session."""
    now = pd.Timestamp.now(tz="America/New_York") if now is None else pd.Timestamp(now)
    day = now.tz_localize(None).normalize() if now.tzinfo else now.normalize()
    days = trading_days(day - pd.Timedelta(days=14), day)
    done = days[days < day] if (now.hour, now.minute) < (17, 0) or day not in days else days
    return pd.Timestamp(done[-1])


def check_fresh(last_bar: pd.Timestamp, now: pd.Timestamp | None = None) -> str:
    """'ok' (bar present), 'lag' (one session missing: skip quietly), or raise StaleData (two or more missing)."""
    exp = expected_last_bar(now)
    missing = len(trading_days(pd.Timestamp(last_bar) + pd.Timedelta(days=1), exp)) if exp > pd.Timestamp(last_bar) else 0
    if missing == 0:
        return "ok"
    if missing == 1:
        return "lag"
    raise StaleData(f"last bar {pd.Timestamp(last_bar).date()} but {missing} sessions expected up to {exp.date()}")


def _sha(path: Path, nbytes: int | None = None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read() if nbytes is None else f.read(nbytes))
    return h.hexdigest()


def _files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.csv") if p.name != RUN_LOG)


def verify_history(root: str | Path) -> int:
    """Raise HistoryChanged unless every file in the manifest still starts with its recorded bytes. Returns files checked."""
    root = Path(root)
    mp = root / MANIFEST
    if not mp.exists():
        return 0
    man = json.loads(mp.read_text())
    for rel, m in man.items():
        p = root / rel
        if not p.exists() or p.stat().st_size < m["bytes"] or _sha(p, m["bytes"]) != m["sha256"]:
            raise HistoryChanged(f"{rel}: committed history was modified or removed")
    return len(man)


def write_manifest(root: str | Path) -> int:
    root = Path(root)
    man = {str(p.relative_to(root)): {"bytes": p.stat().st_size, "sha256": _sha(p)} for p in _files(root)}
    (root / MANIFEST).write_text(json.dumps(man, indent=0, sort_keys=True))
    return len(man)


def log_run(root: str | Path, asof, status: str, detail: str = "", rows: int = 0) -> None:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    p = root / RUN_LOG
    line = f"{datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')},{asof},{status},{rows},{detail.replace(',', ';')[:160]}\n"
    if not p.exists():
        p.write_text("utc,asof,status,rows,detail\n")
    with open(p, "a") as f:
        f.write(line)
