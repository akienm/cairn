"""Proof: a land names every other component's green seal it leaves stale (ticket 420b962c6080).

MEASURED 2026-12-26, the reason this file exists. a738aabc7bf7 landed a change to
``cairn/devices/codemother/machines/clearance/gate.py``. The pre-commit reseal re-ran only
clearance's own proofs, as Akien's answer of 2026-10-05 says it must ("tool proofs: agreed";
``proofs_touching``). ``cairn/devices/codemother/proofs/test_codemother.py`` measures gate.py
through the door: its sealed ``fingerprint_closure`` names gate.py. Its green went stale
silently and surfaced as a red two tickets later, with a park round-trip between. The same
day bf56adba7e32's gate.py land repeated it (seal 5ca77105b5b2cbb2 -> e1c82224b9e1701b).

The rule a hollow build cannot pass: the reseal door NAMES, without running, every standing
green seal outside the re-run set whose sealed closure names a staged file, and the reseal
prints one STALE line for each.

Teeth:
  1. today's case, over the live census: staging gate.py names test_codemother.py stale,
     and test_codemother.py is not among the proofs the commit re-runs.
  2. a seal whose closure does not name the staged file, a red seal, and a proof already in
     the re-run set are NOT named.
  3. the reseal's printer writes one STALE line per named seal, naming the staged file.

    python3 cairn/devices/tester/proofs/test_a_land_names_the_seals_it_leaves_stale.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.tester import reseal as door  # noqa: E402

PROVES = {"420b962c6080": {
    "1": "test_todays_case_names_test_codemother_stale_when_gate_py_lands",
    "2": "test_a_seal_that_does_not_reach_the_change_is_not_named",
    "3": "test_the_reseal_prints_a_stale_line_per_named_seal",
}}

GATE = "cairn/devices/codemother/machines/clearance/gate.py"
CODEMOTHER = _REPO_ROOT / "cairn/devices/codemother/proofs/test_codemother.py"


def _seal(verdict: str, closure: list[str]) -> dict:
    return {"verdict": verdict, "evidence": {"fingerprint_closure": closure}}


def test_todays_case_names_test_codemother_stale_when_gate_py_lands():
    rows = door.census(_REPO_ROOT)
    ran = door.proofs_touching([GATE], root=_REPO_ROOT, rows=rows)
    assert CODEMOTHER.resolve() not in {Path(p).resolve() for p in ran}, (
        "test_codemother.py is in the re-run set; Akien's 2026-10-05 boundary moved")
    stale = door.proofs_left_stale([GATE], ran, root=_REPO_ROOT, rows=rows)
    named = {Path(s["proof"]).resolve(): s["names"] for s in stale}
    assert CODEMOTHER.resolve() in named, (
        f"a gate.py land left test_codemother.py's seal stale and named nothing: {stale}")
    assert named[CODEMOTHER.resolve()] == [GATE], named[CODEMOTHER.resolve()]


def test_a_seal_that_does_not_reach_the_change_is_not_named():
    base = Path("/nonexistent/scratch-world")
    reaches, elsewhere, red, rerun = (base / f"c{i}/proofs/test_p.py" for i in range(4))
    rows = [
        {"proof": reaches, "component": reaches.parent.parent, "seal": _seal("green", ["a/x.py"])},
        {"proof": elsewhere, "component": elsewhere.parent.parent, "seal": _seal("green", ["a/y.py"])},
        {"proof": red, "component": red.parent.parent, "seal": _seal("red", ["a/x.py"])},
        {"proof": rerun, "component": rerun.parent.parent, "seal": _seal("green", ["a/x.py"])},
    ]
    stale = door.proofs_left_stale(["a/x.py"], [rerun], root=base, rows=rows)
    assert [Path(s["proof"]) for s in stale] == [reaches], stale


def test_the_reseal_prints_a_stale_line_per_named_seal():
    from cairn.devices.tester import cli
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        cli._print_stale([{"proof": CODEMOTHER, "names": [GATE]}])
    lines = [ln for ln in out.getvalue().splitlines() if ln.strip()]
    assert len(lines) == 1 and lines[0].lstrip().startswith("STALE"), lines
    assert "test_codemother.py" in lines[0] and GATE in lines[0], lines


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
