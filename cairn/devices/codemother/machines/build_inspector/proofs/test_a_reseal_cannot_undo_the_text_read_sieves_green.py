"""Proof for ticket 98800db32c9c — the text-read sieve credits a seal's closure only while that seal holds.

``a_proof_declares_what_it_reads_as_text`` counts a text read as declared when the proof's latest
seal recorded the file in its closure (d6b28bb73a08, orchestrator 2026-12-03). MEASURED 2026-12-22
over 22 seals of inferenceproxy's test_the_proxy_stands_at_its_outline_address: the tracer is
stable, but the credit was read from a seal taken over the proof's OLD bytes. A commit dropped the
charter from the proof's SCANS; before the commit the sieve still credited the old seal, whose
SCANS held the charter, and read green. After the reseal it redded at 607be82223f4's PROVED close.
A green that the next reseal withdraws is a false green a peer leans on (Law 8). One tooth per outcome:

  1. A proof whose bytes changed since its latest seal gets no closure credit from that seal: a
     text read of F that only the stale seal's closure covers is named by the sieve.
  2. A proof unchanged since its latest seal still gets that seal's closure as credit: the same
     read of F is covered and not named.

"Holds" is validation_store's one answer to "has the code moved under this seal?"
(``sealed_fingerprint_now`` recomputes equal to the seal's ``source_fingerprint``). Every tooth
runs over a scratch repo, marked testing in its name; nothing touches the live tree.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_a_reseal_cannot_undo_the_text_read_sieves_green.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"98800db32c9c": {
    "1": "test_a_stale_seal_gives_no_closure_credit",
    "2": "test_a_holding_seal_still_gives_closure_credit",
}}

SIEVE = "a_proof_declares_what_it_reads_as_text"
COMP = "tools/testing_tool"
READS_REL = [f"cairn/{COMP}/data.json", f"cairn/{COMP}/notes/a.md", f"cairn/{COMP}/notes/b.md"]

READS = '''from pathlib import Path
_R = Path(__file__).resolve().parents[4]


def test_reads():
    (_R / "cairn" / "tools" / "testing_tool" / "data.json").read_text()
    for p in sorted((_R / "cairn" / "tools" / "testing_tool" / "notes").glob("*.md")):
        p.read_text()
'''
DECLARED = READS + f'\nSCANS = ["cairn/{COMP}/data.json", "cairn/{COMP}/notes/*.md"]\n'


def _world(proof_source: str) -> Path:
    """A scratch repo with one tool holding a data file, two notes, an empty seal, and
    ``proofs/test_testing_reads.py`` carrying ``proof_source``."""
    from cairn.tools.scratch.scratch import scratch_dir
    root = scratch_dir("testing-a-reseal-cannot-undo-")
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


def _seal(root: Path) -> None:
    """Seal the world's proof as it stands now: a green record whose closure holds the three
    files it reads, fingerprinted by validation_store's own recipe, so it holds until the
    proof's bytes change."""
    from cairn.tools.validation_store.validation_store import sealed_fingerprint_now
    proof = root / "cairn" / COMP / "proofs" / "test_testing_reads.py"
    rec = {"verdict": "green", "evidence": {
        "fingerprint_closure": [f"cairn/{COMP}/proofs/test_testing_reads.py", *READS_REL]}}
    rec["evidence"]["source_fingerprint"] = sealed_fingerprint_now(str(proof), rec)
    (root / "cairn" / COMP / "validations" / "test_testing_reads.json").write_text(json.dumps([rec]))


def _found(root: Path) -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector import inspector
    row = {"component": COMP.rsplit("/", 1)[-1], "dir": COMP}
    return inspector.run_sieve(SIEVE, row, root / "cairn" / COMP)


def test_a_stale_seal_gives_no_closure_credit():
    root = _world(DECLARED)
    _seal(root)
    (root / "cairn" / COMP / "proofs" / "test_testing_reads.py").write_text(READS)
    found = _found(root)
    assert [f["values"]["paths"] for f in found] == [READS_REL], found
    print(f"a seal taken before SCANS was dropped credits nothing: {found[0]['values']['paths']}")


def test_a_holding_seal_still_gives_closure_credit():
    root = _world(READS)
    _seal(root)
    found = _found(root)
    assert found == [], found
    print("a seal over the proof's current bytes still covers what its closure holds")


TEETH = [test_a_stale_seal_gives_no_closure_credit,
         test_a_holding_seal_still_gives_closure_credit]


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
