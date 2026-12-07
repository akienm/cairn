"""Proof for ticket 503a3f419f29: a live bus stale only by its code serves on, and ends itself once drained.

MEASURED 2026-12-07 (trouble a-proof-run-outside-its-seal-shuts-down-the-live-bus): a land made
the live bus stale by code_stamp, the next client on the house tree read ``stale`` and replaced
it through the shutdown verb (remote.py ``_replace``), and 0131bceeb193's PROVEME crossing lost
its socket mid-request. A client cannot see what the bus holds; only the server sees draining
(Law 6: the bus owns its own life). So at the live home the bus no longer refuses stale by code:
it serves, flags ``code_stale`` in the answer, and when the requests it holds reach zero it ends
itself through the shutdown verb's own path (final_flush, then serve_forever ends), recording the
cause ``stale, drained``. The next client's ensure_bus spawns the new code.

  1. test_a_stale_live_bus_serves_and_flags_it: at a live home, a request that finds the bus stale
     by code is served, its answer carrying ``code_stale`` and never ``stale`` (the client replaces
     on ``stale``);
  2. test_a_request_in_flight_is_answered_before_the_bus_ends: a slow request in flight when the
     bus goes stale gets its own answer, the bus is still up while it is held, and it exits within
     10 s of the last answer;
  3. test_the_stop_names_stale_drained: that exit writes exactly one stop line, cause
     ``stale, drained``;
  4. test_a_scratch_bus_still_refuses_stale: a scratch home's stale bus still answers ``stale``
     (its client replaces it, as before) and does not end itself.

Each tooth starts a real bus over a scratch table at a scratch home, through a driver that adds
two testing ops (``testing_slow``, ``testing_stale``) and passes ``scratch`` as the tooth asks;
``scratch=False`` is what makes the home serve as the live one. The server module is imported by
the driver at run time, never by this proof.

    bin/cairn test cairn/devices/cairn/machines/bus/proofs/test_a_stale_live_bus_ends_itself_when_drained.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"503a3f419f29": {
    "1": "test_a_stale_live_bus_serves_and_flags_it",
    "2": "test_a_request_in_flight_is_answered_before_the_bus_ends",
    "3": "test_the_stop_names_stale_drained",
    "4": "test_a_scratch_bus_still_refuses_stale",
}}

_START_S = 30.0
_STOP_S = 30.0

_DRIVER = r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
home = Path(sys.argv[2])
scratch = sys.argv[3] == "1"
from cairn.devices.cairn.machines.bus import server
from cairn.devices.cairn.machines.bus.bus import BusDevice
def op_testing_slow(self, req):
    s = float(req.get("s", 1))
    time.sleep(s)
    return {"ok": True, "slept": s}
def op_testing_stale(self, req):
    self.stamp = -1.0
    return {"ok": True, "stale_on_cue": True}
server.BusProcess.op_testing_slow = op_testing_slow
server.BusProcess.op_testing_stale = op_testing_stale
with BusDevice.scratch("bus_stale_end_proof") as bus:
    sys.exit(server.serve(home, bus, lan=0, scratch=scratch))
"""


_STARTED: list[tuple[subprocess.Popen, Path]] = []


def _live_homes() -> set[Path]:
    """The live bus's home, from the account's home in the password database (never ``HOME``,
    which a run may point elsewhere) and from ``~``."""
    rel = Path(".cairn/devices/cairn/machines/bus/0")
    homes = {(Path(os.path.expanduser("~")) / rel).resolve()}
    try:
        import pwd
        homes.add((Path(pwd.getpwuid(os.getuid()).pw_dir) / rel).resolve())
    except ImportError:
        pass
    return homes


def _end(proc: subprocess.Popen, home: Path) -> None:
    """End a bus this proof started through its own shutdown verb, so BusDevice.scratch drops
    its scratch table and companion on its own path; kill only what that leaves running.
    Measured 2026-12-07: the red over main (a bus that never ends itself) was killed, the drop
    never ran, and the six tables it left in cairn_testing red the bus's
    test_no_bus_table_lacks_an_owner in the next run (pids 983305, 983552, 983767).

    The shutdown goes only to the home this proof spawned the bus at, by its path, and never
    to the live bus's home (a proof's shutdown is what stopped the live bus on 2026-12-07):
    the guard runs for every bus this proof started, before anything is sent."""
    target = home
    assert target.resolve() not in _live_homes(), (
        f"refusing to send shutdown to the live bus home {target}")
    if proc.poll() is None:
        try:
            _ask(target, {"op": "shutdown"}, timeout=30)
        except Exception:  # noqa: BLE001 — the kill below is the fallback
            pass
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def _home() -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir("testing-503a3f419f29-bus-stale-end-")


def _serve(home: Path, scratch: bool) -> subprocess.Popen:
    env = dict(os.environ)
    env["CAIRN_BUS_HOME"] = str(home)
    env["PYTHONPATH"] = str(_REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("CAIRN_BUS_DRAIN_S", None)
    proc = subprocess.Popen([sys.executable, "-c", _DRIVER, str(_REPO), str(home), "1" if scratch else "0"],
                            cwd=str(_REPO), env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    _STARTED.append((proc, home))
    deadline = time.monotonic() + _START_S
    while time.monotonic() < deadline:
        if (home / "bus.sock").exists():
            return proc
        if proc.poll() is not None:
            raise AssertionError(f"the bus exited {proc.returncode} before it answered: "
                                 f"{proc.stdout.read()[-800:]}")
        time.sleep(0.05)
    proc.kill()
    raise AssertionError(f"no bus.sock at {home} within {_START_S:.0f}s")


def _stopped(proc: subprocess.Popen, home: Path, within: float = _STOP_S) -> str:
    try:
        out, _ = proc.communicate(timeout=within)
    except subprocess.TimeoutExpired:
        _end(proc, home)
        out, _ = proc.communicate()
        raise AssertionError(f"the bus did not stop within {within:.0f}s: {out[-800:]}")
    return out


def _ask(home: Path, req: dict, timeout: float = 60) -> dict:
    from cairn.tools.bus_client.remote import exchange
    return exchange(req, home, timeout=timeout)


class _InFlight:
    """One request on its own thread; ``result`` is its reply, or the exception it raised."""

    def __init__(self, home: Path, req: dict) -> None:
        self.result: object = None
        self.answered_at: float | None = None
        self._t = threading.Thread(target=self._run, args=(home, req), daemon=True)
        self._t.start()

    def _run(self, home: Path, req: dict) -> None:
        try:
            self.result = _ask(home, req, timeout=120)
        except Exception as exc:  # noqa: BLE001 — the reply is what the tooth reads
            self.result = exc
        self.answered_at = time.monotonic()

    def join(self, timeout: float) -> None:
        self._t.join(timeout)


def _stop_lines(home: Path) -> list[dict]:
    path = home / "stops.jsonl"
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


_RUN: dict = {}


def _stale_live_run() -> dict:
    """One live-home run every tooth 1-3 reads: a 4 s request in flight, the bus made stale, a
    second request that finds it stale, then the bus left to end itself."""
    if _RUN:
        return _RUN
    home = _home()
    proc = _serve(home, scratch=False)
    held = _InFlight(home, {"op": "testing_slow", "s": 4})
    time.sleep(0.5)
    assert proc.poll() is None, "the bus died before the slow request was held"
    cue = _ask(home, {"op": "testing_stale"})
    served = _ask(home, {"op": "testing_slow", "s": 0})
    time.sleep(1.0)
    alive = proc.poll() is None   # the held request has ~2.5 s left: the bus must still be up
    held.join(30)
    out = _stopped(proc, home, within=15)
    _RUN.update(home=home, cue=cue, served=served, alive=alive, held=held.result,
                gone=time.monotonic() - (held.answered_at or time.monotonic()), out=out,
                lines=_stop_lines(home))
    return _RUN


def test_a_stale_live_bus_serves_and_flags_it():
    run = _stale_live_run()
    assert run["cue"].get("stale_on_cue"), f"the bus was not made stale: {run['cue']!r}"
    served = run["served"]
    assert served.get("ok") and served.get("slept") == 0.0, (
        f"a live bus stale by code refused or failed the request: {served!r}; bus said {run['out'][-600:]}")
    assert served.get("code_stale") is True, f"the answer does not flag the bus stale: {served!r}"
    assert "stale" not in served, f"the answer says 'stale', which sends the client to replace: {served!r}"


def test_a_request_in_flight_is_answered_before_the_bus_ends():
    run = _stale_live_run()
    assert run["alive"], f"the bus ended while it held a request: {run['out'][-800:]}"
    assert run["held"] == {"ok": True, "slept": 4.0}, (
        f"the held request got {run['held']!r}, not its own answer; bus said {run['out'][-800:]}")
    assert run["gone"] < 10, f"the bus lived {run['gone']:.1f}s past its last request"


def test_the_stop_names_stale_drained():
    run = _stale_live_run()
    lines = run["lines"]
    assert len(lines) == 1 and lines[0].get("cause") == "stale, drained", (
        f"stop lines {lines!r}; bus said {run['out'][-800:]}")


def test_a_scratch_bus_still_refuses_stale():
    home = _home()
    proc = _serve(home, scratch=True)
    try:
        assert _ask(home, {"op": "testing_stale"}).get("stale_on_cue"), "the bus was not made stale"
        reply = _ask(home, {"op": "testing_slow", "s": 0})
        time.sleep(2.0)
        alive = proc.poll() is None
    finally:
        try:
            _ask(home, {"op": "shutdown"}, timeout=30)
        except Exception:  # noqa: BLE001 — the tooth's own reads are the record
            pass
        out = _stopped(proc, home)
    assert reply.get("stale") is True and not reply.get("ok"), f"a stale scratch bus answered {reply!r}"
    assert alive, f"a scratch bus ended itself on stale: {out[-800:]}"


if __name__ == "__main__":
    failed = 0
    try:
        for name in PROVES["503a3f419f29"].values():
            try:
                globals()[name]()
                print(f"  PASS  {name}")
            except Exception as e:  # noqa: BLE001 — the reason is the record
                failed += 1
                print(f"  FAIL  {name}: {type(e).__name__}: {str(e)[:300]}")
    finally:
        for proc, home in _STARTED:
            _end(proc, home)
    sys.exit(1 if failed else 0)
