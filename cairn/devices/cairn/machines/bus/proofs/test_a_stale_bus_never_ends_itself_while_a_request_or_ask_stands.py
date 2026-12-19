"""Proof for ticket 378093a0a65a: a stale bus does not end itself while a request is in flight.

MEASURED 2026-12-19 (~/.cairn/logs/bus.log lines 26592-26627, stops.jsonl): the live bus, stale
by code since 10:57:35 local, began its drain at about 11:02:48 with the hourly tier's ask to
codemother (3986a3c830764de3a111a32967b17b19) still standing, because the start check read held
requests only, never the ask book. At the 600 s cap it logged 'bus: drain cut 3 request(s): call,
call, 2 ask(s) unanswered' and exited, cutting asus's BUILDME crossing for bf66856e64d9 mid
commons-write: 'the bus process closed the socket without an answer'.

  1. test_a_stale_bus_with_an_ask_standing_does_not_begin_its_drain: a bus made stale by code
     while an ask it holds stands, its cap set short, is still up past that cap, never prints a
     drain cut, and ends (cause 'stale, drained') only after the ask is answered;
  2. test_a_stale_drain_past_its_cap_serves_on: a stale drain begun while a slow request is
     held (the driver's ``testing_drain_stale`` starts the server's own stale drain at once,
     since a drain that begins only at zero reaches a held request live only through a dial
     landing in the door-shut settle window) does not exit at its cap: the request is
     answered, the bus raises one trouble naming it, prints no drain cut, and ends once
     nothing stands;
  3. test_the_shutdown_verbs_drain_still_cuts_at_its_cap: the shutdown verb's drain with a
     slow request held ends at its cap and names the cut, as before.

Each tooth starts a real bus over a scratch table at a scratch home served as the live one
(``scratch=False``), through a driver that adds testing ops and records the bus's raised troubles
at that home (so no trouble reaches the live logs); the server module is imported by the driver at
run time, never by this proof.

    bin/cairn test cairn/devices/cairn/machines/bus/proofs/test_a_stale_bus_never_ends_itself_while_a_request_or_ask_stands.py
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

PROVES = {"378093a0a65a": {
    "1": "test_a_stale_bus_with_an_ask_standing_does_not_begin_its_drain",
    "2": "test_a_stale_drain_past_its_cap_serves_on",
    "3": "test_the_shutdown_verbs_drain_still_cuts_at_its_cap",
}}

_START_S = 30.0
_CAP_S = 1.5       # CAIRN_BUS_DRAIN_S for every tooth: the cap, set short
_ASK_S = 5.0       # tooth 1: the held ask stands past the cap
_SLOW_S = 5.0      # teeth 2 and 3: the slow request outlives the cap

_DRIVER = r"""
import json, sys, threading, time, uuid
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
_seen = {}
_check = getattr(server, "_end_if_stale_and_drained", None)   # absent before 378093a0a65a's build
if _check is not None:
    def _end_if_stale_and_drained(srv):
        _seen["server"] = srv   # the serving server, as every request and tick hands it
        return _check(srv)
    server._end_if_stale_and_drained = _end_if_stale_and_drained
def op_testing_drain_stale(self, req):
    # The server's own stale drain, begun now, whatever is held.
    srv = _seen.get("server")
    if srv is None or not hasattr(server, "_drain_then_stop"):
        return {"ok": False, "error": "this server has no stale drain to begin"}
    self.code_stale = True
    if not self.in_flight.begin(server._drain_cap(), stale=True):
        return {"ok": False, "error": "already draining"}
    srv.stop.set("stale, drained", {"testing": True})
    threading.Thread(target=server._drain_then_stop, args=(srv,), daemon=True).start()
    return {"ok": True, "draining": self.in_flight.count}
server.BusProcess.op_testing_drain_stale = op_testing_drain_stale
server.BusProcess.op_testing_slow = op_testing_slow
server.BusProcess.op_testing_stale = op_testing_stale
server.BusProcess.op_testing_hold_ask = op_testing_hold_ask
with BusDevice.scratch("bus_stale_cap_proof") as bus:
    def raise_trouble(identity, *, why, detail=None, now=None):
        with open(home / "troubles.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"identity": identity, "why": why, "at": time.time()}) + "\n")
        return {"poke": "recorded by the proof's driver"}
    bus.raise_trouble = raise_trouble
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
    return scratch_dir("testing-378093a0a65a-bus-stale-cap-")


def _serve(home: Path) -> subprocess.Popen:
    env = dict(os.environ)
    env["CAIRN_BUS_HOME"] = str(home)
    env["PYTHONPATH"] = str(_REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["CAIRN_BUS_DRAIN_S"] = str(_CAP_S)
    proc = subprocess.Popen([sys.executable, "-c", _DRIVER, str(_REPO), str(home)],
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


def _stopped(proc: subprocess.Popen, home: Path, within: float) -> str:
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


def _troubles(home: Path) -> list[dict]:
    path = home / "troubles.jsonl"
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _slow_in_thread(home: Path, s: float) -> dict:
    """Send one slow request on its own thread; the dict fills with its reply or its error."""
    got: dict = {}

    def run() -> None:
        try:
            got["reply"] = _ask(home, {"op": "testing_slow", "s": s}, timeout=60)
        except Exception as exc:  # noqa: BLE001 — the kind is the record
            got["error"] = f"{type(exc).__name__}: {exc}"
    t = threading.Thread(target=run, daemon=True)
    t.start()
    got["thread"] = t
    return got


def test_a_stale_bus_with_an_ask_standing_does_not_begin_its_drain():
    home = _home()
    proc = _serve(home)
    held = _ask(home, {"op": "testing_hold_ask", "s": _ASK_S})
    assert held.get("held_ask"), f"the bus did not hold the ask: {held!r}"
    assert _ask(home, {"op": "testing_stale"}).get("stale_on_cue"), "the bus was not made stale"
    served = _ask(home, {"op": "testing_slow", "s": 0})   # finds it stale, nothing held, an ask standing
    assert served.get("code_stale") is True, f"the bus was not stale by code: {served!r}"
    time.sleep(_CAP_S + 1.5)
    alive = proc.poll() is None
    out = _stopped(proc, home, within=_ASK_S + 15)
    answered = home / "ask.answered"
    lines = _stop_lines(home)
    assert alive, f"the bus ended past its cap while it held an unanswered ask: {out[-800:]}"
    assert "drain cut" not in out, f"the bus cut what stood: {out[-800:]}"
    assert answered.is_file(), f"the bus exited before the ask it held was answered: {out[-800:]}"
    assert len(lines) == 1 and lines[0].get("cause") == "stale, drained", f"stop lines {lines!r}"
    assert (home / "stops.jsonl").stat().st_mtime >= answered.stat().st_mtime, (
        "the stop line was written before the ask was answered")
    assert not _troubles(home), (
        f"a drain that began only once the ask was answered never reached its cap, yet raised "
        f"{_troubles(home)!r}")


def test_a_stale_drain_past_its_cap_serves_on():
    home = _home()
    proc = _serve(home)
    slow = _slow_in_thread(home, _SLOW_S)
    time.sleep(0.3)   # held before the drain begins
    began = _ask(home, {"op": "testing_drain_stale"})
    assert began.get("ok"), f"the stale drain did not begin: {began!r}"
    slow["thread"].join(_SLOW_S + 20)
    out = _stopped(proc, home, within=20)
    lines = _stop_lines(home)
    troubles = _troubles(home)
    assert slow.get("reply", {}).get("slept") == _SLOW_S, (
        f"the request held past the cap was not answered: {slow.get('reply') or slow.get('error')!r}; "
        f"bus said {out[-800:]}")
    assert "drain cut" not in out, f"the stale drain cut what stood at its cap: {out[-800:]}"
    assert len(troubles) == 1, f"one trouble names what stood past the cap; raised {troubles!r}"
    assert "testing_slow" in troubles[0]["why"], f"the trouble does not name what stood: {troubles!r}"
    assert len(lines) == 1 and lines[0].get("cause") == "stale, drained", f"stop lines {lines!r}"


def test_the_shutdown_verbs_drain_still_cuts_at_its_cap():
    home = _home()
    proc = _serve(home)
    slow = _slow_in_thread(home, _SLOW_S)
    time.sleep(0.3)   # held before the shutdown arrives
    reply = _ask(home, {"op": "shutdown"})
    assert reply.get("draining") == 1, f"the shutdown did not drain the held request: {reply!r}"
    began = time.monotonic()
    out = _stopped(proc, home, within=_CAP_S + 10)
    took = time.monotonic() - began
    slow["thread"].join(10)
    lines = _stop_lines(home)
    assert took < _SLOW_S - 1, f"the verb's drain waited {took:.1f}s, past its {_CAP_S}s cap: {out[-800:]}"
    assert "drain cut 1 request(s): testing_slow" in out, f"the verb's drain named no cut: {out[-800:]}"
    assert "reply" not in slow, f"the cut request was answered: {slow!r}"
    assert len(lines) == 1 and lines[0].get("cause") == "verb", f"stop lines {lines!r}"
    assert not _troubles(home), f"the verb's capped drain raised {_troubles(home)!r}"


if __name__ == "__main__":
    failed = 0
    try:
        for name in PROVES["378093a0a65a"].values():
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
