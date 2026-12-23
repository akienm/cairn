"""Proof for ticket d6b28bb73a08 — a proof that reads a repo path as text declares it in SCANS.

76a5e369f7b6 made a proof's SCANS globs count in its seal's fingerprint, but SCANS is opt-in:
measured 2026-12-02, 190 of 909 standing proofs read a repo-anchored path as text and 0 declared
one. The sieve ``a_proof_declares_what_it_reads_as_text`` in build_inspector reads each proof's
AST and reds one whose text read of a repo file no SCANS glob covers and no import brings into
its closure. One tooth per falsifier clause:

  1. a fixture proof that reads a repo-anchored file as text, with no SCANS covering it, reds the
     sieve, naming the proof and the path (a read through a loop over ``.glob`` too);
  2. the same fixture with a SCANS glob covering the path reads green;
  3. a proof reading only a file it imports, only temp, or only a seal reads green; so does a
     read its latest seal's recorded runtime closure already holds (it stales that seal).

Every tooth runs over a scratch repo, marked testing in its name; nothing touches the live tree.
The sieve is reached by name at call time, so a build without it reds every tooth by KeyError
rather than crashing the import.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_proof_declares_what_it_reads_as_text.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"d6b28bb73a08": {
    "1": "test_an_undeclared_text_read_reds_naming_proof_and_path",
    "2": "test_a_scans_glob_covering_the_read_greens",
    "3": "test_an_imported_file_temp_or_a_seal_reads_green",
}}

SIEVE = "a_proof_declares_what_it_reads_as_text"
COMP = "tools/testing_tool"

HEAD = '''from pathlib import Path
_R = Path(__file__).resolve().parents[4]
'''
READS = HEAD + '''
def test_reads():
    text = (_R / "cairn" / "tools" / "testing_tool" / "data.json").read_text()
    for p in sorted((_R / "cairn" / "tools" / "testing_tool" / "notes").glob("*.md")):
        p.read_text()
'''


def _world(proof_source: str) -> Path:
    """A scratch repo with a cairn/ census root: one tool holding a module, a data file, two
    notes, a seal, and ``proofs/test_testing_reads.py`` carrying ``proof_source``."""
    from cairn.tools.scratch.scratch import scratch_dir
    root = scratch_dir("testing-a-proof-declares-what-it-reads-")
    files = {
        f"cairn/{COMP}/intention+why.json": "{}",
        f"cairn/{COMP}/tool.py": "X = 1\n",
        f"cairn/{COMP}/data.json": "{}\n",
        f"cairn/{COMP}/notes/a.md": "a\n",
        f"cairn/{COMP}/notes/b.md": "b\n",
        f"cairn/{COMP}/validations/test_testing_reads.json": "[]\n",
        f"cairn/{COMP}/proofs/test_testing_reads.py": proof_source,
    }
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


def _red(root: Path) -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector import inspector
    row = {"component": COMP.rsplit("/", 1)[-1], "dir": COMP}
    return inspector.run_sieve(SIEVE, row, root / "cairn" / COMP)


def test_an_undeclared_text_read_reds_naming_proof_and_path():
    found = _red(_world(READS))
    assert len(found) == 1, found
    f = found[0]
    assert f["method"] == SIEVE, f
    assert f["values"]["proof"] == "test_testing_reads.py", f
    want = [f"cairn/{COMP}/data.json", f"cairn/{COMP}/notes/a.md", f"cairn/{COMP}/notes/b.md"]
    assert f["values"]["paths"] == want, f
    assert "test_testing_reads.py" in f["about"] and f"cairn/{COMP}/data.json" in f["about"], f
    print(f"red names {f['values']['proof']} and {f['values']['paths']}")


def test_a_scans_glob_covering_the_read_greens():
    covered = READS + f'\nSCANS = ["cairn/{COMP}/data.json", "cairn/{COMP}/notes/*.md"]\n'
    assert _red(_world(covered)) == [], _red(_world(covered))
    half = READS + f'\nSCANS = ["cairn/{COMP}/notes/*.md"]\n'
    left = _red(_world(half))
    assert [x["values"]["paths"] for x in left] == [[f"cairn/{COMP}/data.json"]], left
    print("a covering SCANS greens; a partial one leaves exactly the uncovered path")


def test_an_imported_file_temp_or_a_seal_reads_green():
    imported = HEAD + '''
from cairn.tools.testing_tool import tool

def test_reads():
    (_R / "cairn" / "tools" / "testing_tool" / "tool.py").read_text()
'''
    assert _red(_world(imported)) == [], _red(_world(imported))
    temp = HEAD + '''
from cairn.tools.scratch.scratch import scratch_dir

def test_reads():
    d = scratch_dir("testing-nothing-here-")
    (d / "x.json").write_text("{}")
    (d / "x.json").read_text()
    open(Path("/tmp") / "testing-nothing-here.txt").read()
'''
    assert _red(_world(temp)) == [], _red(_world(temp))
    seal = HEAD + '''
def test_reads():
    (_R / "cairn" / "tools" / "testing_tool" / "validations" / "test_testing_reads.json").read_text()
    with open(_R / "cairn" / "tools" / "testing_tool" / "data.json", "w") as fh:
        fh.write("{}")
'''
    assert _red(_world(seal)) == [], _red(_world(seal))
    closed = _world(READS)
    import json
    v = closed / "cairn" / COMP / "validations" / "test_testing_reads.json"
    from cairn.tools.validation_store.validation_store import sealed_fingerprint_now
    rec = {"evidence": {"fingerprint_closure": [
        f"cairn/{COMP}/proofs/test_testing_reads.py", f"cairn/{COMP}/data.json",
        f"cairn/{COMP}/notes/a.md", f"cairn/{COMP}/notes/b.md"]}}
    # The seal must HOLD over the proof's current bytes to credit its closure (98800db32c9c).
    proof = closed / "cairn" / COMP / "proofs" / "test_testing_reads.py"
    rec["evidence"]["source_fingerprint"] = sealed_fingerprint_now(str(proof), rec)
    v.write_text(json.dumps([rec]))
    assert _red(closed) == [], _red(closed)
    print("an imported file, a temp read, a seal read, a write, and a read the seal's closure "
          "already holds all read green")


TEETH = [test_an_undeclared_text_read_reds_naming_proof_and_path,
         test_a_scans_glob_covering_the_read_greens,
         test_an_imported_file_temp_or_a_seal_reads_green]


def main() -> int:
    failed = 0
    for tooth in TEETH:
        try:
            tooth()
            print(f"  PASS  {tooth.__name__}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            failed += 1
            print(f"  FAIL  {tooth.__name__}: {type(exc).__name__}: {exc}")
    print(f"{len(TEETH) - failed}/{len(TEETH)} green")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
