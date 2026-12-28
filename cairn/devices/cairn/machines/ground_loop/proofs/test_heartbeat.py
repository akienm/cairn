"""THE GROUND LOOP IS ONLY A HEARTBEAT — ticket bae622881f03 (Akien, 2026-09-30).

The whole of what the loop does, each clause a tooth:

  1. on start it records the mtimes of its own files;
  2. each beat it compares them; a change re-execs the loop in place, unless
     COMMAND_DO_NOT_RESTART is set; COMMAND_EXIT stops it;
  3. it calls nothing (ticket 164da559823d retired the pulse calls);
  4. it writes one JSON carrying the beat, the pid, the recorded and the current
     mtimes;
  5. a second loop exits (3) while one runs and is LIVE.

And ticket a808e21d646f's clause 6, at this address because the beat record is this
component's: the record's state carries ``devices``, the rack's ids under its class root
(``cairn.tools.rack``) — a fixture rack of two folders, so neither a missing key nor a
constant reads green.

WHY TOOTH 1 READS THE REAL FOLDER. The old predicate (bytecode comparison, staleness.py)
called an untouched tree stale on Python 3.14 and restarted the loop 61 times. The new
predicate is an mtime compare, and the proof runs it over the loop's own real folder on
whatever interpreter runs the proof, which is the interpreter the loop runs on.

EVERYTHING ELSE RUNS AGAINST TEMP TREES. The runner is a subprocess with its instance root,
its class root, its watched folder and its cadence injected, so the live singleton's claim
and the live beat record are never touched. Touching the watched
folder of a fixture runner is what drives the restart teeth; the real loop's files are
never touched by this proof.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parents[6]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

# Clause keys follow the falsifier's (N) markers; (8) and (9) name what the builder_check's
# delete list and D4 required and the first falsifier text left unstated.
PROVES = {
    "b845985caddb": {"1": "test_it_declares_every_file_it_reads_as_text", "2": "test_it_reads_only_its_own_component"},
    "bae622881f03": {
    "1": "an untouched folder reads unchanged",
    "2": "a changed own file restarts the loop in place (new start; same pid where the OS keeps it)",
    "3": "with COMMAND_DO_NOT_RESTART a change is recorded and the loop stays",
    "4": "COMMAND_EXIT stops the loop cleanly",
    "6": "the record carries pid, last_run, and the heartbeat state",
    "7": "a second loop exits 0 and silently while one runs and is LIVE",
    "8": "the loop carries no probes of its own",
    "9": "the charter describes only the heartbeat",
}, "a808e21d646f": {
    "6": "the beat record's device list is the rack",
}, "f9c7ac6a69ba": {
    "1": "a second loop exits 0 and silently while one runs and is LIVE",
}, "67b9318e2710": {
    "1": "the record carries pid, last_run, and the heartbeat state",
}, "46b04f7a0563": {
    # renamed under 46b04f7a0563 from "a changed own file re-execs the loop in place (same pid, new start)": on nt it reads a new live pid
    "8": "a changed own file restarts the loop in place (new start; same pid where the OS keeps it)",
}}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
# ticket b845985caddb adds what the shared reader (cairn/tools/proof_reads) found undeclared.
SCANS = ["cairn/devices/cairn/machines/ground_loop/__main__.py", "cairn/devices/cairn/machines/ground_loop/intention+why.json"]
FAILURES: list[str] = []
CADENCE = 0.3   # the fixture runner's cadence; the live one is 60s


def ok(name: str, passed: bool, detail: str = "") -> None:
    # The detail rides its own unmarked line, so the marked line is the tooth's name alone and
    # a PROVES declaration can match it byte for byte (tmp paths and pids would not).
    print(f"  {'ok  ' if passed else 'RED '} {name}")
    if detail:
        print(f"         -> {detail}")
    if not passed:
        FAILURES.append(f"{name}: {detail}")


def _now():
    return datetime.now(timezone.utc).astimezone()


def teeth_pure() -> None:
    try:
        from cairn.devices.cairn.machines.ground_loop import heartbeat as hb
    except ImportError as exc:
        ok("heartbeat module exists", False, f"{type(exc).__name__}: {exc}")
        return

    # 1 — an untouched real folder never reads as changed, on this interpreter
    own = hb.own_files()
    first = hb.mtimes(own)
    second = hb.mtimes(hb.own_files())
    ok("the loop's own files are its folder's .py files",
       bool(own) and all(p.suffix == ".py" and p.parent == Path(hb.__file__).parent for p in own),
       f"{len(own)} files")
    ok("an untouched folder reads unchanged",
       hb.changed(first, second) == [],
       f"Python {sys.version.split()[0]}: {hb.changed(first, second)}")

    with tempfile.TemporaryDirectory(prefix="cairn-proof-heartbeat-pure-") as t:
        td = Path(t)
        w = td / "watch"
        w.mkdir()
        (w / "a.py").write_text("")
        (w / "b.py").write_text("")
        (w / "notes.txt").write_text("")
        rec = hb.mtimes(hb.own_files(w))
        ok("only .py files are watched", sorted(Path(k).name for k in rec) == ["a.py", "b.py"],
           str(sorted(rec)))
        t0 = os.stat(w / "a.py").st_mtime
        os.utime(w / "a.py", (t0 + 5, t0 + 5))
        ch = hb.changed(rec, hb.mtimes(hb.own_files(w)))
        ok("a touched file is named as changed", [Path(c).name for c in ch] == ["a.py"], str(ch))
        (w / "c.py").write_text("")
        (w / "b.py").unlink()
        ch = hb.changed(rec, hb.mtimes(hb.own_files(w)))
        ok("an added and a removed file are named too",
           sorted(Path(c).name for c in ch) == ["a.py", "b.py", "c.py"], str(ch))


def _runner_src(td: Path, class_root: Path, watch: Path) -> str:
    # The runner writes its own os.getpid() to runner.pid before the loop starts (ticket
    # 67b9318e2710): under a Windows venv, sys.executable is a launcher whose child is the real
    # interpreter, so Popen.pid is not the pid the loop records (measured 2026-12-24 on
    # akienlivingroom: Popen pid 11292, child os.getpid() 12932).
    return (
        "import sys, os; sys.path.insert(0, %r)\n"
        "from pathlib import Path\n"
        "Path(%r).write_text(str(os.getpid()))\n"
        "from cairn.tools.base.address import ROOTS\n"
        "from cairn.devices.cairn.machines.ground_loop.__main__ import main\n"
        "roots = dict(ROOTS); roots['instance'] = Path(%r)\n"
        "raise SystemExit(main(roots=roots, cadence=%r, watch=Path(%r), class_root=Path(%r)))\n"
        % (str(_REPO), str(td / "runner.pid"), str(td / "inst"), CADENCE, str(watch),
           str(class_root)))


def _reported_pid(td: Path) -> int | None:
    """The pid the runner wrote for itself (the interpreter, never the venv launcher)."""
    try:
        return int((td / "runner.pid").read_text().strip())
    except (OSError, ValueError):
        return None


def _home(td: Path) -> Path:
    return td / "inst" / "devices" / "cairn" / "0" / "machines" / "ground_loop"


def _record(td: Path) -> dict:
    try:
        return json.loads((_home(td) / "beat.json").read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def _wait(pred, secs=30.0) -> bool:
    end = time.monotonic() + secs
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.1)
    return False


def _spawn(src: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-c", src], cwd=str(_REPO),
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                            env={**os.environ, "PYTHONPATH": str(_REPO)})


def teeth_runner() -> None:
    with tempfile.TemporaryDirectory(prefix="cairn-proof-heartbeat-runner-") as t:
        td = Path(t)
        class_root = td / "class"
        watch = td / "watch"
        watch.mkdir()
        (watch / "loop_file.py").write_text("")
        for dev in ("rack_one", "rack_two"):
            (class_root / "cairn" / "devices" / dev).mkdir(parents=True)
        src = _runner_src(td, class_root, watch)
        proc = _spawn(src)
        try:
            beating = _wait(lambda: _record(td).get("state", {}).get("beats", 0) >= 2)
            rec = _record(td)
            st = rec.get("state", {})
            ok("the runner beats and writes its record", beating and proc.poll() is None,
               f"beats={st.get('beats')} rc={proc.poll()}")
            if not beating:
                err = proc.stderr.read() if proc.poll() is not None else ""
                ok("runner alive for the remaining teeth", False, err[-400:])
                return
            want = {"beats", "started", "recorded_mtimes", "current_mtimes", "changed"}
            # The record's pid is the runner's own (what it reported for itself); on POSIX that
            # is also proc.pid, as before. On nt the launcher sits between them (67b9318e2710).
            own = _reported_pid(td)
            pid_ok = own is not None and rec.get("pid") == own and (os.name == "nt" or own == proc.pid)
            ok("the record carries pid, last_run, and the heartbeat state",
               pid_ok and "last_run" in rec and want <= set(st),
               f"missing={sorted(want - set(st))} pid={rec.get('pid')} own={own} popen={proc.pid} "
               f"last_run={'last_run' in rec}")
            from cairn.tools.rack.rack import rack_ids
            want_rack = rack_ids(class_root)
            ok("the beat record's device list is the rack",
               st.get("devices") == want_rack == ["rack_one", "rack_two"],
               f"record devices={st.get('devices')} rack={want_rack}")
            ok("recorded and current mtimes name the watched file, unchanged",
               list(st.get("recorded_mtimes", {})) == [str(watch / "loop_file.py")]
               and st.get("changed") == [], f"changed={st.get('changed')}")
            # 5 — a second loop exits 0 and SILENTLY while this one is LIVE (outline 5.3.5.2.1;
            # Akien 2026-11-13, Q#93). Exit 3 belongs to a --force that cannot take the claim
            # (ticket f9c7ac6a69ba; the old tooth predated the quiet exit and asked for 3).
            second = _spawn(src)
            try:
                rc = second.wait(timeout=30)
                err = second.stderr.read()
            except subprocess.TimeoutExpired:
                second.kill()
                rc, err = "still running", ""
            ok("a second loop exits 0 and silently while one runs and is LIVE", rc == 0 and not err.strip(),
               f"rc={rc} stderr={err.strip()[-300:]!r}")
            ok("the first loop is untouched by the second", proc.poll() is None)

            # 2b — COMMAND_DO_NOT_RESTART suppresses the restart but the change is recorded
            started = _record(td)["state"]["started"]
            (_home(td) / "COMMAND_DO_NOT_RESTART.flag").touch()
            t0 = os.stat(watch / "loop_file.py").st_mtime
            os.utime(watch / "loop_file.py", (t0 + 5, t0 + 5))
            seen = _wait(lambda: _record(td).get("state", {}).get("changed") == [str(watch / "loop_file.py")])
            time.sleep(CADENCE * 4)
            ok("with COMMAND_DO_NOT_RESTART a change is recorded and the loop stays",
               seen and _record(td)["state"]["started"] == started and proc.poll() is None,
               f"seen={seen} started_same={_record(td)['state']['started'] == started}")

            # 2a — without the flag, the change re-execs in place: same pid, new image
            pid_before = _record(td).get("pid")   # the venv launcher is the child, so proc.pid is not the loop's
            (_home(td) / "COMMAND_DO_NOT_RESTART.flag").unlink()
            restarted = _wait(lambda: _record(td).get("state", {}).get("started") not in (None, started))
            rec = _record(td)
            # same pid is the POSIX reading (execv); on nt the successor is a new live process and the
            # old one is gone (ticket 46b04f7a0563; answered question open-56e08f4ba5cb)
            if os.name == "nt":
                alive = _wait(lambda: _record(td).get("pid") not in (None, pid_before), 30)
                ok("a changed own file restarts the loop in place (new start; same pid where the OS keeps it)",
                   restarted and alive,
                   f"restarted={restarted} pid={_record(td).get('pid')} old={pid_before}")
            else:
                ok("a changed own file restarts the loop in place (new start; same pid where the OS keeps it)",
                   restarted and rec.get("pid") == proc.pid and proc.poll() is None,
                   f"restarted={restarted} pid={rec.get('pid')} vs {proc.pid}")
            ok("the new image records the new mtime as its baseline",
               _wait(lambda: _record(td).get("state", {}).get("changed") == [] and
                     _record(td).get("state", {}).get("beats", 0) >= 1),
               str(_record(td).get("state", {}).get("changed")))

            # 2c — COMMAND_EXIT stops it
            (_home(td) / "COMMAND_EXIT.flag").touch()
            try:
                rc = proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                rc = "still running"
            ok("COMMAND_EXIT stops the loop cleanly", rc == 0, f"rc={rc}")
            ok("the flag menu is laid out in flags/",
               sorted(p.name for p in (_home(td) / "flags").glob("*.flag"))
               == ["COMMAND_DO_NOT_RESTART.flag", "COMMAND_EXIT.flag"])
        finally:
            if os.name == "nt" and _record(td).get("pid") not in (None, proc.pid) and _record(td).get("state", {}).get("beats"):   # the successor is not our child
                subprocess.run(["taskkill", "/F", "/PID", str(_record(td)["pid"])], capture_output=True)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=30)


def teeth_nothing_else() -> None:
    """The runner imports none of what the heartbeat no longer does."""
    src = (Path(__file__).resolve().parents[1] / "__main__.py").read_text()
    banned = ["bus.bus", "BusDevice", "staleness", "discover,", "arbitrate_newcomer"]
    hits = [b for b in banned if b in src]
    ok("the runner reaches no bus, no probe discovery, no bytecode staleness", not hits, str(hits))
    probes = Path(__file__).resolve().parents[1] / "probes"
    left = sorted(p.name for p in probes.glob("*.py")) if probes.is_dir() else []
    ok("the loop carries no probes of its own", not left, str(left))


def teeth_charter() -> None:
    """The charter says what the loop is now: it parses, cites this ticket, and no longer
    describes the roster/subscription/probe loop it replaced. (The build commit first landed
    it without its opening brace; nothing read it, so nothing noticed.)"""
    path = Path(__file__).resolve().parents[1] / "intention+why.json"
    try:
        what = json.loads(path.read_text(encoding="utf-8")).get("what", "")
    except (OSError, ValueError) as e:
        ok("the charter describes only the heartbeat", False, f"{type(e).__name__}: {e}")
        return
    stale = [w for w in ("roster()", "subscribed device", "PROBES") if w in what]
    ok("the charter describes only the heartbeat",
       "bae622881f03" in what and not stale, f"stale={stale}")


def main() -> int:
    print("the ground loop is only a heartbeat")
    teeth_pure()
    teeth_runner()
    teeth_nothing_else()
    teeth_charter()
    print()
    if FAILURES:
        print(f"RED — {len(FAILURES)} failure(s):")
        for f in FAILURES:
            print(f"  - {f}")
        return 1
    print("GREEN — mtimes, flags, one record, one loop. Nothing else.")
    return 0


def test_it_declares_every_file_it_reads_as_text():
    """Ticket b845985caddb clause 1: every repo file this proof reads as text is declared, in SCANS or by
    import, so an edit to it stales this proof's seal. Read through the one shared reader,
    cairn/tools/proof_reads (d039c5541d1a), the same one build_inspector's
    a_proof_declares_what_it_reads_as_text sieve calls."""
    from cairn.tools.proof_reads.proof_reads import uncovered_reads
    got = uncovered_reads(__file__)
    assert got == {}, f"read as text and declared nowhere: {got}"


def test_it_reads_only_its_own_component():
    """Ticket b845985caddb clause 2: every file this proof declares it reads lies in its own component,
    cairn/devices/cairn/machines/ground_loop/ (RULE 1, outline 19.6). With test_it_declares_every_file_it_reads_as_text (every read declared), no read leaves it."""
    outside = [s for s in SCANS if not s.startswith("cairn/devices/cairn/machines/ground_loop/")]
    assert outside == [], f"declared reads outside cairn/devices/cairn/machines/ground_loop/: {outside}"


if __name__ == "__main__":
    _rc = main()
    # The SCANS teeth run here, after the runner above, which calls a fixed list and would never reach them.
    for _tooth in (test_it_declares_every_file_it_reads_as_text, test_it_reads_only_its_own_component):
        try:
            _tooth()
            print(f"  PASS   {_tooth.__name__}")
        except AssertionError as _exc:
            print(f"  RED    {_tooth.__name__}: {_exc}")
            _rc = 1
    raise SystemExit(_rc)
