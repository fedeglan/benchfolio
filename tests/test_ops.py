"""Daily shadow-run safeguards: retries, staleness, holidays, append-only manifest, idempotence, missing-data day."""
import numpy as np
import pandas as pd
import pytest

from benchfolio import Tracker
from benchfolio import ops as O
from benchfolio._engine import config as C
from benchfolio._engine.fund.market import Market


def _mkt(end="2014-12-31"):
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2009-01-01", end)
    tk = C.TICKERS + C.AUX_TICKERS
    adj = pd.DataFrame(100 * np.exp(np.cumsum(rng.standard_normal((len(idx), len(tk))) * 0.01 + 0.0003, 0)), index=idx, columns=tk)
    curve = pd.DataFrame({m: 0.01 + 0.002 * i for i, m in enumerate(sorted(C.FRED_DAILY.values()))}, index=idx)
    macro = {"curve": curve, "rf": curve[0.25], "baa": curve[0.25] * 0, "fx": pd.DataFrame(0.01, index=idx, columns=list(C.FRED_FX_RATES))}
    z = pd.Series(18.0, index=idx)
    return Market(adj, macro, z, z + 1, pd.DataFrame(1.0, index=idx, columns=list(C.FRED_SPOT)))


def test_retry_backs_off_then_succeeds():
    calls, waits = [], []

    def f():
        calls.append(1)
        if len(calls) < 3:
            raise ConnectionError("boom")
        return "ok"
    assert O.retry(f, tries=4, base=2, sleep=waits.append, log=lambda *a: None) == "ok"
    assert waits == [2, 4]
    with pytest.raises(ValueError):
        O.retry(lambda: (_ for _ in ()).throw(ValueError("x")), tries=2, sleep=lambda s: None, log=lambda *a: None)


def test_calendar_and_staleness():
    # Thursday 2026-12-24 after the close: last bar must be the 24th; Christmas (Fri 25th) is a holiday, so Monday 28th still expects the 24th
    assert O.expected_last_bar(pd.Timestamp("2026-12-24 18:00", tz="America/New_York")) == pd.Timestamp("2026-12-24")
    assert O.expected_last_bar(pd.Timestamp("2026-12-28 09:00", tz="America/New_York")) == pd.Timestamp("2026-12-24")
    now = pd.Timestamp("2026-12-15 18:00", tz="America/New_York")
    assert O.check_fresh(pd.Timestamp("2026-12-15"), now) == "ok"
    assert O.check_fresh(pd.Timestamp("2026-12-14"), now) == "lag"
    with pytest.raises(O.StaleData):
        O.check_fresh(pd.Timestamp("2026-12-11"), now)


def test_manifest_detects_edits_and_allows_appends(tmp_path):
    f = tmp_path / "strategies" / "x" / "nav.csv"
    f.parent.mkdir(parents=True)
    f.write_text("date,nav\n2020-01-02,100\n")
    O.write_manifest(tmp_path)
    assert O.verify_history(tmp_path) == 1
    with open(f, "a") as h:
        h.write("2020-01-03,101\n")
    assert O.verify_history(tmp_path) == 1          # append is fine
    f.write_text("date,nav\n2020-01-02,999\n2020-01-03,101\n")
    with pytest.raises(O.HistoryChanged):
        O.verify_history(tmp_path)


def test_daily_idempotent_append_only_and_missing_day(tmp_path):
    m = _mkt()
    tr = Tracker(tmp_path, strategies=["classic_6040", "halloween"], combiners=["EW"])
    first = tr.daily("2014-12-17", market=m)
    assert first["status"] == "appended"
    nav = pd.read_csv(tmp_path / "strategies" / "classic_6040" / "nav.csv")
    assert len(nav) == 1
    again = tr.daily("2014-12-17", market=m)
    assert again["status"] == "noop" and again["rows"] == 0           # second run is a no-op
    snap = {p: p.read_bytes() for p in tmp_path.rglob("*.csv") if p.name != O.RUN_LOG}
    out = tr.daily("2014-12-30", market=m)
    assert out["status"] == "appended" and out["rows"] > 0
    for p, b in snap.items():                                          # old bytes are a prefix of the new file
        assert p.read_bytes().startswith(b)
    # one session of provider lag: append through the last complete bar (no skipping), the next run catches up
    n0 = len(pd.read_csv(tmp_path / "strategies" / "classic_6040" / "nav.csv"))
    now = pd.Timestamp("2015-01-02 18:00", tz="America/New_York")      # last bar in m is 2014-12-31; Jan 1 holiday, Jan 2 expected
    lagged = tr.daily(None, market=m, now=now)
    assert lagged["lag"] is True and lagged["status"] in ("appended", "noop")
    n1 = len(pd.read_csv(tmp_path / "strategies" / "classic_6040" / "nav.csv"))
    assert n1 > n0                                                      # 2014-12-31 was booked, not skipped
    assert tr.daily(None, market=m, now=now)["status"] == "noop"        # a repeat adds nothing
    # two sessions missing: fail loudly and write nothing
    far = pd.Timestamp("2015-01-12 18:00", tz="America/New_York")
    with pytest.raises(O.StaleData):
        tr.daily(None, market=m, now=far)
    assert len(pd.read_csv(tmp_path / "strategies" / "classic_6040" / "nav.csv")) == n1
    log = pd.read_csv(tmp_path / O.RUN_LOG)
    assert "provider lag" in " ".join(log["detail"].fillna("")) and log["status"].iloc[-1] == "FAIL"


def test_a_persistent_one_session_lag_still_advances_the_ledger(tmp_path):
    """The old behaviour skipped whenever the provider was one session behind, so a provider that is always one bar behind
    froze the ledger forever. Each day the ledger now reaches the last bar that exists."""
    m = _mkt()
    tr = Tracker(tmp_path, strategies=["halloween"], combiners=["EW"])
    seen = []
    for last_bar, now in (("2014-12-16", "2014-12-17 18:00"), ("2014-12-17", "2014-12-18 18:00"), ("2014-12-18", "2014-12-19 18:00")):
        mk = m.truncate(last_bar)
        out = tr.daily(None, market=mk, now=pd.Timestamp(now, tz="America/New_York"))
        assert out["lag"] is True and out["status"] == "appended"
        seen.append(str(pd.read_csv(tmp_path / "strategies" / "halloween" / "nav.csv")["date"].iloc[-1]))
    assert seen == ["2014-12-16", "2014-12-17", "2014-12-18"]


def test_daily_fails_when_history_was_edited(tmp_path):
    m = _mkt()
    tr = Tracker(tmp_path, strategies=["halloween"], combiners=["EW"])
    tr.daily("2014-12-17", market=m)
    p = tmp_path / "strategies" / "halloween" / "nav.csv"
    p.write_text(p.read_text().replace("100", "101", 1))
    with pytest.raises(O.HistoryChanged):
        tr.daily("2014-12-30", market=m)
