import numpy as np
import pandas as pd
import pytest

import benchfolio as bf
from benchfolio import cli
from benchfolio._engine.fund import combiners as CB
from benchfolio._engine.fund import observatory as OB
from benchfolio._engine.fund import portfolio as PF
from benchfolio._engine.fund import sleeves as S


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
    R = pd.DataFrame(rng.standard_normal((120, 8)) * 0.02 + 0.004, index=idx, columns=list("abcdefgh"))
    ctx = pd.DataFrame(0.0, index=idx, columns=["x"])
    w = CB.combine_at("t_sharpe_tilt", R, ctx)
    assert abs(w.sum() - 1) < 1e-9 and (w >= 0).all() and w.max() <= max(0.2, 1 / 8) + 1e-9
    # weights decided at month 90 must not move when everything after month 90 changes (the FULL shocked series is passed in)
    R2 = R.copy()
    R2.iloc[90:] = R2.iloc[90:] * 5 + 0.1
    base = CB.walk_forward("t_sharpe_tilt", R, ctx, idx)
    shocked = CB.walk_forward("t_sharpe_tilt", R2, ctx, idx)
    pd.testing.assert_frame_equal(base.iloc[:60].loc[:idx[89]], shocked.iloc[:60].loc[:idx[89]], check_freq=False)
    assert len(base.loc[:idx[89]]) > 40
    assert not np.allclose(base.loc[idx[100]], shocked.loc[idx[100]])      # the shock does reach later weights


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


def test_config_applies_inside_the_block_only(tmp_path):
    from benchfolio._engine import config as C
    p = tmp_path / "c.toml"
    p.write_text('[risk]\nvol_target = 0.08\n[costs]\nborrow_bps_per_year = 60.0\n')
    before = (dict(PF.LIMITS), C.BORROW_BPS_PER_YEAR, dict(C.COST_BPS), C.SEED)
    with bf.Config.load(p).using():
        assert PF.LIMITS["vol_target"] == 0.08 and C.BORROW_BPS_PER_YEAR == 60.0
    assert (dict(PF.LIMITS), C.BORROW_BPS_PER_YEAR, dict(C.COST_BPS), C.SEED) == before


def test_config_restores_even_on_error():
    cfg = bf.Config(risk={"vol_target": 0.05})
    with pytest.raises(RuntimeError), cfg.using():
        raise RuntimeError("boom")
    assert PF.LIMITS["vol_target"] == 0.10


def test_cli_list_and_leaderboard(capsys, tmp_path):
    assert cli.main(["--config", "none.toml", "list"]) == 0
    assert "strategies:" in capsys.readouterr().out
    assert cli.main(["--config", "none.toml", "leaderboard", "--plot", str(tmp_path / "lb.png")]) == 0
    out = capsys.readouterr().out
    assert "| EW |" in out and (tmp_path / "lb.png").exists()


def test_config_using_restores_globals_reaches_the_combiner_seed_and_refuses_reentry():
    from benchfolio._engine import config as EC
    from benchfolio._engine.fund import combiners as CB
    from benchfolio._engine.fund import portfolio as PF
    before = (dict(PF.LIMITS), EC.SEED, CB.SEED, EC.BORROW_BPS_PER_YEAR, dict(EC.COST_BPS))
    cfg = bf.Config(seed=7, risk={"vol_target": 0.2, "scale_max": 3.0}, costs={"borrow_bps_per_year": 99.0})
    with cfg.using():
        assert PF.LIMITS["vol_target"] == 0.2 and PF.LIMITS["scale_max"] == 3.0
        assert EC.SEED == 7 and CB.SEED == 7 and EC.BORROW_BPS_PER_YEAR == 99.0
        with pytest.raises(RuntimeError, match="not re-entrant"), bf.Config().using():
            pass
        assert PF.LIMITS["scale_max"] == 3.0                      # the refused inner block changed nothing
    assert (dict(PF.LIMITS), EC.SEED, CB.SEED, EC.BORROW_BPS_PER_YEAR, dict(EC.COST_BPS)) == before
    with bf.Config().using():                                      # the lock was released
        pass


def test_prior_trials_raises_on_a_missing_record(tmp_path):
    import importlib.util
    from pathlib import Path

    from benchfolio._engine import config as EC
    spec = importlib.util.spec_from_file_location("run_round5_probe", Path(__file__).parents[1] / "scripts" / "run_round5.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with EC.using_home(tmp_path), pytest.raises(FileNotFoundError, match="prior trial record missing"):
        mod.prior_trials()


def test_cli_outside_the_repo_gives_a_clear_error_with_the_fix(capsys, tmp_path):
    for cmd in (["leaderboard"], ["report"]):
        assert cli.main(["--root", str(tmp_path), "--config", "none.toml", *cmd]) == 2
        err = capsys.readouterr().err
        assert "not found" in err and "--root" in err and "BENCHFOLIO_HOME" in err and "Traceback" not in err


def test_cli_leaderboard_prints_the_risk_matched_columns(capsys):
    assert cli.main(["--config", "none.toml", "leaderboard"]) == 0
    out = capsys.readouterr().out
    for col in ("Realised vol", "@10% vol", "(x NAV/yr)", "Eff. bets", "Div. ratio", "MCS p"):
        assert col in out


def test_verify_outside_a_root_fails_instead_of_reporting_zero_files(tmp_path, capsys):
    from benchfolio.cli import main
    assert main(["--root", str(tmp_path), "verify"]) == 2                    # no track_record/ here
    assert "not found" in capsys.readouterr().err
    (tmp_path / "track_record" / "strategies" / "x").mkdir(parents=True)
    assert main(["--root", str(tmp_path), "verify"]) == 0                    # an empty ledger root is fine (before the first run)
    (tmp_path / "track_record" / "strategies" / "x" / "nav.csv").write_text("date,nav\n2020-01-02,100\n")
    assert main(["--root", str(tmp_path), "verify"]) == 2                    # ledgers without a manifest cannot be verified
    assert "missing" in capsys.readouterr().err
