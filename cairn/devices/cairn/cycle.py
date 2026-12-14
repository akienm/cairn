"""cairn start / stop / restart — bring the system up, take it down, cycle it (ticket 3264ef726e35).

Outline 5.3.4: "`cairn start` (= cairn cairn start) brings the system up: ground loop, bus, shims.
`cairn stop` takes it down." The shims live in the one bus process, so the system's parts are
two, and the order between them is containment: the loop's pulse wakes shims and their mail wakes
the bus (5.3.5.5), so stop takes the loop down first and then the bus, and start wakes the loop and
then the bus. Claude Code sessions are not touched (Akien, open-b5cabfa28fb6: "No, cairn restart
does not restart the running cc instance(s)").

`cairn shutdown` (outline 5.3.4.2, ticket 00ced7595a95) is the one verb that does touch them, and
that is a different act, not a reversal: Akien, 2026-11-30, "Stop Cairn + CC sessions". Every
interactive session on this box but the caller's is asked to save its slate; when every slate has
landed, each session's superclaude loop is told not to relaunch it (COMMAND_DO_NOT_RESTART.flag,
cairn/devices/cc/superclaude.py inner()) and its claude gets SIGTERM; then stop(); then the
caller's own session, last, because ending it first would end the command. The caller cannot
answer an ask while its turn is blocked here, so its slate must already be fresh. A missing slate
ends nothing (Law 7). RULE 1: the flag is written by path and the ask is a subprocess; nothing
here imports the cc device.

Nothing here is a new mechanism. The loop is named by its lock (guard.held) and its record
(heartbeat.read_record), stopped by SIGTERM (which ends it promptly: ground_loop proof
test_stop_is_prompt) and woken by shim.ensure_ground_loop. The bus is asked through
remote.exchange, which dials and never wakes, and woken by remote.ensure_bus. Every home is read
from HOME, so the same verbs run over a scratch HOME cycle a scratch system.

Each part prints one line. A part still in the wrong state after its bounded wait is said
plainly and makes the verb exit 1 (Law 7).
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from cairn.devices.cairn.machines.ground_loop.guard import held
from cairn.devices.cairn.machines.ground_loop.heartbeat import read_record
from cairn.tools.base.address import instance_path

COMMAND_EXIT = "COMMAND_EXIT.flag"   # the loop's stop flag (ground_loop/__main__.py)
LOOP_DOWN_WAIT_S = 90                # a beat in flight costs about 24 s; SIGTERM ends the sleep at once
LOOP_UP_WAIT_S = 60                  # a wake waits at most 60 s (5.3.5.4)
BUS_DOWN_WAIT_S = 60
SLATE_WAIT_S = 900                   # a session asked mid-turn reads the ask at its turn's end
SLATE_FRESH_S = 1800                 # the caller's own slate: written within the last 30 minutes
SESSION_DOWN_WAIT_S = 30
SLATE_POLL_S = 5
DO_NOT_RESTART = "COMMAND_DO_NOT_RESTART.flag"
_REPO = Path(__file__).resolve().parents[3]


def _loop_home() -> Path:
    return instance_path("cairn", 0) / "machines" / "ground_loop"


def _loop_pid(home: Path) -> int | None:
    return (read_record(home).get("record") or {}).get("pid")


def _bus_answer() -> dict | None:
    """The bus's answer to stats, or None when nothing answers. Dials; never wakes."""
    from cairn.tools.bus_client.remote import exchange
    try:
        return exchange({"op": "stats"}, timeout=10)
    except (OSError, ConnectionError, ValueError):
        return None


def _wait(cond, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if cond():
            return True
        time.sleep(0.25)
    return cond()


def _stop_loop() -> bool:
    home = _loop_home()
    if not held(home):
        print("ground loop: already down")
        return True
    pid = _loop_pid(home)
    if pid:
        try:
            os.kill(int(pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
    if _wait(lambda: not held(home), LOOP_DOWN_WAIT_S):
        print(f"ground loop: stopped (pid {pid})")
        return True
    print(f"ground loop: STILL UP after {LOOP_DOWN_WAIT_S}s (its record names pid {pid})")
    return False


def _stop_bus() -> bool:
    found = _bus_answer()
    if found is None:
        print("bus: already down")
        return True
    pid = (found.get("json") or {}).get("pid")
    from cairn.tools.bus_client.remote import exchange
    try:
        exchange({"op": "shutdown"}, timeout=60)
    except (OSError, ConnectionError, ValueError):
        pass
    if _wait(lambda: _bus_answer() is None, BUS_DOWN_WAIT_S):
        print(f"bus: stopped (pid {pid}; its shims with it)")
        return True
    print(f"bus: STILL ANSWERING after {BUS_DOWN_WAIT_S}s (pid {pid})")
    return False


def _start_loop() -> bool:
    from cairn.tools.base.shim import ensure_ground_loop
    home = _loop_home()
    flag = home / COMMAND_EXIT
    if flag.exists():               # a stop flag left here would end the new loop at its first beat
        flag.unlink()
    woke = ensure_ground_loop()
    if _wait(lambda: held(home), LOOP_UP_WAIT_S):
        print(f"ground loop: up (pid {_loop_pid(home)})")
        return True
    print(f"ground loop: NOT UP after {LOOP_UP_WAIT_S}s ({woke.get('note')})")
    return False


def _start_bus() -> bool:
    from cairn.tools.bus_client.remote import ensure_bus
    try:
        stats = ensure_bus()
    except (OSError, ConnectionError, RuntimeError) as exc:
        print(f"bus: NOT UP ({exc})")
        return False
    print(f"bus: up (pid {stats.get('pid')})")
    return True


def stop() -> int:
    """Take the system down: the ground loop, then the bus. 0 when both are down."""
    ok = _stop_loop()
    ok = _stop_bus() and ok
    return 0 if ok else 1


def start() -> int:
    """Bring the system up: the ground loop, then the bus. 0 when both are up."""
    ok = _start_loop()
    ok = _start_bus() and ok
    return 0 if ok else 1


def restart() -> int:
    """stop, then start; 1 if either leaves a part in the wrong state."""
    down = stop()
    up = start()
    return 0 if down == 0 and up == 0 else 1


# ── shutdown: stop plus this box's Claude Code sessions (ticket 00ced7595a95) ────────────────────
def _proc_parent(pid: int) -> int | None:
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
        return int(stat.rsplit(")", 1)[1].split()[1])
    except (OSError, ValueError, IndexError):
        return None


def _caller_chain() -> list[int]:
    chain, pid = [], os.getpid()
    while pid and pid not in chain and len(chain) < 64:
        chain.append(pid)
        pid = _proc_parent(pid)
    return chain


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _ask(name: str) -> None:
    """A detached headless claude tells the session to save its slate (the cc shim's poke shape)."""
    prompt = (f'Call SendMessage exactly once with to="{name}" and message="cairn shutdown is '
              f'ending this session: run /saveslate now. The session ends once your slate lands." '
              f'Do nothing else.')
    from cairn.tools.windowless_spawn.windowless_spawn import detached_kwargs
    subprocess.Popen(["claude", "-p", "--model", "haiku", "--permission-mode", "bypassPermissions",
                      prompt], cwd=str(_REPO), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, **detached_kwargs())


def _real_seams() -> dict:
    return {"home": Path(os.environ.get("HOME") or Path.home()),
            "slates": _REPO.parent / "CairnCommons" / "slates",
            "caller_chain": _caller_chain(), "pid_alive": _pid_alive, "parent": _proc_parent,
            "ask": _ask, "kill": os.kill, "stop": stop, "sleep": time.sleep, "now": datetime.now}


def _sessions(home: Path, alive) -> tuple[list[dict], list[dict]]:
    """(named, unnamed) live interactive Claude Code sessions, from Claude Code's own records."""
    named, unnamed = [], []
    for p in sorted((home / ".claude" / "sessions").glob("*.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            pid = int(rec.get("pid"))
        except (OSError, ValueError, TypeError):
            continue
        if rec.get("kind") != "interactive" or not alive(pid):
            continue
        (named if rec.get("name") else unnamed).append({"pid": pid, "name": rec.get("name")})
    return named, unnamed


def _slate_at(slates: Path, author: str) -> datetime | None:
    """written_at of the newest slate this author wrote, or None."""
    best = None
    for p in slates.glob("*.json"):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
            if rec.get("author") != author:
                continue
            at = datetime.fromisoformat(str(rec.get("written_at")))
        except (OSError, ValueError, TypeError):
            continue
        best = at if best is None or at > best else best
    return best


def _flags_home(home: Path, claude_pid: int, parent, alive) -> Path | None:
    """The superclaude flags home whose live loop is this claude's parent, or None."""
    loop = parent(claude_pid)
    for lp in (home / ".cairn" / "launchers" / "superclaude").glob("*/loop.pid"):
        try:
            pid = int(lp.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            continue
        if pid == loop and alive(pid):
            return lp.parent
    return None


def _end(s: dict, sess: dict) -> bool:
    """Arm the loop's do-not-restart flag, then SIGTERM the claude; True once it is gone."""
    fh = _flags_home(s["home"], sess["pid"], s["parent"], s["pid_alive"])
    if fh is not None:
        (fh / DO_NOT_RESTART).touch()
    try:
        s["kill"](sess["pid"], signal.SIGTERM)
    except ProcessLookupError:
        pass
    deadline = s["now"]() + timedelta(seconds=SESSION_DOWN_WAIT_S)
    while s["pid_alive"](sess["pid"]) and s["now"]() < deadline:
        s["sleep"](1)
    gone = not s["pid_alive"](sess["pid"])
    held = f"; its loop will not relaunch it ({fh.name})" if fh else ""
    print(f"session {sess['name']}: {'ended' if gone else 'STILL UP'} (pid {sess['pid']}{held})",
          flush=True)
    return gone


def shutdown(seams: dict | None = None) -> int:
    """Slates, then the sessions, then stop(), then the caller's own session. 0 when all is down.

    ``seams`` replaces any of the OS-touching callables (the proof's door); empty in use."""
    s = dict(seams) if seams else _real_seams()
    named, unnamed = _sessions(s["home"], s["pid_alive"])
    for u in unnamed:
        print(f"session pid {u['pid']}: has no name, so it cannot be asked for a slate; left running")
    chain = set(s["caller_chain"])
    own = next((x for x in named if x["pid"] in chain), None)
    others = [x for x in named if x is not own]
    start = s["now"]()
    if own is not None:
        at = _slate_at(s["slates"], own["name"])
        if at is None or at < start - timedelta(seconds=SLATE_FRESH_S):
            print(f"cairn shutdown: REFUSED — this session ({own['name']}) has no slate written in the "
                  f"last {SLATE_FRESH_S // 60} minutes; run /saveslate first. Nothing was asked or ended.",
                  file=sys.stderr)
            return 1
    for x in others:
        s["ask"](x["name"])
        print(f"session {x['name']}: asked to save its slate", flush=True)
    deadline = start + timedelta(seconds=SLATE_WAIT_S)
    while True:
        missing = [x["name"] for x in others
                   if (_slate_at(s["slates"], x["name"]) or datetime.min) < start]
        if not missing or s["now"]() >= deadline:
            break
        s["sleep"](SLATE_POLL_S)
    if missing:
        print(f"cairn shutdown: REFUSED — no slate landed in {SLATE_WAIT_S}s from: "
              f"{', '.join(missing)}. Nothing was ended and the system was not stopped.",
              file=sys.stderr)
        return 1
    ok = all([_end(s, x) for x in others])
    ok = (s["stop"]() == 0) and ok
    if own is not None:
        print(f"session {own['name']}: this one, ending last", flush=True)
        sys.stdout.flush()
        ok = _end(s, own) and ok
    return 0 if ok else 1


USAGE = {
    "start": "usage: cairn start\n  bring the system up: the ground loop, then the bus. Takes no argument.",
    "stop": "usage: cairn stop\n  take the system down: the ground loop, then the bus (its shims with it). Takes no argument.",
    "restart": "usage: cairn restart\n  stop, then start. Takes no argument.",
    "shutdown": ("usage: cairn shutdown\n  stop, plus this box's Claude Code sessions: each saves its "
                 "slate first, then the sessions end and are not relaunched, then the system stops; "
                 "run from inside a session, that one ends last and needs a slate from the last 30 "
                 "minutes. The box stays on. Takes no argument."),
}
VERBS = {"start": start, "stop": stop, "restart": restart, "shutdown": shutdown}


def main(verb: str, argv: list[str]) -> int:
    """The shortcut's whole body (ticket a817fce02520). -h/--help prints the usage and changes
    nothing; any other argument is refused with exit 2 before the loop or the bus is touched;
    no argument runs the verb. `cairn stop --help` once took the live system down."""
    if argv and argv[0] in ("-h", "--help"):
        print(USAGE[verb])
        return 0
    if argv:
        import sys
        print(f"cairn {verb}: unknown argument {argv[0]} (it takes none)", file=sys.stderr)
        return 2
    return VERBS[verb]()
