"""Proof for ticket ffc5f97a4382: a stale bus drain strands nothing.

MEASURED 2026-12-07 (9376fc60cdcf's land, ~/.cairn/logs/bus.log line 20254): a land wrote house
*.py, the live bus went stale by code_stamp and drained (503a3f419f29), and the land's next
commons write met 'the bus process closed the socket without an answer' (remote.py:194) while
codemother's commons machine had staged its write and not committed it. The drain began at
``in_flight.count == 0`` and waited on in_flight alone, and it shut the server down while the
listener still accepted, so a request accepted in that window was dropped with the process.

  1. test_a_stale_drain_waits_on_an_unanswered_ask: a bus made stale by code while an ask it
     holds stands unanswered (``bus._asked``, as a hosted device's deferred reply stands) does
     not exit until that ask is answered; the answer lands, then the stop line 'stale, drained';
  2. test_a_request_racing_the_drain_is_answered_or_refused: requests sent in a loop while the
     stale drain ends the bus each get their own answer or a refused connect
     (ConnectionRefusedError / FileNotFoundError), never a socket closed without an answer.
     The window from the drain's last look to the exit is widened by a driver whose
     final_flush sleeps ``_FLUSH_S`` (measured 2026-12-07: unwidened, eight racers over three
     scratch bus lives never landed in it, while the live bus's flush of a real table did).

Each tooth starts a real bus over a scratch table at a scratch home served as the live one
(``scratch=False``), through a driver that adds testing ops; the server module is imported by
the driver at run time, never by this proof.

    bin/cairn test cairn/devices/cairn/machines/bus/proofs/test_a_stale_drain_strands_nothing.py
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

PROVES = {"ffc5f97a4382": {
    "1": "test_a_stale_drain_waits_on_an_unanswered_ask",
    "2": "test_a_request_racing_the_drain_is_answered_or_refused",
}}

_START_S = 30.0
_STOP_S = 30.0
_ASK_S = 4.0       # how long the held ask stands before it is answered
_RACERS = 8        # clients racing the drain
_RACE_S = 2.0      # each racer's request: longer than the window from the drain's look to the exit
_FLUSH_S = 1.0     # the window, widened: the driver's final_flush takes this long

_DRIVER = r"""
import sys, threading, time, uuid
from pathlib import Path
sys.path.insert(0, sys.argv[1])
home = Path(sys.argv[2])
from cairn.devices.cairn.machines.bus import server
from cairn.devices.cairn.machines.bus.bus import BusDevice
def op_testing_slow(self, req):
    s = float(req.get("s", 1))
    time.sleep(s)
    return {"ok": True, "slept": s}
def op_testing_stale(self, req):
    self.stamp = -1.0
    return {"ok": True, "stale_on_cue": True}
def op_testing_hold_ask(self, req):
    # An ask this bus holds unanswered, as bus.request holds one while a hosted device's
    # deferred reply is on its way: in the ask book, answered on another thread later.
    s = float(req.get("s", 1))
    eid = uuid.uuid4().hex
    self.bus._asked[eid] = "testing-asker"
    def answer():
        time.sleep(s)
        (home / "ask.answered").write_text(str(time.time()))
        self.bus._asked.pop(eid, None)
    threading.Thread(target=answer, daemon=True, name="testing-held-ask").start()
    return {"ok": True, "held_ask": eid}
server.BusProcess.op_testing_slow = op_testing_slow
server.BusProcess.op_testing_stale = op_testing_stale
server.BusProcess.op_testing_hold_ask = op_testing_hold_ask
slow = float(sys.argv[3])
if slow:
    # The window between the drain's last look and the exit, widened: the live bus flushes a
    # real table there, and 9376fc60cdcf's commons write landed inside it (2026-12-07).
    _flush = server.final_flush
    def final_flush(bus, home):
        time.sleep(slow)
        return _flush(bus, home)
    server.final_flush = final_flush
with BusDevice.scratch("bus_drain_strands_proof") as bus:
    sys.exit(server.serve(home, bus, lan=0, scratch=False))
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
    """End a bus this proof started, through its own shutdown verb at the home it was spawned
    at (never the live bus's home: the guard runs before anything is sent); kill only what that
    leaves running."""
    assert home.resolve() not in _live_homes(), f"refusing to send shutdown to the live bus home {home}"
    if proc.poll() is None:
        try:
            _ask(home, {"op": "shutdown"}, timeout=30)
        except Exception:  # noqa: BLE001 — the kill below is the fallback
            pass
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


def _home() -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    return scratch_dir("testing-ffc5f97a4382-bus-drain-")


def _serve(home: Path, slow_flush: float = 0.0) -> subprocess.Popen:
    env = dict(os.environ)
    env["CAIRN_BUS_HOME"] = str(home)
    env["PYTHONPATH"] = str(_REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("CAIRN_BUS_DRAIN_S", None)
    proc = subprocess.Popen([sys.executable, "-c", _DRIVER, str(_REPO), str(home), str(slow_flush)],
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


def _stop_lines(home: Path) -> list[dict]:
    path = home / "stops.jsonl"
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_a_stale_drain_waits_on_an_unanswered_ask():
    home = _home()
    proc = _serve(home)
    held = _ask(home, {"op": "testing_hold_ask", "s": _ASK_S})
    assert held.get("held_ask"), f"the bus did not hold the ask: {held!r}"
    assert _ask(home, {"op": "testing_stale"}).get("stale_on_cue"), "the bus was not made stale"
    served = _ask(home, {"op": "testing_slow", "s": 0})   # finds it stale: the drain begins after it
    assert served.get("code_stale") is True, f"the bus was not stale by code: {served!r}"
    time.sleep(1.0)
    alive = proc.poll() is None
    answered = home / "ask.answered"
    out = _stopped(proc, home, within=_ASK_S + 15)
    lines = _stop_lines(home)
    assert alive, f"the bus ended while it held an unanswered ask: {out[-800:]}"
    assert answered.is_file(), f"the bus exited before the ask it held was answered: {out[-800:]}"
    assert len(lines) == 1 and lines[0].get("cause") == "stale, drained", f"stop lines {lines!r}"
    assert (home / "stops.jsonl").stat().st_mtime >= answered.stat().st_mtime, (
        "the stop line was written before the ask was answered")


def test_a_request_racing_the_drain_is_answered_or_refused():
    """The drain begins at once (nothing held); while it flushes, ``_RACERS`` clients send
    ``_RACE_S`` requests in a loop, each on a fresh connection, until the bus is gone. Every
    outcome is counted by kind: an answer, a refused connect, or anything else (dropped)."""
    home = _home()
    proc = _serve(home, slow_flush=_FLUSH_S)
    seen = {"answered": 0, "refused": 0, "dropped": []}
    lock = threading.Lock()

    def racer() -> None:
        quit_at = time.monotonic() + 30
        while time.monotonic() < quit_at:
            try:
                reply = _ask(home, {"op": "testing_slow", "s": _RACE_S}, timeout=30)
                kind = "answered" if reply.get("ok") else f"refused in band: {reply!r}"
            except (ConnectionRefusedError, FileNotFoundError):
                kind = "refused"
            except Exception as exc:  # noqa: BLE001 — the kind is the record
                kind = f"{type(exc).__name__}: {exc}"
            with lock:
                if kind in ("answered", "refused"):
                    seen[kind] += 1
                else:
                    seen["dropped"].append(kind)
            if kind != "answered":
                return

    assert _ask(home, {"op": "testing_stale"}).get("stale_on_cue"), "the bus was not made stale"
    served = _ask(home, {"op": "testing_slow", "s": 0})   # finds it stale: the drain begins after it
    assert served.get("code_stale") is True, f"the bus was not stale by code: {served!r}"
    # The drain begins on the server's thread just after that answer: a racer dialling in the
    # same instant holds a request first and the drain waits behind every racer (measured
    # 2026-12-07: 120 answered over 30 s, the drain never began). Let it begin, then race.
    time.sleep(0.2)
    threads = []
    for _ in range(_RACERS):
        t = threading.Thread(target=racer, daemon=True)
        t.start()
        threads.append(t)
        time.sleep(_FLUSH_S / _RACERS)
    for t in threads:
        t.join(40)
    out = _stopped(proc, home)
    lines = _stop_lines(home)
    assert len(lines) == 1 and lines[0].get("cause") == "stale, drained", (
        f"stop lines {lines!r}; bus said {out[-600:]}")
    assert not seen["dropped"], (
        f"a request racing the drain got neither its answer nor a refused connect: "
        f"{seen['dropped'][:3]!r} ({len(seen['dropped'])} of "
        f"{seen['answered'] + seen['refused'] + len(seen['dropped'])}; {seen!r})")
    assert seen["refused"], f"no racer met the shut door: {seen!r}"


if __name__ == "__main__":
    failed = 0
    try:
        for name in PROVES["ffc5f97a4382"].values():
            try:
                globals()[name]()
                print(f"  PASS  {name}")
            except Exception as e:  # noqa: BLE001 — the reason is the record
                failed += 1
                print(f"  FAIL  {name}: {type(e).__name__}: {str(e)[:300]}")
    finally:
        for proc, home in _STARTED:
            if proc.poll() is None:
                _end(proc, home)
    sys.exit(1 if failed else 0)
