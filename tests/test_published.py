"""Published documents must agree with the generated outputs; links must resolve; banned wording must be absent."""
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
R5 = ROOT / "reports" / "round5"
USER_FACING = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "CHANGELOG.md", ROOT / "reports" / "tearsheet.md",
               ROOT / "track_record" / "summary.json", ROOT / "protocols" / "round5" / "README.md",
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
    lb = json.loads(Path(R5 / "leaderboard.json").read_text())
    sm = json.loads(Path(ROOT / "track_record" / "summary.json").read_text())
    assert sm["flagship"].split(":")[-1] == lb["flagship"].split(":")[-1] and sm["n_trials_counted"] == {k: v["n_trials"] for k, v in lb["dsr_spec"].items()}
    assert sm["walk_forward_window"] == lb["window"]
    assert sm["n_strategies"] == len(json.loads(Path(R5 / "strategies.json").read_text()))
    ts = (ROOT / "reports" / "tearsheet.md").read_text()
    for name, v in lb["results"].items():
        row = next(line for line in ts.splitlines() if line.startswith(f"| {name} ") or line.startswith(f"| `{name}` "))
        assert f"{v['sharpe']:.2f}" in row, (name, row)


def test_strategy_cards_match_strategies_json():
    st = json.loads(Path(R5 / "strategies.json").read_text())
    doc = (ROOT / "docs" / "strategies.md").read_text()
    for name, v in st.items():
        assert f"`{name}`" in doc or f"### {name}" in doc or name in doc
        assert f"{v['sharpe']:.2f}" in doc


# Built from fragments so that this file does not itself contain the words it forbids.
_BANNED = [("contam", "inated"), ("hold", "out"), ("hold-", "out"), ("in-", "sample"), ("\\bin_", "sample"), ("pre-", "regist"),
           ("pre", "reg\\b"), ("/Us", "ers/"), ("mahal", "anobis"), ("d", "qi"), ("dob", "by"), ("av", "aq")]
_BANNED_RE = re.compile("|".join("".join(f) for f in _BANNED), re.I)
_BANNED_CASE = re.compile("\\b" + "PA" + "CE" + "\\b")          # the upper-case acronym only


def _tracked_text_files() -> list[Path]:
    import subprocess
    try:
        names = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).split("\n")
    except (OSError, subprocess.CalledProcessError):
        names = [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and ".venv" not in p.parts and ".git" not in p.parts]
    ok = (".md", ".py", ".json", ".toml", ".yml", ".txt", ".csv", ".cfg")
    return [ROOT / n for n in names if n and n.endswith(ok + ("Makefile",)) and (ROOT / n).is_file()]


def test_no_banned_wording_or_local_paths():
    files = _tracked_text_files()
    assert files, "no tracked files found"
    hits = []
    for p in files:
        rel = str(p.relative_to(ROOT))
        if _BANNED_RE.search(rel) or _BANNED_CASE.search(rel):
            hits.append((rel, "filename"))
            continue
        text = p.read_text(errors="ignore")
        m = _BANNED_RE.search(text) or _BANNED_CASE.search(text)
        if m:
            hits.append((rel, m.group(0)))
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
