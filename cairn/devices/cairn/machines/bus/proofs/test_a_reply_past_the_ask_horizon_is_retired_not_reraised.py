"""PROOF for ticket 11690e5fab35: a reply whose asker is past the ask horizon is retired, not
re-raised at every bus life.

Measured 2026-12-12 on akiendelllinux: trouble ``mail-commons-client-stood-600s`` stood OPEN
with count 150. One envelope (8a42afd5bf3a4d75afdd4660445b89e1, codemother's 2026-12-04
"queueme reply" to a ``commons_client`` ask, reply_to 0418b7f146c4...) was raised again at
age 739602s. ``report_stood`` remembers what it raised only for one bus life
(``_stood_reported``), and bus.log names 3207 bus starts. So a reply nobody will ever take is
raised again by every new bus. No asker outlives ``ASK_HORIZON_S``: ``hand_over_asks`` does
not carry one past it. A reply standing past the horizon therefore has nobody to deliver it
to, and the bus receipts it ``bus-asker-gave-up`` (the receipt a late reply already gets
inside the horizon).

The teeth, each on its own scratch bus. Every name is ``testing-1169-...``; diagnostics go to
a list, never the live trouble lane:

  1. a reply standing past the ask horizon is receipted ``bus-asker-gave-up`` at the flush,
     and neither this bus life nor the next (a second BusProcess over the same store)
     raises a trouble for it;
  2. a reply standing 700s, inside the horizon, still raises one trouble and stays
     undelivered (the 600s report is unchanged);
  3. mail that is NOT a reply and stands past the horizon still raises: it has no asker to
     have given up, so nothing is retired silently.

    python3 cairn/devices/cairn/machines/bus/proofs/test_a_reply_past_the_ask_horizon_is_retired_not_reraised.py
"""
from __future__ import annotations

import contextlib
import sys
from datetime import datetime, timedelta
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.cairn.machines.bus.bus import ASK_HORIZON_S, BusDevice  # noqa: E402
from cairn.devices.cairn.machines.bus.server import BusProcess  # noqa: E402

PROVES = {"11690e5fab35": {
    "1": "a_reply_past_the_horizon_is_retired_and_never_reraised",
    "2": "a_reply_inside_the_horizon_still_raises",
    "3": "mail_that_is_no_reply_still_raises_past_the_horizon",
}}

_SCRATCH = contextlib.ExitStack()
PASS = 0
FAIL = 0
_ASKER = "testing-1169-asker"
_PAST = int(ASK_HORIZON_S) + 3600


class _Inbox:
    def __init__(self) -> None:
        self.records: list[dict] = []

    def receive_diagnostic(self, record: dict) -> None:
        self.records.append(record)

    def stood(self, envelope_id: str) -> list[dict]:
        return [r for r in self.records
                if r.get("gate") == "raise_trouble" and envelope_id in repr(r)]


def _rig():
    bus = _SCRATCH.enter_context(BusDevice.scratch("bus_1169"))
    inbox = _Inbox()
    bus.set_diagnostic_receiver(inbox)
    return bus, inbox


def _post(bus, *, age_s: int, reply: bool) -> dict:
    env = bus.post(sender="testing-1169-answerer", to=_ASKER, channel="personal",
                   why="testing-1169 mail nobody took",
                   reply_to="testing-1169-request-id" if reply else None)
    env["date"] = (datetime.now() - timedelta(seconds=age_s)).isoformat(timespec="seconds")
    return env


def _waiting(bus, envelope_id: str) -> bool:
    return envelope_id in {e["id"] for e in bus.undelivered(to=_ASKER, limit=1000)}


def a_reply_past_the_horizon_is_retired_and_never_reraised():
    bus, inbox = _rig()
    env = _post(bus, age_s=_PAST, reply=True)
    BusProcess(bus).answer({"op": "flush"}, in_process=True)
    # Read the receipt before the next flush: a flush commits the ring and empties it.
    by = [r.get("by") for r in list(bus._ring_receipts) if r.get("envelope") == env["id"]]
    BusProcess(bus).answer({"op": "flush"}, in_process=True)
    raised = inbox.stood(env["id"])
    assert not raised, (
        f"a reply {_PAST}s old (past the {int(ASK_HORIZON_S)}s ask horizon) was raised "
        f"{len(raised)} time(s) over two bus lives")
    assert not _waiting(bus, env["id"]), "the reply past the horizon still stands undelivered"
    assert by == ["bus-asker-gave-up"], f"expected one bus-asker-gave-up receipt, got {by}"


def a_reply_inside_the_horizon_still_raises():
    bus, inbox = _rig()
    env = _post(bus, age_s=700, reply=True)
    BusProcess(bus).answer({"op": "flush"}, in_process=True)
    assert len(inbox.stood(env["id"])) == 1, (
        f"a reply 700s old raised {len(inbox.stood(env['id']))} troubles, expected 1")
    assert _waiting(bus, env["id"]), "the report receipted a reply inside the horizon"


def mail_that_is_no_reply_still_raises_past_the_horizon():
    bus, inbox = _rig()
    env = _post(bus, age_s=_PAST, reply=False)
    BusProcess(bus).answer({"op": "flush"}, in_process=True)
    assert len(inbox.stood(env["id"])) == 1, (
        f"mail with no reply_to, {_PAST}s old, raised {len(inbox.stood(env['id']))} "
        "troubles, expected 1")
    assert _waiting(bus, env["id"]), "mail with no asker was retired silently"


TEETH = [a_reply_past_the_horizon_is_retired_and_never_reraised,
         a_reply_inside_the_horizon_still_raises,
         mail_that_is_no_reply_still_raises_past_the_horizon]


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
