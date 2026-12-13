#!/usr/bin/env python3
"""Proof for ticket 185cee7cce24, clauses 1-6: the base shim fires each due entry on its
device's scheduled list (outline 5.9, 5.6.4.6).

A fixture shim (device ``fixture-185c``) carries a scratch class root for its schedule.json and a
scratch file for its last_fired, and a recording bus. Nothing reads or writes the live
cairn/devices/ or ~/.cairn. Times are built in local time (the cadences are local), on December
dates, so no daylight-saving edge falls inside a tooth.

  (1) a pulse at a due time fires the entry's verb once and records last_fired; the next pulse
      in the same slot fires nothing;
  (2) after a gap spanning three slots, the next pulse fires the entry once;
  (3) set refuses a verb the device does not declare and a cadence it cannot read, naming each,
      and writes nothing;
  (4) list, show and get answer from schedule.json as written;
  (5) the list is read from <class root>/<device>/<instance>/schedule.json as
      [{name, cadence, verb, why}]; hourly, daily@HH:MM and weekly@<Day> HH:MM parse; an entry
      whose cadence does not parse is reported by name and fires nothing;
  (6) a sub-second beat and a 60 s beat over the same hour each fire an hourly entry exactly
      once; the fire pokes the device's own verb, and last_fired moves only on an ok poke.

The subject is imported inside each tooth, so a hollow build reds per tooth.

    bin/cairn test cairn/tools/base/proofs/test_a_due_scheduled_entry_fires_on_the_pulse.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"185cee7cce24": {
    "1": "test_a_due_entry_fires_once_and_records_last_fired",
    "2": "test_a_gap_of_three_slots_fires_once",
    "3": "test_set_refuses_an_undeclared_verb_and_an_unreadable_cadence",
    "4": "test_list_show_and_get_answer_from_the_file",
    "5": "test_the_list_is_read_from_the_instance_address_and_a_bad_cadence_is_named",
    "6": "test_any_beat_fires_once_and_only_an_ok_poke_moves_last_fired",
}}

DEVICE = "fixture-185c"


def _local(*args) -> datetime:
    return datetime(*args).astimezone()


class _Bus:
    def __init__(self, refuse: bool = False) -> None:
        self.posts: list[dict] = []
        self.refuse = refuse

    def post(self, **kw) -> dict:
        if self.refuse:
            raise RuntimeError("bus refused the poke")
        if kw.get("channel") != "announce":
            self.posts.append(kw)
        return {"id": f"env-{len(self.posts)}"}

    def wire_delivery(self, device_id: str, deliver=None) -> None:
        pass

    def undelivered(self, **kw) -> list:
        return []

    def read(self, **kw) -> list:
        return []

    def count(self, **kw) -> int:
        return 0


def _shim(entries, bus=None, verbs=("sleep", "check")):
    """A fixture shim over a scratch class root; returns (shim, schedule_path, last_fired_path)."""
    from cairn.tools.base.shim import BaseShim
    root = scratch_dir("sched-185c-")
    sched = root / "class" / DEVICE / "0" / "schedule.json"
    fired = root / "instance" / DEVICE / "0" / "scheduler" / "last_fired.json"
    if entries is not None:
        sched.parent.mkdir(parents=True, exist_ok=True)
        sched.write_text(json.dumps(entries, indent=1) + "\n")

    class _Fixture(BaseShim):
        device_id = DEVICE

        def __init__(self, bus=None):
            super().__init__(bus=bus)
            self._delivery_wired = True  # the proof's subject is the schedule, not mail wiring

        def declared_contract(self) -> dict:
            return {"verbs": list(verbs), "panes": []}

        def _schedule_path(self) -> Path:
            return sched

        def _last_fired_path(self) -> Path:
            return fired

    return _Fixture(bus=bus), sched, fired


def _fires(record: dict) -> list[dict]:
    return [s for s in record.get("scheduled", []) if s.get("outcome") == "ok"]


HOURLY = [{"name": "tick", "cadence": "hourly", "verb": "check", "why": "fixture hourly"}]


def test_a_due_entry_fires_once_and_records_last_fired() -> None:
    bus = _Bus()
    shim, _, fired = _shim(HOURLY, bus)
    assert not _fires(shim.on_pulse(_local(2026, 12, 13, 9, 59, 50))), "the first sight fired"
    rec = shim.on_pulse(_local(2026, 12, 13, 10, 0, 5))
    assert len(_fires(rec)) == 1 and len(bus.posts) == 1, (rec, bus.posts)
    assert bus.posts[0]["verb"] == "check" and bus.posts[0]["to"] == DEVICE, bus.posts
    stamped = json.loads(fired.read_text())
    assert "tick" in stamped, stamped
    rec = shim.on_pulse(_local(2026, 12, 13, 10, 30, 0))
    assert not _fires(rec) and len(bus.posts) == 1, ("fired twice in one slot", rec)


def test_a_gap_of_three_slots_fires_once() -> None:
    bus = _Bus()
    shim, _, _ = _shim(HOURLY, bus)
    shim.on_pulse(_local(2026, 12, 13, 9, 59, 0))
    shim.on_pulse(_local(2026, 12, 13, 10, 0, 1))
    assert len(bus.posts) == 1, bus.posts
    rec = shim.on_pulse(_local(2026, 12, 13, 13, 0, 30))  # slots 11:00, 12:00, 13:00 all fell
    assert len(_fires(rec)) == 1 and len(bus.posts) == 2, (rec, bus.posts)


def test_set_refuses_an_undeclared_verb_and_an_unreadable_cadence() -> None:
    shim, sched, _ = _shim(HOURLY)
    before = sched.read_bytes()
    r = shim.resolve(["scheduler", "set", "bad", "--cadence", "fortnightly", "--verb", "dance",
                      "--why", "fixture"])
    assert r["exit"] == 2, r
    assert "dance" in r["text"] and "fortnightly" in r["text"], r["text"]
    assert sched.read_bytes() == before, "a refused set wrote the list"
    r = shim.resolve(["scheduler", "set", "nightly", "--cadence", "daily@03:00", "--verb", "sleep",
                      "--why", "fixture nightly"])
    assert r["exit"] == 0, r
    names = [e["name"] for e in json.loads(sched.read_text())]
    assert names == ["tick", "nightly"], names


def test_list_show_and_get_answer_from_the_file() -> None:
    entries = HOURLY + [{"name": "weekly-ssd", "cadence": "weekly@Sun 04:30", "verb": "check",
                         "why": "fixture weekly"}]
    shim, sched, _ = _shim(entries)
    got = shim.resolve(["scheduler", "get"])
    assert got["exit"] == 0, got
    assert got["data"]["entries"] == json.loads(sched.read_text()), got["data"]
    for verb in ("list", "show"):
        r = shim.resolve(["scheduler", verb])
        assert r["exit"] == 0 and "tick" in r["text"] and "weekly-ssd" in r["text"], (verb, r)
    one = shim.resolve(["scheduler", "get", "weekly-ssd"])
    assert one["exit"] == 0 and one["data"]["entries"] == [entries[1]], one


def test_the_list_is_read_from_the_instance_address_and_a_bad_cadence_is_named() -> None:
    from cairn.tools.base import scheduler
    root = scratch_dir("sched-185c-addr-")
    assert scheduler.schedule_path(DEVICE, 0, class_root=root) == root / DEVICE / "0" / "schedule.json"
    for good in ("hourly", "daily@03:00", "weekly@Mon 07:15"):
        scheduler.parse_cadence(good)
    bus = _Bus()
    entries = HOURLY + [{"name": "garbled", "cadence": "every so often", "verb": "check",
                         "why": "fixture bad"}]
    shim, _, _ = _shim(entries, bus)
    shim.on_pulse(_local(2026, 12, 13, 9, 59, 0))
    rec = shim.on_pulse(_local(2026, 12, 13, 10, 0, 1))
    bad = [s for s in rec["scheduled"] if s.get("name") == "garbled"]
    assert bad and bad[0]["outcome"] == "unreadable", rec["scheduled"]
    assert len(bus.posts) == 1 and bus.posts[0]["body"].get("scheduled") == "tick", bus.posts
    bare, _, _ = _shim(None, _Bus())
    assert "scheduled" not in bare.on_pulse(_local(2026, 12, 13, 10, 0, 1)), \
        "a device with no schedule.json grew a scheduled key"


def test_any_beat_fires_once_and_only_an_ok_poke_moves_last_fired() -> None:
    start = _local(2026, 12, 13, 9, 30, 0)
    for beat in (0.5, 60.0):
        bus = _Bus()
        shim, _, _ = _shim(HOURLY, bus)
        t = start
        while t < start + timedelta(hours=1):
            shim.on_pulse(t)
            t += timedelta(seconds=beat)
        assert len(bus.posts) == 1, (beat, len(bus.posts))
    refusing = _Bus(refuse=True)
    shim, _, fired = _shim(HOURLY, refusing)
    shim.on_pulse(_local(2026, 12, 13, 9, 59, 0))
    seeded = fired.read_text()
    rec = shim.on_pulse(_local(2026, 12, 13, 10, 0, 1))
    assert [s["outcome"] for s in rec["scheduled"]] == ["refused"], rec["scheduled"]
    assert fired.read_text() == seeded, "a refused poke moved last_fired"
    refusing.refuse = False
    rec = shim.on_pulse(_local(2026, 12, 13, 10, 0, 2))
    assert len(_fires(rec)) == 1, ("the refused slot did not fire on the next pulse", rec)
    unwired, _, ufired = _shim(HOURLY, None)
    unwired.on_pulse(_local(2026, 12, 13, 9, 59, 0))
    useeded = ufired.read_text()
    rec = unwired.on_pulse(_local(2026, 12, 13, 10, 0, 1))
    assert [s["outcome"] for s in rec["scheduled"]] == ["unwired"], rec["scheduled"]
    assert ufired.read_text() == useeded, "an unwired poke moved last_fired"


def _main() -> int:
    failed = []
    for name in PROVES["185cee7cce24"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth reports, none aborts the run
            print(f"  FAIL  {name}: {type(exc).__name__}: {exc}")
            failed.append(name)
    print("RED" if failed else "GREEN")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
