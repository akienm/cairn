"""Proof for ground_loop — THE HEARTBEAT's records: its beat record, its single-start guard,
and its cadence.

The beat itself is ``__main__.py`` (proved in test_heartbeat.py). These teeth write the beat
record through the loop's own write face (``heartbeat.write_record``), read it back through
its read face (``heartbeat.read_record``) and contend for the singleton. The heartbeat's
page is the cairn device's since ticket 229ee25ff6f0 (the ground loop has no shim, outline 5.6.3);
its teeth berth at cairn/devices/cairn/proofs/test_the_cairn_page_carries_the_heartbeat.py.

THE STALENESS VERDICT IS RETIRED (ticket 6208d0a27d6e, Q#53; outline 5.6.3 "what it must never
grow back: ... staleness, managers"). The record no longer answers LIVE/DEAD by its age, and a
newcomer no longer takes over from a holder it judges hung. Whether the loop is up is its held
lock (a measurement with no threshold); "is it up?" for a device is the rack's to answer
(5.7.3.5). The teeth that measured the threshold went with it.

Teeth a hollow build could not pass:
  - THE STAMP ADVANCES, the pid and state ride, the instance dir is born on first write.
  - AN ABSENT OR TORN RECORD IS A NAMED LACK, never a raise — and a reader never sees a torn one.
  - EXACTLY ONE CLAIMANT WINS the singleton; a corpse leaves no stale claim.
  - A SECOND LOOP REFUSES WITH NO TAKEOVER, whatever the record's age (6208d0a27d6e clause 6).
  - THE LOOP OWNS ITS CADENCE, 60 s, at its own address (clause 7).
  - THE BASE SHIM PROBES THE SAME LOCK FILE THE GUARD CLAIMS (clause 8).

Runnable bare (NO DB, NO framework):
    python3 cairn/devices/cairn/machines/ground_loop/proofs/test_ground_loop.py     # exit 0 = green
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


PROVES = {
    "bae622881f03": {"7": "test_the_doors_loser_exits_zero_and_says_nothing"},
    "46b04f7a0563": {"10": "test_a_reader_never_sees_a_torn_record"},
    "6208d0a27d6e": {
        "6": "test_a_second_loop_refuses_with_no_takeover",
        "7": "test_the_loop_owns_its_cadence",
        "8": "test_the_shim_probes_the_guards_lock",
    },
}


# --- the beat record ----------------------------------------------------------
# The loop, while running, writes one record in its own device space on each pass —
# last-run, state, pid — atomically. All teeth run against an INJECTED scratch home and
# injected nows: nothing here touches ~/.cairn or a wall clock.

import inspect as _inspect
import json as _json
import os as _os
import tempfile as _tempfile
import threading as _threading
from datetime import datetime as _dt, timedelta as _td, timezone as _tz



class _Absent:
    """A subject the hollow revert took away (ticket 6208d0a27d6e): any use re-raises the import
    error INSIDE the tooth, so the house runner prints that tooth FAIL instead of the module
    crashing UNREAD. The error is kept on the instance — an except-name unbinds."""

    def __init__(self, exc: BaseException) -> None:
        self._exc = exc

    def __getattr__(self, name):
        raise self._exc

    def __call__(self, *args, **kwargs):
        raise self._exc


def _subject(module: str, *names: str):
    import importlib
    try:
        mod = importlib.import_module(module)
        return mod if not names else tuple(getattr(mod, n) for n in names)
    except Exception as exc:  # noqa: BLE001 — a reverted world may break any way at all
        stand = _Absent(exc)
        return stand if not names else tuple(stand for _ in names)

_hb = _subject("cairn.devices.cairn.machines.ground_loop.heartbeat")

_T0 = _dt(2026, 8, 9, 12, 0, 0, tzinfo=_tz.utc)


def test_the_stamp_advances_across_beats_and_pid_and_state_ride():
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        _hb.write_record(_T0, {"beats": 1}, _os.getpid(), home)
        first = _hb.read_record(home, _T0)
        assert first["age_s"] == 0.0 and "lack" not in first
        assert first["record"]["last_run"] == _T0.isoformat(), \
            "last-run is THIS beat's injected now — the write is part of the pass"

        t1 = _T0 + _td(seconds=1)
        _hb.write_record(t1, {"beats": 2}, _os.getpid(), home)
        second = _hb.read_record(home, t1)
        assert second["record"]["last_run"] == t1.isoformat(), "the stamp ADVANCES while the loop runs"
        assert second["record"]["pid"] == _os.getpid(), "the pid rides the record"
        assert second["record"]["state"] == {"beats": 2}, \
            "the state riding the record is the state the writer handed it, post-pass"
        assert "verdict" not in second, "the record carries no staleness verdict (6208d0a27d6e)"


def test_the_instance_dir_is_born_on_first_write():
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "devices" / "ground_loop" / "0"   # does not exist yet
        assert not home.exists()
        _hb.write_record(_T0, {"beats": 1}, _os.getpid(), home)
        assert (home / _hb.RECORD_NAME).exists() and _hb.RECORD_NAME == "beat.json", \
            "the device space is born with its first record — no separate mkdir step to forget"


def test_an_absent_or_torn_record_is_a_named_lack():
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        gone = _hb.read_record(home, _T0)
        assert gone["record"] is None and "no record at" in gone["lack"], \
            "absent — never ran — is a named lack, not an exception"
        assert not home.exists(), "reading creates nothing"
        _hb.write_record(_T0, {"beats": 1}, _os.getpid(), home)
        later = _hb.read_record(home, _T0 + _td(hours=5))
        assert later["record"]["pid"] == _os.getpid() and later["age_s"] == 5 * 3600.0, \
            "an old record is returned whole with its age — the reader judges nothing"
        assert _hb.read_record(home)["age_s"] is None, "no now given, no age computed"
        (home / _hb.RECORD_NAME).write_text("{torn")
        torn = _hb.read_record(home, _T0)
        assert torn["record"] is None and "lack" in torn, "garbage is a named lack, never a raise"


def test_a_reader_never_sees_a_torn_record():
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        _hb.write_record(_T0, {"beats": 1}, 111, home)

        # A writer that dies MID-WRITE (before the rename) leaves the OLD record whole.
        real_replace = _os.replace
        def _crash(src, dst):
            raise OSError("simulated crash between temp-write and rename")
        _os.replace = _crash
        try:
            try:
                _hb.write_record(_T0 + _td(seconds=1), {"beats": 2}, 222, home)
                raise AssertionError("the simulated crash must surface loudly (Law 7)")
            except OSError:
                pass
        finally:
            _os.replace = real_replace
        survivor = _json.loads((home / _hb.RECORD_NAME).read_text())
        assert survivor["pid"] == 111, "the interrupted write left the OLD record intact, whole"
        assert [p.name for p in home.iterdir()] == [_hb.RECORD_NAME], \
            "no temp debris stands beside the record — the failed write cleaned itself"

        def _hammer():
            for i in range(200):
                _hb.write_record(_T0 + _td(seconds=i), {"beats": i}, _os.getpid(), home)
        w = _threading.Thread(target=_hammer)
        w.start()
        try:
            while w.is_alive():
                # the component's own reader: a torn record or a refused open on Windows (the replace holds the
                # name for an instant) must never read as "no record"; both are lacks, so a lack here is red
                got = _hb.read_record(home)
                assert got["record"] is not None, "a reader saw no whole record mid-write: " + got["lack"]
        finally:
            w.join()   # the writer ends before the directory goes, whatever the reader saw
        assert _hb.read_record(home)["record"] is not None


# --- the single-start guard ---------------------------------------------------
# The claim is ONE syscall — flock, held for life, kernel-released on death — and these
# teeth are ADVERSARIAL: real processes contend, exactly one wins, the loser is loud, and a
# corpse leaves nothing stale.

import signal as _signal
import subprocess as _subprocess
import time as _time

_guard = _subject("cairn.devices.cairn.machines.ground_loop.guard")

_CLAIMANT = (
    "import sys, time\n"
    "from pathlib import Path\n"
    "from cairn.devices.cairn.machines.ground_loop.guard import ClaimRefused, claim_singleton\n"
    "try:\n"
    "    claim = claim_singleton(Path(sys.argv[1]))\n"
    "except ClaimRefused:\n"
    "    print('LOST', flush=True); sys.exit(3)\n"
    "print('WON', flush=True)\n"
    "time.sleep(15)\n"
)

_DOOR = ("import sys\n"
         "from pathlib import Path\n"
         "from cairn.devices.cairn.machines.ground_loop.__main__ import main\n"
         "sys.exit(main(Path(sys.argv[1])))\n")


def _env():
    return dict(_os.environ, PYTHONPATH=str(_REPO_ROOT))


def _spawn_claimant(home):
    return _subprocess.Popen([sys.executable, "-c", _CLAIMANT, str(home)],
                             stdout=_subprocess.PIPE, stderr=_subprocess.PIPE,
                             env=_env(), text=True)


def test_two_claimants_exactly_one_wins_and_the_loser_refuses_loudly():
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        a, b = _spawn_claimant(home), _spawn_claimant(home)
        deadline = _time.time() + 10
        loser = None
        while _time.time() < deadline and loser is None:
            for p in (a, b):
                if p.poll() is not None:
                    loser = p
            if loser is None:
                _time.sleep(0.05)
        assert loser is not None, \
            "one claimant must lose within the bound — a blocked (or doubly-won) race is the defect"
        winner = b if loser is a else a
        assert winner.poll() is None, "exactly ONE winner — the other still holds its claim"
        out, _ = loser.communicate(timeout=5)
        assert loser.returncode == 3 and out.strip() == "LOST", \
            "the loser's refusal is loud and typed — nonzero, distinct, never a silent exit"
        winner.kill()
        winner.wait(timeout=5)


def test_a_sigkilled_winner_leaves_no_stale_claim():
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        holder = _spawn_claimant(home)
        assert holder.stdout.readline().strip() == "WON"
        holder.kill()                      # SIGKILL — no cleanup code runs, by design
        holder.wait(timeout=5)
        claim = _guard.claim_singleton(home)   # wins IMMEDIATELY: the kernel released it
        claim.release()
        assert (home / _guard.LOCK_NAME).exists(), \
            "the leftover lock file is INERT, not stale — only the held flock ever meant anything"


def test_the_held_claim_survives_the_records_churn():
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        claim = _guard.claim_singleton(home)
        for i in range(50):                # the beat's os.replace churns beat.json's inode
            _hb.write_record(_T0 + _td(seconds=i), {"beats": i}, _os.getpid(), home)
        contender = _spawn_claimant(home)
        contender.communicate(timeout=10)
        assert contender.returncode == 3, \
            "the claim rides its own file's inode — 50 record replaces cannot shake it loose"
        claim.release()
        after = _spawn_claimant(home)
        assert after.stdout.readline().strip() == "WON", "released → the very next claimant wins"
        after.kill()
        after.wait(timeout=5)


def test_the_doors_loser_exits_zero_and_says_nothing():
    """A second loop sees the first and exits QUIETLY with 0 (Akien 2026-11-13, Q#93: "it should exit
    silently"); it was exit 3 with a pid-naming refusal until then (ticket b38af5fd1852)."""
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        claim = _guard.claim_singleton(home)
        _hb.write_record(_dt.now(_tz.utc).astimezone(), {"beats": 4}, 4242, home)
        loser = _subprocess.run([sys.executable, "-c", _DOOR, str(home)],
                                capture_output=True, text=True, timeout=10, env=_env())
        assert loser.returncode == 0, f"a second loop exits 0, got {loser.returncode}: {loser.stderr[-300:]!r}"
        assert loser.stderr.strip() == "" and loser.stdout.strip() == "",             f"a second loop is silent: stderr={loser.stderr!r} stdout={loser.stdout!r}"
        claim.release()


def test_a_second_loop_refuses_with_no_takeover():
    """Clause 6: a holder whose record is an hour old is NOT judged hung. The newcomer
    exits quietly at once, sends no signal, and the holder lives on."""
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        holder = _spawn_claimant(home)
        try:
            assert holder.stdout.readline().strip() == "WON"
            _hb.write_record(_dt.now(_tz.utc).astimezone() - _td(hours=1), {"beats": 4},
                             holder.pid, home)
            t0 = _time.monotonic()
            door = _subprocess.run([sys.executable, "-c", _DOOR, str(home)],
                                   capture_output=True, text=True, timeout=20, env=_env())
            assert door.returncode == 0, f"rc={door.returncode} stderr={door.stderr[-300:]!r}"
            assert door.stderr.strip() == "", f"the second loop is silent: {door.stderr[-300:]!r}"
            assert "SIGTERM" not in door.stderr and "stale" not in door.stderr.lower(), \
                f"no takeover and no staleness judgement: {door.stderr[-300:]!r}"
            _time.sleep(0.3)
            assert holder.poll() is None, \
                f"the holder was signaled (rc={holder.returncode}) — a takeover happened"
            assert _time.monotonic() - t0 < 10
            src = (Path(_guard.__file__).parent / "__main__.py").read_text(encoding="utf-8")
            assert "os.kill" not in src, "the runner signals no loop itself; only guard.force_claim does, under --force"
        finally:
            holder.kill()
            holder.wait(timeout=5)


def test_the_loop_owns_its_cadence():
    """Clause 7: the beat interval is the ground loop's own setting, 60 s (outline 5.6.4.6),
    defined in its own heartbeat module and read by its runner; it borrows no tool's."""
    assert _hb.CADENCE_S == 60.0, f"CADENCE_S={_hb.CADENCE_S}"
    from cairn.devices.cairn.machines.ground_loop import __main__ as runner
    default = _inspect.signature(runner.main).parameters["cadence"].default
    assert default is _hb.CADENCE_S, f"main()'s cadence default is {default!r}, not the loop's own"
    assert runner.CADENCE_S is _hb.CADENCE_S, "the runner binds the loop's own value"
    import ast
    tree = ast.parse((Path(_guard.__file__).parent / "__main__.py").read_text(encoding="utf-8"))
    tools = [n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
             and (n.module or "").startswith("cairn.tools.") and "CADENCE_S" in [a.name for a in n.names]]
    assert not tools, f"the cadence is still imported from a tool: {tools}"


def test_the_shim_probes_the_guards_lock():
    """Clause 8: the base shim decides "is the loop up" by probing the very lock file the
    guard claims — by path, through the base singleton tool, importing nothing of this
    device (RULE 1). Held while a claim stands; free after release; the probe takes nothing."""
    from cairn.tools.base import shim as base_shim, singleton
    with _tempfile.TemporaryDirectory() as td:
        home = Path(td) / "0"
        assert base_shim.loop_lock_path(home) == home / _guard.LOCK_NAME, \
            "the shim's lock path is the guard's lock file"
        assert not singleton.held(base_shim.loop_lock_path(home)) and not home.exists(), \
            "an absent lock is not held, and probing creates nothing"
        claim = _guard.claim_singleton(home)
        try:
            assert singleton.held(base_shim.loop_lock_path(home)) and _guard.held(home), \
                "a held claim reads held through the shim's path"
            contender = _spawn_claimant(home)
            contender.communicate(timeout=10)
            assert contender.returncode == 3, "the probe never released or stole the claim"
        finally:
            claim.release()
        assert not singleton.held(base_shim.loop_lock_path(home)) and not _guard.held(home), \
            "released → not held"
        winner = _spawn_claimant(home)
        try:
            assert winner.stdout.readline().strip() == "WON", "the probe left no claim behind"
            assert singleton.held(base_shim.loop_lock_path(home)), "another process's claim reads held"
        finally:
            winner.kill()
            winner.wait(timeout=5)


def _main() -> int:
    failed = 0
    for check in (test_the_stamp_advances_across_beats_and_pid_and_state_ride,
                  test_the_instance_dir_is_born_on_first_write,
                  test_an_absent_or_torn_record_is_a_named_lack,
                  test_a_reader_never_sees_a_torn_record,
                  test_two_claimants_exactly_one_wins_and_the_loser_refuses_loudly,
                  test_a_sigkilled_winner_leaves_no_stale_claim,
                  test_the_held_claim_survives_the_records_churn,
                  test_the_doors_loser_exits_zero_and_says_nothing,
                  test_a_second_loop_refuses_with_no_takeover,
                  test_the_loop_owns_its_cadence,
                  test_the_shim_probes_the_guards_lock):
        try:
            check()
            print(f"  PASS  {check.__name__}")
        except Exception as exc:  # noqa: BLE001 — the house runner: every tooth runs and reads
            failed += 1
            print(f"  FAIL  {check.__name__}: {type(exc).__name__}: {exc}")
    if failed:
        print(f"RED — {failed} failure(s)")
        return 1
    print("green — ground_loop: the beat record, the single-start guard and the cadence hold")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
