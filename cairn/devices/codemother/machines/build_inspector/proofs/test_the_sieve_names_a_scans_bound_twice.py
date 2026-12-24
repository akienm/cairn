"""Proof for ticket b1a374460d47 — a proof that binds SCANS twice is named by the text-read sieve.

Measured 2026-12-22: bddd50a3d gave two inferenceproxy proofs a second module-level SCANS
binding. Python keeps the last binding and both SCANS readers kept the first, so a declaration
went dead with no word said, and 607be82223f4's PROVED close redded on it after the reseal. The
sieve ``a_proof_declares_what_it_reads_as_text`` now counts the bindings: more than one is a
finding naming the proof and the lines, and none of the globs counts. One tooth per outcome
this component carries:

  1. a scratch proof binding SCANS twice gets a finding naming both lines, and its reads stay
     uncovered (no glob of either binding is credited); one binding reads as before;
  3. no proof under the house's census binds SCANS more than once.

Tooth 1 runs over a scratch repo, marked testing in its name. Tooth 3 reads every proof in the
live house census and counts SCANS bindings by AST on its own, so it cannot pass by the sieve
missing what it was built to see.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_the_sieve_names_a_scans_bound_twice.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"b1a374460d47": {
    "1": "test_a_scans_bound_twice_is_named_and_credits_nothing",
    "3": "test_no_proof_in_the_house_binds_scans_twice",
}}

SIEVE = "a_proof_declares_what_it_reads_as_text"
COMP = "tools/testing_tool"
DATA = f"cairn/{COMP}/data.json"

READS = '''from pathlib import Path
_R = Path(__file__).resolve().parents[4]


def test_reads():
    (_R / "cairn" / "tools" / "testing_tool" / "data.json").read_text()
'''


def _world(proof_source: str) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    root = scratch_dir("testing-scans-bound-twice-")
    files = {
        f"cairn/{COMP}/intention+why.json": "{}",
        f"cairn/{COMP}/tool.py": "X = 1\n",
        f"cairn/{COMP}/data.json": "{}\n",
        f"cairn/{COMP}/validations/test_testing_reads.json": "[]\n",
        f"cairn/{COMP}/proofs/test_testing_reads.py": proof_source,
    }
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


def _found(root: Path) -> list[dict]:
    from cairn.devices.codemother.machines.build_inspector import inspector
    row = {"component": COMP.rsplit("/", 1)[-1], "dir": COMP}
    return inspector.run_sieve(SIEVE, row, root / "cairn" / COMP)


def test_a_scans_bound_twice_is_named_and_credits_nothing():
    twice = READS + f'\nSCANS = ["{DATA}"]\nSCANS = ["{DATA}"]\n'
    found = _found(_world(twice))
    bound = [f for f in found if "scans_lines" in f["values"]]
    assert len(bound) == 1, found
    lines = bound[0]["values"]["scans_lines"]
    assert len(lines) == 2 and lines[0] < lines[1], bound
    assert "test_testing_reads.py" in bound[0]["about"] and "2 times" in bound[0]["about"], bound
    uncovered = [f["values"]["paths"] for f in found if "paths" in f["values"]]
    assert uncovered == [[DATA]], found
    once = READS + f'\nSCANS = ["{DATA}"]\n'
    assert _found(_world(once)) == [], _found(_world(once))
    print(f"two bindings at lines {lines} are named and credit nothing; one binding covers the read")


def _binding_lines(path: Path) -> list[int]:
    """Every module-level SCANS binding in one proof, counted here by AST and not by the sieve,
    so this tooth reds on a house that binds twice whether or not the sieve can see it."""
    import ast
    lines = []
    for n in ast.parse(path.read_text(encoding="utf-8")).body:
        targets = n.targets if isinstance(n, ast.Assign) else (
            [n.target] if isinstance(n, ast.AnnAssign) and n.value is not None else [])
        if any(isinstance(t, ast.Name) and t.id == "SCANS" for t in targets):
            lines.append(n.lineno)
    return lines


def test_no_proof_in_the_house_binds_scans_twice():
    from cairn.tools.orient.orient import device_census
    root = _REPO_ROOT / "cairn"
    twice = []
    for row in device_census(root=root)["measured"]["components"]:
        for proof in sorted((root / row["dir"] / "proofs").glob("*.py")):
            try:
                lines = _binding_lines(proof)
            except (OSError, SyntaxError, ValueError):
                continue   # an unparseable proof is the sieve's own finding, not this tooth's
            if len(lines) > 1:
                twice.append((str(proof.relative_to(_REPO_ROOT)), lines))
    assert twice == [], twice
    print("no proof in the house census binds SCANS more than once")


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
