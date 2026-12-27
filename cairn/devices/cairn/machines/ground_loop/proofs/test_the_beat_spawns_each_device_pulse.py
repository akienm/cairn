"""Teeth for ticket 81eb3e46aed9 — the beat launches each device's groundloop/pulse.py.

Akien's outline (2026-10-17, ground_loop): the loop "launches a script in each device's
cairn/cairn/devices/<device>/groundloop called pulse.py", and its record holds "what it
spawned". 164da559823d (2026-10-05) had deleted the launcher; his answer to
open-a322e5166e5d restores it as a child process the loop never waits on. The record is
the outline's (V1 line 251, V2 5.5.3.5): each device found, its pulse.py's name or NOT
FOUND, the file's mtime, the pid it spawned.

One run of the loop, in a subprocess at cadence 0.5 s, over a scratch class root holding
four devices: alpha's pulse.py appends its pid to a marker, beta's sleeps 30 s, gamma's
raises, delta carries no groundloop/pulse.py. Every beat record the run writes is kept
by beat number, and each tooth reads that run. Clause keys follow the falsifier's (N)
markers. Every tooth needs the ``spawned`` key, so a loop that spawns nothing reds them all.
The run kills the loop and every pid it spawned before the teeth read.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "12df055f9830": {
        "1": "test_the_teardown_ends_each_spawn_where_killpg_does_not_exist",
    },
    "81eb3e46aed9": {
        "1": "test_alphas_pulse_runs_on_every_beat",
        "2": "test_the_beat_does_not_wait_on_a_sleeping_pulse",
        "3": "test_the_record_lists_each_spawn_with_device_path_mtime_and_pid",
        "4": "test_a_device_without_a_pulse_is_listed_not_found_and_not_spawned",
        "5": "test_a_raising_pulse_does_not_stop_the_next_beats_spawns",
    },
}

_CADENCE = 0.5
_PULSES = {
    "alpha": "import os\nwith open({marker!r}, 'a') as f:\n    f.write(f'{{os.getpid()}}\\n')\n",
    "beta": "import time\ntime.sleep(30)\n",
    "gamma": "raise RuntimeError('gamma pulse raises on purpose')\n",
}


def _end_spawned(records: dict) -> None:
    """End every pulse the beats spawned (ticket 12df055f9830).

    os.killpg and signal.SIGKILL do not exist on win32, and their AttributeError is not an
    OSError: the old inline teardown raised out of the module fixture there, so all five teeth
    errored together (measured red on akienlivingroom 2026-12-25; reproduced on Linux 2026-12-27
    with both names deleted: 5 errors, against 5 passed). On POSIX a pulse leads its own session,
    so its group is killed; elsewhere os.kill(pid, SIGTERM) is TerminateProcess."""
    for state in records.values():
        for entry in state.get("spawned") or []:
            pid = entry.get("pid") if isinstance(entry, dict) else None
            if not isinstance(pid, int):
                continue
            try:
                if hasattr(os, "killpg") and hasattr(signal, "SIGKILL"):
                    os.killpg(pid, signal.SIGKILL)
                else:
                    os.kill(pid, signal.SIGTERM)
            except OSError:
                pass


@pytest.fixture(scope="module")
def run():
    td = Path(str(scratch_dir("beat-spawns-each-device-pulse-proof-")))
    marker = td / "alpha-pulse-pids.txt"
    class_root = td / "class"
    for dev, src in _PULSES.items():
        d = class_root / "cairn" / "devices" / dev / "groundloop"
        d.mkdir(parents=True)
        (d / "pulse.py").write_text(src.format(marker=str(marker)), encoding="utf-8")
    (class_root / "cairn" / "devices" / "delta").mkdir(parents=True)
    watch = td / "watch"
    watch.mkdir()
    (watch / "loop_file.py").write_text("", encoding="utf-8")
    home = td / "home"
    src = ("import sys; sys.path.insert(0, %r)\n"
           "from pathlib import Path\n"
           "from cairn.devices.cairn.machines.ground_loop.__main__ import main\n"
           "raise SystemExit(main(home=Path(%r), cadence=%r, watch=Path(%r), "
           "class_root=Path(%r)))\n"
           % (str(_REPO), str(home), _CADENCE, str(watch), str(class_root)))
    proc = subprocess.Popen([sys.executable, "-c", src], cwd=str(_REPO),
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                            env={**os.environ, "PYTHONPATH": str(_REPO)})
    records: dict[int, dict] = {}
    first_seen = beat3_at = None
    try:
        end = time.monotonic() + 30
        while time.monotonic() < end:
            try:
                state = json.loads((home / "beat.json").read_text(encoding="utf-8"))["state"]
            except (OSError, ValueError, KeyError, TypeError):
                state = None
            if state:
                first_seen = first_seen or time.monotonic()
                records.setdefault(state.get("beats", 0), state)
                if state.get("beats", 0) > 3 and beat3_at is None:
                    beat3_at = time.monotonic()
                if state.get("beats", 0) >= 5:
                    break
            time.sleep(0.05)
        (home / "COMMAND_EXIT.flag").touch()
        proc.wait(timeout=30)
        time.sleep(1.0)   # the last beat's alpha writes its pid
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=30)
        _end_spawned(records)
    pids = marker.read_text(encoding="utf-8").split() if marker.exists() else []
    return {"records": records, "pids": pids, "class_root": class_root,
            "advance_s": (beat3_at - first_seen) if beat3_at and first_seen else None,
            "stderr": proc.stderr.read()[-400:] if proc.stderr else ""}


def _spawning(run) -> list[tuple[int, list]]:
    """Every beat >= 1 with its ``spawned`` list; asserts the key is there on each."""
    beats = sorted(b for b in run["records"] if b >= 1)
    assert beats, f"the loop wrote no beat: {run['stderr']}"
    out = []
    for b in beats:
        state = run["records"][b]
        assert "spawned" in state, f"beat {b}'s record has no 'spawned' key: {sorted(state)}"
        out.append((b, state["spawned"]))
    return out


def _devices(entries) -> set:
    return {e.get("device") for e in entries if isinstance(e, dict)}


def test_alphas_pulse_runs_on_every_beat(run):
    _spawning(run)
    assert len(set(run["pids"])) >= 2, \
        f"alpha's pulse.py ran {len(set(run['pids']))} time(s) over {len(run['records'])} beats"


def test_the_beat_does_not_wait_on_a_sleeping_pulse(run):
    spawning = _spawning(run)
    assert sum("beta" in _devices(e) for _, e in spawning) >= 3, \
        f"beta was not spawned on 3 beats: {spawning}"
    assert run["advance_s"] is not None and run["advance_s"] < 5, \
        f"the beat did not pass 3 within 5 s while beta slept: {run['advance_s']}"


def test_the_record_lists_each_spawn_with_device_path_mtime_and_pid(run):
    for b, entries in _spawning(run):
        assert {"alpha", "beta", "gamma"} <= _devices(entries), \
            f"beat {b}'s 'spawned' lacks a device: {entries}"
        for e in entries:
            if not isinstance(e, dict) or e.get("device") == "delta":
                continue
            assert e.get("device") and e.get("path") and isinstance(e.get("mtime"), float) \
                and isinstance(e.get("pid"), int), f"beat {b}: entry lacks device+path+mtime+pid: {e}"


def test_a_device_without_a_pulse_is_listed_not_found_and_not_spawned(run):
    for b, entries in _spawning(run):
        delta = [e for e in entries if isinstance(e, dict) and e.get("device") == "delta"]
        assert len(delta) == 1, f"beat {b} does not list delta once: {entries}"
        assert delta[0].get("pulse") == "NOT FOUND" and "pid" not in delta[0], \
            f"beat {b}: delta is not NOT FOUND, or was spawned: {delta[0]}"


def test_a_raising_pulse_does_not_stop_the_next_beats_spawns(run):
    spawning = _spawning(run)
    gamma_beats = [b for b, e in spawning if "gamma" in _devices(e)]
    assert gamma_beats, f"gamma was never spawned: {spawning}"
    later = [b for b, e in spawning if b > gamma_beats[0] and "alpha" in _devices(e)]
    assert later, f"no beat after gamma's first spawn (beat {gamma_beats[0]}) spawned alpha"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))


def test_the_teardown_ends_each_spawn_where_killpg_does_not_exist(monkeypatch):
    """The fixture's teardown runs on a platform without os.killpg or signal.SIGKILL (win32)
    and still ends the spawn it names (ticket 12df055f9830). A teardown that reaches for either
    name raises AttributeError here; one that swallows the lack leaves the child alive."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        monkeypatch.delattr(os, "killpg", raising=False)
        monkeypatch.delattr(signal, "SIGKILL", raising=False)
        _end_spawned({1: {"spawned": [{"device": "beta", "pid": child.pid}]}})
        child.wait(timeout=10)
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=10)
    assert child.returncode is not None, "the teardown left the spawn running"
