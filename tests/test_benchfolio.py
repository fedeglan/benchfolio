import numpy as np
import pandas as pd
import pytest

import benchfolio as bf
from benchfolio import cli
from spl.fund import combiners as CB
from spl.fund import observatory as OB
from spl.fund import portfolio as PF
from spl.fund import sleeves as S
from test_round2 import mk2  # noqa: F401
from test_round3 import mk3  # noqa: F401


@bf.register_strategy
class _Trend(bf.Strategy):
    name = "t_spy_trend_200"
    label = "test strategy"

    def targets(self, mkt):
        px = mkt.adj["SPY"].dropna()
        on = (px > px.rolling(200).mean()).astype(float)
        return pd.DataFrame({"SPY": on[on.index.day_of_week == 4]})


@bf.register_combiner
def t_sharpe_tilt(R):
    r = R.tail(36)
    return np.maximum((r.mean() / r.std(ddof=1)).clip(lower=0).fillna(0).to_numpy(), 0.05)


def test_registration_and_listing():
    assert "t_spy_trend_200" in bf.list_strategies() and "t_sharpe_tilt" in bf.list_combiners()
    assert len(bf.list_strategies()) >= 16 and bf.list_combiners()[:4] == ["EW", "IV", "ERC", "HRP"]
    with pytest.raises(ValueError):
        bf.register_combiner(lambda R: R.mean(), name="ERC")
    with pytest.raises(ValueError):
        bf.register_strategy(type("X", (bf.Strategy,), {"name": "faber_gtaa"}))


def test_custom_strategy_targets_are_causal(mk3):
    asof = pd.Timestamp("2012-06-29")
    s = S.by_name("t_spy_trend_200")
    full, cut = s.targets(mk3), s.targets(mk3.truncate(asof))
    pd.testing.assert_frame_equal(full.loc[:asof].reindex(cut.index), cut, check_freq=False)


def test_custom_combiner_constraints_and_no_lookahead():
    rng = np.random.default_rng(1)
    idx = pd.date_range("2005-01-31", periods=120, freq="ME")
    R = pd.DataFrame(rng.standard_normal((120, 6)) * 0.02 + 0.004, index=idx, columns=list("abcdef"))
    ctx = pd.DataFrame(0.0, index=idx, columns=["x"])
    w = CB.combine_at("t_sharpe_tilt", R, ctx)
    assert abs(w.sum() - 1) < 1e-9 and (w >= 0).all() and w.max() <= 0.2 + 1e-9
    R2 = R.copy(); R2.iloc[90:] *= 5
    w2 = CB.combine_at("t_sharpe_tilt", R2.iloc[:90], ctx.iloc[:90])
    w1 = CB.combine_at("t_sharpe_tilt", R.iloc[:90], ctx.iloc[:90])
    pd.testing.assert_series_equal(w1, w2)


def test_custom_entities_flow_into_live_ledgers(mk3, tmp_path):
    cfg = {"strategies": ["t_spy_trend_200", "faber_gtaa"], "combiners": ["x:t_sharpe_tilt", "x:EW"], "limits": PF.LIMITS}
    idx = mk3.adj.index
    t0, t1 = idx[idx >= "2014-06-30"][0], idx[idx >= "2014-07-31"][0]
    OB.run_all(mk3, cfg, t0, root=tmp_path, log=lambda *a: None)
    b = (tmp_path / "strategies" / "t_spy_trend_200" / "nav.csv").read_bytes()
    OB.run_all(mk3, cfg, t1, root=tmp_path, log=lambda *a: None)
    a = (tmp_path / "strategies" / "t_spy_trend_200" / "nav.csv").read_bytes()
    assert a.startswith(b) and len(a) > len(b)
    assert (tmp_path / "combiners" / "t_sharpe_tilt" / "nav.csv").exists()


def test_config_applies(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('[risk]\nvol_target = 0.08\n[costs]\nborrow_bps_per_year = 60.0\n')
    old = (PF.LIMITS["vol_target"], __import__("spl.config", fromlist=["x"]).BORROW_BPS_PER_YEAR)
    try:
        bf.Config.load(p).apply()
        assert PF.LIMITS["vol_target"] == 0.08
    finally:
        PF.LIMITS["vol_target"] = old[0]
        __import__("spl.config", fromlist=["x"]).BORROW_BPS_PER_YEAR = old[1]


def test_cli_list_and_leaderboard(capsys, tmp_path):
    assert cli.main(["--config", "none.toml", "list"]) == 0
    assert "strategies:" in capsys.readouterr().out
    assert cli.main(["--config", "none.toml", "leaderboard", "--plot", str(tmp_path / "lb.png")]) == 0
    out = capsys.readouterr().out
    assert "| EW |" in out and (tmp_path / "lb.png").exists()
