"""Proof for ticket f7b07bdfb0c3: a busy commons machine is still running the ask, not refusing it.

Measured 2026-12-17, n=3 in ~20 min: commons_client waited 120 s and said "gave no answer" while
codemother's commons machine sat behind the hourly tier's whole-repo inspect (envelope
f556b3784b78); a write asked at 21:18 landed in 9.6 s. The wait now takes the bus's ceiling (the
bound c709647fa594 gave clearance), and a wait that outruns it says still running, naming the
envelope, because the machine refused nothing.

Each tooth drives client._ask with a stub bus, so nothing is dialled and nothing is written:

  1. TIMEOUT_S is at least 890 s, and an ask with no timeout named hands the bus that bound;
  2. a TimeoutError raises CommonsAskStillRunning, a CommonsAskRefused, whose words say still
     running, name the envelope (from the exception's envelope_id, else from its words) and the
     path, and never say refused;
  3. a bounce and an accepted False still raise plain CommonsAskRefused with the machine's reason.

    bin/cairn test cairn/devices/codemother/tools/commons_client/proofs/test_a_busy_commons_machine_is_still_running_not_refused.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"f7b07bdfb0c3": {
    "1": "test_the_wait_is_the_bus_ceiling",
    "2": "test_an_outrun_wait_says_still_running_with_its_envelope",
    "3": "test_a_bounce_and_a_refusal_still_refuse"}}

REL = "ideas/a-busy-machine.json"
ENV = "f556b3784b78aa00bb11cc22dd33ee44"


class _Bus:
    def __init__(self, answer):
        self.answer, self.timeouts = answer, []

    def request(self, **kw):
        self.timeouts.append(kw.get("timeout"))
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer


def _ask(bus, **kw):
    from cairn.devices.codemother.tools.commons_client import client
    return client._ask([{"path": REL, "verb": "idea", "content": "{}"}], "testing", bus=bus,
                       sender="testing", **kw)


def test_the_wait_is_the_bus_ceiling():
    import inspect as _inspect
    from cairn.devices.codemother.tools.commons_client import client
    assert client.TIMEOUT_S >= 890.0, f"commons_client waits {client.TIMEOUT_S}s, under the bus ceiling"
    for fn in (client.write, client.write_all, client.commit_all):
        default = _inspect.signature(fn).parameters["timeout"].default
        assert default == client.TIMEOUT_S, f"{fn.__name__} hands the bus {default}s by default"
    bus = _Bus({"body": {"accepted": True, "sha": "abc123"}})
    assert _ask(bus, timeout=client.TIMEOUT_S) == "abc123"
    assert bus.timeouts == [client.TIMEOUT_S], bus.timeouts
    print(f"ok test_the_wait_is_the_bus_ceiling (TIMEOUT_S={client.TIMEOUT_S})")


def test_an_outrun_wait_says_still_running_with_its_envelope():
    from cairn.devices.codemother.tools.commons_client import client
    carried = TimeoutError("no reply within 890 s")
    carried.envelope_id = ENV
    worded = TimeoutError(f"no reply to envelope {ENV} within 890 s")
    for exc in (carried, worded):
        try:
            _ask(_Bus(exc), timeout=890.0)
        except client.CommonsAskStillRunning as got:
            words = str(got)
            assert isinstance(got, client.CommonsAskRefused), "callers catching CommonsAskRefused miss it"
            assert "still running" in words, words
            assert f"envelope {ENV}" in words, f"the envelope is not named: {words}"
            assert REL in words, f"the path is not named: {words}"
            assert "refused" not in words.lower(), f"a running ask is called refused: {words}"
        else:
            raise AssertionError(f"a timed-out ask ({exc!r}) did not raise CommonsAskStillRunning")
    print("ok test_an_outrun_wait_says_still_running_with_its_envelope (envelope_id, and the words)")


def test_a_bounce_and_a_refusal_still_refuse():
    from cairn.devices.codemother.tools.commons_client import client
    cases = (({"body": {"accepted": False, "is_bounce": True, "reason": "no handler for it"}},
              "no handler for it"),
             ({"body": {"accepted": False, "reason": "testing: the tree is not on main"}},
              "testing: the tree is not on main"))
    for answer, reason in cases:
        try:
            _ask(_Bus(answer), timeout=890.0)
        except client.CommonsAskStillRunning as got:
            raise AssertionError(f"an answered refusal reads as still running: {got}")
        except client.CommonsAskRefused as got:
            assert reason in str(got), str(got)
        else:
            raise AssertionError(f"{answer} returned")
    print("ok test_a_bounce_and_a_refusal_still_refuse (bounce, accepted False)")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
