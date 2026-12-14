"""PROOF for ticket 4d4ac5963fdc: the bus's pulse op reaches the named device's held shim.

A device's ``groundloop/pulse.py`` tells the bus ``{"op": "pulse", "device", "instance"}``
(cairn/tools/base/pulse_entry.py). The bus answers at once and runs ``on_pulse`` once on the
named device's shim, holding the shim first when it is not held.

  4. test_the_pulse_op_calls_on_pulse_once_on_the_held_shim: a fixture shim held on a scratch
     bus process; one pulse op names it; ``on_pulse`` runs exactly once on it, and the answer
     names the device pulsed.
  5. test_an_unheld_device_is_held_first_then_pulsed: on a fresh bus process holding nothing,
     a pulse naming ``cairn`` holds the cairn shim from disk (cairn/devices/cairn/shim.py) and
     then pulses it once; at the moment ``on_pulse`` runs, the shim is already in the roster.
     The op also passes the stale-code filter like flush: a pulse on a bus whose code moved
     on is served, never answered ``stale``.

Requires Postgres; each tooth's bus rides BusDevice.scratch inside a ``with`` and drops when the tooth ends.

    bin/cairn test cairn/devices/cairn/machines/bus/proofs/test_the_pulse_op_reaches_the_held_shim.py
"""
from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.base.shim import BaseShim  # noqa: E402
from cairn.devices.cairn.machines.bus.bus import BusDevice  # noqa: E402
from cairn.devices.cairn.machines.bus.server import BusProcess  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {"4d4ac5963fdc": {
    "4": "test_the_pulse_op_calls_on_pulse_once_on_the_held_shim",
    "5": "test_an_unheld_device_is_held_first_then_pulsed",
}}

class _Inbox:
    def __init__(self) -> None:
        self.records: list[dict] = []

    def receive_diagnostic(self, record: dict) -> None:
        self.records.append(record)


class _Counted(BaseShim):
    """A shim that counts its pulses and holds no device."""
    def __init__(self, device_id: str, bus) -> None:
        super().__init__(bus=bus)
        self._device_id = device_id
        self.pulses = 0
        self.pulsed = threading.Event()

    @property
    def device_id(self) -> str:
        return self._device_id

    def on_pulse(self, now, context=None):
        self.pulses += 1
        self.pulsed.set()
        return {"pulsed": self._device_id}


def _proc(bus) -> BusProcess:
    """Each tooth holds its scratch bus in a ``with``: under pytest no ``__main__`` runs, so a
    module-level stack closed only there would leave every table standing."""
    bus.set_diagnostic_receiver(_Inbox())
    return BusProcess(bus)


def test_the_pulse_op_calls_on_pulse_once_on_the_held_shim():
    with BusDevice.scratch("bus_4d4a") as bus:
        _held_once(_proc(bus))


def _held_once(proc: BusProcess) -> None:
    shim = _Counted("testing-4d4a-held", proc.bus)
    shim.set_diagnostic_receiver(_Inbox())
    proc.roster.hold(shim)
    reply = proc.answer({"op": "pulse", "device": "testing-4d4a-held", "instance": "0"},
                        in_process=True)
    assert reply.get("ok") is True, reply
    assert reply.get("pulsed") == "testing-4d4a-held", reply
    assert shim.pulsed.wait(5), f"on_pulse never ran on the held shim; answer {reply}"
    time.sleep(0.3)   # a second call, were there one, has had its moment
    assert shim.pulses == 1, f"on_pulse ran {shim.pulses} times for one pulse"


def test_an_unheld_device_is_held_first_then_pulsed():
    with BusDevice.scratch("bus_4d4a") as bus:
        _unheld_first(_proc(bus))


def _unheld_first(proc: BusProcess) -> None:
    from cairn.devices.cairn.shim import CairnShim
    proc.stamp = 0.0             # the code has moved on since this bus started
    assert "cairn" not in proc.roster.held, proc.roster.held
    seen: list[bool] = []
    done = threading.Event()
    original = CairnShim.on_pulse

    def counted(self, now, context=None):
        seen.append("cairn" in proc.roster.held)
        done.set()
        return {"pulsed": "cairn"}

    CairnShim.on_pulse = counted
    try:
        reply = proc.answer({"op": "pulse", "device": "cairn", "instance": "0"})
        assert reply.get("ok") is True and not reply.get("stale"), reply
        assert done.wait(5), f"on_pulse never ran on the cairn shim; answer {reply}"
        time.sleep(0.3)
    finally:
        CairnShim.on_pulse = original
    assert "cairn" in proc.roster.held, proc.roster.held
    assert isinstance(proc.roster.shim_for("cairn"), CairnShim), type(proc.roster.shim_for("cairn"))
    assert seen == [True], f"on_pulse calls (held at the time?): {seen}"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
