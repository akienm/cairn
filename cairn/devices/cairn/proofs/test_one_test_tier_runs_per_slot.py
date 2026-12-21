"""Proof for ticket 7f744cd1da4b — Cairn's list runs one test tier per slot (outline 9.4.2.3.7.2;
trouble the-hourly-and-daily-tiers-collide-in-one-slot) — and for ticket 5f010cd07eae, which took
the daily ask out of sleep and the hourly off the list.

Teeth:

  7f74 1. Served by the real cairn shim at the 23:00 slot, where sleep (an away window) and the
     daily are both due, the tester is asked run-every-proof once and nothing else; while that
     daily runs, an on-demand reseal-yellow ask reads outcome 'yielded'.
  5f01 2. Minting the sleep cycle asks the tester nothing.
  5f01 3. The list served at a 22:00 slot, with every entry but sleep one slot of its own behind,
     asks the tester for no tier.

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

PROVES = {
    "7f744cd1da4b": {
        "1": "test_in_one_slot_only_the_daily_is_asked_and_an_ask_beside_it_yields",
    },
    "5f010cd07eae": {
        "2": "test_minting_the_sleep_cycle_asks_the_tester_nothing",
        "3": "test_a_22_00_slot_asks_the_tester_for_no_tier",
    },
}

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


def _local_at(hour: int) -> datetime:
    """Today at ``hour``:00:30 local, aware: a moment just past that hour's slot."""
    return datetime.now().astimezone().replace(hour=hour, minute=0, second=30, microsecond=0)


def _one_slot_behind(entries, now, *, skip=()) -> dict:
    """last_fired for every entry not in ``skip``: the slot before its latest, so each is due."""
    out = {}
    for e in entries:
        if e["name"] in skip:
            continue
        slot = scheduler_mod().latest_slot(e["cadence"], now)
        out[e["name"]] = scheduler_mod().latest_slot(e["cadence"], slot - timedelta(seconds=1)).isoformat()
    return out


def scheduler_mod():
    from cairn.tools.base import scheduler
    return scheduler


def test_in_one_slot_only_the_daily_is_asked_and_an_ask_beside_it_yields():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    scheduler = scheduler_mod()
    entries, bad = scheduler.read_list(scheduler.schedule_path("cairn"))
    assert bad == [], bad
    tester = _StubTester()
    tester.release.clear()                       # the daily is still running
    with tempfile.TemporaryDirectory(prefix="proof-7f74-slot-") as d, \
            scratch_bus.scratch_bus("p7f74_slot") as bus:
        cairn, roots, fired = _rig(bus, Path(d), tester)
        now = _local_at(23)
        stamps = _one_slot_behind(entries, now)
        stamps["test-tier-weekly"] = scheduler.latest_slot("weekly@Sun 02:00", now).isoformat()
        fired.write_text(json.dumps(stamps))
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
        assert "sleep" in [r.get("name") for r in out], out
        assert _wait(lambda: "run-every-proof" in tester.asked), tester.asked
        answer = verbs["ask-tester-reseal-yellow"]({"body": {"scheduled": "on-demand"}})
        assert answer["outcome"] == "yielded", answer
        time.sleep(0.3)
        assert tester.asked == ["run-every-proof"], tester.asked
        tester.release.set()


def test_minting_the_sleep_cycle_asks_the_tester_nothing():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    tester = _StubTester()
    with tempfile.TemporaryDirectory(prefix="proof-5f01-mint-") as d, \
            scratch_bus.scratch_bus("p5f01_mint") as bus:
        cairn, roots, _ = _rig(bus, Path(d), tester)
        minted = cairn._device.declared_verbs()["sleep-cycle"]({"body": {"act": "mint"}})
        assert minted.get("cycle"), minted
        time.sleep(0.5)
        assert tester.asked == [], f"minting the sleep cycle asked the tester {tester.asked}"


def test_a_22_00_slot_asks_the_tester_for_no_tier():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    scheduler = scheduler_mod()
    entries, bad = scheduler.read_list(scheduler.schedule_path("cairn"))
    assert bad == [], bad
    tester = _StubTester()
    with tempfile.TemporaryDirectory(prefix="proof-5f01-2200-") as d, \
            scratch_bus.scratch_bus("p5f01_2200") as bus:
        cairn, roots, fired = _rig(bus, Path(d), tester)
        now = _local_at(22)
        # The list as it stood an hour before: every entry fired at its latest slot as of 21:00, so
        # only what the 22:00 hour brings is due. Sleep fired this slot (its own clock is not what
        # this tooth measures).
        before = now - timedelta(hours=1)
        stamps = {e["name"]: scheduler.latest_slot(e["cadence"], before).isoformat() for e in entries}
        stamps["sleep"] = scheduler.latest_slot("hourly", now).isoformat()
        fired.write_text(json.dumps(stamps))
        out = cairn._serve_schedule(now)
        time.sleep(0.5)
        assert tester.asked == [], (
            f"the 22:00 slot asked the tester {tester.asked} (served {[r.get('name') for r in out]})")


def main() -> int:
    failed = 0
    names = [n for teeth in PROVES.values() for n in teeth.values()]
    for name in names:
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(names) - failed}/{len(names)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
