"""Proof for ticket b1a374460d47 — the tester refuses a SCANS bound twice, by name.

Measured 2026-12-22: bddd50a3d gave two inferenceproxy proofs a second module-level SCANS
binding. Python keeps the last binding and ``read_scans`` kept the first, so the seal recorded a
declaration the module itself no longer held, and nothing said so. ``read_scans`` now counts the
bindings and refuses the whole SCANS when there is more than one, naming the count and the lines,
so the run says it rather than choosing one. One tooth, outcome 2:

  2. a proof binding SCANS twice reads as no globs and one refusal naming "SCANS bound 2 times"
     and both lines; the same proof with one binding reads as before.

The fixture is a scratch file, marked testing in its name, read by AST and never imported.

    bin/cairn test cairn/devices/tester/proofs/test_a_scans_bound_twice_is_refused.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"b1a374460d47": {"2": "test_a_scans_bound_twice_reads_as_one_refusal"}}

# A file that exists in every checkout, so a single binding keeps it.
_GLOB = "cairn/devices/tester/device.py"


def test_a_scans_bound_twice_reads_as_one_refusal():
    from cairn.devices.tester.device import read_scans
    from cairn.tools.scratch.scratch import scratch_dir
    p = scratch_dir("testing-scans-bound-twice-") / "test_testing_fixture.py"
    p.write_text(f'X = 1\nSCANS = ["{_GLOB}"]\nY = 2\nSCANS = ["{_GLOB}"]\n')
    kept, refused = read_scans(p)
    assert kept is None, (kept, refused)
    assert len(refused) == 1 and refused[0]["glob"] == "SCANS", refused
    why = refused[0]["why"]
    assert "SCANS bound 2 times" in why and "2" in why and "4" in why, why
    p.write_text(f'X = 1\nSCANS = ["{_GLOB}"]\n')
    assert read_scans(p) == ([_GLOB], []), read_scans(p)
    print(f"two bindings refused whole: {why}; one binding keeps {_GLOB}")


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
