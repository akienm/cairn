"""The proof_reads tool names each repo file a proof reads as text and declares nowhere, measured
over a scratch repo, never over the live one.

Three teeth, one per clause of the ticket that moved the reader here from build_inspector's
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
    "83fb22369c2d": {"1": "test_a_read_through_a_local_name_inside_a_def_is_named"}}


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
