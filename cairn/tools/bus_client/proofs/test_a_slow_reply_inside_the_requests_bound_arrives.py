"""Proof for ticket de8daab5ae1f (child of 3ce80846870f): a bus request's socket waits the request's
own timeout, not the client socket's default.

Measured 2026-12-09 on a3ac9282bdfa: its verdict berthed green at 17:02:01 while its asker, which
gave the request 3600 s, raised the bare TimeoutError 'timed out' with envelope_id None. The client
socket's 900 s default (_TIMEOUT_S, remote.py) fired before the bus's own id-bearing TimeoutError
could arrive, so the ticket had no id to settle on.

  1. a reply slower than the (shrunk) socket default but inside the request's own bound arrives as
     a reply, never as the bare TimeoutError 'timed out';
  2. a request that times out after the (shrunk) socket default reaches the asker as the bus's own
     TimeoutError, carrying the envelope_id the bus named, never the bare 'timed out' with None.

The wire is a socketpair: remote._dial is replaced so nothing dials a bus, and a thread plays the
bus process, reading the request line and answering after a delay. The socket default is shrunk
to 0.3 s (wherever the default is read, exchange's own default argument included) so the
measurement takes about a second, not fifteen minutes.

    bin/cairn test cairn/tools/bus_client/proofs/test_a_slow_reply_inside_the_requests_bound_arrives.py
"""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"de8daab5ae1f": {
    "1": "test_a_reply_past_the_socket_default_inside_the_requests_bound_arrives",
    "2": "test_a_request_timing_out_past_the_socket_default_carries_the_bus_envelope_id",
}}

_SHRUNK_S = 0.3      # the socket default, shrunk so the proof runs in about a second
_BOUND_S = 1.5       # the request's own timeout, five times the shrunk default
_LATE_S = 0.9        # the stub bus answers this late: past the default, inside the bound
_EID = "fedcba9876543210fedcba9876543210"


def _asked(answer: dict):
    """A RemoteBus.request with timeout=_BOUND_S over a stub bus that answers ``answer`` after
    _LATE_S. Returns (reply, exception, the request the stub read)."""
    from cairn.tools.bus_client import remote
    from cairn.tools.scratch.scratch import scratch_dir
    home = str(scratch_dir("testing-de8d-home-"))
    seen: list[dict] = []

    default = remote._TIMEOUT_S

    def dial(h, timeout):
        near, far = socket.socketpair()
        # The socket default, wherever it is read (exchange's own default argument included),
        # stands for the shrunk one; any other bound is used as given.
        near.settimeout(_SHRUNK_S if timeout == default else timeout)

        def bus():
            with far, far.makefile("r", encoding="utf-8") as fh:
                seen.append(json.loads(fh.readline()))
                time.sleep(_LATE_S)
                try:
                    far.sendall((json.dumps(answer) + "\n").encode())
                except OSError:
                    pass   # the asker already gave up: that is the red this proof reads
        threading.Thread(target=bus, daemon=True).start()
        return near, None

    saved = (remote._dial, remote._TIMEOUT_S, os.environ.get("CAIRN_BUS_HOME"))
    remote._dial, remote._TIMEOUT_S = dial, _SHRUNK_S
    os.environ["CAIRN_BUS_HOME"] = home
    try:
        reply = remote.RemoteBus(home).request(sender="testing-de8d", to="codemother", verb="x",
                                               body={}, why="de8d proof", timeout=_BOUND_S)
        return reply, None, seen
    except Exception as exc:  # the kind and the id are what is measured
        return None, exc, seen
    finally:
        remote._dial, remote._TIMEOUT_S = saved[0], saved[1]
        if saved[2] is None:
            os.environ.pop("CAIRN_BUS_HOME", None)
        else:
            os.environ["CAIRN_BUS_HOME"] = saved[2]


def test_a_reply_past_the_socket_default_inside_the_requests_bound_arrives():
    reply, exc, seen = _asked({"ok": True, "json": {"reply_to": _EID, "body": {"accepted": True}}})
    assert exc is None, (f"a reply {_LATE_S}s late, inside the request's {_BOUND_S}s bound, raised "
                         f"{type(exc).__name__}: {exc!r} (the socket default {_SHRUNK_S}s fired first)")
    assert reply == {"reply_to": _EID, "body": {"accepted": True}}, f"the reply arrived changed: {reply!r}"
    assert seen and seen[0].get("kwargs", {}).get("timeout") == _BOUND_S, f"the stub read {seen!r}"


def test_a_request_timing_out_past_the_socket_default_carries_the_bus_envelope_id():
    words = (f"no reply to envelope {_EID} from codemother within {_BOUND_S}s — "
             "the target did not reply (CP1: loud, not empty)")
    reply, exc, _ = _asked({"ok": False, "error": f"TimeoutError: {words}"})
    assert isinstance(exc, TimeoutError), f"the bus's timeout arrived as {reply!r} / {exc!r}"
    assert str(exc) == words, (f"the asker raised {str(exc)!r}, not the bus's own words: the socket "
                               f"default {_SHRUNK_S}s fired before the bus answered")
    assert getattr(exc, "envelope_id", None) == _EID, (
        f"the TimeoutError carries envelope_id={getattr(exc, 'envelope_id', 'absent')!r}, not {_EID!r}")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
