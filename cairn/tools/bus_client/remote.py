"""remote — the client side of the instance's one bus process (ticket 48519f4789b1).

A tool: it speaks only the socket ``<home>/bus.sock`` and imports nothing from the bus
package (RULE 1 — the bus's public interface is the socket, and this is its published client).
The process itself is ``<the caller's python> -m cairn.devices.cairn.machines.bus serve``, spawned here by
``ensure_bus`` the way ``ensure_ground_loop`` spawns the heartbeat: the command lazy-inits the
system, and the bus's own flock decides who runs.

``RemoteBus`` has the face callers already used on a ``BusDevice`` (post, read, request,
undelivered, record_delivery, digest, list, toggle, flush, ring_depth), so the callers moved
by changing what they were handed, not how they speak. ``wire_delivery`` holds the device in
the bus process — delivery happens THERE, and the local hook is dropped by design.

THE BUS SERVES THE CODE THAT ASKS (decision 4). Every request carries this file's class root;
a bus started from another root, or one whose code changed under it, answers ``stale``, and
``_call`` shuts it down, starts one from this root, and retries once. NARROWED (ticket
3deafc9e36de): at the live home, only the house root's client replaces. A client from another
checkout (an old sha, a worktree) raises BusStale naming both roots and sends no shutdown.

THE HOUSE IS DECLARED (ticket 08597a245068). Recovery's house declaration, written only by its
``floor.py declare`` (ticket 9376fc60cdcf) and read only through recovery's published ``house_root``
tool (RULE 1), names the checkout the live bus belongs to. Where it stands it is closed: nothing falls through to the env or the install. At the
live home only the house's own class root starts a mail-bearing bus; another checkout raises
BusStale and a trouble. With no declaration the spawn proceeds and raises the
"no house root declared" trouble.

THE ADDRESS (ticket 5183005fa134). A home is a folder or ``host:port``. A folder is this box's
bus: ``<home>/bus.sock`` where Python has AF_UNIX, else the loopback port and key the bus wrote
to ``<home>/bus.port`` (Windows has no AF_UNIX — measured 2026-11-04 on akiendell). ``host:port``
is another box's bus, dialled over pinned mutual TLS (``tls``): never started from here, never
replaced from here, and never stale (it runs its own box's code).

PUBLISHED: ``RemoteBus``, ``exchange``, ``ensure_bus``, ``bus_home``, ``socket_path``, and
``held_connection(home)`` (ticket f62f6b50b047): one connection held open to the bus at a home
until its with block ends, for a caller that must measure the bus with a connection open
without dialling a socket of its own (the sole path).
"""
from __future__ import annotations

import contextlib
import importlib.metadata
import json
import os
import re
import socket
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

from cairn.devices.recovery.tools.house_root import house_root
from cairn.tools.base.diagnostic import DiagnosticBase

# cairn/tools/bus_client/remote.py → three parents up is the class root.
_CLASS_ROOT = Path(__file__).resolve().parents[3]
_BUS_MODULE = "cairn.devices.cairn.machines.bus"
_DEFAULT_HOME = Path("~/.cairn/devices/cairn/machines/bus/0")
_LOG = Path("~/.cairn/logs/bus.log")
_NAME_HELD = ("already loaded", "fragment file", "already exists")
# A bounded wait in the launcher for the process it just started — not a poller (decision 5).
_START_WAIT_S = 15.0
# The bound on asking an interpreter to import the bus (measured 0.3 s; ticket 5b93a8460c33).
_IMPORT_WAIT_S = 10.0
# A verb may run a slow device (the librarian answers in seconds, a request can wait on a
# reply); the socket waits as long as the slowest caller already waited in-process.
_TIMEOUT_S = 900.0
# A REQUEST'S SOCKET WAITS THE REQUEST'S OWN BOUND (ticket de8daab5ae1f). Measured 2026-12-09:
# a3ac9282bdfa asked with 3600 s, the socket gave up at the 900 s default with a bare 'timed out'
# and no envelope id, and the green berth that landed meanwhile was never read. The socket now
# waits the request's timeout plus this margin, so the bus's own id-bearing TimeoutError
# (bus.request) always arrives first.
_REPLY_MARGIN_S = 60.0
# host:port — another box's bus. Two characters of host at least, so ``C:7419`` stays a path.
_REMOTE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]+:\d+$")
_PORT_FILE = "bus.port"


class BusStale(RuntimeError):
    """The bus process is running different code than the caller (decision 4)."""


def bus_home(home: str | Path | None = None) -> Path:
    if home is not None:
        return Path(home).expanduser()
    env = os.environ.get("CAIRN_BUS_HOME")
    return Path(env).expanduser() if env else _DEFAULT_HOME.expanduser()


def remote_address(home: str | Path | None = None) -> tuple[str, int] | None:
    """``(host, port)`` when the home names another box's bus, else None."""
    raw = str(home) if home is not None else os.environ.get("CAIRN_BUS_HOME", "")
    if not _REMOTE_RE.match(raw):
        return None
    host, _, port = raw.rpartition(":")
    return host, int(port)


def tls_dir() -> Path:
    """This box's identity and pins: ``CAIRN_BUS_TLS_DIR``, else the live bus home's ``tls``."""
    env = os.environ.get("CAIRN_BUS_TLS_DIR")
    return Path(env).expanduser() if env else _live_home() / "tls"


def live_home() -> Path:
    """The box's own bus home, whatever ``HOME`` or ``CAIRN_BUS_HOME`` say: the public name for
    ``_live_home``'s reading (ticket 483c8f723d8b). A scratch bus that must wake a part through
    the box's own bus (db_domain waking the database proxy) asks here, never at ``bus_home()``,
    which answers the scratch home the caller set."""
    return _live_home()


def _live_home() -> Path:
    """The instance's own bus home, read from the account's home directory in the password
    database — never from ``HOME``, which a proof points at a scratch folder. Windows has no
    password database; there the profile folder is the account's home."""
    try:
        import pwd
    except ImportError:
        return Path(os.path.expanduser("~")) / ".cairn/devices/cairn/machines/bus/0"
    return Path(pwd.getpwuid(os.getuid()).pw_dir) / ".cairn/devices/cairn/machines/bus/0"


def _unit(home: Path) -> str:
    """The systemd unit name for the bus at ``home`` (decision 11): ``CAIRN_BUS_UNIT`` if set,
    ``cairn-bus`` for the live instance's home, else ``cairn-bus-<hash of home>`` — one unit
    per bus home, so a scratch HOME never takes the live unit's name and never waits on it."""
    env = os.environ.get("CAIRN_BUS_UNIT")
    if env:
        return env
    if home == _live_home():
        return "cairn-bus"
    import hashlib
    return "cairn-bus-" + hashlib.sha1(str(home).encode()).hexdigest()[:10]


# Linux's sun_path is 108 bytes with its NUL.
_SUN_PATH_MAX = 107


def socket_path(home: str | Path | None = None) -> Path:
    """Where the bus at ``home`` binds and is dialled — the one spelling of the address, so the
    bind and the dial cannot differ (ticket e44cf1f23c84, RULE 1).

    The live home keeps ``<home>/bus.sock``. Any other home's socket is
    ``$XDG_RUNTIME_DIR/cairn-bus-<hash of home>.sock``, the hash ``_unit`` names an unpinned unit with, so
    its length is fixed whatever TMPDIR or HOME say. Measured 2026-11-19 on akiendelllinux:
    ``<scratch home>/bus.sock`` came to 110 bytes under /var/tmp against the limit of 107, and
    /tmp, where it fit, was too small for the tester's instance snapshots that the same TMPDIR
    places. ``$XDG_RUNTIME_DIR`` is a 0700 directory this user owns, so the file mode stays the
    gate (server.py's THE ADDRESS); an abstract socket has no file mode and was refused for it.
    Without a usable runtime dir, ``<home>/bus.sock`` serves when it fits, and otherwise this
    raises naming the path and its byte count (Law 7): never a truncated or guessed path."""
    home = bus_home(home)
    own = home / "bus.sock"
    if home == _live_home():
        return own
    run = os.environ.get("XDG_RUNTIME_DIR")
    if run and _private_dir(Path(run)):
        # Named by the home alone, never by CAIRN_BUS_UNIT: the unit name is the spawner's,
        # and the bind and the dial run in processes whose env differs (measured 2026-11-20 at
        # 9401ffe5d: a proof's CAIRN_BUS_UNIT sent an empty home's dial to another home's bus,
        # and a unit spawned with its own CAIRN_BUS_UNIT bound where its caller did not dial).
        import hashlib
        return Path(run) / f"cairn-bus-{hashlib.sha1(str(home).encode()).hexdigest()[:10]}.sock"
    n = len(os.fsencode(str(own)))
    if n <= _SUN_PATH_MAX:
        return own
    raise OSError(f"AF_UNIX path too long: {own} is {n} bytes (limit {_SUN_PATH_MAX}) and "
                  f"XDG_RUNTIME_DIR is not usable ({run or 'unset'})")


def _private_dir(path: Path) -> bool:
    """A directory this uid owns that nobody else can enter."""
    import stat
    try:
        st = path.stat()
    except OSError:
        return False
    getuid = getattr(os, "getuid", None)
    return (stat.S_ISDIR(st.st_mode) and getuid is not None and st.st_uid == getuid()
            and not st.st_mode & 0o077)


def _where(home) -> str:
    """The address for a diagnostic: the path, or why there is none."""
    try:
        return str(socket_path(home))
    except OSError as exc:
        return str(exc)


# The bus process registers itself here (``answer_in_process``), so code it hosts — a shim
# whose handler calls ``reach()`` — is answered on its OWN thread, never over the socket.
# Measured 2026-10-03: codemother's commit handler, running inside the bus under the hold
# lock, reached the bus through the socket; a second handler thread then waited on that lock
# for ever. On the same thread the bus's RLocks re-enter, as they did in one process before.
_IN_PROCESS: tuple[Path, object] | None = None


def answer_in_process(home: Path, answer) -> None:
    """Called once by the bus process at ``home``: requests to that home from inside the
    process go to ``answer(req) -> reply`` directly."""
    global _IN_PROCESS
    _IN_PROCESS = (Path(home), answer)


def exchange(request: dict, home: str | Path | None = None, *, timeout: float = _TIMEOUT_S) -> dict:
    """One JSON line out, one back. ``root`` is filled with this class root unless the
    request names one. ConnectionRefusedError / FileNotFoundError propagate: no bus."""
    req = {"root": str(_CLASS_ROOT), **request}
    if _IN_PROCESS is not None and bus_home(home) == _IN_PROCESS[0]:
        # The wire's shape both ways, so a caller cannot tell which path answered it.
        req = json.loads(json.dumps(req, default=str))
        return json.loads(json.dumps(_IN_PROCESS[1](req), default=str))
    line = _wire(req, home, timeout)
    if not line:
        raise ConnectionError("the bus process closed the socket without an answer")
    return json.loads(line)


def _wire(req: dict, home, timeout: float) -> str:
    """Send one line, read one, over the transport the address names."""
    conn, key = _dial(home, timeout)
    if key is not None:
        req = {**req, "key": key}
    with conn:
        conn.sendall((json.dumps(req, default=str) + "\n").encode())
        with conn.makefile("r", encoding="utf-8") as fh:
            return fh.readline()


@contextlib.contextmanager
def held_connection(home: str | Path | None = None, *, timeout: float = _TIMEOUT_S):
    """Hold one connection to the bus at ``home`` open until the with block ends (ticket
    f62f6b50b047). It is dialled where every exchange dials (``socket_path``, the one spelling),
    yielded unread and unwritten, and closed on exit, an exception included. The bus counts a
    connection open from accept, so while this is held a scratch bus cannot idle out.

    A failed dial raises (Law 7) naming the address, and never starts a bus: ``ensure_bus`` is
    the starter."""
    try:
        conn, _key = _dial(home, timeout)
    except OSError as exc:
        raise ConnectionError(f"no bus to hold at {_where(home)}: "
                              f"{type(exc).__name__}: {exc}") from exc
    try:
        yield conn
    finally:
        conn.close()


def _dial(home, timeout: float):
    """One connected socket to the bus the address names, and the loopback key it must carry
    (None but on the Windows loopback)."""
    far = remote_address(home)
    if far is not None:
        from cairn.tools.bus_client import tls
        return tls.dial(tls_dir(), far[0], far[1], timeout=timeout), None
    if hasattr(socket, "AF_UNIX"):
        conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            conn.settimeout(timeout)
            conn.connect(str(socket_path(home)))
        except BaseException:
            conn.close()
            raise
        return conn, None
    # No AF_UNIX (Windows): the bus wrote its loopback port and key beside its lock. No
    # record is no bus — FileNotFoundError, the same signal a missing bus.sock gives.
    # (Ticket 266986fcda94: this block once sat under the AF_UNIX branch, dead after its return.)
    rec = json.loads((bus_home(home) / _PORT_FILE).read_text())
    if not rec.get("port"):
        raise FileNotFoundError(f"{bus_home(home) / _PORT_FILE} names no loopback port")
    return socket.create_connection(("127.0.0.1", int(rec["port"])), timeout=timeout), rec["key"]


def _answers(home) -> dict | None:
    try:
        return exchange({"op": "stats"}, home, timeout=5)
    except (OSError, ValueError):
        return None


def _last_answer(home) -> str:
    try:
        return repr(exchange({"op": "stats"}, home, timeout=5))[:300]
    except Exception as exc:  # noqa: BLE001 — this IS the report of what went wrong
        return f"{type(exc).__name__}: {exc}"


def _note(text: str) -> None:
    log = _LOG.expanduser()
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} client: {text}\n")
    except OSError:
        pass


def _beside_the_manager() -> bool:
    """Whether this process sees the filesystem the systemd user manager sees. A unit runs in
    the MANAGER's mount namespace: a caller inside a sandbox that swapped ``~/.cairn`` (the
    tester's instance seal) would start a bus serving the real home, never the one it can see
    — measured 2026-10-03, every proof that reached the bus under that seal read "spawned:
    none" against the live unit's name. The manager reports its namespace through a transient
    unit (measured 23ms); no systemd at all reads as beside it, and the setsid path runs."""
    try:
        r = subprocess.run(["systemd-run", "--user", "--wait", "--pipe", "--quiet", "--",
                            "readlink", "/proc/self/ns/mnt"],
                           capture_output=True, text=True, timeout=30)
        mine = os.readlink("/proc/self/ns/mnt")
    except (OSError, subprocess.SubprocessError):
        return True
    return r.returncode != 0 or r.stdout.strip() == mine


def _spawn(home: Path, scratch: bool, *, via_unit: bool = True, env: dict | None = None) -> str:
    """Start the bus process — ``ensure_ground_loop``'s systemd-run block, spelled again for
    the bus (unit, append log, reset-failed retry, setsid fall-through; no SuccessExitStatus, since a second bus exits 0 quietly, ticket 6ba3a921dd8d).
    ``via_unit=False`` goes straight to setsid: the caller's filesystem is not the manager's.

    ``env`` is the LAUNCH ENVIRONMENT (ticket 0c2c3f53c2be): the whole environment the bus
    process gets, for a caller that launches a scratch world (a scratch HOME, a device's roots).
    A Popen gets it as its environment; a systemd unit starts from the MANAGER's environment, not
    this process's, so every key of ``env`` rides a ``--setenv``. None is the caller's own
    environment, as before (HOME, PATH and CAIRN_TESTER_TEST_ID carried to a unit)."""
    log = _LOG.expanduser()
    log.parent.mkdir(parents=True, exist_ok=True)
    if not via_unit:
        return _setsid(home, scratch, log, "this process's mount namespace is not the user "
                                           "manager's — bus spawned with setsid beside it", env)
    if os.name == "nt":
        return _detached(home, scratch, log, env)
    # Bound at call time (ticket 0156856b1fae). The caller's own interpreter, never a bare
    # "python3" that PATH may resolve to a python without psycopg2 (ticket 5370ad4f474d).
    from cairn.tools.windowless_spawn.windowless_spawn import background_pythonw
    unit = _unit(home)
    cmd = [background_pythonw(), "-m", _BUS_MODULE, "serve", "--home", str(home)]
    if scratch:
        cmd.append("--scratch")
    if not hasattr(socket, "AF_UNIX"):
        cmd.append("--tcp")
    launch = os.environ if env is None else env
    env_home = launch.get("HOME", str(Path.home()))
    argv = ["systemd-run", "--user", "--quiet", "--unit", unit,
            "--working-directory", str(_CLASS_ROOT),
            f"--setenv=HOME={env_home}", f"--setenv=PATH={launch.get('PATH', '')}",
            "-p", f"StandardOutput=append:{log}", "-p", f"StandardError=append:{log}"]
    # inside a test run the bus is the run's (the twin of 2120e74dcf44's mark on the loop):
    # systemd-run hands a unit the MANAGER's environment, so the run's id is carried by hand where
    # the tester's stop reads it (the manager's record), and a failed bus of a run collects itself
    test_id = launch.get("CAIRN_TESTER_TEST_ID")
    if test_id:
        argv += [f"--setenv=CAIRN_TESTER_TEST_ID={test_id}", "-p", "CollectMode=inactive-or-failed"]
    argv += _launch_setenv(env)
    argv += ["--", *cmd]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        r = None
    if r is not None and r.returncode == 0:
        _note(f"bus spawn attempted as {unit}.service (the flock decides; a second bus exits 0 quietly)")
        return "unit"
    if r is not None:
        err = (r.stderr or "") + (r.stdout or "")
        _note(err.strip())
        if any(k in err for k in _NAME_HELD) or ("Unit " in err and "already" in err):
            subprocess.run(["systemctl", "--user", "reset-failed", f"{unit}.service"],
                           capture_output=True, text=True, timeout=30)
            r2 = subprocess.run(argv, capture_output=True, text=True, timeout=30)
            if r2.returncode == 0:
                _note(f"bus spawn attempted as {unit}.service after reset-failed")
                return "unit"
            _note(f"{unit}.service refused the start — the name is held, so a bus already "
                  f"holds it: {((r2.stderr or '') + (r2.stdout or '')).strip()[:200]}")
            return "none"
    return _setsid(home, scratch, log,
                   "systemd-run unavailable — bus spawned with setsid (dies with this session)", env)


def _launch_setenv(env: dict | None) -> list[str]:
    """One ``--setenv`` per key of a launch environment, HOME, PATH and CAIRN_TESTER_TEST_ID
    excepted (``_spawn`` sets those already). Every key, not only the ones this process lacks:
    the unit starts from the manager's environment, which is not this process's."""
    if env is None:
        return []
    done = {"HOME", "PATH", "CAIRN_TESTER_TEST_ID"}
    return [f"--setenv={k}={v}" for k, v in sorted(env.items()) if k not in done]


def _detached(home: Path, scratch: bool, log: Path, env: dict | None = None) -> str:
    """The Windows spawn (the shape of superclaude's _sc_spawn_detached): this venv's python,
    TCP loopback, no console, its own process group."""
    # Bound at call time (ticket 0156856b1fae): remote.py's top level stays stdlib plus
    # diagnostic, which test_every_bus_client_class_reaches_the_diagnostic_mixin holds.
    from cairn.tools.windowless_spawn.windowless_spawn import background_pythonw, detached_kwargs
    cmd = [background_pythonw(), "-m", _BUS_MODULE, "serve", "--home", str(home), "--tcp"]
    if scratch:
        cmd.append("--scratch")
    with open(log, "a", encoding="utf-8") as fh:
        subprocess.Popen(cmd, cwd=str(_CLASS_ROOT), stdin=subprocess.DEVNULL, stdout=fh,
                         stderr=fh, env=env, **detached_kwargs("nt"))
    _note("bus spawned detached (Windows: no systemd, no AF_UNIX — loopback TCP)")
    return "detached"


def _setsid(home: Path, scratch: bool, log: Path, why: str, env: dict | None = None) -> str:
    # Bound at call time (ticket 0156856b1fae): remote.py's top level stays stdlib plus
    # diagnostic, which test_every_bus_client_class_reaches_the_diagnostic_mixin holds.
    from cairn.tools.windowless_spawn.windowless_spawn import background_pythonw, detached_kwargs
    cmd = [background_pythonw(), "-m", _BUS_MODULE, "serve",
           "--home", str(home)]
    if scratch:
        cmd.append("--scratch")
    if not hasattr(socket, "AF_UNIX"):
        cmd.append("--tcp")
    with open(log, "a", encoding="utf-8") as fh:
        subprocess.Popen(cmd, cwd=str(_CLASS_ROOT), **detached_kwargs(),
                         stdin=subprocess.DEVNULL, stdout=fh, stderr=fh, env=env)
    _note(why)
    return "setsid"


def _unit_active(home: Path) -> bool:
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", f"{_unit(home)}.service"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.stdout.strip() in ("active", "activating", "deactivating", "reloading")


def ensure_bus(home: str | Path | None = None, *, scratch: bool = False,
               env: dict | None = None) -> dict:
    """The instance's bus process is answering when this returns, or it raises.

    Answering already = one stats exchange and nothing else. At a scratch home a bus answering
    ``stale`` is shut down and replaced by one from this class root; at the live home the call
    raises BusStale (``_refuse_a_live_replace``, ticket e9585e66f1b1). Returns the stats it ended with.
    ``env``, when given, is the launch environment of a bus this call starts (``_spawn``)."""
    far = remote_address(home)
    if far is not None:
        # Another box's bus is that box's to start (Law 6): answer, or say who did not.
        found = _answers(home)
        if found is not None and found.get("ok"):
            return found["json"]
        raise ConnectionError(f"the bus at {far[0]}:{far[1]} did not answer "
                              f"(last answer: {_last_answer(home)}) — it is started on its box")
    home = bus_home(home)
    found = _answers(home)
    if found is not None and found.get("stale"):
        reply = _replace(home, found.get("root"))
        found = None
        if reply and reply.get("draining"):
            # The stale bus is draining and serves on: use it. A spawn now would lose
            # bus.lock to it and raise (ticket 99258e9bbdb1).
            again = _answers(home)
            if again is not None and again.get("ok"):
                _note(f"stale bus at {home} draining {reply['draining']} request(s); "
                      "served by it until it exits")
                return again["json"]
    if found is not None and found.get("ok"):
        return found["json"]
    # A bus at any home but the live instance's rides a throwaway table (decision 11): a
    # proof's scratch HOME holds every shim it asks for, and holding drains mail — live mail
    # drained into a throwaway instance would be receipted and lost.
    beside = _beside_the_manager()
    # Beside a different filesystem the bus rides a throwaway table too: the home it serves
    # is a sandbox's copy, and mail drained into it would be receipted and lost.
    scratch = scratch or home != _live_home() or not beside
    if not scratch:
        # A mail-bearing bus at the live home starts only from the declared house (ticket 08597a245068).
        _refuse_a_foreign_spawn(home)
    _refuse_an_interpreter_without_the_bus(home, env)
    spawned = _spawn(home, scratch, via_unit=beside, env=env)
    deadline = time.monotonic() + _START_WAIT_S
    while time.monotonic() < deadline:
        found = _answers(home)
        if found is not None and found.get("ok"):
            return found["json"]
        if spawned == "none" and not _unit_active(home):
            # The name was held by a bus on its way out (a stale one just shut down); once
            # the unit is gone the name is free, so start ours.
            spawned = _spawn(home, scratch, via_unit=beside, env=env)
        time.sleep(0.05)
    # What the socket last said is the diagnosis (Law 7): silence, a refusal, or stale.
    raise ConnectionError(f"no bus process answered at {_where(home)} within "
                          f"{_START_WAIT_S:.0f}s (spawned: {spawned}; last answer: "
                          f"{_last_answer(home)}; log {_LOG})")


def _cairn_home() -> Path:
    """The account's own ``~/.cairn``, read off the live home (ticket 08597a245068)."""
    return _live_home().parents[4]


def _house_file() -> Path:
    """Where recovery's house declaration stands, as its published reader names it (RULE 1)."""
    return house_root.house_file(_cairn_home())


def _same(a, b) -> bool:
    """One checkout, however it is spelled: both sides resolved (ticket 08597a245068). Measured
    2026-12-07: akienasus reaches its one clone as ~/dev/src/cairn (a symlink) and as
    /home/akien/cairn."""
    return Path(a).expanduser().resolve() == Path(b).expanduser().resolve()


def _file_url_path(url: str) -> Path:
    """A ``file://`` URL as this host's path (ticket 08597a245068): ``url2pathname`` over the URL's
    path, so ``file:///C:/automation/local/cairn`` is ``C:\\automation\\local\\cairn`` on Windows, where
    ``removeprefix("file://")`` gave ``/C:/automation/local/cairn``, and ``%20`` decodes."""
    return Path(url2pathname(urlparse(url).path))


def _declared_house() -> tuple[Path | None, str | None]:
    """``(root, None)`` when a declaration stands, ``(None, why)`` when one stands unreadable,
    ``(None, None)`` when none does (ticket 08597a245068)."""
    try:
        d = house_root.read(_cairn_home())   # recovery's reader: None, or a ValueError naming the file
    except ValueError as e:
        return None, str(e)
    if d is None:
        return None, None
    return Path(d["root"]).expanduser().resolve(), None


def _house_root() -> Path | None:
    """The checkout this box's live bus belongs to (ticket 3deafc9e36de).

    DECLARATION FIRST, AND CLOSED (ticket 08597a245068): where a declaration stands, its root is
    the house and nothing falls through, so an unreadable one is None, never the env or the
    install. With none: env ``CAIRN_BUS_CLIENT_HOUSE_ROOT``, else the editable install's
    ``direct_url.json``. None when nothing resolves; the replace guard then fails closed
    (ticket df67dc4d0e0b)."""
    declared, bad = _declared_house()
    if declared is not None or bad is not None:
        return declared
    env = os.environ.get("CAIRN_BUS_CLIENT_HOUSE_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    try:
        raw = importlib.metadata.distribution("cairn").read_text("direct_url.json")
        doc = json.loads(raw or "{}")
    except (importlib.metadata.PackageNotFoundError, OSError, ValueError):
        return None
    url = str(doc.get("url") or "")
    if not (doc.get("dir_info") or {}).get("editable") or not url.startswith("file://"):
        return None
    return _file_url_path(url).resolve()


def _trouble(identity: str, why: str, detail: dict) -> None:
    """Raise a trouble into this tool's own trail (DiagnosticBase: sending is a tool)."""
    RemoteBus(_live_home()).raise_trouble(identity, why=why, detail=detail)


def _refuse_a_foreign_spawn(home: Path) -> None:
    """Only the declared house starts the live home's mail-bearing bus (ticket 08597a245068).

    Measured 2026-12-06: a client from a worktree started the live bus from its own root, and
    every client on the box was then served by a throwaway checkout's code. A declaration that
    names another checkout, or stands unreadable, refuses loudly (Law 7): BusStale, and the
    ``bus-client-foreign-spawn-refused`` trouble. With no declaration the spawn proceeds and
    raises ``bus-client-no-house-root-declared`` (the orchestrator's call, 2026-12-07)."""
    house, bad = _declared_house()
    mine = Path(_CLASS_ROOT)
    detail = {"home": str(home), "client_root": str(mine), "declaration": str(_house_file())}
    if house is None and bad is None:
        _trouble("bus-client-no-house-root-declared",
                 f"no house root is declared at {_house_file()}, so a client from any checkout "
                 f"starts the live bus; this one runs from {mine}. Declare it: python "
                 "<house>/cairn/devices/recovery/floor.py declare", detail)
        return
    if house is not None and _same(mine, house):
        return
    why = bad or (f"the live bus at {home} belongs to the house checkout {house}; this client runs "
                  f"from {mine}, a different checkout, so it starts no bus there")
    _trouble("bus-client-foreign-spawn-refused", why, {**detail, "house": str(house)})
    raise BusStale(f"{why}. Run it against its own bus: CAIRN_BUS_HOME=<scratch home>")


def _refuse_an_interpreter_without_the_bus(home: Path, env: dict | None = None) -> None:
    """No spawn on an interpreter that cannot import the bus server (ticket 5b93a8460c33).

    The interpreter is asked before anything starts, once per ``ensure_bus`` and not in ``_spawn``,
    which that loop may call again every 50 ms. It is asked for ``.server``: the package and its
    ``__main__`` import without psycopg2 (measured 2026-12-28). ``background_python()`` and not
    pythonw, which has no stderr to name the error from. A refusal is loud (Law 7): BusStale and
    the ``bus-client-interpreter-cannot-run-the-bus`` trouble. An asking that times out says
    nothing about imports, so it is noted and the spawn goes on."""
    from cairn.tools.windowless_spawn.windowless_spawn import background_python, windowless_kwargs
    python = background_python()
    try:
        r = subprocess.run([python, "-c", f"import {_BUS_MODULE}.server"], cwd=str(_CLASS_ROOT), env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
                           timeout=_IMPORT_WAIT_S, **windowless_kwargs())
    except subprocess.TimeoutExpired:
        _note(f"{python} gave no answer about imports within {_IMPORT_WAIT_S:.0f}s; spawning anyway")
        return
    if r.returncode == 0:
        return
    error = ((r.stderr or "").strip().splitlines() or [f"exit {r.returncode}, nothing on stderr"])[-1]
    why = f"{python} cannot run the bus, so none was started at {home}: {error}"
    _trouble("bus-client-interpreter-cannot-run-the-bus", why,
             {"home": str(home), "python": python, "error": error, "client_root": str(_CLASS_ROOT)})
    raise BusStale(f"{why}. Run the client on Cairn's venv")


def _refuse_a_live_replace(home: Path, live_root: str | None) -> None:
    """No client shuts the live home's bus down (ticket e9585e66f1b1): at the live home a stale
    answer raises BusStale, loudly (Law 7), and nothing is sent. Measured 2026-12-07: a client that
    found the live bus stale sent it shutdown and cut 0131bceeb193's crossing mid-request; a client
    cannot see what the bus holds. Since ticket 503a3f419f29 the live bus, stale by its code, serves
    on and ends itself once drained, and the next client's ensure_bus starts the new code; a stale
    answer there now means it serves another checkout. This replaces the house-root guard of
    tickets 3deafc9e36de and df67dc4d0e0b, which still let the house's own root send shutdown."""
    if Path(home).expanduser().resolve() != _live_home().resolve():
        return
    mine = Path(_CLASS_ROOT).resolve()
    house = _house_root() or "unresolved: no CAIRN_BUS_CLIENT_HOUSE_ROOT and no editable install"
    raise BusStale(f"the live bus at {home} answered stale: it serves {live_root or 'a root it did not name'} "
                   f"(house root {house}); this client runs from {mine}. No client shuts the live bus "
                   "down: stale by its code it serves on and ends itself once drained, and the next "
                   "client starts the new code. Run against your own bus: CAIRN_BUS_HOME=<scratch home>")



def _replace(home: Path, live_root: str | None = None) -> dict | None:
    """Shut a stale bus down and wait (bounded) for its socket to stop answering. Returns the
    shutdown's reply (None when the exchange raised). A bus holding requests answers
    ``draining`` and serves on until they are answered (ticket 1029d5146152): that reply
    returns at once, since waiting for it to stop answering would outlast the wait. At the live
    home no client replaces: it raises BusStale and sends nothing (``_refuse_a_live_replace``)."""
    _refuse_a_live_replace(home, live_root)
    try:
        reply = exchange({"op": "shutdown"}, home, timeout=30)
    except (OSError, ValueError):
        reply = None
    if reply and reply.get("draining"):
        return reply
    deadline = time.monotonic() + _START_WAIT_S
    while time.monotonic() < deadline and _answers(home) is not None:
        time.sleep(0.05)
    unit = _unit(home)
    try:
        subprocess.run(["systemctl", "--user", "reset-failed", f"{unit}.service"],
                       capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pass   # no systemd (Windows): nothing holds a unit name
    return reply


def _socket_wait(request: dict) -> float:
    """The socket bound for one request (ticket de8daab5ae1f): a call whose kwargs carry a
    ``timeout`` waits that timeout plus _REPLY_MARGIN_S, never less than the default; any other
    request waits the default."""
    t = (request.get("kwargs") or {}).get("timeout") if request.get("op") == "call" else None
    try:
        return max(_TIMEOUT_S, float(t) + _REPLY_MARGIN_S) if t is not None else _TIMEOUT_S
    except (TypeError, ValueError):
        return _TIMEOUT_S


class RemoteBus(DiagnosticBase):
    """A bus handle that is a socket to the instance's one bus process."""

    def __init__(self, home: str | Path | None = None, *, scratch: bool = False,
                 env: dict | None = None) -> None:
        self._far = remote_address(home)
        self._home = str(home if home is not None else os.environ["CAIRN_BUS_HOME"]) \
            if self._far else bus_home(home)
        self._scratch = scratch
        self._env = env   # the launch environment of a bus this handle starts (ticket 0c2c3f53c2be)

    def _call(self, request: dict) -> dict:
        wait = _socket_wait(request)
        try:
            reply = exchange(request, self._home, timeout=wait)
        except (FileNotFoundError, ConnectionRefusedError):
            if self._far is not None:
                raise
            # No bus answers at this box's home: the command lazy-inits the system.
            ensure_bus(self._home, scratch=self._scratch, env=self._env)
            reply = exchange(request, self._home, timeout=wait)
        if reply.get("stale") and self._far is not None:
            raise BusStale(f"the bus at {self._home} answered stale ({reply.get('root')}) — "
                           "a bus on another box is never replaced from here")
        if reply.get("stale"):
            _replace(self._home, reply.get("root"))
            ensure_bus(self._home, scratch=self._scratch, env=self._env)
            reply = exchange(request, self._home, timeout=wait)
            if reply.get("stale"):
                raise BusStale(f"the bus process still runs other code ({reply.get('root')})")
        if not reply.get("ok"):
            error = reply.get("error", "the bus process refused without a reason")
            if error.startswith("LookupError: ") or error.startswith("no shim answers to"):
                raise LookupError(error.removeprefix("LookupError: "))
            if error.startswith("TimeoutError: "):
                # The asker's own wait ran out inside the bus process (bus.request). It stays a
                # TimeoutError here, so a caller that waits on its record past the reply timeout
                # (Ticket.queueme, ticket 0bcb816d6e9c) sees it (ticket 11d79defab3b).
                # The envelope id the bus names in its words rides back as envelope_id, so a
                # remote asker can name its own request as an in-process one does (ticket
                # 8e3f61a0d25b); words naming no full id carry None.
                words = error.removeprefix("TimeoutError: ")
                exc = TimeoutError(words)
                m = re.search(r"no reply to envelope ([0-9a-f]{32})\b", words)
                exc.envelope_id = m.group(1) if m else None
                raise exc
            raise RuntimeError(f"bus process: {error}")
        return reply

    def _method(self, method: str, **kwargs):
        return self._call({"op": "call", "method": method, "kwargs": kwargs}).get("json")

    # --- the BusDevice face -----------------------------------------------------------

    def post(self, **kwargs):
        return self._method("post", **kwargs)

    def read(self, **kwargs):
        return self._method("read", **kwargs)

    def count(self, **kwargs):
        return self._method("count", **kwargs)

    def request(self, *, envelope_id: str | None = None, **kwargs):
        """bus.request through the wire, under an envelope id minted HERE (ticket 9c466bb5816c).

        The id is a fresh uuid4 hex unless the caller gave one, and it rides to bus.request, which
        takes a caller-minted id since 05c2040ca4fe. So a wire that fails mid-wait (the socket's
        timeout, a reset, a closed socket) still knows the request it posted: the exception carries
        the sent id as ``envelope_id``, and a timeout stays a TimeoutError (ticket 11d79defab3b).
        A refused connection or a missing socket never reached a bus, so nothing was posted under
        the id and none is carried."""
        eid = uuid.uuid4().hex if envelope_id is None else envelope_id
        try:
            return self._method("request", envelope_id=eid, **kwargs)
        except (FileNotFoundError, ConnectionRefusedError):
            raise
        except OSError as exc:   # TimeoutError and every ConnectionError are OSErrors
            if getattr(exc, "envelope_id", None) is None:
                exc.envelope_id = eid
            raise

    def undelivered(self, **kwargs):
        return self._method("undelivered", **kwargs)

    def record_delivery(self, *args, **kwargs):
        if args:
            kwargs = {"envelope_id": args[0], **kwargs}
        return self._method("record_delivery", **kwargs)

    def digest(self, **kwargs):
        return self._method("digest", **kwargs)

    def list(self, **kwargs):
        return self._method("list", **kwargs)

    def toggle(self, device_id: str, channel: str, enabled: bool) -> dict:
        return self._method("toggle", device_id=device_id, channel=channel, enabled=enabled)

    def flush(self) -> dict:
        # A FAR HANDLE HAS NOTHING TO FLUSH (ticket 3195b3b834bc). Flush exists so a ring held
        # in a process about to die becomes a store; a far handle posted into the ring of the
        # far box's bus process, which outlives this one, and the LAN door refuses flush because
        # that ring is its own box's to flush (LAN_OPS, Law 6). Sending it anyway raised after
        # the post had landed and been handled, and the tester then reported, falsely, that the
        # crossings its seals fire did not (measured 2026-11-12: 12 of 12 sealed posts accepted).
        if self._far is not None:
            host, port = self._far
            return {"flushed": 0, "receipts": 0, "far": f"{host}:{port}",
                    "why": f"the ring lives in the bus process on {host}, which outlives this "
                           "client and flushes it itself; flush is not open across the LAN"}
        return self._call({"op": "flush"}).get("json")

    def stats(self) -> dict:
        return self._call({"op": "stats"}).get("json")

    @property
    def ring_depth(self) -> int:
        return int(self.stats()["ring_depth"])

    def shutdown(self) -> dict:
        return exchange({"op": "shutdown"}, self._home, timeout=60)

    # --- the shims the process holds --------------------------------------------------

    def hold(self, *devices: str) -> dict:
        return self._call({"op": "hold", "devices": list(devices)})

    def hold_shim(self, spec: str) -> dict:
        return self._call({"op": "hold", "shim": spec})

    def verbs(self, device_or_shim: str, argv: list[str]) -> dict:
        key = "shim" if ":" in device_or_shim else "device"
        return self._call({"op": "verbs", key: device_or_shim, "verbs": list(argv)})

    def wire_delivery(self, device_id: str, _deliver=None) -> None:
        """Delivery happens in the bus process: holding the device there IS the wiring."""
        self.hold(device_id)

    def unwire_delivery(self, device_id: str) -> None:
        return None
