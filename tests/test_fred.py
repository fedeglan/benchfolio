"""FRED refusing a download (403 from its CDN, seen on 2026-12-19) must not lose a day of ledgers, within a hard limit."""
import pandas as pd
import pytest
import requests

from benchfolio._engine import config as C
from benchfolio._engine import data as D


def _refused(*a, **k):
    raise requests.HTTPError("403 Client Error: Forbidden")


def _cache(sid: str, age_days: float) -> None:
    C.data_dir().mkdir(exist_ok=True)
    (C.data_dir() / f"fred_{sid}.csv").write_text("date,DGS3MO\n2026-12-16,4.0\n")
    D.stamp_fetch(f"fred_{sid}.csv", when=pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=age_days))


def test_a_refused_download_reuses_a_recent_copy_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "_fred", _refused)
    with C.using_home(tmp_path):
        _cache("DGS3MO", 2)
        with pytest.warns(UserWarning, match="keeping the copy"):
            D.refresh_fred("DGS3MO")
        assert D._read_fred("DGS3MO").iloc[-1] == 4.0
        assert D.stale_fred() == ["DGS3MO"]


@pytest.mark.parametrize("age", [None, D.FRED_MAX_AGE_DAYS + 1])
def test_a_refused_download_fails_without_a_recent_copy(tmp_path, monkeypatch, age):
    monkeypatch.setattr(D, "_fred", _refused)
    with C.using_home(tmp_path):
        C.data_dir().mkdir()
        if age is not None:
            _cache("DGS3MO", age)
        with pytest.raises(requests.HTTPError):
            D.refresh_fred("DGS3MO")


def test_the_api_is_used_with_a_key_and_the_key_never_reaches_an_error(monkeypatch):
    seen = {}

    class Reply:
        def __init__(self, status):
            self.ok, self.status_code = status == 200, status

        def json(self):
            return {"observations": [{"date": "2026-12-16", "value": "4.0"}, {"date": "2026-12-17", "value": "."}]}

    def get(url, params, timeout):
        seen["url"] = url
        return Reply(seen.get("status", 200))

    monkeypatch.setattr(requests, "get", get)
    monkeypatch.setenv("FRED_API_KEY", "not-a-real-key")
    s = D._fred("DGS3MO")
    assert seen["url"] == D.FRED_API_URL and list(s) == [4.0] and s.name == "DGS3MO"
    seen["status"] = 403
    with pytest.raises(requests.HTTPError) as e:
        D._fred("DGS3MO", retries=1)
    assert "not-a-real-key" not in str(e.value)
