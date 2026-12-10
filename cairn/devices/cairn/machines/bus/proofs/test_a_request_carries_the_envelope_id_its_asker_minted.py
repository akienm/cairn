"""PROOF for ticket 05c2040ca4fe (child of 3ce80846870f): bus.request takes the envelope id its
asker minted.

Measured 2026-12-10: bus.request minted the envelope id inside itself (eid = uuid4().hex) and took
none from its caller, so a remote asker whose socket reset or closed mid-wait never knew which
request it had sent, and its ticket could settle on nothing (a3ac9282bdfa, 2026-12-09).

The world. A bare scratch bus. One target, wired by ``wire_delivery``, records each envelope it
receives and either answers it (a reply posted with reply_to set to the envelope's id) or stays
mute. The asker is unwired. Every ask runs on a daemon thread with a join bound, so a red cannot
hang the proof.

  1. a request given a well-formed caller-minted id posts under exactly that id: the target
     receives that id, an answered ask's reply carries it as reply_to, and a timed-out ask's
     TimeoutError carries it as envelope_id.
  2. a request given a malformed id (not 32 lowercase hex) is refused with ValueError naming the
     id, and nothing is posted.
  3. a request given an id the bus already holds is refused with ValueError naming the id, and
     nothing is posted.
  4. a request given no id mints one as before: 32 hex, distinct per request.

Requires Postgres; every bus rides BusDevice.scratch and drops at close.

    bin/cairn test cairn/devices/cairn/machines/bus/proofs/test_a_request_carries_the_envelope_id_its_asker_minted.py
"""

from __future__ import annotations

import contextlib
import re
import sys
import threading
import uuid
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"05c2040ca4fe": {
    "1": "a_given_id_is_the_envelopes_id_its_reply_and_its_timeout",
    "2": "a_malformed_id_is_refused_and_nothing_is_posted",
    "3": "an_id_the_bus_already_holds_is_refused_and_nothing_is_posted",
    "4": "no_id_given_mints_a_distinct_one_as_before",
}}

TIMEOUT = 0.5
_SCRATCH = contextlib.ExitStack()
PASS = 0
FAIL = 0


def _rig(n: int, *, answers: bool):
    """A scratch bus and a target wired to record each envelope it receives (and answer it if
    ``answers``). Returns (bus, target, asker, the ids the target received)."""
    from cairn.devices.cairn.machines.bus.bus import BusDevice
    bus = _SCRATCH.enter_context(BusDevice.scratch("bus_rmid"))
    target, asker = f"testing-target-{n}", f"testing-asker-{n}"
    got: list[str] = []

    def deliver(envelope):
        got.append(envelope["id"])
        if answers:
            bus.post(sender=target, to=asker, channel="personal", verb="answer",
                     why="testing-05c2040ca4fe the answer", body={"ok": True},
                     reply_to=envelope["id"])
    bus.wire_delivery(target, deliver)
    return bus, target, asker, got


def _ask(bus, target, asker, **kwargs) -> dict:
    """One request on a daemon thread; returns {"reply": ...} or {"raised": ...}."""
    out: dict = {}

    def call():
        try:
            out["reply"] = bus.request(sender=asker, to=target, verb="run",
                                       why="testing-05c2040ca4fe the ask", timeout=TIMEOUT,
                                       **kwargs)
        except BaseException as exc:  # noqa: BLE001 — the proof reads it
            out["raised"] = exc
    th = threading.Thread(target=call, daemon=True)
    th.start()
    th.join(TIMEOUT + 10)
    assert out, "the request neither answered nor raised inside its bound"
    return out


def a_given_id_is_the_envelopes_id_its_reply_and_its_timeout():
    bus, target, asker, got = _rig(1, answers=True)
    minted = uuid.uuid4().hex
    out = _ask(bus, target, asker, envelope_id=minted)
    assert "reply" in out, f"an answered ask given an id raised {out.get('raised')!r}"
    assert got == [minted], f"the target received {got!r}, not the asker's id {minted!r}"
    assert out["reply"].get("reply_to") == minted, (
        f"the reply carries reply_to={out['reply'].get('reply_to')!r}, not {minted!r}")
    bus, target, asker, got = _rig(11, answers=False)
    minted = uuid.uuid4().hex
    out = _ask(bus, target, asker, envelope_id=minted)
    raised = out.get("raised")
    assert isinstance(raised, TimeoutError), f"a mute target's ask gave {out!r}, not a TimeoutError"
    assert got == [minted], f"the target received {got!r}, not the asker's id {minted!r}"
    assert getattr(raised, "envelope_id", None) == minted, (
        f"the TimeoutError carries envelope_id={getattr(raised, 'envelope_id', None)!r}, "
        f"not {minted!r}")
    assert f"no reply to envelope {minted}" in str(raised), str(raised)


def a_malformed_id_is_refused_and_nothing_is_posted():
    for i, bad in enumerate(["F" * 32, "abc", uuid.uuid4().hex + "0", "g" * 32]):
        bus, target, asker, got = _rig(20 + i, answers=True)
        out = _ask(bus, target, asker, envelope_id=bad)
        raised = out.get("raised")
        assert isinstance(raised, ValueError), f"id {bad!r} gave {out!r}, not a ValueError"
        assert repr(bad) in str(raised) or bad in str(raised), (
            f"the refusal {str(raised)!r} does not name the id {bad!r}")
        assert got == [], f"id {bad!r} was refused yet the target received {got!r}"
        assert bus.count(to=target) == 0, f"id {bad!r} was refused yet the bus holds mail to it"


def an_id_the_bus_already_holds_is_refused_and_nothing_is_posted():
    bus, target, asker, got = _rig(3, answers=True)
    minted = uuid.uuid4().hex
    first = _ask(bus, target, asker, envelope_id=minted)
    assert "reply" in first, f"the first ask under {minted} raised {first.get('raised')!r}"
    held = bus.count(to=target)
    again = _ask(bus, target, asker, envelope_id=minted)
    raised = again.get("raised")
    assert isinstance(raised, ValueError), f"a second ask under {minted} gave {again!r}"
    assert minted in str(raised), f"the refusal {str(raised)!r} does not name {minted}"
    assert got == [minted], f"the target received {got!r}: the refused ask was posted"
    assert bus.count(to=target) == held, "the refused ask added mail to the bus"


def no_id_given_mints_a_distinct_one_as_before():
    bus, target, asker, got = _rig(4, answers=True)
    replies = [_ask(bus, target, asker) for _ in range(2)]
    assert all("reply" in r for r in replies), replies
    assert len(got) == 2 and all(re.fullmatch(r"[0-9a-f]{32}", g) for g in got), got
    assert got[0] != got[1], f"two asks minted the same id {got[0]}"
    assert [r["reply"].get("reply_to") for r in replies] == got, (replies, got)


TEETH = [a_given_id_is_the_envelopes_id_its_reply_and_its_timeout,
         a_malformed_id_is_refused_and_nothing_is_posted,
         an_id_the_bus_already_holds_is_refused_and_nothing_is_posted,
         no_id_given_mints_a_distinct_one_as_before]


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
