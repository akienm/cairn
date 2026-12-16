"""Proof for ticket 6e39b0ae47eb, outcome 4: a clearance that queued the ask is not a refusal.

Outline 19.8 (Akien, open-a7512c680eee): a busy gate queues, it does not refuse. When clearance
parks a BUILDME behind another ticket's red-first proof it answers at once ``{accepted: true,
queued: true, behind: [ids], park: <path>}`` and crosses the ticket in turn when those tickets
reach PROVED. sail.py cross used to read any reply without a ``workflow`` as a refusal and exit 1.

  4. sail.py cross reading a queued reply with behind set prints 'queued behind <ids>' and the
     park file's path, says nothing of a refusal, and exits 0; a reply refusing the same ticket
     still exits 1 (the guard: queued is read only when behind is set).

The teeth run in the scratch world of test_sail_queues_the_ticket_at_codemothers_gates.py,
borrowed by path at call time, with its recording bus scripted to the gate's reply.

    bin/cairn test cairn/devices/cc/proofs/test_a_queued_clearance_is_not_a_refusal.py
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "6e39b0ae47eb": {
        "4": "test_a_queued_reply_with_behind_set_exits_0_and_names_the_wait",
    },
}

_HERE = Path(__file__).resolve().parent
_BEHIND = ["0000feedbeef", "0000cafef00d"]
_PARK = "/scratch/instance/devices/codemother/0/machines/clearance/parked/fixture91a2a.json"


def _harness():
    spec = importlib.util.spec_from_file_location(
        "cc_sail_gates_harness_6e39", _HERE / "test_sail_queues_the_ticket_at_codemothers_gates.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_queued_reply_with_behind_set_exits_0_and_names_the_wait():
    h = _harness()
    sail = h._sail()
    with h._world("TICKETME") as w:
        bus = h._Bus([{"body": {"accepted": True, "queued": True, "behind": list(_BEHIND),
                                "park": _PARK, "target": "BUILDME", "ticket": h._TID,
                                "reason": f"waits for {_BEHIND[0]} to reach PROVED"}}])
        said, out = h._quiet()
        rc = sail.cross(h._TID, participant=sail.Asker(bus), tickets_dir=w["store"], out=out, err=out)
        assert rc == 0, f"a queued clearance reply exited {rc}, not 0: {said}"
        line = " ".join(said)
        assert f"queued behind {', '.join(_BEHIND)}" in line, f"no 'queued behind <ids>' line: {said}"
        assert _PARK in line, f"the park file's path is not printed: {said}"
        assert "refused" not in line, f"a queued reply was said as a refusal: {said}"
    with h._world("TICKETME") as w:
        bus = h._Bus([{"body": {"accepted": False, "target": "BUILDME",
                                "reason": "EntryGateRed: the fixture refuses"}}])
        said, out = h._quiet()
        rc = sail.cross(h._TID, participant=sail.Asker(bus), tickets_dir=w["store"], out=out, err=out)
        assert rc == 1 and any("refused" in s for s in said), (
            f"a refusing clearance no longer reads as refused: rc={rc} {said}")


if __name__ == "__main__":
    failed = 0
    for _name, _fn in list(globals().items()):
        if _name.startswith("test_") and callable(_fn):
            try:
                _fn()
                print(f"PASS {_name}")
            except Exception as exc:  # noqa: BLE001 — every tooth reports, red or raising
                failed += 1
                print(f"FAIL {_name}: {type(exc).__name__}: {exc}")
    sys.exit(1 if failed else 0)
