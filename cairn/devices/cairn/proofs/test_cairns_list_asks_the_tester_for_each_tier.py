"""Proof for ticket c811a8b1b8c7 — Cairn's scheduled list asks the tester for the hourly, daily
and weekly runs (outline 9.4.2.3.7, 5.9, 5.3.3.1).

Teeth, one per outcome:

  1. Cairn's schedule.json carries test-tier-hourly, sleep and test-tier-weekly. Served by the
     real cairn shim at a moment both test tiers are due, the tester is sent reseal-yellow once
     and weekly-run once, and the serve returns while the tester is still running (the ask
     never holds Cairn's pulse). Served again at the same moment, nothing is sent again.
  2. sleep-check inside an away window mints a cycle through Cairn's own sleep, which sends
     run-every-proof to the tester once; a second sleep-check, with that cycle already run,
     is not due and sends nothing.
  3. A tester that refuses raises a trouble naming the tier; a tester with no such verb bounces
     and the bounce is raised. The ask's own answer says asked, never done.

THE WORLD IS A SCRATCH BUS (cairn/devices/cairn/tools/scratch_bus) holding the real cairn shim,
pointed at temp roots, and a stub tester that records what it is asked. Every diagnostic is
HELD (set_diagnostic_receiver(None)), so no trouble reaches the live logs tree.

    python3 cairn/devices/cairn/proofs/test_cairns_list_asks_the_tester_for_each_tier.py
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

PROVES = {"c811a8b1b8c7": {
    "1": "test_the_list_sends_the_hourly_and_weekly_asks_once_without_holding_the_pulse",
    "2": "test_sleep_on_the_list_sends_the_daily_ask_once_inside_cairns_own_sleep",
    "3": "test_a_refused_or_bounced_ask_is_raised_and_never_reads_as_done",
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

    def __init__(self, verbs=TIER_VERBS, answer=None) -> None:
        self.asked: list[str] = []
        self.release = threading.Event()
        self.release.set()
        self._verbs = verbs
        self._answer = answer or {"accepted": True}

    @property
    def device_id(self) -> str:
        return "tester"

    def declared_verbs(self) -> dict:
        return {v: (lambda env, v=v: self._run(v)) for v in self._verbs}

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
    # Delivery wires on a shim's first pulse; wired here instead, so no pulse serves the
    # schedule behind the tooth's back.
    for shim in (tester_shim, cairn):
        shim._wire_delivery()
    return cairn, roots, fired


def _troubles(*holders) -> list[str]:
    return [r.get("pointer") for h in holders for r in h.held_diagnostics()
            if r.get("gate") == "raise_trouble"]


def test_the_list_sends_the_hourly_and_weekly_asks_once_without_holding_the_pulse():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    from cairn.tools.base import scheduler
    entries, bad = scheduler.read_list(scheduler.schedule_path("cairn"))
    assert bad == [], bad
    got = {e["name"]: (e["cadence"], e["verb"]) for e in entries}
    want = {"test-tier-hourly": ("hourly", "ask-tester-reseal-yellow"),
            "sleep": ("hourly", "sleep-check"),
            "test-tier-weekly": ("weekly@Sun 02:00", "ask-tester-weekly-run")}
    assert got == want, got
    tester = _StubTester()
    tester.release.clear()                       # the tester's run is still going
    with tempfile.TemporaryDirectory(prefix="proof-c811-list-") as d, \
            scratch_bus.scratch_bus("c811_list") as bus:
        cairn, roots, fired = _rig(bus, Path(d), tester)
        now = datetime.now(timezone.utc)
        hourly = scheduler.latest_slot("hourly", now)
        weekly = scheduler.latest_slot("weekly@Sun 02:00", now)
        # Both tiers fired one slot ago; sleep was never seen, so it seeds and fires nothing.
        fired.write_text(json.dumps({"test-tier-hourly": (hourly - timedelta(hours=1)).isoformat(),
                                     "test-tier-weekly": (weekly - timedelta(days=7)).isoformat()}))
        served = {}
        t = threading.Thread(target=lambda: served.setdefault("out", cairn._serve_schedule(now)))
        t.start()
        t.join(10)
        assert not t.is_alive(), "the serve did not return while the tester was still running"
        out = served["out"]
        assert sorted(r.get("name") for r in out) == ["test-tier-hourly", "test-tier-weekly"], out
        assert all(r.get("outcome") == "ok" for r in out), out
        assert _wait(lambda: sorted(tester.asked) == ["reseal-yellow", "weekly-run"]), tester.asked
        tester.release.set()
        again = cairn._serve_schedule(now)
        assert again == [], again
        time.sleep(0.3)
        assert sorted(tester.asked) == ["reseal-yellow", "weekly-run"], tester.asked


def test_sleep_on_the_list_sends_the_daily_ask_once_inside_cairns_own_sleep():
    from cairn.devices.cairn.machines.sleep_cycle import token
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    tester = _StubTester()
    with tempfile.TemporaryDirectory(prefix="proof-c811-sleep-") as d, \
            scratch_bus.scratch_bus("c811_sleep") as bus:
        cairn, roots, _ = _rig(bus, Path(d), tester)
        verbs = cairn._device.declared_verbs()
        now = datetime.now(timezone.utc)
        verbs["away"]({"body": {"act": "set", "start": (now - timedelta(hours=1)).isoformat(),
                                "end": (now + timedelta(hours=1)).isoformat(),
                                "why": "proof c811: an away window makes sleep due at once"}})
        first = verbs["sleep-check"]({"body": {"scheduled": "sleep"}})
        assert first["due"] is True and first["minted"], first
        cycle = token.standing(roots)
        assert cycle is not None and cycle["cycle_id"] == first["minted"], cycle
        assert _wait(lambda: tester.asked == ["run-every-proof"]), tester.asked
        second = verbs["sleep-check"]({"body": {"scheduled": "sleep"}})
        assert second["due"] is False and not second["minted"], second
        time.sleep(0.3)
        assert tester.asked == ["run-every-proof"], tester.asked


def test_a_refused_or_bounced_ask_is_raised_and_never_reads_as_done():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    refusing = _StubTester(answer={"refused": "ResealYellowBusy: a tier run holds the lock"})
    with tempfile.TemporaryDirectory(prefix="proof-c811-refused-") as d, \
            scratch_bus.scratch_bus("c811_refused") as bus:
        cairn, _, _ = _rig(bus, Path(d), refusing)
        answer = cairn._device.declared_verbs()["ask-tester-reseal-yellow"]({"body": {}})
        assert answer["outcome"] == "asked" and answer["asked"] == "reseal-yellow", answer
        assert _wait(lambda: "tester-refused-the-hourly-tier" in _troubles(cairn._device)), \
            _troubles(cairn._device)
    verbless = _StubTester(verbs=("reseal-yellow",))
    with tempfile.TemporaryDirectory(prefix="proof-c811-bounce-") as d, \
            scratch_bus.scratch_bus("c811_bounce") as bus:
        cairn, _, _ = _rig(bus, Path(d), verbless)
        answer = cairn._device.declared_verbs()["ask-tester-weekly-run"]({"body": {}})
        assert answer["outcome"] == "asked", answer
        assert _wait(lambda: any("weekly-run" in (p or "") for p in _troubles(cairn))), \
            _troubles(cairn, cairn._device)
        assert verbless.asked == [], verbless.asked


def main() -> int:
    failed = 0
    for name in PROVES["c811a8b1b8c7"].values():
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['c811a8b1b8c7']) - failed}/{len(PROVES['c811a8b1b8c7'])} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
