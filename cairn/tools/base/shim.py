"""BaseShim — a device's front, and a part of the bus.

THE INTENTION lives in the bus charter (``cairn/devices/cairn/machines/bus/intention+why.json``,
Akien 2026-09-30): *"the shims are part of the bus (same process). a device is a shim + it's
component(s)."* A device is its shim plus the component(s) or external thing it talks to —
the librarian is a separate process its shim wakes and hands the message to; Calibre is all
shim, talking to the Calibre db itself.

The shim's jobs:
  1. **Receive** messages addressed to its device (delivery is an event, never a clock tick).
  2. **Wake the component** when it is not running, then hand it the message
     (``_start_device``).
  3. **Route** everything else for its device — views, verbs, panes (ruled 2026-08-04,
     ``CairnCommons/decisions/2026-08-04-the-shim-routes-everything-rescoped.json``: *"since the
     shim knows about the device, it should know exactly how everything should be routed."*).

A shim fires NO probes on the heartbeat (Akien 2026-09-30: *"all probes respond to
events"*). Where the code below still does, it is the gap the bus charter's filed edges name,
not the design. The one thing the heartbeat is FOR here is the device's own schedule (outline
5.9, 5.6.4.6, ticket 185cee7cce24): on each pulse the shim pokes its device's declared verb
for every entry of schedule.json whose slot has come due (``_serve_schedule``).

Composes ``CoreValuesMixin`` (Law 2, proofs/test_composition.py). The bus is INJECTED, not
imported, so this module pulls in no DB and no threads.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path

from cairn.tools.base.script_argv import runs_as_verb
from cairn.tools.base.probe import Probe, _pulse
from cairn.tools.base.core_values import CoreValuesMixin
from cairn.tools.base.diagnostic import DiagnosticBase
from cairn.tools.system_word import canon
from cairn.tools.base.address import instance_path
from cairn.tools.base import testing_mark
from cairn.tools.base.device import view_args_refusal


NEVER_BOOTED = "NEVER_BOOTED"
OFFLINE = "OFFLINE"
ONLINE = "ONLINE"

# THE ROOT VERBS, ruled 2026-09-06 (ticket 15d6a0ef9c11), resolved once in BaseShim.resolve
# (ticket b41b0c0fff0e). `hot` is a modifier, never a verb; status and settings are the two
# views every device has without declaring them.
#
# THE VOCABULARY IS DATA, NOT PROSE (15d6a0ef9c11, WRONG INTENT clause): verb -> what it
# means, one table, and ROOT_VERBS is DERIVED from it so the two cannot drift. `list`
# carries the table so a caller reads the meaning from the device itself, never from a doc.
ROOT_VERB_SEMANTICS = {
    "list": "enumerates the verbs, views and panes — cold from the declared contract, hot from the device",
    "show": "renders one view for a human — cold from last_known, hot from the device",
    "get": "returns one view as one line of JSON: device, view, cached, timestamp, data",
    "stop": "puts the device instance's process down; presence reads OFFLINE",
    "start": "wakes the device instance's process; presence reads ONLINE",
    "settings": "renders the settings view; 'No settings' when the device declares none",
    # Akien 2026-11-05 (ticket 2d6c1c36f3bd): "help can just call list. help is specifically an
    # anticipation of the behavior of the other monkeys in my species." Asked from anywhere, so
    # defined once here; _resolve answers it as list, word for word.
    "help": "the word people type for list — answers exactly as list does",
}
ROOT_VERBS = tuple(ROOT_VERB_SEMANTICS)
ROOT_VIEWS = ("status", "settings")
HOT = "hot"
SCHEDULER = "scheduler"  # the machine word, routed before the root verbs (ticket 185cee7cce24)
SCHEDULER_VERBS = ("list", "show", "get", "set")
# The Chat pane carries at most this many turns, the newest (a43109013780): the whole channel
# made GET /device/cairn 1.45 GB on 2026-10-10.
FEED_PANE_LIMIT = 200
# ...and each turn's body at most this many serialized bytes (a43109013780 D5): after the slice
# the page was still 131.9 MB, 199 of 200 turns being ~355 KB trouble snapshots.
FEED_PANE_BODY_BYTES = 8192


def _bounded_body(body):
    """The body as the pane shows it: whole, or — past FEED_PANE_BODY_BYTES — a stub naming
    its size and its top-level keys (the type name when it has none)."""
    size = len(json.dumps(body, default=str))
    if size <= FEED_PANE_BODY_BYTES:
        return body
    keys = sorted(map(str, body)) if isinstance(body, dict) else type(body).__name__
    return {"too_large": size, "keys": keys}


class RootVerbCollision(ValueError):
    """A device registered a view or a bus verb that steps on the ruled root vocabulary
    (15d6a0ef9c11: "a verb that collides with a standard one is refused at registration
    time"). Raised by ``BaseShim._register`` the moment the device wakes — before any
    query resolves through it — so a colliding device never answers a root word with its
    own meaning. ``resolve`` reads it as exit 2, the refusal shape of every other bad line."""

# --- the first shim starts the ground loop (ticket d6eb399ab6ad) -----------------------

# THE REFUSAL VOCABULARY systemd-run speaks when the unit NAME is already held — copied from the
# shell superclaude's case arms (retired by e179281f6eff; superclaude.py asks the launch tool, whose
# _HELD_WORDS carries the same words), so the two callers of the same runner cannot read the same
# refusal two ways.
_LOOP_NAME_HELD = ("already loaded", "fragment file", "already exists")
_LOOP_MODULE = "cairn.devices.cairn.machines.ground_loop"
_LOOP_LOG = Path("~/.cairn/logs/ground_loop_nohup.log")


def loop_lock_path(home: Path | None = None) -> Path:
    """The ground loop's lock file for this instance. Its name is the loop's ``guard.LOCK_NAME``,
    spelled here so a shim asks without importing the device (RULE 1); the loop's own proof
    holds the two spellings equal (ticket 6208d0a27d6e)."""
    from cairn.tools.base.address import instance_path

    home = Path(home) if home is not None else instance_path("cairn", 0) / "machines" / "ground_loop"
    return home / "run.lock"


def _is_scratch_home(env_home: str) -> bool:
    """True when HOME is not the account's own (a proof's scratch HOME). No pwd (Windows): False."""
    try:
        import pwd
        return os.path.realpath(env_home) != os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)
    except (ImportError, KeyError, OSError):
        return False


def _scratch_env_flags(subprocess) -> list[str]:
    """systemd-run flags that make a scratch-HOME unit carry the caller's CAIRN_* and none of the
    user manager's (ticket 34da9a98a484). Measured 2026-11-12 on akienasus: the manager holds
    CAIRN_BUS_HOME=akiendelllinux.local:7419, and a unit inherits it, so a proof's scratch loop
    dialled the Dell's live bus whatever scratch.home_env stripped from the caller."""
    flags = [f"--setenv={k}={v}" for k, v in sorted(os.environ.items())
             if k.startswith("CAIRN_") and k != "CAIRN_TESTER_TEST_ID"]
    try:
        r = subprocess.run(["systemctl", "--user", "show-environment"],
                           capture_output=True, text=True, timeout=10)
        lines = r.stdout.splitlines() if r.returncode == 0 else []
    except Exception:                       # noqa: BLE001 — no manager to read: nothing to unset
        lines = []
    for line in lines:
        key = line.partition("=")[0]
        if key.startswith("CAIRN_") and key not in os.environ:
            flags += ["-p", f"UnsetEnvironment={key}"]
    return flags


def ensure_ground_loop(*, home: Path | None = None, log: Path | None = None) -> dict:
    """Every shim, on start, checks the instance's ground loop and launches it if it is not
    running (Akien, 2026-09-06, verbatim in I-the-command-lazy-inits-the-system.md: "shims, on
    start, check to see if the ground loop is running. if it' not, the shim launches the ground
    loop"). The heartbeat is lazy-inited by the first thing that needs a pulse and by nothing
    else — no service unit, no boot script.

    THE CHECK IS THE LOOP'S HELD LOCK and nothing else (ticket 6208d0a27d6e, Q#53: "Is it up?"
    is the lock, never a record's age): ``singleton.held`` on ``loop_lock_path`` — never the
    process table, never a unit query. A slow loop still holds its lock, so it is never
    mistaken for a dead one. THE SPAWN IS THE RUNNER MODULE, spawned, never imported:
    the runner's own flock is the only-once guarantee (ground_loop charter: "a CALL, not a
    policy"), so a race between two shims costs the loser an exit 3 and nothing else. The
    argv is the shell superclaude's systemd-run block (retired by e179281f6eff), spelled once here for python; the three
    outcomes (started | refused | fall-through) are that launcher's three, decided before
    anything is logged, and every one is a dated line in the same log a human already reads.

    Returns ``{up, spawned, note}``: up as probed (True|False), spawned one of
    'unit' | 'setsid' | 'none'. NOTHING ESCAPES: a shim always constructs (Law 7 — loud in the
    log, never a silent pass and never a crashed shim), and it owns nothing about the loop
    beyond what its one attempt did. When up this is one lock probe and no spawn."""
    import subprocess
    from cairn.tools.base import singleton

    log = (log or _LOOP_LOG).expanduser()

    def note(text: str) -> None:
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')} shim: ground_loop: {text}\n")
        except OSError:
            pass

    if singleton.held(loop_lock_path(home)):
        return {"up": True, "spawned": "none", "note": "loop up (its lock is held)"}

    # systemd's append: opens the log itself and creates no directory — under a fresh HOME
    # the unit dies at 209/STDOUT before python runs (measured 2026-09-16, first proof run).
    try:
        log.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        note(f"log directory unwritable ({exc}) — nothing spawned")
        return {"up": False, "spawned": "none", "note": f"log directory unwritable: {exc}"}
    unit = os.environ.get("CAIRN_GROUND_LOOP_UNIT", "cairn-ground-loop")
    repo_root = Path(__file__).resolve().parents[3]
    env_home = os.environ.get("HOME", str(Path.home()))
    argv = ["systemd-run", "--user", "--quiet", "--unit", unit,
            "--working-directory", str(repo_root),
            f"--setenv=HOME={env_home}", f"--setenv=PATH={os.environ.get('PATH', '')}",
            "-p", "SuccessExitStatus=3",
            "-p", f"StandardOutput=append:{log}", "-p", f"StandardError=append:{log}"]
    # inside a test run the loop is the run's (ticket 2120e74dcf44, the launcher's twin f04d5ef26a48):
    # systemd-run hands a unit the MANAGER's environment, so the run's id is carried by hand where
    # the tester's stop reads it (the manager's record), and a failed loop of a run collects itself
    test_id = os.environ.get("CAIRN_TESTER_TEST_ID")
    if test_id:
        argv += [f"--setenv=CAIRN_TESTER_TEST_ID={test_id}", "-p", "CollectMode=inactive-or-failed"]
    if _is_scratch_home(env_home):
        argv += _scratch_env_flags(subprocess)
    argv += ["--", "python3", "-m", _LOOP_MODULE]

    def run_unit():
        return subprocess.run(argv, capture_output=True, text=True, timeout=30)

    # A LOOP A SEALED RUN STARTS STAYS IN THE SEAL (ticket dda0e72b9c67, D6). A unit runs in the
    # user MANAGER's mount namespace: inside the tester's seal, where ~/.cairn is a swap, the unit
    # would beat on the live tree (measured 2026-11-18 on akiendelllinux: a unit stat'd live dev
    # 66306 against the swap's 50). The bus spawn already asks first (remote._beside_the_manager,
    # remote.py:354); the loop asks the same, and away from the manager it takes setsid below,
    # which inherits this process's environment and so the run's CAIRN_TESTER_TEST_ID — the id the
    # tester's stop collects by pid (runs.kill_what_it_started).
    # ASKED ONLY UNDER THE SEAL'S MARKER. The question costs a transient unit (~23 ms), and only
    # the tester's instance seal swaps ~/.cairn; it marks its runs CAIRN_TESTER_INSTANCE_SEALED=1
    # (read by name, RULE 1). Unmarked, the loop takes the unit as before, unasked. Measured
    # 2026-11-18: asking unconditionally reds test_a_scratch_loop_carries_no_manager_bus, whose
    # faked subprocess.run answers the probe's systemd-run with an empty namespace. A sealed
    # process that strips the marker escapes the question, the sibling of the id-stripped child
    # (CairnCommons/ideas/2026-11-18-a-process-that-strips-cairn-tester-test.json).
    try:
        from cairn.tools.bus_client.remote import _beside_the_manager  # deferred: keep shim.py light
        if os.environ.get("CAIRN_TESTER_INSTANCE_SEALED") == "1" and not _beside_the_manager():
            r = None
            note("this process does not see the user manager's filesystem (a sandbox swapped "
                 "~/.cairn) — a unit would run on the live tree, so the loop is spawned here")
        else:
            try:
                r = run_unit()
            except FileNotFoundError:
                r = None
        if r is not None and r.returncode == 0:
            note(f"spawn attempted as {unit}.service on the user manager (singleton guard decides; loser exits 3)")
            return {"up": False, "spawned": "unit", "note": f"{unit}.service started"}
        if r is not None:
            err = (r.stderr or "") + (r.stdout or "")
            note(err.strip())
            if any(k in err for k in _LOOP_NAME_HELD) or ("Unit " in err and "already" in err):
                subprocess.run(["systemctl", "--user", "reset-failed", f"{unit}.service"],
                               capture_output=True, text=True, timeout=30)
                r2 = run_unit()
                if r2.returncode == 0:
                    note(f"spawn attempted as {unit}.service after reset-failed (singleton guard decides; loser exits 3)")
                    return {"up": False, "spawned": "unit", "note": f"{unit}.service started after reset-failed"}
                err2 = (r2.stderr or "") + (r2.stdout or "")
                note(err2.strip())
                note(f"{unit}.service refused the start — nothing was spawned, and NOTHING was spawned another way "
                     "either, because the name being held means a loop already holds it; the lines above are "
                     "systemd-run's reason")
                return {"up": False, "spawned": "none", "note": f"refused: {err2.strip()[:200]}"}
        # systemd-run absent, or refused for a reason that is not the name being held: the
        # fall-through, which leaves the loop in THIS session and it dies with it.
        from cairn.tools.windowless_spawn.windowless_spawn import background_pythonw, detached_kwargs
        with open(log, "a", encoding="utf-8") as fh:
            subprocess.Popen([background_pythonw() if os.name == "nt" else "python3", "-m", _LOOP_MODULE],
                             cwd=str(repo_root), **detached_kwargs(),
                             stdin=subprocess.DEVNULL, stdout=fh, stderr=fh)
        note("spawned with setsid (systemd-run unavailable, or this process is not beside the manager), which "
             "leaves it in THIS cgroup and it will die with this process's session (singleton guard decides; "
             "loser exits 3)")
        return {"up": False, "spawned": "setsid", "note": "spawned with setsid"}
    except Exception as exc:  # noqa: BLE001
        note(f"spawn failed ({type(exc).__name__}: {exc}) — nothing spawned")
        return {"up": False, "spawned": "none", "note": f"spawn failed: {exc}"}



# --- the cold face of list/help (ticket 2d6c1c36f3bd) ------------------------------------------
# A device's instance bin holds its shortcuts — the executables `cairn <device> <word>` runs
# (bin/cairn reads $CAIRN_INSTANCE_ROOT, default ~/.cairn/devices, then <device>/<n>/bin). list
# shows them beside the verbs, and cold_list answers the same with no shim built and no bus
# opened, so `cairn <device> help` can answer when nothing else is up.

def _instance_bin(device_id: str, instance_root: str | Path | None, instance: int) -> Path:
    root = instance_root or os.environ.get("CAIRN_INSTANCE_ROOT")
    base = Path(root) / device_id / str(instance) if root else instance_path(device_id, instance)
    return base / "bin"


def _first_comment(path: Path) -> str:
    """The first non-shebang comment line's text, or the first line of a docstring that comes
    before any such comment (a Python shortcut's about, 5.4.3.4); '' when there is none (or the
    file is binary)."""
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh):
                if i > 40:
                    break
                line = line.strip()
                if line[:3] in ('"""', "'''"):
                    text = line[3:].split(line[:3])[0].strip()
                    if text:
                        return text
                    continue
                if not line.startswith("#") or line.startswith("#!"):
                    continue
                text = line.lstrip("#").strip()
                if text:
                    return text
    except OSError:
        pass
    return ""


def _executables(b: Path) -> list[Path]:
    return [p for p in sorted(b.iterdir()) if runs_as_verb(p)] if b.is_dir() else []


def bin_shortcuts(device_id: str, instance_root: str | Path | None = None, instance: int = 0,
                  class_root: str | Path | None = None) -> list[dict]:
    """The device's shortcuts: each executable in its instance bin and in the bin/ beside its code
    (``class_root``/<device>/bin, outline 5.4.3.3: "That folder IS its list of shortcuts"), the
    same two folders the launcher runs (ticket 30366e99655a). A name both hold is the instance
    bin's, as the launcher runs it. Sorted by name, each with its about (ticket ba777080011b).
    ``class_root`` defaults to $CAIRN_CLASS_ROOT, else the devices folder beside cairn/tools."""
    root = class_root or os.environ.get("CAIRN_CLASS_ROOT") or Path(__file__).resolve().parents[2] / "devices"
    rows = {p.name: p for p in _executables(Path(root) / device_id / "bin")}
    rows.update({p.name: p for p in _executables(_instance_bin(device_id, instance_root, instance))})
    return [{"name": n, "about": _first_comment(rows[n])} for n in sorted(rows)]


def _semantics_and_shortcuts_lines(shortcuts: list[dict]) -> list[str]:
    lines = ["semantics:"]
    lines.extend(f"  {verb}: {meaning}" for verb, meaning in ROOT_VERB_SEMANTICS.items())
    lines.append("shortcuts:")
    if shortcuts:
        lines.extend(f"  {s['name']} — {s['about']}" if s["about"] else f"  {s['name']}" for s in shortcuts)
    else:
        lines.append("  (none)")
    return lines


def cold_list(device_id: str, instance_root: str | Path | None = None, instance: int = 0) -> dict:
    """list/help with nothing up: the root verbs with their semantics and the device's bin
    shortcuts, read from disk alone — no shim constructed, no bus opened, no device woken.
    ``instance_root`` is the devices root (bin/cairn's ``$CAIRN_INSTANCE_ROOT``); None honours that
    variable, else the instance address. Returns resolve()'s shape: exit, text, data, cached."""
    shortcuts = bin_shortcuts(device_id, instance_root, instance)
    data = {"verbs": list(ROOT_VERBS), "semantics": dict(ROOT_VERB_SEMANTICS), "shortcuts": shortcuts}
    lines = ["verbs:"] + [f"  {v}" for v in ROOT_VERBS] + _semantics_and_shortcuts_lines(shortcuts)
    lines.append(f"(cold — read from disk; views and panes need the {device_id}'s shim)")
    return {"exit": 0, "text": "\n".join(lines), "data": data, "cached": True}


class BaseShim(CoreValuesMixin, DiagnosticBase, ABC):
    """Abstract base for every Cairn device shim.

    Composes ``CoreValuesMixin`` (CP1-CP6, Law 2). Pins ``device_id`` (one shim per device).
    Carries the per-pulse probe-firing (``on_pulse``), message receipt (``deliver``), and
    on-demand device start (``_start_device``). The bus is injected so firing has somewhere to
    poke; a shim with no bus records what it *would* have fired (honest, not silent).
    """

    def __init_subclass__(cls, **kwargs) -> None:
        """A SHIM THAT OVERRIDES deliver() STILL RETURNS MARKED MAIL (ticket 3bf728e5328d).
        cc_0 persists every envelope, codemother persists verbless mail and the tester takes
        replies, all without calling the base; the return has to run before any of them, so the
        override is wrapped here, once, where every shim class is made. An unmarked envelope
        reaches the override untouched."""
        super().__init_subclass__(**kwargs)
        own = cls.__dict__.get("deliver")
        if own is None or getattr(own, "_returns_marked_mail", False):
            return

        def deliver(self, envelope: dict, _own=own):
            returned = self._return_if_marked(envelope)
            if returned is not None:
                return returned
            return _own(self, envelope)

        deliver.__doc__ = own.__doc__
        deliver.__wrapped__ = own
        deliver._returns_marked_mail = True
        cls.deliver = deliver

    def __init__(self, bus=None) -> None:
        super().__init__()
        self._bus = bus
        self._delivery_wired = False
        # ENVELOPES WHOSE deliver() IS STILL ON THE STACK. The receipt is written only AFTER
        # deliver() returns (at-least-once, below), so while a handler runs its envelope is
        # still ``undelivered`` — and a handler that POSTS pokes its own mailbox, which drains
        # and hands it the same envelope again. MEASURED 2026-09-09, ticket 8754ae677af6:
        # codemother's ``cross`` handler (since retired, ticket 0be964512fb0) was the first verb
        # handler that posted, and the harbor's
        # reply (addressed back to codemother) poked codemother mid-delivery. faulthandler
        # dumped the cycle repeating without bound —
        # post -> _receive_poke -> _check_mail -> deliver -> _handle_cross -> request -> post
        # (the handler is gone; the guard stands for every handler that posts).
        # This set is the cycle-breaker, and it is narrow ON PURPOSE: it suppresses ONLY the
        # envelope already in flight, so genuinely new mail arriving during a handler is still
        # delivered on the same poke.
        self._in_flight: set = set()
        # ENVELOPES A NESTED DRAIN ALREADY TOOK (ticket 1c5e0e7a9d42). The outer drain works
        # from a snapshot of ``undelivered``; a handler that ASKS (request -> the server's
        # _serve_held) drains this mailbox again from inside, and that inner drain takes the
        # rest of the snapshot. Without this the outer loop then hands each of them over a
        # second time. MEASURED 2026-11-12 03:09:50-51 UTC: three asks CC had given up on were
        # delivered to codemother 2, 2 and 3 times in 1.7 s; the first reply to each was
        # receipted bus-asker-gave-up and the four after it stood as mail-cc-stood-600s (20x).
        # Cleared when the outermost drain returns, so it never grows past one batch.
        self._taken_in_drain: set = set()
        self._drain_depth = 0
        # The mail troubles this process has already cleared (ticket 7cb1989e7825): a take
        # is a measured green, and one clear per identity per process is enough — the trouble
        # shim declines a clear on a non-live identity, so the first is cheap and the rest
        # would be noise.
        self._mail_cleared: set = set()
        self._device = None      # the heavier process, instantiated on demand
        self._presence = NEVER_BOOTED
        self._pulses = 0
        self._last_pulse: dict | None = None
        # Which declarations were TRUE at the last pulse — the memory that turns a level into a
        # crossing. Lives here because a Probe is frozen and holds no state (see probe.py):
        # the probe declares, the firer remembers. Keyed by Probe.identity, so a shim that
        # rebuilds its probe list every pulse still recognises the same standing watch.
        self._was_true: set = set()
        # Which declarations have GATHERED ENOUGH and are retired for good. A DIFFERENT memory
        # from ``_was_true`` on purpose: that one is the anti-bounce resting state (the watch
        # stands, the next crossing pokes), this one is terminal (the watch is over). Kept as
        # its own set so the two can never be read for each other — the distinguishability the
        # enough-condition is worthless without. Also keyed by Probe.identity.
        self._cleared: set = set()
        # THE SILENCE MEMORY (ticket watchme-emits-a-probe falsifier clause (2), 2026-07-30).
        # A THIRD memory, and a third one on purpose: ``_was_true`` is the resting state of a
        # standing watch and ``_cleared`` is a watch that ended well, but a watch that has
        # NEVER FIRED is neither — it looks exactly like a healthy resting watch from both of
        # those, which is precisely the silent failure the clause names. ``_first_seen`` is
        # the pulse index a declaration was first evaluated at; ``_ever_fired`` is every
        # identity that has ever poked. Overdue = declared a horizon, never fired, and more
        # pulses than the horizon have passed since it was first seen.
        self._first_seen: dict = {}
        self._ever_fired: set = set()
        # THE PULSE SERVICE (ticket the-pulse-file-is-the-subscription, 2026-08-15): the
        # activated groundloop/pulse.py modules this device carries THIS pass. Handed over
        # whole each reconcile (like the probe list — replaced, never accumulated), fired
        # here because "pulse.py will be our webserver's SHIM's pulse" — the loop only
        # beats, and firing stays in the shim. Empty for every device without one.
        self._pulse_mods: list = []
        self._last_known: dict | None = None
        # THE FIRST SHIM STARTS THE GROUND LOOP (ticket d6eb399ab6ad). The constructor is the
        # one event every shim start shares, so the check sits here and nowhere else; the
        # result is kept, not acted on — the shim owns nothing about the loop beyond what its
        # one attempt did. ensure_ground_loop never raises; the guard is belt over braces.
        try:
            self._ground_loop = ensure_ground_loop()
        except Exception as exc:  # noqa: BLE001
            self._ground_loop = {"up": False, "spawned": "none", "note": f"check failed: {exc}"}

    @property
    @abstractmethod
    def device_id(self) -> str:
        """The id of the device this shim manages — one shim per device."""

    # --- the device's declared probes ------------------------------------

    def probes(self) -> list[Probe]:
        """The device's probes — the immutable declarations the shim fires on each pulse.

        Default empty: a device with no probes is honest, not broken (it simply is not
        driven by the beat). A concrete shim overrides this to expose its device's probes
        (e.g. the system device's live threshold subscriptions)."""
        return []

    def set_pulse_modules(self, modules: list) -> None:
        """Hand this shim its device's activated pulse modules for the coming pulses.

        Called by the loop's reconcile with whatever the PulseCache holds for this device —
        the whole list, every pass, so a vanished pulse is forgotten by replacement exactly
        like a vanished probe file. The shim never imports; it only fires what it was
        handed (the discovery/firing split the 584aa74 goof record demands)."""
        self._pulse_mods = list(modules)

    def _serve_pulses(self, now, context: dict) -> list[dict]:
        """Fire each carried pulse module's ``on_pulse(now, context)`` hook — batch-safe.

        A module with no callable hook is import-only (its top-level already ran at
        activation; that is a legitimate v0 pulse). A raising hook becomes a loud entry
        and the rest keep firing (CP2, Law 7) — one device's bad pulse is isolated by the
        same physics as one device's bad probe."""
        served: list[dict] = []
        for mod in self._pulse_mods:
            name = getattr(mod, "__name__", repr(mod))
            hook = getattr(mod, "on_pulse", None)
            if not callable(hook):
                served.append({"module": name, "outcome": "import-only"})
                continue
            try:
                returned = hook(now, context)
                served.append({"module": name, "outcome": "ok", "returned": returned})
            except Exception as exc:  # noqa: BLE001 — a bad pulse must not stop the batch
                served.append({"module": name, "outcome": "refused",
                               "error": f"{type(exc).__name__}: {exc}"})
        return served

    def cleared(self) -> set:
        """The identities of probes that GATHERED ENOUGH and are retired — read-only, and
        deliberately a separate surface from the anti-bounce memory. An operator (or a tooth)
        asking "did this watch end, or is it just resting?" gets a different answer from a
        different place, which is the whole point of the split."""
        return set(self._cleared)

    def overdue(self, probes: list[Probe] | None = None) -> list[dict]:
        """THE LOUD SURFACE FOR A WATCH THAT NEVER FIRED — every armed probe that declared a
        ``horizon``, has never poked, and has now stood more pulses than its horizon allows.

        Ticket ``watchme-emits-a-probe`` falsifier clause (2): *"A probe is armed and never
        fires, and nothing is loud about it — a watcher emitted into a heartbeat nobody runs
        learns nothing while LOOKING like learning."* Nothing in ``_was_true`` or
        ``_cleared`` can answer this: a watch resting correctly and a watch that has been
        dead since the day it was armed have byte-identical resting states there. This is the
        third reading, and it is the one that goes loud.

        A READ IS AN EVENT, so this is callable on demand and not only from a pulse — the
        pulse-record carries it too, but a heartbeat that never runs cannot report its own
        absence, so the read-side door is the one that catches the worst case. No clock, no
        sweep, no registry: bounded OUT, and unnecessary — the shim already counts pulses.

        A probe with no ``horizon`` is NEVER overdue. That is the declaration's own choice
        (a standing watch with no deadline is legitimate), not a gap in this check."""
        out = []
        for cb in (self.probes() if probes is None else probes):
            if cb.horizon is None or cb.identity in self._ever_fired:
                continue
            if cb.identity in self._cleared:
                continue          # retired deliberately — an ending, not a silence
            first = self._first_seen.get(cb.identity)
            if first is None:
                continue          # never yet evaluated: no silence to measure against
            stood = self._pulses - first
            if stood > cb.horizon:
                out.append({"why": cb.why, "to": cb.to, "horizon": cb.horizon,
                            "pulses_stood": stood,
                            "finding": "ARMED AND NEVER FIRED past its horizon — this watch "
                                       "has looked like learning for %d pulses and has "
                                       "gathered nothing (Law 7)" % stood})
        return out

    # --- (1) fire due probes on a heartbeat pulse ------------------------

    def on_pulse(self, now, context: dict | None = None) -> dict:
        """One heartbeat pulse reaching this shim. Evaluate every probe (Law 6 — a trigger
        reads its owned data where it lives) and POKE the target of each that fires, onto the
        bus. Returns a PULSE-RECORD — what fired, what held, what kicked back — so a pulse is
        itself evidence — a record, never a silent ``RUNNING``. (Until 2026-07-30 this line
        named a node state as the alternative to silent RUNNING; ticket watchme-emits-a-probe
        dissolved it — what a pulse yields is EVIDENCE, which was always the claim here.)
        A batch drainer must not die on one bad
        probe: a trigger that raises or a poke that is refused becomes a permanent, loud
        entry and the rest keep firing (CP2, Law 7).

        THE BEAT'S CONTEXT REACHES EVERY SHIM, and until 2026-09-07 (ticket 9579a6f9cec6)
        it did not: this line read ``context or {}``, and ``beat`` hands every shim the SAME
        empty dict, which is falsy — so each shim swapped it for a fresh one and the pulse
        memo was per-shim rather than per-beat. MEASURED, by watching the memo counter climb
        and reset once per shim across a whole beat. Two probes in different shims therefore
        re-derived identical surveys, which is exactly the re-derivation Law 1 calls a
        defect. Same defect, same fix and same reason as ``probe._pulse`` — read its
        docstring for the account; the short form is Law 6, the context has one owner."""
        context = _pulse(context)
        fired: list[dict] = []
        held: list[dict] = []
        still_true: set = set()
        declared = self.probes()
        for cb in declared:
            try:
                # WHEN THIS WATCH STARTED STANDING — stamped before anything can skip the
                # rest of the body, including the cleared branch and a raising trigger, so a
                # probe that has been broken since birth still has a silence that can be
                # measured (a trigger that always raises is the loudest never-fires there is).
                self._first_seen.setdefault(cb.identity, self._pulses)
                # CLEARED IS TERMINAL and is checked FIRST: a retired declaration is not
                # evaluated at all, so its trigger costs nothing on every later pulse. The
                # reason is its own string — never "trigger false", which is the re-armed
                # resting state and means the opposite (the watch still stands).
                if cb.identity in self._cleared:
                    held.append({"why": cb.why, "to": cb.to,
                                 "reason": "cleared — gathered enough, retired"})
                    continue
                true_now = cb.fires(now, context)
                if true_now:
                    still_true.add(cb.identity)
                    # A POKE PER CROSSING, NOT PER PULSE: a condition that STAYS true pokes once,
                    # when it crosses. ``while_true`` opts back into per-pulse for the probe
                    # that means "keep telling me while this holds."
                    if cb.while_true or cb.identity not in self._was_true:
                        fired.append(self._fire(cb, context))
                        # It has poked at least once, so its silence is over for good — a
                        # watch that fired and then went quiet is a DIFFERENT question
                        # (that is the trigger's resting state), and clause (2) is only
                        # about the watcher that never spoke at all.
                        self._ever_fired.add(cb.identity)
                        # ASKED ONLY AFTER A FIRE: a probe that has not poked has gathered
                        # nothing. A broken enough leaves the watch STANDING (Law 7) and the
                        # kick-back is recorded rather than swallowed — the poke already landed,
                        # so this must not fall into the outer handler and be read as a refusal.
                        try:
                            if cb.gathered_enough(context):
                                self._cleared.add(cb.identity)
                                fired[-1]["cleared"] = "gathered enough — retired"
                        except Exception as exc:  # noqa: BLE001 — a broken stop must not stop the watch
                            fired[-1]["enough_failed"] = f"{type(exc).__name__}: {exc}"
                    else:
                        held.append({"why": cb.why, "to": cb.to, "reason": "still true — "
                                     "already poked at the crossing"})
                else:
                    held.append({"why": cb.why, "to": cb.to, "reason": "trigger false"})
            except Exception as exc:  # noqa: BLE001 — record every kick-back, never abort the batch
                # A trigger that RAISED tells us nothing about the line, so it must not be
                # remembered as either side of it: leaving it out of ``still_true`` means the
                # next true reading is a fresh crossing and pokes. A swallowed error must never
                # ALSO swallow the next real poke (Law 7).
                fired.append({"to": cb.to, "why": cb.why, "outcome": "refused",
                              "error": f"{type(exc).__name__}: {exc}"})
        record = {
            "device": self.device_id,
            "date": str(now),
            "fired": fired,
            "fired_count": sum(1 for f in fired if f.get("outcome") == "ok"),
            "held": held,
        }
        # THE SCHEDULE fires after the probes, additively: the key exists only when the device
        # has a schedule.json, so every device without one pulses byte-identically to before.
        scheduled = self._serve_schedule(now)
        if scheduled is not None:
            record["scheduled"] = scheduled
        # THE PULSE SERVICE fires after the probes, on the same pulse, additively: the key
        # exists only when this device carries a pulse module, so every pulse-less device's
        # record is byte-identical to what it was before this seam existed.
        if self._pulse_mods:
            record["services"] = self._serve_pulses(now, context)
        # Remember the line's position for the next pulse. Assigned WHOLE, so a declaration that
        # has gone false (or vanished from probes() entirely) is forgotten — and therefore
        # pokes again when it next crosses, instead of being suppressed by a stale memory.
        self._was_true = still_true
        self._pulses += 1
        # Computed AFTER the count advances, so the record answers for the pulse that just
        # happened. Its own key, never folded into ``held``: a watch resting correctly and a
        # watch that has been silent since it was armed must not read the same (Law 7 — loud
        # at a diagnostic surface, and a pulse-record is one).
        record["overdue"] = self.overdue(declared)
        if not self._delivery_wired:
            mail = self._wire_delivery()
            if mail is not None:
                record["mail"] = mail
        self._last_pulse = record
        return record

    def _wire_delivery(self) -> dict | None:
        """Register this shim with the bus for event-driven delivery and drain any backlog.

        Called once, on the first pulse — by then device_id is guaranteed to be set. After
        wiring, post() pokes this shim directly at post time; no per-pulse poll needed.
        Returns the drain result (same shape as ``_check_mail``) so the pulse record
        can carry it."""
        if self._bus is None:
            self._delivery_wired = True
            return None
        self._bus.wire_delivery(self.device_id, self._receive_poke)
        self._delivery_wired = True
        self._announce_menu()
        result = self._check_mail()
        if result:
            self.emit("delivery_backlog_drained", values=result)
        return result

    def _announce_menu(self) -> None:
        """Publish this device's verb menu onto its own announce channel.

        COMPILED from declared_verbs() — add a handler, it appears, no second edit (Law 1).
        The menu is a record on the announce channel, not a deliverable message — readers
        come to it via bus.read(to=device_id, channel='announce')."""
        if self._bus is None:
            return
        try:
            self._ensure_device()
            dev = self._device
            if dev is None:
                dev = self._start_device()
                self._device = dev
        except Exception:  # noqa: BLE001
            return
        verbs = {}
        if hasattr(dev, "declared_verbs") and callable(dev.declared_verbs):
            verbs = dev.declared_verbs()
        self._bus.post(
            sender=self.device_id, to=self.device_id, channel="announce",
            why="menu published at wiring",
            body={"verbs": sorted(verbs.keys())},
        )

    def _receive_poke(self, _envelope: dict) -> None:
        """Poke from the bus at post time. Processes ALL undelivered mail for this device,
        including the just-posted envelope and any retries from earlier failures. The envelope
        argument is ignored — it is already in the transit table and will be found by
        undelivered()."""
        self._check_mail()

    # --- (1b) the device's own schedule (outline 5.9, ticket 185cee7cce24) ---------------

    def _schedule_path(self) -> Path:
        """The device instance's list, cairn/devices/<device>/<instance>/schedule.json."""
        from cairn.tools.base import scheduler
        return scheduler.schedule_path(self._last_known_home(), self.diagnostic_instance)

    def _last_fired_path(self) -> Path:
        """The instance's memory of what fired, ~/.cairn/devices/<device>/<instance>/scheduler/."""
        return instance_path(self._last_known_home(), self.diagnostic_instance) / "scheduler" / "last_fired.json"

    def _serve_schedule(self, now) -> list[dict] | None:
        """Poke the device's own verb for each entry whose slot came due since it last fired.
        None when the device has no schedule.json. Every entry that does not parse is reported
        by name and fires nothing; last_fired moves only on an ok poke (and on a first sight,
        which seeds and fires nothing). Never raises: a broken list is one loud entry (Law 7)."""
        from cairn.tools.base import scheduler
        try:
            sched = self._schedule_path()
            if not sched.exists():
                return None
            entries, bad = scheduler.read_list(sched)
        except Exception as exc:  # noqa: BLE001
            return [{"outcome": "unreadable", "error": f"{type(exc).__name__}: {exc}"}]
        out = [{"name": n, "outcome": "unreadable", "error": why} for n, why in bad]
        try:
            fired_path = self._last_fired_path()
            last = scheduler.read_last_fired(fired_path)
        except Exception as exc:  # noqa: BLE001
            return out + [{"outcome": "unreadable", "error": f"last_fired: {type(exc).__name__}: {exc}"}]
        stamps = dict(last)
        for entry in entries:
            name = entry["name"]
            try:
                if name not in last:
                    stamps[name] = scheduler.latest_slot(entry["cadence"], now).isoformat()
                    continue
                slot = scheduler.due(entry["cadence"], last[name], now)
                if slot is None:
                    continue
                rec = self._poke_scheduled(entry, slot)
            except Exception as exc:  # noqa: BLE001
                rec = {"name": name, "outcome": "refused", "error": f"{type(exc).__name__}: {exc}"}
            out.append(rec)
            if rec.get("outcome") == "ok":
                stamps[name] = rec["slot"]
        if stamps != last:
            scheduler.write_last_fired(fired_path, stamps)
        return out

    def _poke_scheduled(self, entry: dict, slot) -> dict:
        """One due entry, poked onto the bus at this device's own verb through ``_fire``."""
        probe = Probe(why=entry["why"], trigger=lambda *_: True, to=self.device_id,
                      verb=entry["verb"], body={"scheduled": entry["name"], "slot": slot.isoformat()})
        try:
            rec = self._fire(probe)
        except Exception as exc:  # noqa: BLE001 — a refused poke stays due
            rec = {"to": self.device_id, "verb": entry["verb"], "why": entry["why"],
                   "outcome": "refused", "error": f"{type(exc).__name__}: {exc}"}
        rec.update(name=entry["name"], slot=slot.isoformat())
        return rec

    def _fire(self, cb: Probe, context: dict | None = None) -> dict:
        """Fire one probe: POKE its target on the bus (the fire path). With no bus wired, it
        records what it WOULD have posted (honest, not a silent no-op). The fire-and-die
        separate-process spawn is a filed edge — the SHAPE (a poke onto the bus) is here.

        The body is ``cb.payload(context)``, not ``cb.body``: the probe's carrier runs HERE,
        at fire time, against the context the trigger just saw — so what rides along is the
        artifact as it was AT the gate, in whatever form the receiver can process."""
        body = cb.payload(context)
        if self._bus is None:
            return {"to": cb.to, "verb": cb.verb, "channel": cb.channel, "why": cb.why,
                    "outcome": "unwired", "body": body}
        envelope = self._bus.post(sender=self.device_id, to=cb.to, verb=cb.verb,
                                  channel=cb.channel, why=cb.why, body=body)
        return {"to": cb.to, "verb": cb.verb, "channel": cb.channel, "why": cb.why,
                "outcome": "ok", "envelope": envelope["id"]}

    # --- (2b) event-driven mail: poked by the bus at post time ----------------

    _MAIL_LIMIT = 50

    def _check_mail(self) -> dict | None:
        """Read this device's own undelivered mail and deliver each envelope to itself.

        Called from two event-driven sites — never per-pulse:
        (1) ``_wire_delivery`` — one-time backlog drain at wiring.
        (2) ``_receive_poke`` — bus poke at post() time.

        Each device self-serves; a device that cannot wake (DiscoveredShim)
        never reaches here because its _start_device raises before deliver()
        can land, so it returns early and the mail waits honestly.

        The receipt is written AFTER deliver() returns — same at-least-once guarantee the
        postman had, same reason: a raising receiver leaves the mail in the inbox. That is also
        why this drain is RE-ENTRANT and must guard itself: an envelope being handled is still
        unreceipted, so a handler that posts (and every request does) pokes this mailbox and is
        handed its own envelope back. ``_in_flight`` breaks that cycle; see its comment for the
        measurement."""
        if self._bus is None:
            return None
        self._drain_depth += 1
        try:
            return self._drain_mail()
        finally:
            self._drain_depth -= 1
            if self._drain_depth == 0:
                self._taken_in_drain.clear()

    def _drain_mail(self) -> dict | None:
        """One pass of ``_check_mail`` — see its docstring; this is its body."""
        try:
            waiting = self._bus.undelivered(to=self.device_id, limit=self._MAIL_LIMIT)
        except Exception:  # noqa: BLE001 — an unreachable store cannot stop the pulse
            return None
        waiting = [e for e in waiting if e.get("id") not in self._in_flight
                   and e.get("id") not in self._taken_in_drain]
        if not waiting:
            return None
        delivered = []
        refused = []
        for envelope in waiting:
            eid = envelope.get("id")
            if eid in self._taken_in_drain:
                continue
            self._in_flight.add(eid)
            try:
                taken = self.deliver(envelope)
            except NotImplementedError:
                return {"waiting": len(waiting), "outcome": "no_receiver",
                        "lack": f"{self.device_id} cannot wake a device to receive mail"}
            except Exception as exc:  # noqa: BLE001 — one bad envelope cannot stop the batch
                refused.append({"envelope": eid,
                                "error": f"{type(exc).__name__}: {exc}"})
                continue
            finally:
                self._in_flight.discard(eid)
            self._taken_in_drain.add(eid)
            try:
                self._bus.record_delivery(
                    envelope["id"], to=self.device_id, by=self.device_id)
            except Exception:  # noqa: BLE001 — unreceipted is at-least-once, not lost
                pass
            delivered.append(envelope.get("id"))
            self._clear_mail_troubles(envelope, taken)
        result = {"waiting": len(waiting), "delivered": delivered}
        if refused:
            result["refused"] = refused
        return result

    # --- the web presentation surface: assemble the device's ACTIVE page ----

    def device(self):
        """The introspectable device this shim fronts, woken on demand.

        The web server reaches a device's ACTIVE page THROUGH its always-on shim
        (the device may be asleep); querying the page is itself a poke, so it wakes
        the device (wake-to-a-poke). A concrete shim that already holds its device
        directly overrides this to hand it back without the lazy start."""
        self._ensure_device()
        return self._device

    def _channel_tail(self, channel: str) -> tuple[list[dict], dict]:
        """The newest FEED_PANE_LIMIT messages on one of this device's channels, and the older
        line when the channel holds more (ticket 86423bb5f054: no pane reads a whole channel).
        The bus is asked for exactly what the pane shows and counts the rest; a bus without
        ``limit``/``count`` raises, and the pane's caller renders it absent with the reason."""
        messages = self._bus.read(to=self.device_id, channel=channel, limit=FEED_PANE_LIMIT)
        older = self._bus.count(to=self.device_id, channel=channel) - len(messages)
        extra: dict = {}
        if older > 0:
            extra["older"] = older
            extra["older_note"] = (
                f"{older} older messages not shown — read them all: "
                "PYTHONPATH=~/dev/src/cairn python3 -c \"import json; "
                "from cairn.tools.bus_client.remote import RemoteBus; "
                "[print(json.dumps(m, default=str)) for m in "
                f"RemoteBus().read(to='{self.device_id}', channel='{channel}')]\"")
        return messages, extra

    def _channel_pane(self, kind: str, label: str, channel: str, key: str) -> dict:
        """One channel projected as a pane: the bounded tail, each body through _bounded_body."""
        if self._bus is None:
            return {"kind": kind, "label": label, "data": None, "absent": "no bus injected"}
        try:
            messages, extra = self._channel_tail(channel)
        except Exception as exc:  # noqa: BLE001
            return {"kind": kind, "label": label,
                    "data": None, "absent": f"bus read refused: {type(exc).__name__}: {exc}"}
        rows = [
            {"sender": m.get("sender", "?"),
             "date": m.get("date", "?"),
             "body": _bounded_body(m.get("body", {}))}
            for m in messages
        ]
        return {"kind": kind, "label": label, "data": {key: rows, **extra}}

    def _personal_feed_pane(self) -> dict:
        """Floor pane: the personal channel projected as a conversation view."""
        return self._channel_pane("personal_feed", "Chat", "personal", "turns")

    def _info_pane(self) -> dict:
        """Floor pane: the info channel projected as a diagnostic log."""
        return self._channel_pane("info", "Info", "info", "entries")

    def _debug_pane(self) -> dict:
        """Floor pane: the debug channel projected as a diagnostic log."""
        return self._channel_pane("debug", "Debug", "debug", "entries")

    def active_page(self, *, cursor: int | None = None) -> dict:
        """Assemble the device's ACTIVE page as structured DATA — the STANDARD
        machinery, here in the shim and not in each device (Law 6) and not in the web
        server (which only renders). Returns ``{"device", "panes": [...]}`` where each
        pane is ``{kind, label, data}`` and may optionally carry ``cursor``, ``window``,
        and ``count`` when the handler returns bounded-read metadata.

        The STATUS + SETTINGS FLOOR is projected from the device's ``introspect()``
        (Form v0 #2 — STATUS = intention + state, the reported side of the drift
        detector; SETTINGS = settings). The device's ``declared_panes()`` are then
        appended IN ORDER, multiples of a kind allowed. Payload is DATA (dicts / lists
        / scalars), never HTML — the web server renders (Law 7).

        An offered pane whose handler is ``None``, or whose handler RAISES, renders
        ABSENT with a reason and the page still assembles (CP2, Law 7 — loud at this
        diagnostic surface, never a silent drop, never an aborted page).

        FILED EDGE (child b's job, not faked here): STATUS carries only the REPORTED
        intention; flagging drift against the FILED ``intention+why.json`` on disk is
        the web server's render-time comparison (it already reads disk intentions),
        not the shim's — the shim must not couple to charter file paths."""
        dev = self.device()
        surface = dev.introspect()
        panes: list[dict] = [
            {"kind": "status", "label": "Status",
             "data": {"intention": surface["intention"], "state": surface["state"]}},
            {"kind": "settings", "label": "Settings", "data": surface["settings"]},
            self._personal_feed_pane(),
            self._info_pane(),
            self._debug_pane(),
        ]
        for desc in dev.declared_panes():
            kind = desc.get("kind")
            label = desc.get("label", kind)
            handler = desc.get("handler")
            if handler is None:
                panes.append({"kind": kind, "label": label, "data": None,
                              "absent": "offered but unwired (no handler)"})
                continue
            try:
                import inspect as _inspect
                sig = _inspect.signature(handler)
                if "cursor" in sig.parameters:
                    data = handler(cursor=cursor)
                else:
                    data = handler()
            except Exception as exc:  # noqa: BLE001 — a bad pane is loud + absent, never an aborted page
                panes.append({"kind": kind, "label": label, "data": None,
                              "absent": f"handler refused: {type(exc).__name__}: {exc}"})
                continue
            pane_entry = {"kind": kind, "label": label, "data": data}
            if isinstance(data, dict):
                for key in ("cursor", "window", "count"):
                    if key in data:
                        pane_entry[key] = data[key]
            panes.append(pane_entry)
        return {"device": self.device_id, "panes": panes}

    # --- the diagnostic mailbox: receive gate-contact breadcrumbs (for now) --

    def receive_diagnostic(self, record: dict) -> None:
        """Receive a gate's diagnostic breadcrumb, sent HOME. In the running system THIS is CC's
        own shim (``cc_0``) — the diagnostic mailbox, *for now* (the honest stopgap until a
        diagnostic device owns it). A device inherits ``emit`` (``cairn/tools/base/diagnostic.py``); its
        gates point breadcrumbs here, each tied to a ticket (``pointer``) and stamped to the
        microsecond (which indexes the fuller 30-day logs). The interpreter crawls this mailbox.
        Records land in arrival order; the µs stamp the emitter applied is what orders them
        precisely, so none collide and none are lost (Law 7)."""
        self.__dict__.setdefault("_diagnostics", []).append(record)

    def diagnostics(self) -> list[dict]:
        """The diagnostic mailbox — breadcrumbs sent home, in arrival order. The log interpreter
        reads this, follows each ``pointer`` + µs stamp, and compiles the slice (the next build)."""
        return list(getattr(self, "_diagnostics", []))

    # --- (2)+(3) receive mail; wake the device on demand --------------------

    def deliver(self, envelope: dict):
        """Receive an incoming bus message for this device. Start the device on demand if it is
        not running (3), then hand the envelope to it (2). This is the wake-to-a-poke: the shim
        is always on and receiving; the device is woken only when there is mail.

        BOUNCES BACK TO SENDER WHEN THERE IS NO HANDLER (ticket
        undeliverable-mail-returns-to-sender, 2026-08-27). The sender owns the decision about
        what to do with returned mail (Law 6); the base class fallback (handle_bounce) emits a
        diagnostic and returns — loud, not silent (Law 7). Devices override handle_bounce when
        they grow capacity. An ``is_bounce`` flag in the body prevents infinite loops: a bounced
        message that itself has no handler raises instead of bouncing again.

        Note the ``_device is None`` check rather than ``_ensure_device`` alone: a shim that is
        always-on (``_presence`` ONLINE from birth, like a discovered one) never enters the lazy
        start, so asking ``_presence`` would answer "ONLINE" about a shim holding no
        device at all."""
        returned = self._return_if_marked(envelope)
        if returned is not None:
            return returned
        if envelope.get("body", {}).get("is_bounce"):
            return self.handle_bounce(envelope)
        self._ensure_device()
        if self._device is None:
            self._device = self._start_device()   # loud by contract; see _start_device
        verb = envelope.get("verb", "")
        if verb:
            verbs = {}
            if hasattr(self._device, "declared_verbs") and callable(self._device.declared_verbs):
                verbs = self._device.declared_verbs()
            verb = canon(verb, verbs) or verb      # a verb is a system word (ruled 2026-09-07)
            if verb not in verbs:
                declared = list(verbs) if verbs else "none"
                reason = (f"{self.device_id} has no verb {verb!r} — declared verbs: "
                          f"{declared}")
                return self._bounce_to_sender(
                    envelope, reason, trouble=f"mail-{self.device_id}-has-no-verb-{verb}")
            handler = verbs[verb]
            if not callable(handler):
                reason = (f"{self.device_id} declares verb {verb!r} but its handler is "
                          "not callable")
                return self._bounce_to_sender(
                    envelope, reason, trouble=f"mail-{self.device_id}-has-no-verb-{verb}")
            try:
                result = handler(envelope)
            except Exception as exc:
                # A RAISING HANDLER STILL ANSWERS ITS ASKER (ticket 41f57726a609): the batch
                # records the raise in refused, but a synchronous asker correlates by reply_to
                # and heard nothing until its timeout. Bounce, then re-raise the ORIGINAL —
                # the error stays loud (Law 7). A bounce that cannot be delivered (no sender,
                # no bus) must not replace it: NotImplementedError reads as no_receiver for
                # the whole batch.
                if not envelope.get("body", {}).get("is_bounce"):
                    try:
                        self._bounce_to_sender(
                            envelope, f"{self.device_id} verb {verb!r} handler raised "
                            f"{type(exc).__name__}: {exc}",
                            trouble=f"mail-{self.device_id}-verb-{verb}-raised")
                    except NotImplementedError:
                        pass
                raise
            if isinstance(result, dict) and self._bus is not None:
                # A PERFORMED TEST'S REPLY RIDES THE TEST'S MARK (ticket d0c8c4b4283e): the
                # device never learns about testing; the shim stamps the mark it passed through.
                mark = testing_mark.mark_of(envelope.get("body") or {})
                body = ({**result, testing_mark.FIELD: mark}
                        if mark is not None and mark["kind"] == testing_mark.PERFORM
                        and testing_mark.FIELD not in result else result)
                self._bus.post(
                    sender=self.device_id, to=envelope["sender"],
                    channel="personal", why=f"{verb} reply",
                    body=body, reply_to=envelope["id"],
                )
            return result
        receive = getattr(self._device, "receive", None)
        if not callable(receive):
            reason = (f"{self.device_id} was delivered mail but its device declares no "
                      "receive() and the envelope carries no verb")
            return self._bounce_to_sender(
                envelope, reason, trouble=f"mail-{self.device_id}-has-no-receive")
        return receive(envelope)

    def _clear_mail_troubles(self, envelope: dict, taken) -> None:
        """A genuine take clears this device's mail troubles (ticket 7cb1989e7825): the list
        Akien ruled the sender raises must shrink by itself once the receiver is built, or it
        is a hand-kept list again. A returned letter is not a take, and neither is mail this
        shim had to bounce."""
        if (envelope.get("body") or {}).get("is_bounce"):
            return
        if isinstance(taken, dict) and (taken.get("bounced") is True
                                        or taken.get("returned") is True):
            return
        identities = [f"mail-{self.device_id}-has-no-receiver"]
        verb = envelope.get("verb") or ""
        if verb:
            identities.append(f"mail-{self.device_id}-has-no-verb-{verb}")
        for identity in identities:
            if identity in self._mail_cleared:
                continue
            self._mail_cleared.add(identity)
            self.clear_trouble(identity, by="cc", what_changed=(
                f"{self.device_id} took envelope {envelope.get('id')} from "
                f"{envelope.get('sender', '?')}"))

    def _return_if_marked(self, envelope: dict) -> dict | None:
        """RETURN TO SENDER, UNACTED ON (ticket 3bf728e5328d; Akien 2026-10-05: "the shim. device
        gets the "perform this test" kind later"). A body carrying a ``return``-kind testing mark
        goes back to its sender with the mark and ``is_return``, answering the envelope by
        ``reply_to``; the device is never woken and no handler runs. The return is the "got here".
        A return that arrives here goes to ``handle_return`` and is never returned again. Any
        other kind passes through (a perform mark is stamped onto the verb reply in deliver).
        Returns None when the envelope is not this shim's to return."""
        body = envelope.get("body") or {}
        mark = testing_mark.mark_of(body)
        if mark is None:
            return None
        if body.get("is_return"):
            return self.handle_return(envelope)
        if mark["kind"] != testing_mark.RETURN:
            return None
        sender = envelope.get("sender")
        if not sender or self._bus is None:
            raise NotImplementedError(
                f"{self.device_id} cannot return test {mark['test']!r}: "
                f"{'no sender on envelope' if not sender else 'no bus on shim'}")
        self._bus.post(
            sender=self.device_id, to=sender, channel="personal",
            why=f"returned: test {mark['test']}",
            body={testing_mark.FIELD: mark, "is_return": True,
                  "original_verb": envelope.get("verb", ""),
                  "original_addressee": envelope.get("addressee", "")},
            reply_to=envelope.get("id"))
        return {"returned": True, "test": mark["test"], "to": sender}

    def handle_return(self, envelope: dict) -> dict:
        """A returned test envelope reached this shim. The base records it and stops; the tester
        overrides this to match the return to its test (re-plan step 4)."""
        mark = testing_mark.mark_of(envelope.get("body") or {}) or {}
        self.emit("test_returned", pointer=envelope.get("reply_to"),
                  values={"test": mark.get("test"), "from": envelope.get("sender", "?")})
        return {"returned": True, "handled": False, "test": mark.get("test")}

    def _bounce_to_sender(self, envelope: dict, reason: str, *, trouble: str | None = None):
        """Post a bounce message back to the sender via the bus. If no bus or no sender,
        raise — the bounce cannot be delivered, so the original error surfaces instead."""
        sender = envelope.get("sender")
        if not sender or not self._bus:
            raise NotImplementedError(
                f"{reason}. Cannot bounce: "
                f"{'no sender on envelope' if not sender else 'no bus on shim'}")
        identity = trouble or f"mail-{self.device_id}-bounced"
        mark = testing_mark.mark_of(envelope.get("body") or {})
        # THE RECEIVER RAISES (ticket eff2fb9810de; Akien, open-b9037ca75019): the component
        # that cannot fill the request issues the trouble at its own address, and the bounce
        # tells the sender which one, so the sender's raise under it is an addition. Guarded:
        # a trouble lane that is down never stops the bounce, and the failure is loud (Law 7).
        # Mail born of a test raises no live trouble, and its bounce inherits the mark so the
        # sender disposes of it too (ticket b3386f431ae3's ruling, carried to the shim).
        if mark is not None:
            self.emit("test_bounce_disposed", pointer=envelope.get("id"),
                      values={"trouble": identity, "test": mark["test"], "to": sender})
        else:
            try:
                self.raise_trouble(identity, why=reason, detail={
                    "sender": sender, "original_verb": envelope.get("verb", ""),
                    "envelope": envelope.get("id")})
            except Exception as exc:  # noqa: BLE001 — the bounce must still go
                print(f"{self.device_id}: could not raise trouble {identity!r}: "
                      f"{type(exc).__name__}: {exc}", file=sys.stderr)
        body = {"is_bounce": True, "reason": reason,
                "original_verb": envelope.get("verb", ""),
                "original_addressee": envelope.get("addressee", ""),
                # the trouble this shim raised, named for the sender to add to
                "trouble": identity}
        if mark is not None:
            body[testing_mark.FIELD] = mark
        self._bus.post(
            sender=self.device_id, to=sender, channel="personal",
            why=f"bounced: {reason}",
            body=body,
            # THE BOUNCE ANSWERS THE REQUEST THAT BORE IT (ticket 60cc220da787): Bus.request
            # correlates by reply_to alone, so without it a synchronous asker sat out its whole
            # timeout and was told the target "did not reply" when it had.
            reply_to=envelope.get("id"))
        self.emit("bounce_sent", pointer=envelope.get("id"),
                  values={"reason": reason, "to": sender})
        return {"bounced": True, "reason": reason, "to": sender}

    def handle_bounce(self, bounce_envelope: dict):
        """Handle a bounced message that was returned to this device as sender. The default
        emits a diagnostic (permanent in records of truth — Law 7) and returns. Devices
        override this when they grow capacity to deal with returned mail (Law 6)."""
        body = bounce_envelope.get("body", {})
        reason = body.get("reason", "unknown")
        original_verb = body.get("original_verb", "?")
        self.emit("bounced_mail", pointer=bounce_envelope.get("id"),
                  values={"reason": reason, "original_verb": original_verb,
                          "from": bounce_envelope.get("sender", "?")})
        # THE SENDER ADDS (ticket 7cb1989e7825; Akien, open-b9037ca75019: "writing is not safe,
        # but appending is"). The receiving shim has already raised this identity (ticket
        # eff2fb9810de); the sender's raise under it folds into that same trouble, and still
        # lands if the receiver's own raise failed.
        receiver = body.get("original_addressee") or ""
        mark = testing_mark.mark_of(body)
        if mark is not None:
            self.emit("test_bounce_disposed", pointer=bounce_envelope.get("id"),
                      values={"trouble": body.get("trouble"), "test": mark["test"]})
            return {"handled": False, "reason": reason, "disposed": True}
        self.raise_trouble(
            body.get("trouble") or f"mail-{receiver}-bounced",
            why=bounce_envelope.get("why") or f"bounced: {reason}",
            detail={"sender": self.device_id, "receiver": receiver, "bounce": True,
                    "original_verb": original_verb,
                    "envelope": bounce_envelope.get("reply_to")})
        return {"handled": False, "reason": reason}

    @property
    def presence(self) -> str:
        return self._presence

    @property
    def running(self) -> bool:
        return self._presence == ONLINE

    @property
    def last_known(self) -> dict | None:
        return self._last_known

    def declared_contract(self) -> dict:
        """The device's static contract — verb names and pane kinds — readable without waking it.

        Default empty: a shim that declares no contract is honest (the device has not
        declared what it does yet). A concrete shim overrides to return its device's
        capabilities, so a caller can enumerate them from the always-on shim alone."""
        return {"verbs": [], "panes": []}

    def _capture_last_known(self) -> None:
        # THE SNAPSHOT IS THE CACHE (ticket b41b0c0fff0e): every `cairn <device> ...` is a
        # fresh process, so the only thing a cold query can answer from is this file. When the
        # device is awake its introspect() rides along; a stop keeps the last live reading
        # under presence OFFLINE, so "what it said last" survives "it is not running now".
        now = datetime.now(timezone.utc)
        record = {"presence": self._presence, "timestamp": now.isoformat()}
        if self._device is not None:
            try:
                record["introspect"] = self._device.introspect()
            except Exception as exc:  # noqa: BLE001
                record["introspect_absent"] = f"{type(exc).__name__}: {exc}"
        elif self._last_known and "introspect" in self._last_known:
            record["introspect"] = self._last_known["introspect"]
        self._last_known = record
        self._persist_last_known()

    def _last_known_home(self) -> str:
        """The instance-space name this shim remembers under: the rack folder whose charter
        declares ``device_id`` as its ``answers_as``, else ``device_id`` unchanged — the
        launcher's own rule (bin/cairn, the answers_as block). So dbproxy, answering as
        ``database``, keeps last_known under ``devices/dbproxy/`` and writes no alias-named dir
        (ticket c3d48108f9f4). Resolved once per shim: the rack read is one charter per folder."""
        home = getattr(self, "_last_known_home_name", None)
        if home is None:
            from cairn.tools.rack.rack import folder_of
            folder = folder_of(self.device_id)
            home = folder.name if folder is not None else self.device_id
            self._last_known_home_name = home
        return home

    def _last_known_path(self) -> Path:
        # Keyed by the folder (above), which for every shim but an aliased one is device_id —
        # the module-derived diagnostic_device is the same name for every real shim (measured
        # 2026-09-16) and None for a proof's throwaway subclass, which still needs somewhere
        # to remember.
        return instance_path(self._last_known_home(), self.diagnostic_instance) / "last_known.json"

    def _read_last_known(self) -> dict | None:
        """The last snapshot, read from the folder's address. A record standing at the old
        alias address (``devices/<answers_as>/<n>/``, where this shim wrote before ticket
        c3d48108f9f4) migrates home once: absent at the folder, it is read and written there
        through _persist_last_known; present at both, the folder's wins. Either way the alias
        file goes, and its ``<n>/`` and ``<alias>/`` dirs too if that leaves them empty —
        never an rmtree, so anything else standing there is left alone."""
        final = self._last_known_path()
        alias = instance_path(self.device_id, self.diagnostic_instance) / "last_known.json"
        record = self._read_record(final)
        if alias != final and alias.is_file():
            if record is None:
                record = self._read_record(alias)
                if record is None:
                    return None   # an unreadable stray is left where it stands, not destroyed
                self._persist_last_known(record)
            alias.unlink()
            for d in (alias.parent, alias.parent.parent):
                try:
                    d.rmdir()
                except OSError:
                    break
        return record

    @staticmethod
    def _read_record(path: Path) -> dict | None:
        try:
            return json.loads(path.read_text())
        except (OSError, ValueError):
            return None

    def _persist_last_known(self, record: dict | None = None) -> None:
        final = self._last_known_path()
        home = final.parent
        home.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix="last_known.json.", dir=str(home))
        try:
            with os.fdopen(fd, "w") as fh:
                json.dump(self._last_known if record is None else record, fh)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, final)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

    def _ensure_device(self) -> None:
        if self._presence != ONLINE:
            device = self._start_device()
            self._register(device)
            self._device = device
            self._presence = ONLINE
            self._capture_last_known()

    @staticmethod
    def _register(device) -> None:
        """REGISTRATION TIME (15d6a0ef9c11 clause 3): the one moment a device's declared
        vocabulary meets the root one. A declared VIEW named after a root view is refused —
        `status` and `settings` are every device's without declaring them, so a device that
        declares its own is two mouths for one word. A declared BUS VERB named after a root
        verb is refused unless its handler is the device's own ``_handle_<verb>`` — the base
        contract for that word (``show``/``get`` from BaseDevice) — so a device may keep or
        override the root meaning but never rebind the word to something else. A device that
        wakes to ``None`` registers nothing (it has declared nothing)."""
        if device is None:
            return
        views = device.declared_views() if callable(getattr(device, "declared_views", None)) else {}
        for view in views:
            root = canon(view, ROOT_VIEWS)
            if root is not None:
                raise RootVerbCollision(f"device view {root!r} collides with the root view")
        verbs = device.declared_verbs() if callable(getattr(device, "declared_verbs", None)) else {}
        for verb, handler in verbs.items():
            root = canon(verb, ROOT_VERBS)
            if root is None:
                continue
            if handler != getattr(device, f"_handle_{root}", None):
                raise RootVerbCollision(
                    f"device verb {root!r} collides with the root verb — {ROOT_VERB_SEMANTICS[root]}; "
                    f"a device keeps the root meaning through _handle_{root}, never rebinds the word")

    def _stop_device(self) -> None:
        """Put the device down — the other half of the process-manager role (ticket
        b41b0c0fff0e). Default: drop the in-process instance and read OFFLINE; the snapshot
        keeps the last live introspect so a cold query still has something honest to say. A
        shim whose device is a real process overrides this to stop it; none does today."""
        if self._presence != ONLINE:
            return
        self._device = None
        self._presence = OFFLINE
        self._capture_last_known()

    # --- the root verbs (ticket b41b0c0fff0e; vocabulary ruled 2026-09-06 on 15d6a0ef9c11) --

    def resolve(self, argv: list[str]) -> dict:
        """The ONE resolver for the ruled root verbs — list, show, get, stop, start, settings —
        and the `hot` modifier. Returns ``{"exit", "text", "data", "cached"}``; ``cli_main``
        below is the mouth that prints it. Devices declare views, panes and a
        ``_start_device``; this reads them and they override nothing here.

        COLD vs HOT is the whole meaning of the modifier: without ``hot`` a query answers from
        what the shim HOLDS (a live device if this process already woke one, else the
        instance's last_known.json snapshot) and starts nothing; with ``hot`` the device is
        woken through the shim's own lazy start and asked, and the answer becomes the next
        cold one. Nothing escapes: any error is exit 1 with its text (Law 7)."""
        try:
            return self._resolve(list(argv))
        except RootVerbCollision as exc:
            return {"exit": 2, "text": str(exc), "data": None, "cached": None}
        except Exception as exc:  # noqa: BLE001
            verb = argv[0] if argv else ""
            return {"exit": 1, "text": f"{self.device_id}: {verb} failed: {type(exc).__name__}: {exc}",
                    "data": None, "cached": None}

    def _bare(self) -> dict:
        """The answer to a bare ``cairn <device>`` — the one place a device changes it (ticket
        59f7456dd9f5). A device overrides THIS, never ``_resolve``: the root vocabulary is
        inherited whole by every roster shim (test_root_verb_vocabulary)."""
        dev = self.device_id
        return {"exit": 0, "text": f"device: {dev}\nclass:  cairn/devices/{dev}/", "data": None, "cached": None}

    def _scheduler_verb(self, argv: list[str]) -> dict:
        """``scheduler list|show|get [name]|set <name> --cadence C --verb V --why W``.

        list, show and get answer from schedule.json as written; set refuses a verb the device
        does not declare and a cadence that does not parse, naming each, and writes nothing
        then; otherwise it adds the entry (or replaces the one of that name) through the
        artifact door."""
        from cairn.tools.base import scheduler
        dev = self.device_id
        sub = canon(argv[0], SCHEDULER_VERBS) if argv else "list"
        if sub is None:
            return {"exit": 2, "text": f"cairn {dev} scheduler: no such verb {argv[0]!r} — "
                                       f"{' '.join(SCHEDULER_VERBS)}", "data": None, "cached": None}
        path = self._schedule_path()
        entries = scheduler.read_raw(path)
        rest = argv[1:]
        if sub == "set":
            return self._scheduler_set(path, entries, rest)
        if rest:
            entries = [e for e in entries if isinstance(e, dict) and e.get("name") == rest[0]]
            if not entries:
                return {"exit": 2, "text": f"cairn {dev} scheduler: no entry named {rest[0]!r}",
                        "data": None, "cached": None}
        data = {"path": str(path), "entries": entries}
        if sub == "get":
            return {"exit": 0, "text": json.dumps(entries, indent=1), "data": data, "cached": None}
        lines = [f"schedule: {path}"] if entries else [f"schedule: {path} — no entries"]
        for e in entries:
            if isinstance(e, dict):
                lines.append(f"  {e.get('name')}  {e.get('cadence')}  -> {e.get('verb')}  ({e.get('why')})")
            else:
                lines.append(f"  {e!r}")
        return {"exit": 0, "text": "\n".join(lines), "data": data, "cached": None}

    def _scheduler_set(self, path: Path, entries: list, argv: list[str]) -> dict:
        from cairn.tools.base import scheduler
        dev = self.device_id
        entry: dict = {"name": "", "cadence": "", "verb": "", "why": ""}
        lacks: list[str] = []
        i = 0
        while i < len(argv):
            a = argv[i]
            if a.startswith("--") and a[2:] in ("cadence", "verb", "why"):
                if i + 1 >= len(argv):
                    lacks.append(f"{a} needs a value")
                    break
                entry[a[2:]] = argv[i + 1]
                i += 2
            elif not entry["name"] and not a.startswith("--"):
                entry["name"] = a
                i += 1
            else:
                lacks.append(f"unexpected {a!r}")
                i += 1
        lacks += scheduler.validate_set(entry, self.declared_contract().get("verbs", []))
        if lacks:
            return {"exit": 2, "text": f"cairn {dev} scheduler set refused, nothing written:\n  "
                                       + "\n  ".join(lacks), "data": {"lacks": lacks}, "cached": None}
        kept = [e for e in entries if not (isinstance(e, dict) and e.get("name") == entry["name"])]
        replaced = len(kept) != len(entries)
        if replaced:
            at = next(n for n, e in enumerate(entries) if isinstance(e, dict) and e.get("name") == entry["name"])
            kept.insert(at, entry)
        else:
            kept.append(entry)
        scheduler.write_list(path, kept, why=f"cairn {dev} scheduler set {entry['name']}: {entry['why']}")
        return {"exit": 0, "text": f"{'replaced' if replaced else 'added'} {entry['name']}: "
                                   f"{entry['cadence']} -> {entry['verb']}",
                "data": {"path": str(path), "entry": entry}, "cached": None}

    def _resolve(self, argv: list[str]) -> dict:
        dev = self.device_id
        if not argv:
            return self._bare()
        if canon(argv[0], (HOT,)) is not None:
            return {"exit": 2, "text": "hot is a modifier, not a verb — put it after show, get or list",
                    "data": None, "cached": None}
        # The scheduler is a machine every device carries, not a root verb (outline 2.4.10):
        # `cairn <device> scheduler list|show|get|set` routes here and the vocabulary is unmoved.
        if canon(argv[0], (SCHEDULER,)) is not None:
            return self._scheduler_verb(argv[1:])
        verb = canon(argv[0], ROOT_VERBS)
        if verb is None:
            return {"exit": 2, "text": f"cairn {dev}: no such verb {argv[0]!r} — root verbs: {' '.join(ROOT_VERBS)}",
                    "data": None, "cached": None}
        if verb == "help":  # help IS list (2d6c1c36f3bd): one answer, two words
            verb = "list"
        rest = [a for a in argv[1:] if canon(a, (HOT,)) is None]
        hot = len(rest) != len(argv) - 1
        # --key value pairs after the view name are the view's arguments (ticket 35b92c5de7ef):
        # a bare --flag is 'true', '-' in a key folds to '_', values stay strings. A
        # parameterised read is never answered from last_known, so args imply hot.
        args: dict = {}
        if verb in ("show", "get") and len(rest) > 1:
            tokens, rest = rest[1:], rest[:1]
            i = 0
            while i < len(tokens):
                tok = tokens[i]
                if not tok.startswith("--") or len(tok) < 3:
                    return {"exit": 2, "text": f"cairn {dev}: {tok!r} is not an argument — "
                            f"arguments are --key value", "data": None, "cached": None}
                key = tok[2:].replace("-", "_")
                if i + 1 < len(tokens) and not tokens[i + 1].startswith("--"):
                    args[key], i = tokens[i + 1], i + 2
                else:
                    args[key], i = "true", i + 1
            hot = True

        if verb == "start":
            if self.running:
                return {"exit": 0, "text": f"{dev} already running", "data": None, "cached": False}
            self._ensure_device()
            return {"exit": 0, "text": f"started {dev}", "data": None, "cached": False}
        if verb == "stop":
            if not self.running:
                return {"exit": 0, "text": f"{dev} is not running", "data": None, "cached": False}
            self._stop_device()
            return {"exit": 0, "text": f"stopped {dev}", "data": None, "cached": False}

        if hot and not self.running:
            self._ensure_device()
        live = self.running
        snap = None if live else self._read_last_known()
        introspect = self._device.introspect() if live else (snap or {}).get("introspect")
        if live:
            self._capture_last_known()
            timestamp = self._last_known["timestamp"]
        else:
            timestamp = (snap or {}).get("timestamp")
        cached = not live

        if verb == "list":
            if live:
                views = list(self._device.declared_views())
                panes = [p.get("kind") for p in self._device.declared_panes()]
            else:
                contract = self.declared_contract()
                views = list(contract.get("views") or [])
                panes = list(contract.get("panes") or [])
            shortcuts = bin_shortcuts(self.device_id, None, self.diagnostic_instance)
            data = {"verbs": list(ROOT_VERBS), "views": list(ROOT_VIEWS) + views, "panes": panes,
                    "semantics": dict(ROOT_VERB_SEMANTICS), "shortcuts": shortcuts}
            lines = []
            for key in ("verbs", "views", "panes"):
                lines.append(f"{key}:")
                if data[key]:
                    lines.extend(f"  {name}" for name in data[key])
                else:
                    lines.append("  (none)")
            lines.extend(_semantics_and_shortcuts_lines(shortcuts))
            if cached:
                lines.append(f"(cold — the {dev} is not running; add hot for the device's own list)")
            return {"exit": 0, "text": "\n".join(lines), "data": data, "cached": cached}

        # show / get / settings resolve a VIEW
        if verb == "settings":
            what, rest = "settings", []
        elif not rest or not rest[0].strip():  # a launcher may hand an empty token through
            available = list(ROOT_VIEWS) + (list(self._device.declared_views()) if live else [])
            return {"exit": 2, "text": f"cairn {dev} {verb} <view> — views: {' '.join(available)}",
                    "data": None, "cached": cached}
        else:
            what = rest[0]
        # a view colliding with a root view cannot reach here: _register refused it at wake
        device_views = self._device.declared_views() if live else {}
        root = canon(what, ROOT_VIEWS)
        name = root or canon(what, device_views)
        if name is None:
            available = list(ROOT_VIEWS) + list(device_views)
            return {"exit": 2, "text": f"cairn {dev}: no view {what!r} — views: {' '.join(available)}",
                    "data": None, "cached": cached}
        refusal = view_args_refusal(name, (lambda: None) if root is not None else device_views[name], args)
        if refusal:
            return {"exit": 2, "text": f"cairn {dev}: {refusal}", "data": None, "cached": cached}
        if root is not None:
            if introspect is None:
                data = None
            elif root == "status":
                data = {"intention": introspect.get("intention"), "state": introspect.get("state")}
            else:
                data = introspect.get("settings")
        else:
            data = device_views[name](**args)

        if verb == "get":
            payload = {"device": dev, "view": name, "cached": cached, "timestamp": timestamp, "data": data}
            return {"exit": 0, "text": json.dumps(payload, default=str), "data": data, "cached": cached}
        # show (and bare settings)
        if name == "settings" and not data:
            return {"exit": 0, "text": "No settings", "data": data, "cached": cached}
        if data is None:
            return {"exit": 0, "text": "never run", "data": None, "cached": cached}
        if live:
            text = self._device._render_view(name, data)
        else:
            text = (f"cached {timestamp} — the {dev} is not running; add hot for live values\n"
                    + json.dumps(data, indent=2, default=str, ensure_ascii=False))
        return {"exit": 0, "text": text, "data": data, "cached": cached}

    def _start_device(self):
        """Wake the device (the heavier process) — the shim's process-manager role. A shim that
        receives mail must say how it starts its device; the default refuses loudly rather than
        silently doing nothing (CP1). Concrete shims instantiate (today) or spawn a real process
        (the filed process-model edge)."""
        raise NotImplementedError(
            f"shim for {self.device_id!r} received mail but declares no _start_device — a shim "
            f"that is delivered to must know how to wake its device"
        )


def cli_main(shim_cls, argv: list[str]) -> int:
    """The mouth every self-named launcher speaks through (ticket b41b0c0fff0e): resolve the
    line, print the text — stdout on 0, stderr otherwise — and hand back the exit code. One
    function, so `cairn tester show status hot` and `cairn cc show status hot` cannot differ in
    anything but the device.

    IT CONSTRUCTS NO SHIM (ticket 48519f4789b1 decision 6). The shim lives in the instance's
    one bus process, named by its address ``module:Class``, and the line is resolved there —
    a command no longer pays a private beat to wire a roster that dies with it (89.3s,
    measured 2026-09-06). A bus that cannot be reached is exit 1, said on stderr.

    THE ONE SHIM IT STILL BUILDS (decision 10): a class defined in ``__main__`` has no address
    another process can import, so the bus process cannot host it; it is resolved here, in
    the process that defined it. Every launcher's shim lives in a module, so only a proof's
    inline fixture takes this branch."""
    import sys

    if shim_cls.__module__ == "__main__":
        result = shim_cls().resolve(list(argv))
        stream = sys.stdout if result["exit"] == 0 else sys.stderr
        print(result["text"], file=stream)
        return int(result["exit"])
    from cairn.tools.bus_client.remote import RemoteBus, ensure_bus  # deferred: keep shim.py light

    try:
        ensure_bus()
        result = RemoteBus().verbs(f"{shim_cls.__module__}:{shim_cls.__name__}", list(argv))
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"{shim_cls.__name__}: the bus process did not answer — {type(exc).__name__}: {exc}",
              file=sys.stderr)
        return 1
    stream = sys.stdout if result["exit"] == 0 else sys.stderr
    print(result["text"], file=stream)
    return int(result["exit"])
