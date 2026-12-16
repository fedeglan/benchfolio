"""A non-editable install in a fresh virtualenv runs from any directory and resolves data roots as documented."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("uv") is None, reason="uv not installed")


@pytest.fixture(scope="module")
def venv(tmp_path_factory):
    d = tmp_path_factory.mktemp("venv")
    subprocess.run(["uv", "venv", "--python", "3.12", str(d / "v")], check=True, capture_output=True)
    py = d / "v" / "bin" / "python"
    src = shutil.copytree(ROOT, d / "src", ignore=shutil.ignore_patterns(".git", ".venv", "data", "reports", "build", "*.egg-info", "__pycache__", ".claude"))
    subprocess.run(["uv", "pip", "install", "--python", str(py), str(src)], check=True, capture_output=True)
    return d / "v" / "bin"


def run(venv, args, cwd, env=None):
    import os
    e = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "BENCHFOLIO_HOME")}
    e.update(env or {})
    return subprocess.run([str(venv / "benchfolio"), *args], cwd=cwd, env=e, capture_output=True, text=True, timeout=300)


def test_installed_package_lists_the_registry_from_any_directory(venv, tmp_path):
    r = run(venv, ["list"], tmp_path)
    assert r.returncode == 0, r.stderr[-500:]
    assert "tsmom_12m" in r.stdout and "ERC" in r.stdout


def test_installed_package_is_not_the_source_tree(venv, tmp_path):
    r = subprocess.run([str(venv / "python"), "-c", "import benchfolio, sys; print(benchfolio.__file__)"], cwd=tmp_path,
                       capture_output=True, text=True, check=True)
    assert "site-packages" in r.stdout


def test_root_flag_env_var_and_cwd_resolve_in_that_order(venv, tmp_path):
    a, b, c = (tmp_path / n for n in "abc")
    for p in (a, b, c):
        (p / "reports" / "round5").mkdir(parents=True)
    for p, tag in ((a, "FLAG"), (b, "ENVV"), (c, "CWDD")):
        d = p / "reports" / "round5"
        (d / "leaderboard.json").write_text(json.dumps({"results": {tag: {"sharpe": 1.0}}, "subperiods": {}}))
        (d / "strategies.json").write_text(json.dumps({"s_" + tag: {"sharpe": 0.5}}))
    probe = ["leaderboard"]
    out = run(venv, ["--root", str(a), *probe], c, {"BENCHFOLIO_HOME": str(b)})
    assert out.returncode == 0 and "FLAG" in out.stdout, out.stderr[-400:]
    out = run(venv, probe, c, {"BENCHFOLIO_HOME": str(b)})
    assert "ENVV" in out.stdout and "FLAG" not in out.stdout, out.stderr[-400:]
    out = run(venv, probe, c)
    assert "CWDD" in out.stdout and "ENVV" not in out.stdout, out.stderr[-400:]
