"""PROOF for ticket 05910a26e40c: a bare ``cairn <device>`` never waits behind the device's mail.

Measured 2026-12-17: ``cairn/tools/base/validations/test_cli_reaches.json`` sealed red at
03:14, ``bin/cairn tester`` timed out after 30s, three teeth. The run was inside the tester's
run-every-proof sweep (ticket cd40ac53f08a, commits 02:34 to 04:24 that morning). Read off
server.py: a wired shim takes its mail inside ``_drain`` under its own lock, and the tester
takes run-every-proof as mail, so the lock is held for the whole sweep. ``op_verbs`` takes
the same lock before it resolves anything, even the bare call, whose answer (BaseShim._bare)
reads only the device's name. So a bare call waits out the sweep, and the sweep's own run of
test_cli_reaches waited on itself until its 30s timeout.

The teeth, each on its own scratch bus:

  * a bare call on a shim that keeps BaseShim's ``_bare`` answers inside 2s while the
    shim's device is still taking a letter, and names the device;
  * a bare call on a shim whose ``_bare`` wakes its device (harbor_master and librarian do)
    still waits for the lock, and answers once the letter is taken.

Every bus rides ``BusDevice.scratch``; every name is ``testing-bare-...`` so a leak explains
itself; diagnostics go to a list, never the live trouble lane. Threads are daemons.
"""
from __future__ import annotations

import contextlib
import sys
import threading
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.base.device import BaseDevice  # noqa: E402
from cairn.tools.base.shim import BaseShim  # noqa: E402
from cairn.devices.cairn.machines.bus.bus import BusDevice  # noqa: E402
from cairn.devices.cairn.machines.bus.server import BusProcess  # noqa: E402

PROVES = {"05910a26e40c": {
    "1": "test_a_bare_call_answers_while_the_device_takes_its_mail",
    "2": "test_a_bare_call_that_wakes_its_device_still_waits_for_the_lock",
}}

_SCRATCH = contextlib.ExitStack()
PASS = 0
FAIL = 0


class _Busy(BaseDevice):
    """Takes a letter and holds on to it until released, as the tester holds a sweep."""

    def __init__(self) -> None:
        super().__init__()
        self.in_receive = threading.Event()
        self.release = threading.Event()

    def intention(self) -> dict:
        return {"what": "testing-bare busy taker"}

    def state(self) -> dict:
        return {}

    def settings(self) -> dict:
        return {}

    def receive(self, envelope: dict):
        self.in_receive.set()
        self.release.wait(15)
        return {"took": envelope["id"]}


class _Plain(BaseShim):
    """Keeps BaseShim's ``_bare``: the bare answer reads only the name."""

    def __init__(self, device_id: str, bus) -> None:
        super().__init__(bus=bus)
        self._device_id = device_id
        self.dev = _Busy()

    @property
    def device_id(self) -> str:
        return self._device_id

    def _start_device(self):
        return self.dev


class _Waking(_Plain):
    """Overrides ``_bare`` to wake its device, as harbor_master and librarian do."""

    def _bare(self) -> dict:
        self._ensure_device()
        return {"exit": 0, "text": f"testing-bare {self.device_id} awake", "data": None,
                "cached": False}


class _Inbox:
    def __init__(self) -> None:
        self.records: list[dict] = []

    def receive_diagnostic(self, record: dict) -> None:
        self.records.append(record)


def _thread(fn) -> threading.Thread:
    t = threading.Thread(target=fn, daemon=True)
    t.start()
    return t


def _busy_rig(shim_cls, name: str):
    """A scratch bus and one held shim whose device is now inside a letter, holding its lock."""
    bus = _SCRATCH.enter_context(BusDevice.scratch("bus_bare"))
    bus.set_diagnostic_receiver(_Inbox())
    proc = BusProcess(bus)
    shim = shim_cls(name, bus)
    shim.set_diagnostic_receiver(_Inbox())
    proc.roster.hold(shim)
    _thread(lambda: bus.post(sender="testing-bare-sender", to=name, channel="personal",
                             why=f"testing-bare letter for {name}"))
    assert shim.dev.in_receive.wait(5), f"{name} never began taking its letter"
    return proc, shim


def _bare_call(proc, name: str, out: dict) -> threading.Thread:
    return _thread(lambda: out.setdefault("r", proc.answer(
        {"op": "verbs", "device": name, "verbs": []}, in_process=True)))


def test_a_bare_call_answers_while_the_device_takes_its_mail():
    name = "testing-bare-plain"
    proc, shim = _busy_rig(_Plain, name)
    out: dict = {}
    try:
        t = _bare_call(proc, name, out)
        t.join(2)
        assert not t.is_alive(), (
            f"a bare call on {name} was still waiting after 2s behind the letter its device "
            f"is taking")
        r = out["r"]
        assert r.get("exit") == 0 and f"device: {name}" in r.get("text", ""), (
            f"the bare call answered but not with the device's name: {r}")
    finally:
        shim.dev.release.set()


def test_a_bare_call_that_wakes_its_device_still_waits_for_the_lock():
    name = "testing-bare-waking"
    proc, shim = _busy_rig(_Waking, name)
    out: dict = {}
    try:
        t = _bare_call(proc, name, out)
        t.join(1)
        assert t.is_alive() and "r" not in out, (
            f"a bare call whose _bare wakes {name} answered while the device was still "
            f"taking a letter: {out.get('r')}")
    finally:
        shim.dev.release.set()
    t.join(5)
    assert not t.is_alive(), f"the bare call on {name} never answered after the letter was taken"
    assert out["r"].get("exit") == 0 and "awake" in out["r"].get("text", ""), (
        f"the waking bare call answered wrong: {out['r']}")


TEETH = [test_a_bare_call_answers_while_the_device_takes_its_mail,
         test_a_bare_call_that_wakes_its_device_still_waits_for_the_lock]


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
