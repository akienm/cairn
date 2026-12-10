"""Proof for ticket 9c466bb5816c (sibling of 05c2040ca4fe, which 4257e6db8d6a waits on): a remote
request carries the envelope id it minted through any transport failure.

Measured 2026-12-10: bus.request minted the envelope id inside the bus process (bus.py:546), and the
remote client learned it only from the bus's own TimeoutError words (remote.py, ticket 8e3f61a0d25b).
A socket that dropped mid-wait (a reset, a closed socket, the socket's own timeout) raised with no id,
so the asker could not name the request it had already posted. 05c2040ca4fe made bus.request take a
caller-minted id; this makes the remote client mint it and keep it.

  1. a remote request sends a 32-hex envelope_id in its kwargs, a fresh one per request, and a
     caller-given one unchanged;
  2. a transport failure mid-wait (the socket's timeout, a reset, a closed socket) raises carrying the
     sent id as envelope_id, a timeout still a TimeoutError (ticket 11d79defab3b).

The wire is replaced (remote.exchange is a stub, as in test_a_slow_reply_inside_the_requests_bound_arrives.py),
so nothing dials and no socket opens; the proof measures only bus_client (RULE 1).

    bin/cairn test cairn/tools/bus_client/proofs/test_a_remote_request_carries_the_id_it_minted.py
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"9c466bb5816c": {
    "1": "test_a_remote_request_sends_the_id_it_minted_or_was_given",
    "2": "test_a_transport_failure_mid_wait_carries_the_sent_id",
}}

_GIVEN = "0123456789abcdef0123456789abcdef"


def _asked(fail: BaseException | None = None, **extra):
    """One RemoteBus.request over a stub wire. The stub records the request it was handed and either
    raises ``fail`` (the wire dropping mid-wait) or answers with the envelope id it read.
    Returns (reply, exception, the requests the wire saw)."""
    from cairn.tools.bus_client import remote
    from cairn.tools.scratch.scratch import scratch_dir
    home = str(scratch_dir("testing-9c46-home-"))
    seen: list[dict] = []

    def exchange(req, h=None, timeout=None):
        if req.get("op") != "call":
            return {"ok": True, "json": {}}
        seen.append(req)
        if fail is not None:
            raise fail
        return {"ok": True, "json": {"reply_to": (req.get("kwargs") or {}).get("envelope_id")}}

    saved = (remote.exchange, os.environ.get("CAIRN_BUS_HOME"))
    remote.exchange = exchange
    os.environ["CAIRN_BUS_HOME"] = home
    try:
        reply = remote.RemoteBus(home).request(sender="testing-9c46", to="codemother", verb="x",
                                               body={}, why="9c46 proof", timeout=5, **extra)
        return reply, None, seen
    except Exception as exc:  # the kind and the id are what is measured
        return None, exc, seen
    finally:
        remote.exchange = saved[0]
        if saved[1] is None:
            os.environ.pop("CAIRN_BUS_HOME", None)
        else:
            os.environ["CAIRN_BUS_HOME"] = saved[1]


def _sent(seen: list[dict]):
    return (seen[0].get("kwargs") or {}).get("envelope_id") if seen else None


def test_a_remote_request_sends_the_id_it_minted_or_was_given():
    ids = []
    for _ in range(2):
        reply, exc, seen = _asked()
        assert exc is None, f"a request over a healthy stub wire raised {type(exc).__name__}: {exc!r}"
        eid = _sent(seen)
        assert isinstance(eid, str) and re.fullmatch(r"[0-9a-f]{32}", eid), (
            f"the request's kwargs carried envelope_id={eid!r}, not 32 lowercase hex: {seen!r}")
        assert reply == {"reply_to": eid}, f"the reply arrived changed: {reply!r}"
        ids.append(eid)
    assert ids[0] != ids[1], f"two requests sent one id: {ids!r}"
    reply, exc, seen = _asked(envelope_id=_GIVEN)
    assert exc is None, f"a request given an id raised {type(exc).__name__}: {exc!r}"
    assert _sent(seen) == _GIVEN, f"the caller gave {_GIVEN!r}, the wire carried {_sent(seen)!r}"


def test_a_transport_failure_mid_wait_carries_the_sent_id():
    for fail, kind in ((TimeoutError("timed out"), TimeoutError),
                       (ConnectionResetError(104, "Connection reset by peer"), ConnectionResetError),
                       (BrokenPipeError(32, "Broken pipe"), BrokenPipeError)):
        reply, exc, seen = _asked(fail)
        assert isinstance(exc, kind), f"a wire raising {fail!r} reached the asker as {reply!r} / {exc!r}"
        eid = _sent(seen)
        assert eid and getattr(exc, "envelope_id", None) == eid, (
            f"{kind.__name__} carries envelope_id={getattr(exc, 'envelope_id', 'absent')!r}, "
            f"the wire was sent {eid!r}")
    reply, exc, seen = _asked(ConnectionResetError(104, "Connection reset by peer"), envelope_id=_GIVEN)
    assert getattr(exc, "envelope_id", None) == _GIVEN, (
        f"a reset after a caller-given id carries {getattr(exc, 'envelope_id', 'absent')!r}, not {_GIVEN!r}")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
