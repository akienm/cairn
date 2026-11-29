"""Proof for ticket 8e3f61a0d25b (child of 210aaaff9723): a remote bus request timeout reaches the
asker carrying its envelope id.

Measured 2026-11-29 on akiendelllinux: 3f544e08a783's verdict ask timed out at 890 s and its ticket
settled on a berth an EARLIER ask wrote, because a timed-out asker could not name its own request.
The bus names the id in its TimeoutError (sibling child 5b1d0e7c2a94), but RemoteBus._call
re-raises a bus-process "TimeoutError: …" from the message string alone, so nothing beyond the
words crosses the wire. The id is recovered from those words.

  1. a bus-process error "TimeoutError: no reply to envelope <32hex> from …" reaches the asker as
     TimeoutError with envelope_id equal to that id, and the message unchanged;
  2. a timeout message naming no full id reaches the asker as TimeoutError with envelope_id None.

The wire is replaced: remote.exchange answers from a script, so nothing dials (as
test_a_bus_process_timeout_reaches_the_asker_as_a_timeout.py does).

    bin/cairn test cairn/tools/bus_client/proofs/test_a_remote_timeout_carries_its_envelope_id.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"8e3f61a0d25b": {
    "1": "test_a_remote_timeout_carries_the_envelope_id_the_bus_named",
    "2": "test_a_remote_timeout_naming_no_full_id_carries_none",
}}

_EID = "0123456789abcdef0123456789abcdef"
_WORDS = (f"no reply to envelope {_EID} from codemother within 890.0s — "
          "the target did not reply (CP1: loud, not empty)")
_SHORT = ("no reply to envelope 01234567… from codemother within 890.0s — "
          "the target did not reply (CP1: loud, not empty)")


def _raised(error: str):
    """A RemoteBus post answered with ``error``; returns the exception it raised (or None)."""
    from cairn.tools.bus_client import remote
    from cairn.tools.scratch.scratch import scratch_dir
    home = str(scratch_dir("testing-8e3f-home-"))

    def exchange(req, h=None, timeout=None):
        if req.get("op") == "stats":
            return {"ok": True, "json": {"pid": 1}}
        if req.get("op") == "hold":
            return {"ok": True, "held": list(req.get("devices") or [])}
        return {"ok": False, "error": error}

    saved_env, saved = os.environ.get("CAIRN_BUS_HOME"), remote.exchange
    os.environ["CAIRN_BUS_HOME"] = home
    remote.exchange = exchange
    try:
        remote.RemoteBus(home).post(sender="testing-8e3f", to="codemother", verb="x", body={})
    except Exception as exc:  # the kind and the id are what is measured
        return exc
    finally:
        remote.exchange = saved
        if saved_env is None:
            os.environ.pop("CAIRN_BUS_HOME", None)
        else:
            os.environ["CAIRN_BUS_HOME"] = saved_env
    return None


def test_a_remote_timeout_carries_the_envelope_id_the_bus_named():
    got = _raised(f"TimeoutError: {_WORDS}")
    assert isinstance(got, TimeoutError), f"a bus-process timeout arrived as {type(got).__name__}: {got!r}"
    assert str(got) == _WORDS, f"the timeout's words changed: {str(got)!r}"
    assert getattr(got, "envelope_id", "absent") == _EID, (
        f"the TimeoutError carries envelope_id={getattr(got, 'envelope_id', 'absent')!r}, not {_EID!r}")


def test_a_remote_timeout_naming_no_full_id_carries_none():
    got = _raised(f"TimeoutError: {_SHORT}")
    assert isinstance(got, TimeoutError), f"a bus-process timeout arrived as {type(got).__name__}: {got!r}"
    assert str(got) == _SHORT, f"the timeout's words changed: {str(got)!r}"
    assert hasattr(got, "envelope_id") and got.envelope_id is None, (
        f"a timeout naming no full id carries envelope_id={getattr(got, 'envelope_id', 'absent')!r}")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
