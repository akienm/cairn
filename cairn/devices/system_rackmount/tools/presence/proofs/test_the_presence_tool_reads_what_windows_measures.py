"""Proof for ticket 16315a377835, clause 1: the presence tool reads what Windows measures.

Each branch is driven by stubbing the two Windows calls (``_notification_state``,
``_idle_seconds``) and the OS family the host tool answers; nothing here needs Windows. One live
tooth reads this host and asserts only the shape: on Windows the value depends on who is at the
box, so asserting one would be a snapshot, not an invariant.

  1. full screen (busy or D3D full screen) reads present even with no input; input within the
     threshold reads present; neither reads not present; off Windows the answer is unread.

    bin/cairn test cairn/devices/system_rackmount/tools/presence/proofs/test_the_presence_tool_reads_what_windows_measures.py
"""
from __future__ import annotations

import contextlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[6]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PROVES = {"16315a377835": {
    "1": "test_each_branch_reads_from_the_stubbed_windows_calls"}}


@contextlib.contextmanager
def _windows(state, idle, os_name="windows"):
    from cairn.devices.system_rackmount.tools.presence import presence
    saved = (presence.os_id, presence._notification_state, presence._idle_seconds)
    calls = []

    def _state():
        calls.append("state")
        if isinstance(state, Exception):
            raise state
        return state

    def _idle():
        calls.append("idle")
        return idle

    presence.os_id = lambda: os_name
    presence._notification_state = _state
    presence._idle_seconds = _idle
    try:
        yield presence, calls
    finally:
        presence.os_id, presence._notification_state, presence._idle_seconds = saved


def test_each_branch_reads_from_the_stubbed_windows_calls():
    # full screen, both states that mean it, with the last input long ago
    for state in (2, 3):
        with _windows(state, 4000.0) as (p, _):
            r = p.read(idle_threshold_s=300)
            assert r == {"read": True, "full_screen": True, "input_within_threshold": False,
                         "present": True}, (state, r)
    # not full screen, recent input
    with _windows(5, 12.0) as (p, _):
        r = p.read(idle_threshold_s=300)
        assert r["present"] is True and r["full_screen"] is False and r["input_within_threshold"] is True, r
    # neither: accepts notifications and idle past the threshold
    with _windows(5, 301.0) as (p, _):
        r = p.read(idle_threshold_s=300)
        assert r == {"read": True, "full_screen": False, "input_within_threshold": False,
                     "present": False}, r
    # the threshold is the caller's: the same reading crosses at a wider one
    with _windows(5, 301.0) as (p, _):
        assert p.read(idle_threshold_s=600)["present"] is True
    # presentation mode and quiet time are not full screen
    for state in (1, 4, 6, 7):
        with _windows(state, 9999.0) as (p, _):
            assert p.read()["full_screen"] is False and p.read()["present"] is False, state
    # off Windows: unread, and the Windows calls are never made
    for osn in ("linux", "darwin"):
        with _windows(3, 0.0, os_name=osn) as (p, calls):
            r = p.read()
            assert r == {"read": False, "full_screen": None, "input_within_threshold": None,
                         "present": None}, r
            assert calls == [], f"off Windows it called {calls}"
            assert osn in p.sample()["why"]
    # a failing Windows call is unread and named, never a made-up value
    with _windows(OSError("HRESULT 0x80004005"), 1.0) as (p, _):
        raw = p.sample()
        assert raw["read"] is False and "0x80004005" in raw["why"], raw
        assert p.read()["present"] is None


def test_live_this_host_reads_without_asserting_a_value():
    from cairn.devices.system_rackmount.tools.presence import presence
    from cairn.devices.system_rackmount.tools.host.host import os_id
    r = presence.read()
    assert set(r) == {"read", "full_screen", "input_within_threshold", "present"}, r
    if os_id() == "windows":
        assert r["read"] is True and isinstance(r["present"], bool), r
    else:
        assert r["read"] is False and r["present"] is None, r
    print(f"       live ({os_id()}): {r}")


def main() -> int:
    fails = 0
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"  FAIL {name}  — {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not fails else 'RED'} — {len(tests) - fails}/{len(tests)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
