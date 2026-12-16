"""Published documents must agree with the generated outputs; links must resolve; banned wording must be absent."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
R5 = ROOT / "reports" / "round5"
USER_FACING = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "CHANGELOG.md", ROOT / "reports" / "tearsheet.md",
               ROOT / "track_record" / "summary.json", ROOT / "prereg" / "round5" / "README.md",
               *sorted((ROOT / "docs").glob("*.md"))]
USER_FACING = [p for p in USER_FACING if p.exists()]

pytestmark = pytest.mark.skipif(not (R5 / "leaderboard.json").exists(), reason="round-5 outputs not generated")


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_readme_is_regenerated_from_json():
    assert _load(ROOT / "scripts" / "make_readme.py").render() == (ROOT / "README.md").read_text()


def test_summary_and_tearsheet_match_leaderboard():
    lb = json.load(open(R5 / "leaderboard.json"))
    sm = json.load(open(ROOT / "track_record" / "summary.json"))
    assert sm["flagship"].split(":")[-1] == lb["flagship"].split(":")[-1] and sm["n_trials_counted"] == lb["n_trials"]
    assert sm["walk_forward_window"] == lb["window"]
    assert sm["n_strategies"] == len(json.load(open(R5 / "strategies.json")))
    ts = (ROOT / "reports" / "tearsheet.md").read_text()
    for name, v in lb["results"].items():
        row = next(line for line in ts.splitlines() if line.startswith(f"| {name} ") or line.startswith(f"| `{name}` "))
        assert f"{v['sharpe']:.2f}" in row, (name, row)


def test_strategy_cards_match_strategies_json():
    st = json.load(open(R5 / "strategies.json"))
    doc = (ROOT / "docs" / "strategies.md").read_text()
    for name, v in st.items():
        assert f"`{name}`" in doc or f"### {name}" in doc or name in doc
        assert f"{v['sharpe']:.2f}" in doc


def test_no_banned_wording_or_local_paths():
    bad = re.compile(r"contaminat|holdout|hold-out|in-sample|/Users/|mahalanobis|\bdqi\b|dobby|avaq", re.I)
    hits = [(p.name, m.group(0)) for p in USER_FACING for m in [bad.search(p.read_text())] if m]
    # the research log may describe a combiner's internal training window, never the evaluation framing
    assert not hits, hits


def test_no_placeholders_or_debug_leftovers():
    pat = re.compile(r"\bTODO\b|\bFIXME\b|\bXXX\b|lorem ipsum|\bTBD\b")
    assert not [p.name for p in USER_FACING if pat.search(p.read_text())]


def test_relative_links_resolve():
    link = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
    missing = []
    for p in USER_FACING:
        if p.suffix != ".md":
            continue
        for m in link.finditer(p.read_text()):
            tgt = m.group(1)
            if tgt.startswith(("http://", "https://", "mailto:")):
                continue
            if not (p.parent / tgt).resolve().exists():
                missing.append((p.name, tgt))
    assert not missing, missing
