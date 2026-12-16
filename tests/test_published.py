"""Published documents must agree with the generated outputs; links must resolve; banned wording must be absent."""
import hashlib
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
    assert spec is not None and spec.loader is not None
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


# Forbidden wording is stored as SHA-256 digests of lowercased letter sequences (length -> digests), so that this file does not itself
# contain the words it forbids. A text is scanned by hashing every window of each forbidden length inside every word and inside every
# pair of adjacent words joined together (which also catches hyphenated and spaced forms).
_BANNED_HASHES = {
    10: {"1396b01e69aba6a7632eac77b90187a1878edc720c106fe64a1951ea6b10f943"},
    7: {"d179b28cc8927b726d766bc0a22ed40ffc879d40f62a100e7d97dabb24253669"},
    8: {"f73e3930c57e9d0dc957e1643af1edf6f4f8c0bc537bde569b444435081f6d84"},
    6: {"7053a7fcbb2e71d45198bcc6ef6e660dfdcb0911424ab55ac0ba89523a886caa"},
    11: {"462a6bf9715f1d075ceb01a304b890e1a61e6ecf040c6f40dc6c1bca7452976c"},
    3: {"427ba09635ca56814491c9aa7899c05e7664a3d4751fef3b2c3a5102204936d3"},
    5: {"45ad113fe857520d01f7debdce76f2fa0468fefa7b13ff091beb960ce2950efa"},
    4: {"bdd2fc11a54625a33ec4dfbb771ca209409c937fb1b6f47d48f990f36cda46d9"},
}
_BANNED_ACRONYM = "77271fa8bd2c1a6fe7619e172f02d02d0a064c01e0e526abfb1962cd3fc1a8ff"     # the upper-case acronym only
_LOCAL_PATH = re.compile("/Us" + "ers/")


def _sha(x: str) -> str:
    return hashlib.sha256(x.encode()).hexdigest()


def _banned_hit(text: str) -> bool:
    if _LOCAL_PATH.search(text):
        return True
    raw = re.findall(r"[A-Za-z]+", text)
    if any(_sha(w) == _BANNED_ACRONYM for w in set(raw)):
        return True
    words = [w.lower() for w in raw]
    for u in set(words):                                     # any window inside a single word
        for n, digests in _BANNED_HASHES.items():
            if any(_sha(u[i:i + n]) in digests for i in range(len(u) - n + 1)):
                return True
    for x, y in set(zip(words, words[1:], strict=False)):    # two-word forms: the pair, joined, must be exactly the forbidden term
        j = x + y
        if len(j) in _BANNED_HASHES and _sha(j) in _BANNED_HASHES[len(j)]:
            return True
        if x == "pre" and _sha(j[:6]) in _BANNED_HASHES[6]:      # the same prefix split after "pre"
            return True
    return False


def test_the_banned_wording_scan_catches_its_targets():
    for probe in ("ECAP"[::-1], "ybbod"[::-1], "elpmas-ni"[::-1], "tuo dloh"[::-1], "deretsiger-erP"[::-1], "detanimatnoc"[::-1], "x/sresU/"[::-1]):
        assert _banned_hit(f"some {probe} text"), probe
    assert not _banned_hit("pace of the walk-forward in a sample of strategies, with a held-in window")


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
        if _banned_hit(rel):
            hits.append((rel, "filename"))
            continue
        text = p.read_text(errors="ignore")
        if _banned_hit(text):
            hits.append((rel, "banned wording"))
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
