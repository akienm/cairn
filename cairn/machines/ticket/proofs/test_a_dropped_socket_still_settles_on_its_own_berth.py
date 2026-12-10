"""Proof for ticket 4257e6db8d6a (after 9c466bb5816c) — a ticket whose ask dropped on the wire settles
on its own envelope's berth.

Measured 2026-12-10: Ticket.queueme read the asking envelope's id only from a TimeoutError
(ticket.py, ``except TimeoutError``). A socket reset or closed mid-wait raised a ConnectionError out
of queueme, so the ticket never read the berth its own posted ask went on to earn. Since 9c466bb5816c
the remote bus client carries the id it minted on any transport failure; queueme now reads it there
too, and the match stays exactly c3a97b5e1f08's: only a berth recorded for that id settles the ask.

The world is the one test_a_timed_out_ask_settles_only_on_its_own_requests_berth.py builds: a scratch
tickets store with the live store charter, one fixture plan and state, ``ticket_file._TICKETS``
pointed at it, scratch roots. The participant stands in for the bus and the gate: its ``request``
mints a 32-hex envelope id, a thread acting as the gate writes the berth on a ticket instance of its
own after the wire drops (recording the asking id, or another), and the request raises
ConnectionResetError carrying the asking id as ``envelope_id``, as the bus client does since
9c466bb5816c. Nothing dials; the proof measures only the ticket machine (RULE 1).

  1. a socket dropped mid-wait while a berth for that envelope lands settles passed, and a berth
     another envelope asked for still does not.

    bin/cairn test cairn/machines/ticket/proofs/test_a_dropped_socket_still_settles_on_its_own_berth.py
"""

from __future__ import annotations

import json
import shutil
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "4257e6db8d6a": {
        "1": "test_a_dropped_socket_settles_only_on_its_own_envelopes_berth",
    },
}

_TID = "fixture4257e"
_REPLY_S = 0.2   # the wire drops this long after the ask
_SETTLE_S = 2.0  # how long the ticket reads its own record after the drop
_LATE_S = 0.3    # the gate berths this long after the drop
_WF = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
_LIVE_STORE_CHARTER = _REPO_ROOT.parent / "CairnCommons" / "tickets" / "_charter+why.json"
if not _LIVE_STORE_CHARTER.is_file():
    _LIVE_STORE_CHARTER = Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json"


@contextmanager
def _world():
    import cairn.tools.base.ticket_file as tf
    tmp = scratch_dir("t4257-dropped-socket-")
    store = tmp / "tickets"
    store.mkdir()
    shutil.copy(_LIVE_STORE_CHARTER, store / "_charter+why.json")
    plan = store / f"{_TID}-a-fixture-ticket.json"
    plan.write_text(json.dumps({"id": _TID, "title": "a fixture ticket",
                                "owning_intention": "cairn/machines/ticket/intention+why.json"},
                               indent=2) + "\n")
    tf.state_path(plan).write_text(json.dumps({"workflow_and_state": _WF,
                                               "node_class": "code-seam"}, indent=2) + "\n")
    roots = {k: tmp / k for k in ("repo", "commons", "instance")}
    for p in roots.values():
        p.mkdir()
    saved = tf._TICKETS
    tf._TICKETS = store
    try:
        yield {"tmp": tmp, "store": store, "plan": plan, "roots": roots}
    finally:
        tf._TICKETS = saved
        shutil.rmtree(tmp, ignore_errors=True)


def _ticket(w, settle: float = 0.0):
    from cairn.machines.ticket.ticket import Ticket
    return Ticket(w["plan"], roots=w["roots"], settle=settle)


class _DroppedWire:
    """The bus and the gate in one: ``request`` mints the asking envelope's id, and after
    ``timeout`` the wire drops — a ConnectionResetError carrying that id, as the bus client raises
    it since 9c466bb5816c. ``_LATE_S`` later a thread berths ``berth`` on the gate's own ticket,
    recording the asking id (``mine``) or another envelope's."""

    def __init__(self, w, berth: str, *, mine: bool) -> None:
        self._w, self._berth, self._mine = w, berth, mine
        self.eids: list[str] = []
        self.landed = threading.Event()
        self.gate_error: list[BaseException] = []
        self._threads: list[threading.Thread] = []

    def request(self, *, to, verb="", body=None, timeout=30.0, **kw):
        stage = verb.split("/")[1]
        eid = uuid.uuid4().hex
        self.eids.append(eid)
        request = eid if self._mine else uuid.uuid4().hex

        def gate():
            time.sleep(timeout + _LATE_S)
            try:
                _ticket(self._w).berthed(stage, self._berth, why=f"proof gate berths {stage}",
                                         request=request)
                self.landed.set()
            except BaseException as exc:  # noqa: BLE001 — the tooth reads it
                self.gate_error.append(exc)
        th = threading.Thread(target=gate, daemon=True)
        th.start()
        self._threads.append(th)
        time.sleep(timeout)
        exc = ConnectionResetError(104, "Connection reset by peer")
        exc.envelope_id = eid
        raise exc

    def post(self, **kw):
        return {"id": "post"}

    def join(self) -> None:
        for th in self._threads:
            th.join(10)


def _ask(w, wire, stage="verdict"):
    try:
        return _ticket(w, settle=_SETTLE_S).queueme(stage, participant=wire, timeout=_REPLY_S), None
    except Exception as exc:  # the dropped socket escaping queueme is what is measured
        return None, exc
    finally:
        wire.join()


def test_a_dropped_socket_settles_only_on_its_own_envelopes_berth():
    with _world() as w:
        berth = "/scratch/berths/verdict-this-request.json"
        wire = _DroppedWire(w, berth, mine=True)
        got, exc = _ask(w, wire)
        assert exc is None, (f"a socket dropped mid-wait escaped queueme as {type(exc).__name__}: "
                             f"{exc!r}; the ticket never read its own envelope's berth")
        assert wire.landed.is_set(), f"the gate's berth never landed: {wire.gate_error!r}"
        assert got["queued"] is True and got["reply"].get("passed") is True, (
            f"a berth recorded for the dropped ask's own envelope did not settle it: {got}")
        assert got["reply"].get("berth") == berth, got
    with _world() as w:
        berth = "/scratch/berths/verdict-another-request.json"
        wire = _DroppedWire(w, berth, mine=False)
        got, exc = _ask(w, wire)
        assert exc is None, f"a socket dropped mid-wait escaped queueme: {exc!r}"
        assert wire.landed.is_set(), f"the gate's berth never landed: {wire.gate_error!r}"
        assert _ticket(w).berth("verdict") == berth
        assert got["queued"] is False and got["reply"].get("passed") is not True, (
            f"a dropped ask settled on a berth another envelope asked for: {got}")
    print("ok test_a_dropped_socket_settles_only_on_its_own_envelopes_berth")


def main() -> int:
    failed = 0
    for name in PROVES["4257e6db8d6a"].values():
        try:
            globals()[name]()
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print("PASS" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
