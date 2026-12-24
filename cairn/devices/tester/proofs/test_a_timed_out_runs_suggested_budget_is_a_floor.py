"""Proof for ticket 4d1f9c9f5b55: a timed-out run's suggested budget says it is a floor.

Ruled 2026-12-24 by the orchestrator while passing facc427a5070's rung 4: a timed-out wall is the
kill time, not a measurement, so the budget suggested from it (1.5x the wall, rounded up to 10 s)
is a lower bound. facc427a5070 gave both verdicts one rule and one wording, so a timeout's
suggestion read as a measured size.

  1. device.over_budget marks a TIMEOUT floor: True and a completed run past its budget
     floor: False, its suggested_budget rule unchanged;
  2. the reseal door's trouble for a timed-out proof says 'at least <suggested>s', the timed-out
     mark's own suggested_budget.

Tooth 2 runs the fixture of test_the_reseal_door_names_a_wall_past_its_budget.py (borrowed by
path at call time, never edited): a proof declaring PROOF_TIMEOUT_S = 1 that sleeps 30 s.

    bin/cairn test cairn/devices/tester/proofs/test_a_timed_out_runs_suggested_budget_is_a_floor.py
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"4d1f9c9f5b55": {
    "1": "test_a_timeout_mark_is_a_floor_and_a_completed_one_is_not",
    "2": "test_the_timeout_trouble_says_at_least_the_suggested_budget",
}}

_HERE = Path(__file__).resolve().parent


def _facc():
    spec = importlib.util.spec_from_file_location(
        "tester_wall_past_budget_harness_4d1f",
        _HERE / "test_the_reseal_door_names_a_wall_past_its_budget.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _suggested(wall: float) -> int:
    return int(math.ceil(wall * 1.5 / 10.0)) * 10


def test_a_timeout_mark_is_a_floor_and_a_completed_one_is_not():
    from cairn.devices.tester import device
    timed = device.over_budget(1.04, 1, 1, device.TIMEOUT)
    assert isinstance(timed, dict) and timed.get("floor") is True, timed
    assert timed.get("suggested_budget") == _suggested(1.04), timed
    done = device.over_budget(200.0, 120, None, device.GREEN)
    assert isinstance(done, dict) and done.get("floor") is False, done
    assert done.get("suggested_budget") == _suggested(200.0), done


def test_the_timeout_trouble_says_at_least_the_suggested_budget():
    from cairn.devices.tester import reseal as door
    h = _facc()
    proof = h._fixture("cairn-4d1f-2-", "PROOF_TIMEOUT_S = 1\n" + h._SLEEPS_30)
    raiser = h._Raiser()
    with h._store(proof.parents[2] / "notices"):
        out = door.reseal(proof, raiser=raiser, timeout=120)
    assert out.get("outcome") == "timeout", out
    mark = out.get("over_budget")
    assert isinstance(mark, dict) and mark.get("floor") is True, mark
    filed = [r for r in raiser.raised if (r.get("detail") or {}).get("over_budget")]
    assert filed, f"no timeout trouble carried the mark: {raiser.raised}"
    want = f"at least {mark['suggested_budget']}s"
    assert want in filed[0]["why"], (want, filed[0]["why"])


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
