"""Proof for ticket c709647fa594 — sail's clearance wait outlasts a measured clearance, and a wait
that still runs out says the clearance is still running, naming its envelope.

Measured 2026-12-17 (akienasus_cc_0): sail printed 'clearance did not answer e4b145028ce4 within
120s' and the PROVED crossing committed 200 s after the ask. Measured 2026-12-28: ac11e4b7d81e's
PROVED clearance answered about 220 s after its ask, twice (envelope 957df16b asked 15:18:18Z,
reply posted 15:21:58Z and receipted bus-asker-gave-up); the cursor never moved and close.sh
returned rc 3 each time. The gate is a deferred FIFO, so a caller's wait includes the crossings
queued ahead of it: the bound is the bus's (890 s, the one CHART_TIMEOUT_S, VERDICT_TIMEOUT_S and
commons_client already hold), not one crossing's.

1. a clearance whose answer arrives 130 s after the ask (past the old 120 s, inside the bus's
   bound) is HEARD: cross() hands queueme a wait of at least 890 s, prints the gate's workflow and
   returns 0. The stub bus answers only when the wait it is handed reaches the answer's arrival,
   and raises the bus's own TimeoutError otherwise, so the 130 s costs no wall time;
2. a clearance whose wait still runs out makes cross() say 'still running', naming the ticket and
   the whole 32-hex envelope id the bus said, return 3, and say neither 'did not answer' nor
   'refused'.

Both teeth run in the scratch world of test_sail_queues_the_ticket_at_codemothers_gates.py
(borrowed by path at call time).

    python3 cairn/devices/cc/proofs/test_a_clearance_wait_outlasts_a_measured_clearance.py   # exit 0 = green
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "c709647fa594": {
        "1": "test_a_clearance_answering_at_130_s_is_heard",
        "2": "test_a_wait_that_still_runs_out_says_still_running_and_names_its_envelope",
    },
}

_HERE = Path(__file__).resolve().parent
_ANSWERS_AT_S = 130.0  # past the old 120 s wait, inside the bus's 890 s bound
_BUS_BOUND_S = 890.0
_ENVELOPE = "957df16b0c1d4e2fa3b4c5d6e7f8a9b0"
_CROSSED = "code-seam@v2: THINKME -> TICKETME -> BUILDME -> PROVEME -> [PROVED]"


def _harness():
    spec = importlib.util.spec_from_file_location(
        "cc_sail_gates_harness", _HERE / "test_sail_queues_the_ticket_at_codemothers_gates.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _LateBus:
    """A bus whose clearance answers ``answers_at`` seconds after the ask: heard by an asker that
    waits at least that long, and otherwise the bus's own TimeoutError, carrying the envelope id
    the way Bus.request says it (cairn/devices/cairn/machines/bus/bus.py, ticket 5b1d0e7c2a94)."""

    def __init__(self, answers_at: float):
        self.answers_at = answers_at
        self.timeouts: list = []

    def request(self, **kw):
        timeout = kw.get("timeout")
        self.timeouts.append(timeout)
        if timeout is not None and timeout >= self.answers_at:
            return {"body": {"accepted": True, "workflow": _CROSSED, "target": "PROVED",
                             "stale": []}}
        exc = TimeoutError(f"no reply to envelope {_ENVELOPE} from codemother within "
                           f"{timeout}s — the target did not reply (CP1: loud, not empty)")
        exc.envelope_id = _ENVELOPE
        raise exc

    def post(self, **kw):
        return {"id": "post-1"}


def test_a_clearance_answering_at_130_s_is_heard():
    h = _harness()
    sail = h._sail()
    with h._world("PROVEME") as w:
        bus = _LateBus(_ANSWERS_AT_S)
        said, out = h._quiet()
        rc = sail.cross(h._TID, participant=sail.Asker(bus), tickets_dir=w["store"],
                        out=out, err=out)
    assert bus.timeouts and bus.timeouts[0] >= _BUS_BOUND_S, (
        f"cross() handed clearance a wait of {bus.timeouts}, under the bus's {_BUS_BOUND_S} s")
    assert rc == 0, f"rc={rc}: a clearance answering at {_ANSWERS_AT_S} s was not heard: {said}"
    assert any(_CROSSED in s for s in said), said


def test_a_wait_that_still_runs_out_says_still_running_and_names_its_envelope():
    h = _harness()
    sail = h._sail()
    with h._world("PROVEME") as w:
        bus = _LateBus(float("inf"))
        said, out = h._quiet()
        rc = sail.cross(h._TID, participant=sail.Asker(bus), tickets_dir=w["store"],
                        out=out, err=out)
    assert rc == 3, f"rc={rc}: {said}"
    told = [s for s in said if "still running" in s]
    assert told, f"no 'still running' said: {said}"
    assert any(h._TID in s and _ENVELOPE in s for s in told), (
        f"'still running' names neither the ticket {h._TID} and the envelope {_ENVELOPE}: {told}")
    assert not any("did not answer" in s for s in said), said
    assert not any("refused" in s for s in said), said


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
