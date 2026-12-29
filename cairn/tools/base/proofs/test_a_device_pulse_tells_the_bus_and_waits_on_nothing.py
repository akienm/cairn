"""PROOF for ticket 4d4ac5963fdc: a device's pulse tells the bus and waits on nothing.

MEASURED 2026-12-13: the ground loop launches each device's ``groundloop/pulse.py`` once a beat
(heartbeat.spawn_pulses), and cairn/devices/cairn/ had none, so the cairn shim held on the bus
was never pulsed. The shared entry ``cairn/tools/base/pulse_entry.py`` is what a device's pulse
calls; this proof measures it, and the cairn device's pulse that calls it.

One tooth per falsifier clause the entry owns (4 and 5 are the bus's, in its own proof):

  1. test_one_tell_per_declared_instance_and_no_reply_read: a fixture device with instances
     0 and 2 (and a folder that is no instance) gets exactly one tell each, naming device and
     instance, op ``pulse``; the stub's answer raises if anything reads it; the default send
     reaches the bus only through cairn.tools.bus_client.
  2. test_a_hung_bus_costs_the_entry_under_a_second: the send stubbed to hang 30 s, the
     entry returns in under 1 s, the instances recorded as sent.
  3. test_a_down_bus_is_recorded_bus_down_and_nothing_raises: the send raises what the
     published client raises with no bus (FileNotFoundError, ConnectionRefusedError); the
     record names each instance bus-down, and the entry returns.
  6. test_the_cairn_pulse_is_the_entry_call_and_nothing_else: cairn/devices/cairn/groundloop/
     pulse.py holds the entry's import and the call for device cairn, nothing else, and the
     heartbeat's launch path is where it sits.
  7. test_each_outcome_is_pinned_red_first_where_it_lives: this proof declares 1-3, 6 and 7, the
     bus's proof declares 4-5, and git shows each proof first added in a commit that carries
     none of the build's files (the red-first land).

Ticket d576f0ef97f9 (a device's pulse starts a bus that is not running, then tells it the beat)
adds three teeth, each at a scratch HOME and a scratch bus home, never the live bus:

  d1. test_one_pulse_entry_at_a_home_with_no_bus_leaves_a_bus_answering: one entry run in a
      child process leaves a bus answering there, and its line records the instance sent.
  d2. test_a_bus_whose_start_raises_leaves_the_instance_bus_down: the default send, with the
      published client's start made to raise what it raises when no bus answers; the start was
      asked, the exchange was not, the record names the instance bus-down, and main exits 0.
  d3. test_two_pulse_entries_together_leave_exactly_one_bus: two entries started at once at one
      scratch home with no bus leave exactly one bus process, and it answers.

The children tell the pulse for the fixture device, never cairn, so the scratch bus holds no
real device's shim.

The entry is imported inside each tooth, never at module top (a hollow reading takes it away).

    bin/cairn test cairn/tools/base/proofs/test_a_device_pulse_tells_the_bus_and_waits_on_nothing.py
"""
from __future__ import annotations

import ast
import subprocess
import sys
import threading
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"4d4ac5963fdc": {
    "1": "test_one_tell_per_declared_instance_and_no_reply_read",
    "2": "test_a_hung_bus_costs_the_entry_under_a_second",
    "3": "test_a_down_bus_is_recorded_bus_down_and_nothing_raises",
    "6": "test_the_cairn_pulse_is_the_entry_call_and_nothing_else",
    "7": "test_each_outcome_is_pinned_red_first_where_it_lives",
}, "d576f0ef97f9": {
    "1": "test_one_pulse_entry_at_a_home_with_no_bus_leaves_a_bus_answering",
    "2": "test_a_bus_whose_start_raises_leaves_the_instance_bus_down",
    "3": "test_two_pulse_entries_together_leave_exactly_one_bus",
}}
SCANS = ["cairn/devices/cairn/machines/ground_loop/heartbeat.py"]

DEVICE = "testing-4d4a-device"


def _fixture_devices(*instances: str) -> Path:
    root = Path(scratch_dir("testing-4d4a-"))
    dev = root / DEVICE
    dev.mkdir()
    for n in instances:
        (dev / n).mkdir()
    (dev / "groundloop").mkdir()          # a folder that is not an instance
    (dev / "7.txt").write_text("not a folder")
    return root


class _Unread:
    """An answer nobody may read: any look at it raises."""
    def __getattr__(self, name):
        raise AssertionError(f"the entry read the bus's answer ({name})")

    def __getitem__(self, key):
        raise AssertionError(f"the entry read the bus's answer [{key!r}]")

    def __bool__(self):
        raise AssertionError("the entry read the bus's answer (truth)")


def test_one_tell_per_declared_instance_and_no_reply_read():
    from cairn.tools.base import pulse_entry
    told: list[dict] = []
    lock = threading.Lock()

    def send(req):
        with lock:
            told.append(dict(req))
        return _Unread()

    rec = pulse_entry.pulse(DEVICE, devices_dir=_fixture_devices("0", "2"), send=send)
    assert sorted(told, key=lambda r: r["instance"]) == [
        {"op": "pulse", "device": DEVICE, "instance": "0"},
        {"op": "pulse", "device": DEVICE, "instance": "2"},
    ], told
    assert rec["device"] == DEVICE and rec["instances"] == ["0", "2"], rec
    assert sorted(rec["sent"]) == ["0", "2"] and rec["bus-down"] == [], rec
    # The default send is the published client's, and the entry reaches nothing else of the bus.
    src = Path(pulse_entry.__file__).read_text()
    mods = {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom)}
    mods |= {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names}
    assert "cairn.tools.bus_client.remote" in mods, mods
    assert not any(m and m.startswith("cairn.devices") for m in mods), mods


def test_a_hung_bus_costs_the_entry_under_a_second():
    from cairn.tools.base import pulse_entry
    hung = threading.Event()

    def send(_req):
        hung.wait(30)

    t0 = time.monotonic()
    rec = pulse_entry.pulse(DEVICE, devices_dir=_fixture_devices("0", "1", "2"), send=send)
    took = time.monotonic() - t0
    hung.set()
    assert took < 1.0, f"the entry waited {took:.2f}s on a hung bus"
    assert sorted(rec["sent"]) == ["0", "1", "2"], rec


def test_a_down_bus_is_recorded_bus_down_and_nothing_raises():
    # CHANGED BY TICKET d576f0ef97f9: the ground loop's pulse now STARTS a bus that is not
    # running (the default send asks the published client's ensure_bus first), so "a down bus"
    # here no longer means "nobody will start one". The injected send stands in for the whole
    # default send, start and exchange together: what it raises is what a bus that could not be
    # started or reached raises, and that still records bus-down and raises nothing. The start
    # itself is measured by d576's own teeth below. The assertions are unchanged.
    from cairn.tools.base import pulse_entry
    for exc in (FileNotFoundError("no bus.sock"), ConnectionRefusedError("refused")):
        def send(_req, exc=exc):
            raise exc
        rec = pulse_entry.pulse(DEVICE, devices_dir=_fixture_devices("0", "3"), send=send)
        assert sorted(rec["bus-down"]) == ["0", "3"], (type(exc).__name__, rec)
        assert rec["sent"] == [] and "errors" not in rec, rec


def test_the_cairn_pulse_is_the_entry_call_and_nothing_else():
    path = _REPO_ROOT / "cairn/devices/cairn/groundloop/pulse.py"
    assert path.is_file(), f"{path} is not there"
    tree = ast.parse(path.read_text())
    body = list(tree.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]                                   # the docstring
    assert len(body) == 2, [ast.dump(s)[:80] for s in body]
    imp, guard = body
    assert isinstance(imp, ast.ImportFrom) and imp.module == "cairn.tools.base.pulse_entry" \
        and [a.name for a in imp.names] == ["main"], ast.dump(imp)
    assert isinstance(guard, ast.If) and "__main__" in ast.unparse(guard.test), ast.unparse(guard)
    assert len(guard.body) == 1 and ast.unparse(guard.body[0]) == "raise SystemExit(main('cairn'))", \
        ast.unparse(guard)
    beat = (_REPO_ROOT / "cairn/devices/cairn/machines/ground_loop/heartbeat.py").read_text()
    assert 'folder / "groundloop" / "pulse.py"' in beat, "the heartbeat no longer launches groundloop/pulse.py"


_BUS_PROOF = "cairn/devices/cairn/machines/bus/proofs/test_the_pulse_op_reaches_the_held_shim.py"
_THIS_PROOF = "cairn/tools/base/proofs/test_a_device_pulse_tells_the_bus_and_waits_on_nothing.py"
_BUILD = ("cairn/tools/base/pulse_entry.py", "cairn/devices/cairn/groundloop/pulse.py",
          "cairn/devices/cairn/machines/bus/server.py")


def _declared(rel: str) -> set[str]:
    tree = ast.parse((_REPO_ROOT / rel).read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PROVES" for t in node.targets):
            return set(ast.literal_eval(node.value).get("4d4ac5963fdc", {}))
    return set()


def _git(*args: str) -> str:
    out = subprocess.run(["git", "-C", str(_REPO_ROOT), *args], capture_output=True, text=True)
    assert out.returncode == 0, f"git {' '.join(args)} exited {out.returncode}: {out.stderr.strip()}"
    return out.stdout


def test_each_outcome_is_pinned_red_first_where_it_lives():
    assert _declared(_THIS_PROOF) == {"1", "2", "3", "6", "7"}, _declared(_THIS_PROOF)
    assert _declared(_BUS_PROOF) == {"4", "5"}, _declared(_BUS_PROOF)
    for rel in (_THIS_PROOF, _BUS_PROOF):
        added = _git("log", "--diff-filter=A", "--format=%H", "--", rel).split()
        assert added, f"{rel} was never added in git"
        files = set(_git("show", "--name-only", "--format=", added[-1]).split())
        assert rel in files, (added[-1], files)
        assert not files & set(_BUILD), f"{rel} landed beside the build in {added[-1]}: {files & set(_BUILD)}"


# ── ticket d576f0ef97f9: the pulse starts a bus that is not running ──

_CHILD = ("import json, sys; from pathlib import Path; "
          "from cairn.tools.base import pulse_entry; "
          "print(json.dumps(pulse_entry.pulse(sys.argv[1], devices_dir=Path(sys.argv[2]))))")


class _NoBusHome:
    """A scratch HOME and a scratch bus home with no bus; any bus started there is stopped by
    its unit name on exit. CAIRN_BUS_UNIT is kept out of the children's environment, so the
    unit is the scratch home's own."""

    def __init__(self, tag: str):
        self.root = Path(scratch_dir(f"testing-d576-{tag}-"))
        self.home = self.root / "bus"
        self.home.mkdir()
        self.devices = _fixture_devices("0")
        import os
        self.env = {k: v for k, v in os.environ.items() if k != "CAIRN_BUS_UNIT"}
        self.env.update(HOME=str(self.root / "home"), CAIRN_BUS_HOME=str(self.home),
                        CAIRN_BUS_IDLE_S="8", PYTHONPATH=str(_REPO_ROOT),
                        PYTHONDONTWRITEBYTECODE="1")
        (self.root / "home").mkdir()

    def __enter__(self):
        assert not self.answers(), f"a bus already answers at {self.home}"
        return self

    def __exit__(self, *exc):
        from cairn.tools.bus_client import remote
        try:
            subprocess.run(["systemctl", "--user", "stop", f"{remote._unit(self.home)}.service"],
                           capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass   # no systemd here: the scratch bus idles out on its own
        return False

    def entry(self) -> subprocess.Popen:
        return subprocess.Popen([sys.executable, "-c", _CHILD, DEVICE, str(self.devices)],
                                cwd=_REPO_ROOT, env=self.env, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)

    def answers(self) -> bool:
        from cairn.tools.bus_client.remote import exchange
        try:
            return bool(exchange({"op": "stats"}, self.home, timeout=3).get("ok"))
        except (OSError, ValueError):
            return False

    def answers_within(self, s: float) -> bool:
        deadline = time.monotonic() + s
        while time.monotonic() < deadline:
            if self.answers():
                return True
            time.sleep(0.2)
        return False

    def bus_processes(self) -> list[str]:
        out = subprocess.run(["pgrep", "-f", f"serve --home {self.home}"],
                             capture_output=True, text=True)
        return out.stdout.split()


def _record(p: subprocess.Popen) -> dict:
    import json
    out, err = p.communicate(timeout=60)
    assert p.returncode == 0, (p.returncode, out, err)
    lines = [x for x in out.splitlines() if x.strip()]
    assert len(lines) == 1, (out, err)
    return json.loads(lines[0])


def test_one_pulse_entry_at_a_home_with_no_bus_leaves_a_bus_answering():
    with _NoBusHome("one") as w:
        rec = _record(w.entry())
        assert rec["sent"] == ["0"] and rec["bus-down"] == [] and "errors" not in rec, rec
        assert w.answers_within(15), f"no bus answers at {w.home} after one pulse entry ({rec})"


def test_a_bus_whose_start_raises_leaves_the_instance_bus_down():
    import contextlib
    import io
    import json
    from cairn.tools.base import pulse_entry
    from cairn.tools.bus_client import remote
    asked: list[str] = []

    def start(*_a, **_k):
        asked.append("ensure_bus")
        raise ConnectionError("no bus process answered (the proof's stand-in start)")

    def exchange(*_a, **_k):
        asked.append("exchange")
        raise FileNotFoundError("no bus.sock (the proof's stand-in exchange)")

    # Both of the published client's calls are stand-ins, so nothing here reaches any bus; the
    # entry's own main runs for cairn (instance 0 declared in class-space) and prints its line.
    saved = (remote.ensure_bus, remote.exchange)
    remote.ensure_bus, remote.exchange = start, exchange
    try:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = pulse_entry.main("cairn")
    finally:
        remote.ensure_bus, remote.exchange = saved
    rec = json.loads(out.getvalue().strip())
    assert asked[:1] == ["ensure_bus"] and "exchange" not in asked, asked
    assert rec["instances"] == ["0"], rec
    assert rec["bus-down"] == ["0"] and rec["sent"] == [] and "errors" not in rec, rec
    assert rc == 0, rc


def test_two_pulse_entries_together_leave_exactly_one_bus():
    with _NoBusHome("two") as w:
        procs = [w.entry(), w.entry()]
        recs = [_record(p) for p in procs]
        assert all(r["sent"] == ["0"] for r in recs), recs
        assert w.answers_within(15), f"no bus answers at {w.home} after two pulse entries"
        time.sleep(2)   # a second bus that lost the lock has exited by now
        found = w.bus_processes()
        assert len(found) == 1, f"{len(found)} bus processes at {w.home}: {found}"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
