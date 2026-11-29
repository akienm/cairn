"""PROOF for ticket 5b1d0e7c2a94 (child of 210aaaff9723): a bus request that times out names its
whole envelope id.

Measured 2026-11-29 on akiendelllinux: 3f544e08a783's verdict ask timed out at 890 s and its ticket
settled on a berth an EARLIER ask wrote, because a timed-out asker could not name its own request.
bus.request mints the envelope id inside itself, and its TimeoutError named only ``eid[:8]``.

The world. A bare scratch bus has a target wired by ``wire_delivery`` that records each envelope
it receives and never replies. The asker is unwired. The ask runs on a daemon thread with a join
bound, so a red cannot hang the proof.

  1. THE TIMEOUT CARRIES THE ID: the TimeoutError's ``envelope_id`` is the 32-hex id of the
     envelope the target received.
  2. THE MESSAGE NAMES THE WHOLE ID: the message carries that same id right after
     'no reply to envelope ', so a re-raise from the message alone recovers it.

Requires Postgres; every bus rides BusDevice.scratch and drops at close.

    bin/cairn test cairn/devices/cairn/machines/bus/proofs/test_a_request_timeout_names_its_whole_envelope_id.py
"""

from __future__ import annotations

import contextlib
import re
import sys
import threading
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"5b1d0e7c2a94": {
    "1": "the_timeout_carries_the_envelope_id_the_target_received",
    "2": "the_message_names_the_whole_envelope_id",
}}

TIMEOUT = 0.5
_SCRATCH = contextlib.ExitStack()
PASS = 0
FAIL = 0


def _timed_out(n: int) -> tuple[BaseException | None, list[str]]:
    """Ask a target that never replies; returns what request() raised and the ids it received."""
    from cairn.devices.cairn.machines.bus.bus import BusDevice
    bus = _SCRATCH.enter_context(BusDevice.scratch("bus_rteid"))
    target, asker = f"testing-mute-{n}", f"testing-asker-{n}"
    got: list[str] = []
    bus.wire_delivery(target, lambda envelope: got.append(envelope["id"]))
    out: dict = {}

    def call():
        try:
            out["reply"] = bus.request(sender=asker, to=target, verb="run",
                                       why="testing-5b1d0e7c2a94 the ask", timeout=TIMEOUT)
        except BaseException as exc:  # noqa: BLE001 — the proof reads it
            out["raised"] = exc
    th = threading.Thread(target=call, daemon=True)
    th.start()
    th.join(TIMEOUT + 10)
    assert "reply" not in out, f"a target that never replies answered: {out['reply']!r}"
    raised = out.get("raised")
    assert isinstance(raised, TimeoutError), f"request() gave {raised!r}, not a TimeoutError"
    assert len(got) == 1 and re.fullmatch(r"[0-9a-f]{32}", got[0]), got
    return raised, got


def the_timeout_carries_the_envelope_id_the_target_received():
    raised, got = _timed_out(1)
    assert getattr(raised, "envelope_id", None) == got[0], (
        f"the TimeoutError carries envelope_id={getattr(raised, 'envelope_id', None)!r}; "
        f"the target received {got[0]!r}")


def the_message_names_the_whole_envelope_id():
    raised, got = _timed_out(2)
    m = re.search(r"no reply to envelope ([0-9a-f]{32})\b", str(raised))
    assert m and m.group(1) == got[0], f"the message {str(raised)!r} does not name {got[0]!r}"


TEETH = [the_timeout_carries_the_envelope_id_the_target_received,
         the_message_names_the_whole_envelope_id]


def _tooth(fn):
    global PASS, FAIL
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 — a proof reports, never hides
        FAIL += 1
        print(f"  RED   {fn.__name__}: {type(exc).__name__}: {exc}")
    else:
        PASS += 1
        print(f"  green {fn.__name__}")


if __name__ == "__main__":
    try:
        for fn in TEETH:
            _tooth(fn)
    finally:
        _SCRATCH.close()
    print(f"{PASS} passed, {FAIL} failed out of {PASS + FAIL}")
    sys.exit(1 if FAIL else 0)
