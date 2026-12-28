"""PROOF for ticket 267cdaed07d4: the system device runs on the ground loop's beat, live-shaped.

Measured 2026-12-28 (orchestrator, then CC): ~/.cairn/devices/cairn/0/machines/sleep_cycle/
cycle.json minted every morning since at least 12-24 reads roster [] closed_by "nothing to
visit", while /var/run/reboot-required stands on this box. The reboot path 52c245af0adc and
31c2f45d714d proved was measured in-process, never on the live wiring, which had four gaps:
no groundloop/pulse.py, no declared instance, and no shim.py the bus could build with
``bus=`` alone (so a pulse naming the device raised LookupError in the bus).

So these teeth measure the WIRING, the way the box runs it, and not the device's insides:

  1. test_the_beat_launches_the_system_devices_pulse: the ground loop's spawn list is the rack
     (cairn.tools.rack) and each device's ``groundloop/pulse.py`` (heartbeat.spawn_pulses);
     system_rackmount is in the rack, its pulse.py is a file, and the pulse names exactly the
     declared instance ``0`` (pulse_entry.declared_instances, outline 5.7.3.4).
  2. test_one_real_pulse_holds_the_shim_and_announces_sleep: on the run's own bus (the tester's
     instance seal swaps ~/.cairn, so the bus is the seal's, never the live one), the real
     pulse.py runs once as the beat runs it, a child process with PYTHONPATH at the repo; then
     the bus holds system_rackmount, from this device's own shim.py, and the device's newest
     announced menu carries ``sleep``, which is what the 06:00 mint's roster reads
     (token.roster: a rack id whose latest announce lists the sleep verb).

Scope (ticket constraint): instance 0 on the box whose bus is local. A host-qualified system
device on another box's bus is ruled out: it would run in that bus's process and read that
box's /var/run/reboot-required.

    bin/cairn test cairn/devices/system_rackmount/proofs/test_the_system_device_runs_on_the_beat.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.base.pulse_entry import declared_instances  # noqa: E402
from cairn.tools.bus_client.bus_client import reach  # noqa: E402
from cairn.tools.bus_client.remote import ensure_bus, exchange  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402
from cairn.tools.rack.rack import rack  # noqa: E402

PROVES = {"267cdaed07d4": {
    "1": "test_the_beat_launches_the_system_devices_pulse",
    "2": "test_one_real_pulse_holds_the_shim_and_announces_sleep",
}}

DEVICE = "system_rackmount"
DEVICE_DIR = Path(__file__).resolve().parents[1]
PULSE = DEVICE_DIR / "groundloop" / "pulse.py"
SETTLE_S = 60.0   # a shim's wake is bounded at 60 s (outline 5.5.3.9)


def _folder() -> Path:
    """The folder the ground loop's spawn list holds for this device: the rack's own row."""
    rows = {device: folder for device, folder, _shim in rack(None)}
    assert DEVICE in rows, f"{DEVICE} is not in the rack, so the beat never visits it: {sorted(rows)}"
    return Path(rows[DEVICE])


def _held() -> dict:
    stats = exchange({"op": "stats"})
    body = stats.get("json") or {}
    return {"held": body.get("held") or [], "shims": body.get("shims") or {}}


def _menus(bus) -> list:
    menus = []
    for rec in bus.read(to=DEVICE, channel="announce"):
        body = rec.get("body")
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except ValueError:
                continue
        if isinstance(body, dict) and isinstance(body.get("verbs"), list):
            menus.append(body["verbs"])
    return menus


def test_the_beat_launches_the_system_devices_pulse():
    folder = _folder()
    pulse = folder / "groundloop" / "pulse.py"
    assert pulse.is_file(), (
        f"the beat lists {DEVICE} as NOT FOUND: no {pulse.relative_to(_REPO_ROOT)}, so nothing "
        "ever tells the bus this device has a beat")
    got = declared_instances(folder)
    assert got == ["0"], (
        f"the pulse names instances {got}; it must name exactly the declared instance 0 "
        f"(cairn/devices/{DEVICE}/0/, outline 5.7.3.4)")


def test_one_real_pulse_holds_the_shim_and_announces_sleep():
    assert PULSE.is_file(), f"no {PULSE.relative_to(_REPO_ROOT)} to run"
    ensure_bus()
    child = subprocess.run(
        [sys.executable, str(PULSE)], cwd=str(_REPO_ROOT),
        env={**os.environ, "PYTHONPATH": str(_REPO_ROOT)},
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
    assert child.returncode == 0, f"pulse.py exited {child.returncode}: {child.stderr[-800:]}"
    record = json.loads(child.stdout.strip().splitlines()[-1])
    assert record.get("sent") == ["0"], f"the pulse did not tell the bus instance 0: {record}"
    bus = reach()
    deadline = time.monotonic() + SETTLE_S
    held, menus = {}, []
    while time.monotonic() < deadline:
        held = _held()
        menus = _menus(bus)
        if DEVICE in held["held"] and menus:
            break
        time.sleep(0.5)
    assert DEVICE in held["held"], (
        f"one pulse left {DEVICE} unheld on the bus (held: {held['held']}); the bus could not "
        "build its shim from disk")
    origin = str(held["shims"].get(DEVICE) or "")
    assert origin.startswith(str(DEVICE_DIR)), (
        f"the held {DEVICE} shim came from {origin!r}, not from this device's own folder")
    assert menus, f"{DEVICE} is held but announced no verb menu, so the sleep roster cannot see it"
    assert "sleep" in menus[-1], (
        f"{DEVICE}'s newest announced menu {menus[-1]} does not carry sleep, so the 06:00 "
        "rotation never visits it")


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
