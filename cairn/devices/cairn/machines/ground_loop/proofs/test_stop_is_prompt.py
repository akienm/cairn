"""STOPPING IS PROMPT — SIGTERM costs the beat in flight, never the cadence.

MEASURED, 2026-09-08, from both ends of the same defect:

  - ``systemctl --user restart cairn-ground-loop`` logged
    ``State 'stop-sigterm' timed out. Killing.`` at 90s and SIGKILLed the loop — so a beat
    in flight was torn down mid-write instead of finished, which is exactly what the
    beat record's atomic write exists to prevent.
  - ``cairn/devices/recovery/proofs/test_ground_loop_survives_its_caller.py`` died in its own
    ``finally:`` cleanup on ``systemctl --user stop`` at a 20s subprocess timeout, and the
    TimeoutExpired replaced every tooth's verdict with a traceback.

THE CAUSE IS ``time.sleep``'s CONTRACT, not the handler. The runner's handler set a bool and
the loop re-tested it at the top — but PEP 475 makes ``time.sleep`` RETRY after a signal
handler returns, recomputing the timeout from the ORIGINAL deadline. So SIGTERM one second
into a 60s cadence slept 59 more seconds before the ``while`` was ever re-read. The handler
was correct; it simply had no way to shorten the wait it interrupted. ``threading.Event`` is
the same wait with the one property a bool cannot have: ``set()`` from the handler wakes it.

WHY THE TOOTH FIRES **AFTER** A BEAT, AND WHY THAT IS THE WHOLE DESIGN. A beat costs ~23.7s
and the cadence is 60s, so a SIGTERM sent during a beat exits under 60s either way — a tooth
that signalled at once would pass over the broken code. The discriminating instant is the
one where the process is *asleep*: there, the old code costs the remainder of the cadence and
the new code costs nothing. So this proof waits for ``beat.json`` to record a completed
beat, signals into the sleep that follows it, and holds the exit to a bound far below the
cadence. A hollow runner that simply never slept would fail the second tooth, which insists
the loop was still alive and beating when it was signalled.

IT RUNS AGAINST A FIXTURE TREE (``main(roots=...)``), so the live singleton's claim is
untouched and the live beat record is never written. That is the same injection the
runner's own docstring names, used for the same reason.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from cairn.devices.cairn.machines.ground_loop.__main__ import CADENCE_S  # noqa: E402

FAILURES: list[str] = []

# The bound. A stop costs the beat in flight (measured 23.7s steady state) plus interpreter
# teardown; it must NOT cost the cadence. Signalling into the sleep, as this proof does,
# should cost neither — but the number that matters is the one that separates the two
# regimes, and half a cadence is the honest place to draw it: below it the wait was woken,
# above it the wait was served out.
BOUND_S = CADENCE_S / 2

# WINDOWS STOPS BY THE FLAG, NOT BY SIGTERM (ticket 68e133b509f8). On Windows
# Popen.send_signal(SIGTERM) is TerminateProcess(handle, 1) (CPython subprocess.py, measured
# 2026-12-24): a kill, rc 1 by construction, the loop's handler never runs, so the old tooth
# measured nothing there. The live loop runs windowless, so no console event reaches it either.
# Its one self-handled stop is COMMAND_EXIT, which outline 5.6.4.2 specifies as "stops it with
# exit code 0" and promises no latency; the loop reads it after each beat. So on Windows the
# fixture runs a short cadence, the flag is dropped into its sleep, and the stop must come with
# rc 0 inside one cadence + one beat + a cadence of margin. Every term is the fixture's own: the
# cadence is passed to main(), the beat is the cold first beat measured here (an upper bound).
# A loop that ignores the flag, serves out the live 60s cadence, or exits nonzero reads red.
FIXTURE_CADENCE_S = 3.0
_FLAG_TOOTH = "COMMAND_EXIT in the sleep stops the loop inside one cadence, one beat and a margin"

# A literal, not _FLAG_TOOTH: the coverage check reads PROVES as a literal (the reseal refused the name).
PROVES = {
    "68e133b509f8": {"1": "COMMAND_EXIT in the sleep stops the loop inside one cadence, one beat and a margin"},
}


def ok(name: str, passed: bool, detail: str = "") -> None:
    # The detail goes on its own line, so the sealed tooth name matches its PROVES key byte for byte.
    print(f"  {'ok  ' if passed else 'RED '} {name}")
    if detail:
        print(f"         -> {detail}")
    if not passed:
        FAILURES.append(f"{name}: {detail}")


def _record(roots: Path) -> dict | None:
    p = (roots / "devices" / "cairn" / "0" / "machines" / "ground_loop" / "beat.json")
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _windows_flag_stop(proc: subprocess.Popen, roots: Path, *, beat_s: float) -> int:
    """The Windows stop: COMMAND_EXIT dropped into the sleep, rc 0 inside the derived bound."""
    bound = FIXTURE_CADENCE_S + beat_s + FIXTURE_CADENCE_S
    home = roots / "devices" / "cairn" / "0" / "machines" / "ground_loop"
    started = time.monotonic()
    (home / "COMMAND_EXIT.flag").touch()
    try:
        proc.wait(timeout=CADENCE_S * 2)
    except subprocess.TimeoutExpired:
        ok(_FLAG_TOOTH, False, f"still running after {CADENCE_S * 2:.0f}s (bound {bound:.1f}s)")
        return _report()
    took = time.monotonic() - started
    ok(_FLAG_TOOTH, took < bound,
       f"took {took:.2f}s, bound {bound:.1f}s (fixture cadence {FIXTURE_CADENCE_S:.0f}s + first beat "
       f"{beat_s:.1f}s + margin)")
    ok("the bound is derived from the fixture's cadence and its measured beat, not written here",
       bound == 2 * FIXTURE_CADENCE_S + beat_s and FIXTURE_CADENCE_S < CADENCE_S / 2,
       f"bound={bound:.2f} FIXTURE_CADENCE_S={FIXTURE_CADENCE_S} CADENCE_S={CADENCE_S}")
    ok("the flag stop was clean, exit code 0 (outline 5.6.4.2)",
       proc.returncode == 0, f"rc={proc.returncode}")
    return _report()


def _report() -> int:
    print()
    if FAILURES:
        print(f"RED — {len(FAILURES)} failure(s):")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    print("GREEN — the flag stops the loop clean inside one cadence and a beat.")
    return 0


def main() -> int:
    print("the loop's stop costs the beat in flight, not the cadence")
    with tempfile.TemporaryDirectory(prefix="cairn-proof-stopprompt-") as td:
        roots = Path(td)
        # `roots` is the address TABLE, not a path — the repo and commons stay real (the
        # beat's whole job is walking them), and only `instance` is redirected, which is
        # exactly the half that would otherwise stamp the live beat record and take the
        # live singleton's claim.
        runner = (
            "import sys; sys.path.insert(0, %r)\n"
            "from pathlib import Path\n"
            "from cairn.tools.base.address import ROOTS\n"
            "from cairn.devices.cairn.machines.ground_loop.__main__ import main\n"
            "roots = dict(ROOTS); roots['instance'] = Path(%r)\n"
            "raise SystemExit(main(roots=roots))\n" % (str(_REPO), str(roots))
        )
        if sys.platform == "win32":
            runner = runner.replace("main(roots=roots)",
                                    f"main(roots=roots, cadence={FIXTURE_CADENCE_S!r})")
        spawned = time.monotonic()
        proc = subprocess.Popen(
            [sys.executable, "-c", runner],
            cwd=str(_REPO), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
            env={**os.environ, "PYTHONPATH": str(_REPO)},
        )
        try:
            # Wait for a COMPLETED beat — that is what puts the process in the sleep this
            # proof is about. Generous: the first beat is the cold one.
            deadline = time.monotonic() + 180
            beats = 0
            first_beat_s = 0.0
            while time.monotonic() < deadline:
                rec = _record(roots)
                beats = (rec or {}).get("state", {}).get("beats", 0)
                if beats >= 1:
                    first_beat_s = time.monotonic() - spawned
                    break
                if proc.poll() is not None:
                    break
                time.sleep(0.5)

            ok("the fixture loop completed a beat and is now in its cadence sleep",
               beats >= 1 and proc.poll() is None,
               f"beats={beats} exited={proc.poll()}")
            if beats < 1 or proc.poll() is not None:
                return 1

            # Let it settle INTO the sleep rather than racing the write that ends the beat.
            time.sleep(1.0)
            ok("it is still alive to be signalled (not a runner that exited early)",
               proc.poll() is None)
            if sys.platform == "win32":
                return _windows_flag_stop(proc, roots, beat_s=first_beat_s)

            started = time.monotonic()
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=CADENCE_S * 2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=30)
                ok(f"SIGTERM in the sleep exits under {BOUND_S:.0f}s", False,
                   f"still running after {CADENCE_S * 2:.0f}s — SIGKILLed")
                return 1
            took = time.monotonic() - started

            ok(f"SIGTERM in the sleep exits under {BOUND_S:.0f}s (cadence is {CADENCE_S:.0f}s)",
               took < BOUND_S, f"{took:.2f}s")
            # The bound is read from the runner's own constant, so widening the cadence can
            # never be the way this tooth is made to pass.
            ok("the bound is derived from the runner's cadence, not written here",
               BOUND_S == CADENCE_S / 2, f"BOUND_S={BOUND_S} CADENCE_S={CADENCE_S}")
            ok("the stop was clean, not a crash",
               proc.returncode in (0, -signal.SIGTERM), f"rc={proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=30)

    print()
    if FAILURES:
        print(f"RED — {len(FAILURES)} failure(s):")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    print("GREEN — the wait is woken, not served out.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
