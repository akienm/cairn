"""Proof for ticket 7f744cd1da4b — Cairn's list runs one test tier per slot: sleep is served before
the hourly, and the hourly yields to a daily in flight (outline 9.4.2.3.7.2-3; trouble
the-hourly-and-daily-tiers-collide-in-one-slot).

One tooth, one outcome:

  1. schedule.json lists sleep before test-tier-hourly. Served by the real cairn shim at a slot
     where sleep (an away window) and the hourly are both due, the tester is asked
     run-every-proof once and reseal-yellow never; while that daily runs, the hourly's own
     answer reads outcome 'yielded'.

The owed-daily debt (a refused daily paid at the next slot) is its child ticket, held on
open-d3ecc504e388; its teeth live with it.

THE WORLD IS A SCRATCH BUS holding the real cairn shim pointed at temp roots and a stub tester
that records what it is asked — the harness of
cairn/devices/cairn/proofs/test_cairns_list_asks_the_tester_for_each_tier.py, copied (RULE 1:
a proof measures its own component; it does not import a sibling proof). Every diagnostic is
HELD, so no trouble reaches the live logs tree. What the build added is imported at call time.

    python3 cairn/devices/cairn/proofs/test_one_test_tier_runs_per_slot.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"7f744cd1da4b": {
    "1": "test_in_one_slot_the_daily_is_asked_and_the_hourly_yields",
}}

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


def test_in_one_slot_the_daily_is_asked_and_the_hourly_yields():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    from cairn.tools.base import scheduler
    entries, bad = scheduler.read_list(scheduler.schedule_path("cairn"))
    assert bad == [], bad
    names = [e["name"] for e in entries]
    assert names.index("sleep") < names.index("test-tier-hourly"), names
    tester = _StubTester()
    tester.release.clear()                       # the daily is still running
    with tempfile.TemporaryDirectory(prefix="proof-7f74-slot-") as d, \
            scratch_bus.scratch_bus("p7f74_slot") as bus:
        cairn, roots, fired = _rig(bus, Path(d), tester)
        now = datetime.now(timezone.utc)
        hourly = scheduler.latest_slot("hourly", now)
        fired.write_text(json.dumps({
            "test-tier-hourly": (hourly - timedelta(hours=1)).isoformat(),
            "sleep": (hourly - timedelta(hours=1)).isoformat(),
            "test-tier-weekly": scheduler.latest_slot("weekly@Sun 02:00", now).isoformat()}))
        verbs = cairn._device.declared_verbs()
        verbs["away"]({"body": {"act": "set", "start": (now - timedelta(hours=1)).isoformat(),
                                "end": (now + timedelta(hours=1)).isoformat(),
                                "why": "proof 7f744cd1da4b: an away window makes sleep due now"}})
        served = {}
        t = threading.Thread(target=lambda: served.setdefault("out", cairn._serve_schedule(now)))
        t.start()
        t.join(15)
        assert not t.is_alive(), "the serve did not return while the daily was running"
        out = served["out"]
        assert sorted(r.get("name") for r in out) == ["sleep", "test-tier-hourly"], out
        assert _wait(lambda: tester.asked == ["run-every-proof"]), tester.asked
        answer = verbs["ask-tester-reseal-yellow"]({"body": {"scheduled": "test-tier-hourly"}})
        assert answer["outcome"] == "yielded", answer
        time.sleep(0.3)
        assert tester.asked == ["run-every-proof"], tester.asked
        tester.release.set()


def main() -> int:
    failed = 0
    for name in PROVES["7f744cd1da4b"].values():
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['7f744cd1da4b']) - failed}/{len(PROVES['7f744cd1da4b'])} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
