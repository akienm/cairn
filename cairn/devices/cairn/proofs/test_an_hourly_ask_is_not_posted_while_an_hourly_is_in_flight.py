"""Proof for ticket 9091a747be36 — an hourly ask is not posted while an hourly is still in flight
(extends ticket 7f744cd1da4b's yield; keeps ticket 1ca434d1d73e's open-ask book).

Measured 2026-12-19: a 13:00 MST reseal-yellow ran over 4 h and the hourly asked again at 14:00,
15:00, 16:00 and 17:00; the asks stacked in the bus behind the run. Two asks whose answers were
lost to a bus restart stood open in Cairn's ask book for good, so the yield carries a stale bound.

One tooth per outcome:

  1. with an hourly ask open (the stub tester has not answered), a second due hourly posts
     nothing and answers outcome 'yielded', naming the open ask;
  2. an open ask older than the stale bound (CAIRN_TIER_ASK_STALE_S, set small here) leaves the
     ask book with one trouble naming it, and the due hourly asks the tester;
  3. once the open hourly is answered, the next due hourly asks the tester again.

THE WORLD IS A SCRATCH BUS holding the real cairn shim pointed at temp roots and a stub tester
that records what it is asked — the harness of
cairn/devices/cairn/proofs/test_one_test_tier_runs_per_slot.py, copied (RULE 1: a proof never
imports a sibling proof). Every diagnostic is HELD, so no trouble reaches the live logs tree.

    python3 cairn/devices/cairn/proofs/test_an_hourly_ask_is_not_posted_while_an_hourly_is_in_flight.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"9091a747be36": {
    "1": "test_a_second_hourly_yields_to_an_open_hourly",
    "2": "test_an_open_ask_past_its_stale_bound_leaves_loudly_and_the_hourly_asks",
    "3": "test_an_answered_hourly_lets_the_next_one_ask",
}}

_STALE_ENV = "CAIRN_TIER_ASK_STALE_S"


def _wait(pred, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.02)
    return pred()


TIER_VERBS = ("reseal-yellow", "run-every-proof", "weekly-run")


def _wait(pred, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.02)
    return pred()


class _StubTester:
    """Records each ask; answers ``answer`` once ``release`` is set."""

    def __init__(self, answer=None) -> None:
        self.asked: list[str] = []
        self.release = threading.Event()
        self.release.set()
        self._answer = answer or {"accepted": True, "ran": "stub"}

    @property
    def device_id(self) -> str:
        return "tester"

    def declared_verbs(self) -> dict:
        return {v: (lambda env, v=v: self._run(v)) for v in TIER_VERBS}

    def _run(self, verb: str) -> dict:
        self.asked.append(verb)
        self.release.wait(20)
        return dict(self._answer)


def _rig(bus, tmp: Path, tester: _StubTester):
    from cairn.devices.cairn.shim import CairnShim
    from cairn.tools.base.shim import BaseShim, ONLINE
    from cairn.tools.bus_client.roster import DeviceRoster

    roots = {"repo": tmp, "commons": tmp, "instance": tmp / "instance"}
    roster_root = tmp / "empty_roster"
    roster_root.mkdir()
    fired = tmp / "last_fired.json"

    class _Cairn(CairnShim):
        def _start_device(self):
            from cairn.devices.cairn.device import CairnDevice
            dev = CairnDevice(bus=self._bus, roots=roots, roster_root=roster_root)
            dev.set_diagnostic_receiver(None)
            return dev

        def _last_fired_path(self):
            return fired

    class _Tester(BaseShim):
        def __init__(self) -> None:
            super().__init__(bus=bus)
            self._device = tester
            self._presence = ONLINE

        @property
        def device_id(self) -> str:
            return "tester"

        def probes(self):
            return []

        def _start_device(self):
            return tester

    loop = DeviceRoster(bus)
    cairn, tester_shim = _Cairn(bus=bus), _Tester()
    for shim in (cairn, tester_shim):
        shim.set_diagnostic_receiver(None)
        loop.hold(shim)
    cairn._ensure_device()
    if cairn._device is None:
        cairn._device = cairn._start_device()
    for shim in (tester_shim, cairn):
        shim._wire_delivery()
    return cairn, roots, fired


def _troubles(*holders) -> list[str]:
    return [r.get("pointer") for h in holders for r in h.held_diagnostics()
            if r.get("gate") == "raise_trouble"]


def _hourly(cairn) -> dict:
    verbs = cairn._device.declared_verbs()
    return verbs["ask-tester-reseal-yellow"]({"body": {"scheduled": "test-tier-hourly"}})


def _open(cairn) -> list[str]:
    dev = cairn._device
    with dev._asks_lock:
        return list(dev._asks)


def test_a_second_hourly_yields_to_an_open_hourly():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    tester = _StubTester()
    tester.release.clear()                       # the first hourly is still running
    with tempfile.TemporaryDirectory(prefix="proof-9091-yield-") as d, \
            scratch_bus.scratch_bus("p9091_yield") as bus:
        cairn, _roots, _fired = _rig(bus, Path(d), tester)
        try:
            first = _hourly(cairn)
            assert first["outcome"] == "asked", first
            assert _wait(lambda: tester.asked == ["reseal-yellow"]), tester.asked
            second = _hourly(cairn)
            assert second["outcome"] == "yielded", second
            named = {v for v in second.values() if isinstance(v, str)}
            assert first["envelope"] in named, f"the yield does not name the open ask: {second}"
            time.sleep(0.3)
            assert tester.asked == ["reseal-yellow"], tester.asked
        finally:
            tester.release.set()


def test_an_open_ask_past_its_stale_bound_leaves_loudly_and_the_hourly_asks():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    tester = _StubTester()
    tester.release.clear()                       # its answer never comes back in time
    before = os.environ.get(_STALE_ENV)
    os.environ[_STALE_ENV] = "0.5"
    try:
        with tempfile.TemporaryDirectory(prefix="proof-9091-stale-") as d, \
                scratch_bus.scratch_bus("p9091_stale") as bus:
            cairn, _roots, _fired = _rig(bus, Path(d), tester)
            try:
                first = _hourly(cairn)
                assert first["outcome"] == "asked", first
                assert _wait(lambda: tester.asked == ["reseal-yellow"]), tester.asked
                time.sleep(0.8)                  # past the bound
                second = _hourly(cairn)
                assert second["outcome"] == "asked", second
                assert first["envelope"] not in _open(cairn), _open(cairn)
                troubles = _troubles(cairn, cairn._device)
                assert len(troubles) == 1, f"want one trouble naming the stale ask: {troubles}"
                assert _wait(lambda: tester.asked == ["reseal-yellow"] * 2), tester.asked
            finally:
                tester.release.set()
    finally:
        if before is None:
            os.environ.pop(_STALE_ENV, None)
        else:
            os.environ[_STALE_ENV] = before


def test_an_answered_hourly_lets_the_next_one_ask():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    tester = _StubTester()
    with tempfile.TemporaryDirectory(prefix="proof-9091-answered-") as d, \
            scratch_bus.scratch_bus("p9091_answered") as bus:
        cairn, _roots, _fired = _rig(bus, Path(d), tester)
        first = _hourly(cairn)
        assert first["outcome"] == "asked", first
        assert _wait(lambda: first["envelope"] not in _open(cairn)), \
            f"the answered ask is still open: {_open(cairn)}"
        second = _hourly(cairn)
        assert second["outcome"] == "asked", second
        assert _wait(lambda: tester.asked == ["reseal-yellow"] * 2), tester.asked


def main() -> int:
    failed = 0
    for name in PROVES["9091a747be36"].values():
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['9091a747be36']) - failed}/{len(PROVES['9091a747be36'])} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
