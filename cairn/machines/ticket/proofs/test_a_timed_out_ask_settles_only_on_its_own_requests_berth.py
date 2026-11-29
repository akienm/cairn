"""Proof for ticket c3a97b5e1f08 (child of 210aaaff9723) — a ticket whose ask timed out settles only
on the berth its own envelope asked for.

Measured 2026-11-29 on akiendelllinux: 3f544e08a783's verdict ask at 03:47:26 timed out at 890 s,
and ``Ticket._settled`` settled at 04:02:25 on berth 98becbc9a7f6, which an EARLIER ask (02:52:52)
wrote; its own request's berth 18d3b73ab670 landed at 04:38:29, after PROVED. ``_settled`` took any
berth that differed from the one noted before the ask. Now the gate's berth carries the id of the
envelope that asked (``Ticket.berthed(..., request=)``), the timeout names its own envelope
(``envelope_id``, children 5b1d0e7c2a94 and 8e3f61a0d25b), and the two must match.

The world is the one test_a_ticket_waits_on_its_berth_past_the_reply_timeout.py builds: a scratch
tickets store with the live store charter, one fixture plan and state, ``ticket_file._TICKETS``
pointed at it, scratch roots. The participant stands in for the bus and the gate together: its
``request`` mints a 32-hex envelope id, a thread acting as the gate writes the berth on a ticket
instance of its own after the timeout fires (recording the id the tooth chooses), and the request
raises TimeoutError carrying the envelope id the tooth chooses. ``settle`` is 2 s.

  1. a timed-out ask does not settle on a berth recorded with a different envelope id: it keeps
     waiting and returns unqueued when the budget ends with only that berth standing;
  2. a timed-out ask settles passed on a berth recorded with the envelope id its timeout named;
  3. a berth recorded with no id, or a timeout naming none, never settles passed;
  4. the queueme body is still the fileref alone.

    bin/cairn test cairn/machines/ticket/proofs/test_a_timed_out_ask_settles_only_on_its_own_requests_berth.py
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
    "c3a97b5e1f08": {
        "1": "test_a_berth_another_envelope_asked_for_never_settles_the_ask",
        "2": "test_a_berth_its_own_envelope_asked_for_settles_the_ask_passed",
        "3": "test_a_berth_or_a_timeout_naming_no_envelope_never_settles_passed",
        "4": "test_the_queueme_body_is_still_the_fileref_alone",
    },
    # The parent's four clauses are the same four teeth: its code landed in its children
    # (5b1d0e7c2a94 bus, 8e3f61a0d25b bus_client, e60b4d9c7a13 chart_gate, c3a97b5e1f08 here).
    "210aaaff9723": {
        "1": "test_a_berth_another_envelope_asked_for_never_settles_the_ask",
        "2": "test_a_berth_its_own_envelope_asked_for_settles_the_ask_passed",
        "3": "test_a_berth_or_a_timeout_naming_no_envelope_never_settles_passed",
        "4": "test_the_queueme_body_is_still_the_fileref_alone",
    },
}

_TID = "fixturec3a91"
_REPLY_S = 0.2   # the asker's reply timeout
_SETTLE_S = 2.0  # how long the ticket reads its own record after the timeout
_LATE_S = 0.3    # the gate berths this long after the timeout fired
_WF = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
_LIVE_STORE_CHARTER = _REPO_ROOT.parent / "CairnCommons" / "tickets" / "_charter+why.json"
if not _LIVE_STORE_CHARTER.is_file():
    _LIVE_STORE_CHARTER = Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json"
_MINE, _OTHER, _NONE = "mine", "other", "none"


@contextmanager
def _world():
    import cairn.tools.base.ticket_file as tf
    tmp = scratch_dir("tc3a9-own-berth-")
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


class _TimedOutGate:
    """The bus and the gate in one: ``request`` mints the asking envelope's id and raises
    TimeoutError after ``timeout``; ``_LATE_S`` later, a thread berths ``berth`` on the gate's own
    ticket recording ``recorded`` (the id itself, another id, or none). ``named`` picks what the
    TimeoutError carries: the asking id, or none at all."""

    def __init__(self, w, berth: str, *, recorded: str, named: str = _MINE) -> None:
        self._w, self._berth, self._recorded, self._named = w, berth, recorded, named
        self.sent: list[dict] = []
        self.eids: list[str] = []
        self.landed = threading.Event()
        self.gate_error: list[BaseException] = []
        self._threads: list[threading.Thread] = []

    def request(self, *, to, verb="", body=None, timeout=30.0, **kw):
        stage = verb.split("/")[1]
        eid = uuid.uuid4().hex
        self.sent.append(body)
        self.eids.append(eid)
        request = {_MINE: eid, _OTHER: uuid.uuid4().hex, _NONE: None}[self._recorded]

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
        exc = TimeoutError(f"no reply to envelope {eid} from codemother within {timeout}s — "
                           "the target did not reply (CP1: loud, not empty)")
        if self._named == _MINE:
            exc.envelope_id = eid
        raise exc

    def post(self, **kw):
        return {"id": "post"}

    def join(self) -> None:
        for th in self._threads:
            th.join(10)

    def assert_landed(self) -> None:
        assert self.landed.is_set(), f"the gate's berth never landed: {self.gate_error!r}"


def _ask(w, gate, stage="verdict") -> dict:
    try:
        return _ticket(w, settle=_SETTLE_S).queueme(stage, participant=gate, timeout=_REPLY_S)
    finally:
        gate.join()


def test_a_berth_another_envelope_asked_for_never_settles_the_ask():
    with _world() as w:
        berth = "/scratch/berths/verdict-another-request.json"
        gate = _TimedOutGate(w, berth, recorded=_OTHER)
        got = _ask(w, gate)
        gate.assert_landed()
        assert _ticket(w).berth("verdict") == berth
        assert got["queued"] is False and got["reply"].get("passed") is not True, (
            f"the ask settled on a berth another envelope asked for: {got}")
    print("ok test_a_berth_another_envelope_asked_for_never_settles_the_ask")


def test_a_berth_its_own_envelope_asked_for_settles_the_ask_passed():
    with _world() as w:
        berth = "/scratch/berths/verdict-this-request.json"
        gate = _TimedOutGate(w, berth, recorded=_MINE)
        got = _ask(w, gate)
        gate.assert_landed()
        claim = json.loads(Path(str(w["plan"]).replace(".json", ".state.json")).read_text())["chart_claim"]
        assert claim.get("verdict_request") == gate.eids[0], claim
        assert got["queued"] is True and got["reply"].get("passed") is True, got
        assert got["reply"].get("berth") == berth, got
    print("ok test_a_berth_its_own_envelope_asked_for_settles_the_ask_passed")


def test_a_berth_or_a_timeout_naming_no_envelope_never_settles_passed():
    for recorded, named in ((_NONE, _MINE), (_MINE, _NONE)):
        with _world() as w:
            gate = _TimedOutGate(w, f"/scratch/berths/verdict-{recorded}-{named}.json",
                                 recorded=recorded, named=named)
            got = _ask(w, gate)
            gate.assert_landed()
            assert got["reply"].get("passed") is not True, (
                f"recorded={recorded} named={named} settled passed: {got}")
    print("ok test_a_berth_or_a_timeout_naming_no_envelope_never_settles_passed")


def test_the_queueme_body_is_still_the_fileref_alone():
    with _world() as w:
        gate = _TimedOutGate(w, "/scratch/berths/verdict-body.json", recorded=_MINE)
        _ask(w, gate)
        gate.assert_landed()
        assert gate.sent == [{"fileref": _TID}], gate.sent
    print("ok test_the_queueme_body_is_still_the_fileref_alone")


def main() -> int:
    failed = 0
    for name in PROVES["c3a97b5e1f08"].values():
        try:
            globals()[name]()
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print("PASS" if not failed else f"{failed} FAILED")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
