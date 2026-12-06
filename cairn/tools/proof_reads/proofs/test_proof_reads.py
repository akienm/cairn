"""The proof_reads tool names each repo file a proof reads as text and declares nowhere, measured
over a scratch repo, never over the live one.

Teeth for ticket 419c7ef64dad (a read through a walker over a literal root) follow the first
four. The first three are one per clause of the ticket that moved the reader here from build_inspector's
d6b28bb73a08 build: an undeclared read is named with its line; the same read declared in SCANS,
or imported, is not; and a read whose path is built at runtime is never named (it cannot be
resolved statically, so naming it would be a guess).

Run: python3 cairn/tools/proof_reads/proofs/test_proof_reads.py (exit 0 = green).
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

def uncovered_reads(proof):
    """The tool, resolved at call time: a hollow reading that reverts it reds each tooth
    with a FAIL line rather than crashing this proof's import block."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads as _reader
    return _reader(proof)

PROVES = {"d039c5541d1a": {
    "1": "test_an_undeclared_read_is_named_with_its_line",
    "2": "test_a_read_declared_in_scans_or_imported_is_not_named",
    "3": "test_a_read_built_at_runtime_is_never_named"},
    "83fb22369c2d": {"1": "test_a_read_through_a_local_name_inside_a_def_is_named"},
    "419c7ef64dad": {
        "1": "test_a_read_through_rglob_or_iterdir_over_a_root_names_its_files",
        "2": "test_a_read_over_a_list_of_roots_or_a_conditional_names_each_root",
        "3": "test_a_read_through_os_walk_names_the_files_under_its_root",
        "4": "test_a_walked_root_declared_by_a_scans_glob_is_not_named"},
    "f8bd86751cfe": {
        "1": "test_a_name_reused_by_successive_loops_reads_each_loops_root",
        "2": "test_a_name_reused_in_a_comprehension_reads_its_own_root"}}


def _repo(root: Path, proof_body: str) -> Path:
    """A scratch repo: .git beside a cairn/ package, one data file, one module, one proof."""
    (root / ".git").mkdir()
    comp = root / "cairn" / "tools" / "thing"
    (comp / "proofs").mkdir(parents=True)
    (root / "cairn" / "__init__.py").write_text("", encoding="utf-8")
    (root / "cairn" / "tools" / "__init__.py").write_text("", encoding="utf-8")
    (comp / "__init__.py").write_text("", encoding="utf-8")
    (comp / "data.json").write_text("{}", encoding="utf-8")
    (comp / "thing.py").write_text("X = 1\n", encoding="utf-8")
    proof = comp / "proofs" / "test_thing.py"
    proof.write_text(proof_body, encoding="utf-8")
    return proof


_READS = (
    "from pathlib import Path\n"
    "HERE = Path(__file__).resolve().parent.parent\n"
    "def test_it():\n"
    "    assert (HERE / 'data.json').read_text()\n"
    "    assert (HERE / 'thing.py').read_text()\n"
)


def test_an_undeclared_read_is_named_with_its_line():
    with tempfile.TemporaryDirectory() as tmp:
        proof = _repo(Path(tmp).resolve(), _READS)
        got = uncovered_reads(proof)
        assert got == {"cairn/tools/thing/data.json": 4, "cairn/tools/thing/thing.py": 5}, got


def test_a_read_declared_in_scans_or_imported_is_not_named():
    with tempfile.TemporaryDirectory() as tmp:
        body = ("SCANS = ['cairn/tools/thing/data.json']\n"
                "import cairn.tools.thing.thing\n" + _READS)
        proof = _repo(Path(tmp).resolve(), body)
        got = uncovered_reads(proof)
        assert got == {}, got


def test_a_read_built_at_runtime_is_never_named():
    with tempfile.TemporaryDirectory() as tmp:
        body = ("from pathlib import Path\n"
                "def test_it():\n"
                "    name = ''.join(['data', '.json'])\n"
                "    assert (Path(__file__).resolve().parent.parent / name).read_text()\n")
        proof = _repo(Path(tmp).resolve(), body)
        got = uncovered_reads(proof)
        assert got == {}, got


def test_a_read_through_a_local_name_inside_a_def_is_named():
    """Ticket 83fb22369c2d clause 1: a path bound to a local name inside a def, then read through that
    name, is named with its line. Measured 2026-12-05: the reader walked each def's body in
    module scope, where the local name did not resolve, and marked the call seen there, so the
    def's own scope never judged it and the read was named nowhere."""
    with tempfile.TemporaryDirectory() as tmp:
        body = ("from pathlib import Path\n"
                "HERE = Path(__file__).resolve().parent.parent\n"
                "def test_it():\n"
                "    data = HERE / 'data.json'\n"
                "    assert data.read_text()\n")
        proof = _repo(Path(tmp).resolve(), body)
        got = uncovered_reads(proof)
        assert got == {"cairn/tools/thing/data.json": 5}, got


def _walk_repo(root: Path, proof_body: str) -> Path:
    """The scratch repo with two directories under the component and one in another component."""
    proof = _repo(root, proof_body)
    comp = root / "cairn" / "tools" / "thing"
    for rel in ("docs/a.md", "notes/b.md"):
        (comp / rel).parent.mkdir(parents=True, exist_ok=True)
        (comp / rel).write_text("x", encoding="utf-8")
    (root / "skills" / "other").mkdir(parents=True)
    (root / "skills" / "other" / "SKILL.md").write_text("x", encoding="utf-8")
    return proof


_WALKS = (
    "from pathlib import Path\n"
    "HERE = Path(__file__).resolve().parent.parent\n"
    "def test_it():\n"
    "    for p in sorted((HERE / 'docs').rglob('*.md')):\n"
    "        assert p.read_text()\n"
    "    for q in (HERE / 'notes').iterdir():\n"
    "        assert q.read_text()\n"
)


def test_a_read_through_rglob_or_iterdir_over_a_root_names_its_files():
    """Ticket 419c7ef64dad clause 1: a read through a loop over ``<root>.rglob(pat)`` or ``<root>.iterdir()``
    names each file it reaches under that root, with the read's line."""
    with tempfile.TemporaryDirectory() as tmp:
        proof = _walk_repo(Path(tmp).resolve(), _WALKS)
        got = uncovered_reads(proof)
        assert got == {"cairn/tools/thing/docs/a.md": 5, "cairn/tools/thing/notes/b.md": 7}, got


def test_a_read_over_a_list_of_roots_or_a_conditional_names_each_root():
    """Ticket 419c7ef64dad clause 2: the shape a wording sweep uses (measured 2026-12-06 in
    cairn/tools/question's proof, where the reader named none of it): a loop over a literal list
    of roots, each walked by rglob when a directory and read itself when a file."""
    with tempfile.TemporaryDirectory() as tmp:
        body = ("from pathlib import Path\n"
                "REPO = Path(__file__).resolve().parents[4]\n"
                "def test_it():\n"
                "    surfaces = [REPO / 'skills/other', REPO / 'cairn/tools/thing/thing.py']\n"
                "    for base in surfaces:\n"
                "        for p in sorted(base.rglob('*')) if base.is_dir() else [base]:\n"
                "            assert p.read_text()\n")
        proof = _walk_repo(Path(tmp).resolve(), body)
        got = uncovered_reads(proof)
        assert got == {"cairn/tools/thing/thing.py": 7, "skills/other/SKILL.md": 7}, got


def test_a_read_through_os_walk_names_the_files_under_its_root():
    """Ticket 419c7ef64dad clause 3: a read through ``os.walk(<root>)`` names each file under that root."""
    with tempfile.TemporaryDirectory() as tmp:
        body = ("import os\n"
                "HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\n"
                "def test_it():\n"
                "    for dirpath, _dirs, files in os.walk(os.path.join(HERE, 'docs')):\n"
                "        for f in files:\n"
                "            with open(os.path.join(dirpath, f)) as fh:\n"
                "                assert fh.read()\n")
        proof = _walk_repo(Path(tmp).resolve(), body)
        got = uncovered_reads(proof)
        assert got == {"cairn/tools/thing/docs/a.md": 6}, got


def test_a_walked_root_declared_by_a_scans_glob_is_not_named():
    """Ticket 419c7ef64dad clause 4: the same walks, their roots declared by SCANS globs, name nothing."""
    with tempfile.TemporaryDirectory() as tmp:
        body = "SCANS = ['cairn/tools/thing/docs/**', 'cairn/tools/thing/notes/*']\n" + _WALKS
        proof = _walk_repo(Path(tmp).resolve(), body)
        got = uncovered_reads(proof)
        assert got == {}, got


def test_a_name_reused_by_successive_loops_reads_each_loops_root():
    """Ticket f8bd86751cfe clause 1: three loops reuse one name over three roots, and each read names the
    files of the loop around it. Measured 2026-12-06: the binding pass met every loop before any
    read, so all three reads resolved to the last loop's root and the first two roots went unnamed."""
    with tempfile.TemporaryDirectory() as tmp:
        body = ("from pathlib import Path\n"
                "HERE = Path(__file__).resolve().parent.parent\n"
                "def test_it():\n"
                "    for p in sorted((HERE / 'docs').glob('*.md')):\n"
                "        assert p.read_text()\n"
                "    for p in sorted((HERE / 'notes').glob('*.md')):\n"
                "        assert p.read_text()\n"
                "    for p in sorted(HERE.glob('*.py')):\n"
                "        assert p.read_text()\n")
        proof = _walk_repo(Path(tmp).resolve(), body)
        got = uncovered_reads(proof)
        assert got == {"cairn/tools/thing/docs/a.md": 5, "cairn/tools/thing/notes/b.md": 7,
                        "cairn/tools/thing/thing.py": 9, "cairn/tools/thing/__init__.py": 9}, got


def test_a_name_reused_in_a_comprehension_reads_its_own_root():
    """Ticket f8bd86751cfe clause 2: a comprehension that reuses a loop's name reads its own root, and the
    loop's read reads the loop's."""
    with tempfile.TemporaryDirectory() as tmp:
        body = ("from pathlib import Path\n"
                "HERE = Path(__file__).resolve().parent.parent\n"
                "def test_it():\n"
                "    texts = [p.read_text() for p in (HERE / 'docs').glob('*.md')]\n"
                "    for p in (HERE / 'notes').glob('*.md'):\n"
                "        assert p.read_text() and texts\n")
        proof = _walk_repo(Path(tmp).resolve(), body)
        got = uncovered_reads(proof)
        assert got == {"cairn/tools/thing/docs/a.md": 4, "cairn/tools/thing/notes/b.md": 6}, got


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print("PASS", fn.__name__)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", fn.__name__, type(e).__name__, e)
    sys.exit(1 if failed else 0)
