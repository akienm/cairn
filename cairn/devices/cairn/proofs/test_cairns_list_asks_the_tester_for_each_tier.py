"""Proof for ticket c811a8b1b8c7 — Cairn's scheduled list asks the tester for the daily and
weekly runs (outline 9.4.2.3.7, 5.9, 5.3.3.1) — and for ticket 5f010cd07eae, which made the full
run daily at 23:00 as its own entry and took the hourly off the list (outline 9.4.2.3.7.2).

Teeth, one per outcome:

  c811 1. Cairn's schedule.json carries test-tier-daily, sleep and test-tier-weekly. Served by
     the real cairn shim at a moment both test tiers are due, the tester is sent run-every-proof
     once and weekly-run once, and the serve returns while the tester is still running (the ask
     never holds Cairn's pulse). Served again at the same moment, nothing is sent again.
  c811 2. sleep-check inside an away window mints a cycle through Cairn's own sleep; a second
     sleep-check, with that cycle already run, is not due and mints nothing. (The daily ask left
     sleep with 5f010cd07eae; that sleep now asks the tester nothing is that ticket's tooth 2.)
  c811 3. A tester that refuses raises a trouble naming the tier; a tester with no such verb
     bounces and the bounce is raised. The ask's own answer says asked, never done.
  5f01 1. schedule.json carries test-tier-daily at daily@23:00 and no test-tier-hourly, and the
     list served at a 23:00 slot, with every tier entry a slot behind, asks the tester
     run-every-proof once and reseal-yellow never.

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

PROVES = {
    "c811a8b1b8c7": {
        "1": "test_the_list_sends_the_daily_and_weekly_asks_once_without_holding_the_pulse",
        "2": "test_sleep_on_the_list_mints_cairns_own_sleep_once",
        "3": "test_a_refused_or_bounced_ask_is_raised_and_never_reads_as_done",
    },
    "5f010cd07eae": {
        "1": "test_at_23_00_the_list_asks_run_every_proof_once_and_reseal_yellow_never",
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


def test_the_list_sends_the_daily_and_weekly_asks_once_without_holding_the_pulse():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    from cairn.tools.base import scheduler
    entries, bad = scheduler.read_list(scheduler.schedule_path("cairn"))
    assert bad == [], bad
    got = {e["name"]: (e["cadence"], e["verb"]) for e in entries}
    want = {"test-tier-daily": ("daily@23:00", "ask-tester-run-every-proof"),
            "sleep": ("hourly", "sleep-check"),
            "test-tier-weekly": ("weekly@Sun 02:00", "ask-tester-weekly-run")}
    assert got == want, got
    tester = _StubTester()
    tester.release.clear()                       # the tester's run is still going
    with tempfile.TemporaryDirectory(prefix="proof-c811-list-") as d, \
            scratch_bus.scratch_bus("c811_list") as bus:
        cairn, roots, fired = _rig(bus, Path(d), tester)
        now = datetime.now(timezone.utc)
        daily = scheduler.latest_slot("daily@23:00", now)
        weekly = scheduler.latest_slot("weekly@Sun 02:00", now)
        # Both tiers fired one slot ago; sleep was never seen, so it seeds and fires nothing.
        fired.write_text(json.dumps({"test-tier-daily": (daily - timedelta(days=1)).isoformat(),
                                     "test-tier-weekly": (weekly - timedelta(days=7)).isoformat()}))
        served = {}
        t = threading.Thread(target=lambda: served.setdefault("out", cairn._serve_schedule(now)))
        t.start()
        t.join(10)
        assert not t.is_alive(), "the serve did not return while the tester was still running"
        out = served["out"]
        assert sorted(r.get("name") for r in out) == ["test-tier-daily", "test-tier-weekly"], out
        assert all(r.get("outcome") == "ok" for r in out), out
        assert _wait(lambda: sorted(tester.asked) == ["run-every-proof", "weekly-run"]), tester.asked
        tester.release.set()
        again = cairn._serve_schedule(now)
        assert again == [], again
        time.sleep(0.3)
        assert sorted(tester.asked) == ["run-every-proof", "weekly-run"], tester.asked


def test_sleep_on_the_list_mints_cairns_own_sleep_once():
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
        second = verbs["sleep-check"]({"body": {"scheduled": "sleep"}})
        assert second["due"] is False and not second["minted"], second
        assert token.standing(roots)["cycle_id"] == first["minted"], token.standing(roots)


def _local_at(hour: int) -> datetime:
    """Today at ``hour``:00:30 local, aware: a moment just past that hour's slot."""
    return datetime.now().astimezone().replace(hour=hour, minute=0, second=30, microsecond=0)


def test_at_23_00_the_list_asks_run_every_proof_once_and_reseal_yellow_never():
    from cairn.devices.cairn.tools.scratch_bus import scratch_bus
    from cairn.tools.base import scheduler
    entries, bad = scheduler.read_list(scheduler.schedule_path("cairn"))
    assert bad == [], bad
    got = {e["name"]: e["cadence"] for e in entries}
    assert got.get("test-tier-daily") == "daily@23:00", (
        f"schedule.json carries no test-tier-daily at daily@23:00: {got}")
    assert "test-tier-hourly" not in got, f"schedule.json still carries test-tier-hourly: {got}"
    tester = _StubTester()
    with tempfile.TemporaryDirectory(prefix="proof-5f01-daily-") as d, \
            scratch_bus.scratch_bus("p5f01_daily") as bus:
        cairn, roots, fired = _rig(bus, Path(d), tester)
        now = _local_at(23)
        # Every entry but sleep fired one slot of its own ago, so each is due now; sleep was
        # never seen, so it seeds and fires nothing.
        stamps = {}
        for e in entries:
            if e["name"] == "sleep":
                continue
            slot = scheduler.latest_slot(e["cadence"], now)
            stamps[e["name"]] = scheduler.latest_slot(e["cadence"], slot - timedelta(seconds=1)).isoformat()
        stamps["test-tier-weekly"] = scheduler.latest_slot("weekly@Sun 02:00", now).isoformat()
        fired.write_text(json.dumps(stamps))
        out = cairn._serve_schedule(now)
        assert [r.get("name") for r in out] == ["test-tier-daily"], out
        assert _wait(lambda: tester.asked == ["run-every-proof"]), tester.asked
        time.sleep(0.3)
        assert tester.asked == ["run-every-proof"], (
            f"at 23:00 the tester was asked {tester.asked}, not run-every-proof once")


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
