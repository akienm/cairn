"""Proof: hollow reads the plan's outcomes when no chart decompose berth claims the ticket
(ticket 81cf5c78799b).

bf742e22957d (PROVED 2026-12-15) took the chart lane off the BUILDME entry gate, and Akien
scrapped the prebuild chart steps. ``hollow.writes_to`` still read ONLY a decompose berth, so a
ticket built without a chart reached PROVEME and its hollow run raised "names no decompose
berth". Measured 2026-12-16 on c713aade2516, 69e48109b261 and b3bbf02c852a (F1): each needed a
chart drafted by hand only so the hollow could find its writes. The plan is outcomes (outline
9.3.5.1.2.1), and each outcome carries ``writes_to`` — the claim the hollow checks.

  1. no decompose berth: writes_to returns every outcome's writes_to, in outcome order, deduped.
  2. no decompose berth and no outcome names a write: HollowUnmeasurable naming both sources.
  3. approval: a proofs-only build whose skipped files an outcome's writes_to names is
     approved by the plan, with no top-level writes_to; a file no outcome names is not.

The subject is bound at call time, so the hollow reading of this proof reds by tooth.
    python3 cairn/devices/tester/proofs/test_hollow_reads_the_plan_outcomes_when_no_chart.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {"81cf5c78799b": {
    "1": "test_no_decompose_berth_reads_every_outcome_writes_to_in_order",
    "2": "test_no_berth_and_no_outcome_write_is_unmeasurable_naming_both",
    "3": "test_the_outcomes_approve_a_proofs_only_build",
}, "b19e287d0989": {
    "1": "test_the_tester_reads_the_plan_through_the_one_reader",
}}

ID = "81cff1x7e0aa"
SRC = "cairn/x/x.py"
PROOF = "cairn/x/proofs/test_x.py"
OTHER = "cairn/x/proofs/test_y.py"


def _ticket(outcomes, **extra) -> dict:
    return {"id": ID, "outcomes": outcomes, **extra}


def test_no_decompose_berth_reads_every_outcome_writes_to_in_order():
    from cairn.devices.tester.hollow import writes_to
    t = _ticket([{"n": 1, "claim": "a", "writes_to": [SRC, PROOF]},
                 {"n": 2, "claim": "b", "writes_to": [PROOF, OTHER]}])
    with tempfile.TemporaryDirectory() as berths:  # an empty berth store: nothing claims ID
        got = writes_to(t, berths_root=Path(berths))
    assert got == [SRC, PROOF, OTHER], got


def test_no_berth_and_no_outcome_write_is_unmeasurable_naming_both():
    from cairn.devices.tester.hollow import HollowUnmeasurable, writes_to
    t = _ticket([{"n": 1, "claim": "a", "writes_to": []}])
    with tempfile.TemporaryDirectory() as berths:
        try:
            writes_to(t, berths_root=Path(berths))
        except HollowUnmeasurable as e:
            msg = str(e)
        else:
            raise AssertionError("a ticket naming no write anywhere was measured")
    assert "decompose" in msg and "outcome" in msg, msg


def test_the_outcomes_approve_a_proofs_only_build():
    from cairn.devices.tester.hollow import approval
    t = _ticket([{"n": 1, "claim": "a", "writes_to": [PROOF]}])
    assert "writes_to" not in t
    assert approval(t, [PROOF]) == "plan", approval(t, [PROOF])
    assert approval(t, [PROOF, OTHER]) is None
    # the top-level field still approves, as before (ticket bf1cd5d79805)
    assert approval({"id": ID, "writes_to": [OTHER]}, [OTHER]) == "plan"


def test_the_tester_reads_the_plan_through_the_one_reader():
    """Ticket b19e287d0989: the sealer reads the plan through cairn/tools/plan_writes, the reader
    clearance uses, so the two cannot diverge again (cause 4877ec2b6cfb). With the tool's
    readers replaced, hollow follows the tool, not a copy of its own."""
    from cairn.tools.plan_writes import plan_writes
    from cairn.devices.tester.hollow import approval, writes_to
    t = _ticket([{"n": 1, "claim": "a", "writes_to": [PROOF]}])
    saved = (plan_writes.of, plan_writes.of_outcomes)
    plan_writes.of = lambda ticket: [OTHER]
    plan_writes.of_outcomes = lambda ticket: [SRC, OTHER]
    try:
        assert approval(t, [OTHER]) == "plan", approval(t, [OTHER])
        assert approval(t, [PROOF]) is None, approval(t, [PROOF])
        with tempfile.TemporaryDirectory() as berths:
            got = writes_to(t, berths_root=Path(berths))
        assert got == [SRC, OTHER], got
    finally:
        plan_writes.of, plan_writes.of_outcomes = saved


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
