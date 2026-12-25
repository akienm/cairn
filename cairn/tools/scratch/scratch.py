"""Scratch — a throwaway directory a proof CANNOT leave behind.

THE STONE, IN ONE SENTENCE: ``scratch_dir(prefix)`` hands back a temp directory whose
removal is registered BY THE DOOR, not by the caller. There is no cleanup for a proof
author to forget, because there is no cleanup for a proof author to write.

MEASURED, 2026-08-03, and the measurement is why this is a door and not a convention:
thirty ``tempfile.mkdtemp`` call sites across twenty-five proof files, ZERO cleanup at any
of them, and no ``atexit`` anywhere in the repository. Two months of proof runs had left
**3581 leaked entries and 33M in /tmp** (swept the same day; /tmp went 3635 -> 54). Nobody
was careless. Thirty authors — all of them the same one — each wrote the obvious line, and
the obvious line leaks; the largest single prefix, 556 of them, belonged to a component
built THIS WEEK, so this was not old debt draining away. That is the
signature of policy: it binds only the callers who happen to remember it, and there is no
moment at which anyone is told. Law 4 — a rule that matters is enforced by physics.

AND THE SPELLING WAS NOT THE DEFECT. The first pass fixed thirty ``mkdtemp`` sites and the
corpus tooth guarding them grepped for ``mkdtemp`` — which missed a thirty-first leak
wearing a different spelling (``tempfile.gettempdir()`` in ``cairn/devices/recovery/proofs/test_bootstrap.py``,
one boot-log FILE per run, 18 of them standing). A tooth narrower than its own defect is
the hollow kind. The rule is therefore about the REACH, not the function name: a proof
touches the system temp directory only through this door. The three call sites that merely
NAMED a deliberately-nonexistent path came through it too — not because they leaked, but
so that no exemption exists to maintain and no one has to adjudicate which reach is
harmless (the exemption-roster pattern is what let a node through with no watch at all).

HOW IT WAS FOUND, recorded because the finding is worse than the leak: BY ACCIDENT, while
chasing an unrelated ``PermissionError`` in a different proof. Every scan Cairn owns —
``device_census``, ``import_map``, ``repo_truth``, ``call_sites`` — reads CLASS-SPACE,
because class-space is git and git is what we can see. Nothing observes the host. Garbage
accumulated for two months on the machine the system runs on and no feedback loop had an
eye pointed at it. The missing thing was not a check, it was an ADDRESS.
    -> CairnCommons/tickets/nothing-observes-the-host.json

WHY ATEXIT AND NOT A CONTEXT MANAGER. ``tempfile.TemporaryDirectory`` is already the
context-manager answer, and a proof that can use it should (``test_emission_gate`` does).
These thirty could not: they are module-level roots and helper-function returns, alive
across many teeth, with no single ``with`` block whose scope matches. ``atexit`` is the
scope that actually fits their lifetime — the run.

A KILLED RUN IS SWEPT BY THE NEXT ONE (ticket 4784351e4838). A run killed with SIGKILL
fires no atexit hook — the tester's timeout kills that way — and on 2026-10-08 /tmp held
1068 entries (1.7G of tmpfs) while a clean run left the count unchanged: the leak was the
killed runs, not the exiting ones. So every scratch name carries its owner's pid namespace
and pid behind a fixed marker, and each process's FIRST scratch call removes the marked
entries whose owner is dead in its own namespace (a worktree is also deregistered). No
supervisor watches a directory; the next process to ask is the sweep. An entry from another
pid namespace is never judged by its pid, and entries made before the marker existed carry
no owner and are not this door's to judge.
"""

from __future__ import annotations

import ast
import atexit
import shutil
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from cairn.tools.base.diagnostic import DiagnosticBase
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs


# THE MARK (ticket 4784351e4838): ``<prefix>scratch.<pid-namespace inode>-<pid>-<mkdtemp suffix>``.
# The name is the record — a tool holds no state of its own (Law 6).
_MARK = "scratch."
# A host with no pid namespaces (Windows) is one namespace: 0. Measured 2026-10-28 on akiendell,
# where reading /proc at import took the whole tester down before a tooth ran.
_NS = os.stat("/proc/self/ns/pid").st_ino if os.path.exists("/proc/self/ns/pid") else 0
_OWNED = re.compile(r"scratch\.(\d+)-(\d+)-[a-z0-9_]{8}$")


def _rmtree(path, **kw) -> None:
    """``shutil.rmtree``, except that on Windows a read-only entry (git writes its objects 0444)
    is made writable and retried instead of raising [WinError 5]. POSIX removal is unchanged."""
    if os.name != "nt":
        shutil.rmtree(path, **kw)
        return

    def _writable(func, p, exc):
        if isinstance(exc, FileNotFoundError):
            return
        os.chmod(p, 0o700)
        func(p)

    shutil.rmtree(path, onexc=_writable, **kw)
_swept = False


class ScratchPath(DiagnosticBase, type(Path())):
    """A scratch Path that still works as a with-block.

    Python 3.13 removed pathlib.Path.__enter__/__exit__ (since 3.9 they returned self and
    did nothing). 27 sealed with-sites in build_inspector's proofs hold a scratch path that
    way, so the door keeps the old contract. Entering removes nothing on exit: removal stays
    with the atexit sweep below, exactly as before.
    """

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None


# A PROOF RUNS INSIDE THE TESTER'S SEAL, HOWEVER IT IS INVOKED (ticket dda0e72b9c67, D5; outline
# 9.4.2.5.1, Q#101 answer (a)). MEASURED 2026-11-18 on akiendelllinux: the fixture device folders
# that landed in the live ~/.cairn/devices on 11-13 and 11-16 were written by BARE proof runs
# (`timeout 300 python3 $p`, `env PYTHONPATH=. python3 <bus proof>`) that no text gate saw. The
# door the fixture proofs already enter is this one, so the refusal stands here: one check, no
# spelling of the invocation enumerated. A run is the tester's when it carries the run's id
# (runs.ENV, one id per run, handed to every subject the tester runs) or the marker the
# sandbox that bound the instance swap sets (isolation.INSTANCE_SEAL_MARKER); both are read by
# name, since a tool reaches no device's code (RULE 1). The tester itself (hollow's worktrees) and
# the build inspector enter this door outside any run too, so what is refused is a PROOF's call: a
# frame on the stack whose file is a ``proofs/test_*.py``. A proof entered by no file (exec'd text,
# ``python3 -c``) is not seen here.
_RUN_ID_VAR = "CAIRN_TESTER_TEST_ID"
_SEAL_MARKER_VAR = "CAIRN_TESTER_INSTANCE_SEALED"
_PROOF_FILE = re.compile(r"(^|[\\/])proofs[\\/]test_[^\\/]+\.py$")


class OutsideTheSeal(RuntimeError):
    """A proof entered the scratch door outside the tester's seal — refused before anything is made."""


def _refuse_outside_the_seal() -> None:
    if os.environ.get(_RUN_ID_VAR) or os.environ.get(_SEAL_MARKER_VAR) == "1":
        return
    f = sys._getframe(1)
    while f is not None:
        path = f.f_code.co_filename
        if _PROOF_FILE.search(path):
            raise OutsideTheSeal(
                f"refused: the proof {path} entered the scratch door outside the tester's seal (no "
                f"{_RUN_ID_VAR}, no {_SEAL_MARKER_VAR}), where it would write the live ~/.cairn. Run "
                f"it through the tester: bin/cairn test --seal {path} (ticket dda0e72b9c67)")
        f = f.f_back


def _refuse_a_bare_proof_run_at_import() -> None:
    """A proofs/test_*.py run as a script outside the tester is told so the moment it imports this door.

    Ticket 45f6d7b749c3. The call-time refusal above fires only at a proof's first scratch call, after
    every line before it has run. The import is the earliest the run can be told it is bare. Only a
    frame whose globals name it ``__main__`` counts: a proof imported by the inspector, the hollow
    runner or another proof is not a run. The markers are the same two, read by name (RULE 1)."""
    if os.environ.get(_RUN_ID_VAR) or os.environ.get(_SEAL_MARKER_VAR) == "1":
        return
    f = sys._getframe(1)
    while f is not None:
        path = f.f_code.co_filename
        if f.f_globals.get("__name__") == "__main__" and _PROOF_FILE.search(path):
            sys.stderr.write(
                f"refused: the proof {path} was run bare, outside the tester's seal (no {_RUN_ID_VAR}, "
                f"no {_SEAL_MARKER_VAR}). Run it through the tester: bin/cairn test {path} "
                f"(ticket 45f6d7b749c3)\n")
            raise SystemExit(2)
        f = f.f_back


_refuse_a_bare_proof_run_at_import()


def scratch_dir(prefix: str) -> Path:
    """A temp directory removed when this process exits. The caller writes no cleanup.
    A proof's call outside the tester's seal is refused (``OutsideTheSeal``)."""
    _refuse_outside_the_seal()
    _sweep_once()
    d = ScratchPath(tempfile.mkdtemp(prefix=f"{prefix}{_MARK}{_NS}-{os.getpid()}-"))
    atexit.register(_sweep, d)
    return d


# WHAT STILL HOLDS A SCRATCH HOME (ticket bcd271c63764). MEASURED 2026-11-14 on
# akienyoga9i: 27 ground_loop pairs and 2 bus pairs were alive under testing-* scratch HOMEs whose
# proofs had exited hours earlier, each holding a ``*.lock`` inside its HOME (``run.lock``,
# ``bus.lock``), so every one of those HOMEs outlived its run and the sweep met them as
# [WinError 32]. Those proofs ran as plain ``python <proof>``, outside the tester's run_owned job
# (715d2205a2ec) — the standing rule until a ticket is cast — so the door that made the HOME ends
# what ran under it. THE RULE: a PYTHON process holding a file open under the directory being
# removed (a lock first, and then, measured the same day, the web server's log the ground_loop's
# children keep open), plus its parent when the parent runs the identical command line (the Windows
# venv launcher pair), each re-read immediately before it is ended so a reused pid is never killed.
# Never this process or its parent; never a non-python holder (an indexer or a scanner may hold a
# file for a moment and is not the run's), and on Windows never a service, Explorer or a critical
# process. Bounded to the one directory: a file held elsewhere is not this door's to judge.
_REAP_GRACE_S = 5.0
_REAP_ROUNDS = 6
_RM_SKIP = {3, 4, 1000}          # RmService, RmExplorer, RmCritical


def _nt_api():
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = w.HANDLE
    k.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    k.CloseHandle.argtypes = (w.HANDLE,)
    k.TerminateProcess.argtypes = (w.HANDLE, w.UINT)
    k.WaitForSingleObject.argtypes = (w.HANDLE, w.DWORD)
    k.GetProcessTimes.argtypes = (w.HANDLE,) + (ctypes.POINTER(w.FILETIME),) * 4
    nt = ctypes.WinDLL("ntdll")
    nt.NtQueryInformationProcess.argtypes = (w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.ULONG,
                                             ctypes.POINTER(w.ULONG))
    nt.NtQueryInformationProcess.restype = ctypes.c_long
    return ctypes, w, k, nt


def _nt_holders(paths: list[Path]) -> list[tuple[int, int]]:
    """(pid, creation FILETIME) of every process the Restart Manager names as holding any of paths."""
    if not paths:
        return []
    ctypes, w, _, _ = _nt_api()
    rm = ctypes.WinDLL("rstrtmgr")

    class _Unique(ctypes.Structure):
        _fields_ = [("pid", w.DWORD), ("start", w.FILETIME)]

    class _Info(ctypes.Structure):
        _fields_ = [("proc", _Unique), ("app", w.WCHAR * 256), ("svc", w.WCHAR * 64), ("type", w.DWORD),
                    ("status", w.ULONG), ("session", w.DWORD), ("restartable", w.BOOL)]

    h, key = w.DWORD(), ctypes.create_unicode_buffer(64)
    if rm.RmStartSession(ctypes.byref(h), 0, key) != 0:
        raise OSError("RmStartSession refused")
    try:
        arr = (w.LPCWSTR * len(paths))(*[str(p) for p in paths])
        if rm.RmRegisterResources(h, len(paths), arr, 0, None, 0, None) != 0:
            raise OSError("RmRegisterResources refused")
        need, n, why = w.UINT(0), w.UINT(0), w.DWORD()
        rc = rm.RmGetList(h, ctypes.byref(need), ctypes.byref(n), None, ctypes.byref(why))
        if rc not in (0, 234) or not need.value:       # 234: ERROR_MORE_DATA
            return []
        infos, n = (_Info * need.value)(), w.UINT(need.value)
        if rm.RmGetList(h, ctypes.byref(need), ctypes.byref(n), infos, ctypes.byref(why)) != 0:
            raise OSError("RmGetList refused")
        return [(i.proc.pid, (i.proc.start.dwHighDateTime << 32) | i.proc.start.dwLowDateTime)
                for i in infos[:n.value] if i.type not in _RM_SKIP]
    finally:
        rm.RmEndSession(h)


def _nt_read(h) -> tuple[int, str, int]:
    """(creation FILETIME, command line, parent pid) of an open process handle."""
    ctypes, w, k, nt = _nt_api()
    t = [w.FILETIME() for _ in range(4)]
    if not k.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
        raise OSError(ctypes.get_last_error(), "GetProcessTimes")
    created = (t[0].dwHighDateTime << 32) | t[0].dwLowDateTime
    size = w.ULONG(0)
    nt.NtQueryInformationProcess(h, 60, None, 0, ctypes.byref(size))      # ProcessCommandLineInformation
    buf = ctypes.create_string_buffer(max(size.value, 16))
    cmd = ""
    if nt.NtQueryInformationProcess(h, 60, buf, len(buf), ctypes.byref(size)) == 0:
        length = int.from_bytes(buf.raw[:2], "little")
        ptr = int.from_bytes(buf.raw[8:16], "little") if ctypes.sizeof(ctypes.c_void_p) == 8 \
            else int.from_bytes(buf.raw[4:8], "little")
        cmd = ctypes.wstring_at(ptr, length // 2)
    pbi = (ctypes.c_void_p * 6)()                                          # PROCESS_BASIC_INFORMATION
    parent = 0
    if nt.NtQueryInformationProcess(h, 0, pbi, ctypes.sizeof(pbi), None) == 0:
        parent = int(pbi[5] or 0)
    return created, cmd, parent


def _nt_end(pid: int, created: int | None, cmd: str | None) -> dict | None:
    """End pid if it is still the process that was found: same creation time when one is known,
    else the same command line. Returns what was ended, or None."""
    ctypes, w, k, _ = _nt_api()
    h = k.OpenProcess(0x1000 | 0x0001 | 0x00100000, False, pid)   # QUERY_LIMITED | TERMINATE | SYNCHRONIZE
    if not h:
        return None
    try:
        now_created, now_cmd, parent = _nt_read(h)
        if (created is not None and now_created != created) or (cmd is not None and now_cmd != cmd):
            return None
        if "python" not in now_cmd.lower():
            return None
        k.TerminateProcess(h, 1)
        k.WaitForSingleObject(h, int(_REAP_GRACE_S * 1000))
        return {"pid": pid, "parent": parent, "cmdline": now_cmd}
    finally:
        k.CloseHandle(h)


def _posix_holders(d: Path) -> list[tuple[int, int]]:
    """(pid, start ticks) of every process with an open fd, or its cwd, under d (Linux /proc)."""
    proc, me, root = Path("/proc"), os.getpid(), str(d).rstrip("/") + "/"
    if not proc.is_dir():
        return []
    found = []
    for p in proc.iterdir():
        if not p.name.isdigit() or int(p.name) == me:
            continue
        try:
            hit = (os.readlink(p / "cwd") + "/").startswith(root) or any(
                os.readlink(f).startswith(root) for f in (p / "fd").iterdir())
            if hit:
                found.append((int(p.name), int((p / "stat").read_text().rsplit(")", 1)[1].split()[19])))
        except (OSError, IndexError, ValueError):
            continue          # gone, or another user's: not ours to end
    return found


def _posix_read(pid: int) -> tuple[int, str, int]:
    p = Path("/proc", str(pid))
    rest = (p / "stat").read_text().rsplit(")", 1)[1].split()
    cmd = (p / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
    return int(rest[19]), cmd, int(rest[1])


def _posix_end(pid: int, start: int | None, cmd: str | None) -> dict | None:
    try:
        now_start, now_cmd, parent = _posix_read(pid)
        if (start is not None and now_start != start) or (cmd is not None and now_cmd != cmd):
            return None
        if "python" not in now_cmd.lower():
            return None
        os.kill(pid, signal.SIGTERM)
    except (OSError, IndexError, ValueError):
        return None
    deadline = time.monotonic() + _REAP_GRACE_S
    while time.monotonic() < deadline:
        try:
            if (Path("/proc", str(pid), "stat").read_text().rsplit(")", 1)[1].split()[0]) == "Z":
                break
        except OSError:
            break
        time.sleep(0.05)
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    return {"pid": pid, "parent": parent, "cmdline": now_cmd}


def _end_what_holds(d: Path) -> list[dict]:
    """End every python process holding a file under d, and its same-command-line parent. Says
    what it ended at the diagnostic surface (Law 7) and returns it. Never raises.

    REFUSES ANY DIRECTORY THAT IS NOT A SCRATCH DIR OF THIS NAMESPACE: d's own name must carry
    the mark scratch_dir minted (``_OWNED``, this ``_NS``). Today's two callers only ever pass
    such a dir, and this check is what keeps a future caller from turning the door into a
    process killer for an arbitrary path."""
    m = _OWNED.search(Path(d).name)
    if not m or int(m.group(1)) != _NS:
        print(f"scratch: refused to end what holds {d}: not a scratch dir of this namespace",
              file=sys.stderr)
        return []
    nt = os.name == "nt"
    spared = {os.getpid(), os.getppid()}
    ended = []
    try:
        holders = (_nt_holders([f for f in Path(d).rglob("*") if f.is_file()]) if nt
                   else _posix_holders(Path(d)))
        for pid, started in holders:
            if pid in spared:
                continue
            got = (_nt_end if nt else _posix_end)(pid, started, None)
            if not got:
                continue
            ended.append(got)
            par = got["parent"]
            if par and par not in spared:
                twin = (_nt_end if nt else _posix_end)(par, None, got["cmdline"])
                if twin:
                    ended.append(twin)
    except (OSError, ValueError) as e:
        print(f"scratch: could not read what holds {d}: {type(e).__name__}: {e}", file=sys.stderr)
    for e in ended:
        print(f"scratch: {d} outlived its run under pid {e['pid']} ({e['cmdline'][:160]}); ended it",
              file=sys.stderr)
    return ended


def _remove(d: Path) -> None:
    """``_rmtree(d)``, ending first whatever still holds a file under it. POSIX removes a held
    file without complaint, so there the holders are read before; Windows refuses with
    [WinError 32], so there the refusal is the signal: end what holds what is LEFT (rmtree has
    already removed the rest) and retry, a few rounds half a second apart, because an ended
    holder's children let go of the next file a moment later (measured: the web server's log).
    A refusal when this door has ended nothing is raised as it came."""
    if os.name != "nt":
        _end_what_holds(d)
        _rmtree(d)
        return
    ended_any = False
    for _ in range(_REAP_ROUNDS):
        try:
            _rmtree(d)
            return
        except PermissionError:
            if _end_what_holds(d):
                ended_any = True
            elif not ended_any:
                raise                  # nothing this door ended: the refusal is not ours to explain
            time.sleep(0.5)            # an ended holder's children let go a moment after it dies
    _rmtree(d)


def _sweep(d: Path) -> None:
    """Remove it, and SAY SO if it cannot be removed.

    A cleanup that fails silently is the leak wearing a hat — invisible accumulation was
    this defect's entire nature, so a sweep that quietly gives up would reproduce it with
    a clean conscience. It reports at the diagnostic surface and never raises: an
    exception escaping an atexit hook at interpreter shutdown buries the proof's own
    verdict under a teardown traceback, which trades one loud thing for a louder wrong
    thing (Law 7 — loud means legible).
    """
    try:
        _remove(d)
    except FileNotFoundError:
        pass                      # the proof cleaned up after itself — nothing to report
    except OSError as e:
        print(f"scratch: could not remove {d}: {type(e).__name__}: {e}", file=sys.stderr)


# THE VARIABLES GIT EXPORTS INTO A HOOK, WHICH A CHILD MUST NOT INHERIT WHEN IT MEANS A
# DIFFERENT REPOSITORY THAN ITS CALLER DID. Each pins some part of "which repo, which index" to
# the invoking process's answer, and ``git -C <root>`` does NOT override them — GIT_DIR wins.
_GIT_LOCATION_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX",
                      "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                      "GIT_ALTERNATE_OBJECT_DIRECTORIES")


def git_env() -> dict:
    """The caller's environment with git's repo-location variables removed.

    MEASURED, NOT REASONED (2026-09-09). ``test_hollow.py``'s standing seal was found RED —
    nine teeth failed in 0.75s, every one of them a tooth that makes a worktree — and the
    record had been written by the pre-commit hook's ``cairn test --reseal``. Reproduced in
    one line: ``GIT_INDEX_FILE=.git/index pytest ...`` turns those teeth from green into
    ``WorktreeUnavailable`` in 0.12s. The hook runs the reseal door, the door runs proofs as
    subprocesses, and they inherit.

    WHAT GIT ACTUALLY EXPORTS, from a real commit against a scratch repo whose hook dumps
    ``env | grep ^GIT_``: ``GIT_INDEX_FILE=.git/index`` and ``GIT_PREFIX=``, plus the author
    fields. NOT ``GIT_DIR`` — and that mattered, because the first version of this tooth
    guessed ``GIT_DIR``, set it ABSOLUTE, and went green against the unfixed door. The
    RELATIVE path is the defect: it resolves against whatever directory the child is in. The
    rest of the tuple below is guarded anyway — a variable git does not export today is a
    variable another git, or another caller, still can.

    THE DAMAGE IS WORSE THAN A FAILED RUN, which is why the scrub is here rather than in the
    hook. The reseal door does four things with a red — replaces the standing record, bounds a
    repair to the proof's current bytes, opens a ladder, files a trouble — so a commit that
    happened to stage the right file REPLACED A GREEN SEAL WITH A RED ONE and demanded a
    repair to a proof that was never broken. That is a record of truth contradicting the
    measurement (Law 7), manufactured by the machinery built to protect it.

    AND THE FIRST DIAGNOSIS WAS WRONG, which is why this docstring names the experiment. The
    obvious reading was ``index.lock``: a commit is in flight, so git must be locked. Holding
    ``.git/index.lock`` and re-running the tooth passes in 0.17s — ``git worktree add`` never
    wanted that lock. The plausible cause and the real one differed, and only running it told
    them apart (Law 3).

    IT IS PUBLIC, AND THAT WAS MEASURED TOO. The first fix scrubbed only the three calls
    below, on the reasoning that this is the sole door to a worktree — true, and not enough.
    Under the same hook environment four of ``test_hollow.py``'s teeth still failed, and the
    one that named itself was ``test_a_proof_declaring_no_tooth...``: it asserted one hollow
    file and got NONE. The cause is ``hollow._restore``, a ``git -C <worktree> checkout --``
    that silently no-ops against the caller's index — so the PREVIOUS file stays reverted, the
    next file's teeth red for a reason that has nothing to do with it, and a file that really
    is hollow is reported ``ok``. **A hollow read as green is the exact failure the whole verb
    exists to catch** (Law 8: a false green gets leaned on by a peer), manufactured inside the
    catcher. So every git call in the tester takes this env, not only the ones that make
    worktrees — ``git -C <root>`` is not a defence anywhere, because GIT_DIR outranks it
    everywhere. A caller who remembers to scrub is exactly the caller who forgets, which is
    why the scrub is a named import rather than a convention.

    NOT EVERY GIT CALL WANTS THIS, and the line is worth stating because it is easy to over-
    apply. A call that means "the repository I am pointing at" scrubs; a call that means "the
    index my caller is committing" must NOT. ``reseal.staged_files`` is the second kind and is
    deliberately left alone: under ``git commit -a`` git writes a TEMPORARY index and points
    ``GIT_INDEX_FILE`` at it, so the hook's staged set lives there and nowhere else — scrubbing
    would read the pre-``-a`` index and reseal the wrong proofs.
    """
    return {k: v for k, v in os.environ.items() if k not in _GIT_LOCATION_VARS}


# The variable home_env sets to the instance root of the box a scratch-HOME child was moved off.
BOX_INSTANCE_VAR = "CAIRN_SCRATCH_BOX_INSTANCE"


def home_env(home: str | Path, **extra: str) -> dict:
    """The caller's environment for a child given a scratch HOME: every ``CAIRN_BUS_*`` variable
    removed, ``HOME=home``, then the caller's ``extra`` applied last (ticket 3301915df481).

    MEASURED 2026-11-12 on akienasus: the session env carried
    ``CAIRN_BUS_HOME=akiendelllinux.local:7419``, and a proof built its child's env as
    ``dict(os.environ, HOME=scratch)``. The scratch-HOME child dialled the Dell's live bus, and a
    tooth red over the Dell's status while the Dell's own seal read it green. A scratch HOME is no
    isolation while the bus address rides an env var. Same shape as ``git_env``: a caller who
    remembers to scrub is the caller who forgets, so the scrub is a named import. A proof that
    wants a bus names it in ``extra`` (``CAIRN_BUS_HOME=...``), and that one survives.

    ``USERPROFILE=home`` beside HOME (ticket d95796cdfb9b). MEASURED 2026-11-13 on akiendell: on
    Windows ``Path.home()`` and ``expanduser('~')`` read USERPROFILE and ignore HOME, so a child
    given only HOME resolved the LIVE ``~/.cairn`` (address.py builds the instance root from
    ``Path.home()``), and a proof's fixture traces landed in the live librarian berth. POSIX
    ignores USERPROFILE, so there it is inert. It is set before ``extra``, so a caller's explicit
    USERPROFILE still wins.

    ``CAIRN_SCRATCH_BOX_INSTANCE`` names the instance root of the box the child was moved off
    (its caller's ``~/.cairn``; kept as-is when the caller is itself a scratch child, so it always
    names the real box). MEASURED 2026-11-13 on akiendell: with USERPROFILE moved,
    test_clearance.py's scratch-HOME ask red at its first connect with "5432 fe_sendauth: no
    password supplied", because db_domain's TCP route reads its passfile under the instance root
    and the scratch holds none. A credential the scratch does not hold is still the box's (the
    stance of fc4bb2062253): the child is told WHERE the box is, a path and never a secret, and
    the credential's owner decides what to read there.
    """
    _refuse_outside_the_seal()
    env = {k: v for k, v in os.environ.items() if not k.startswith("CAIRN_BUS_")}
    from cairn.tools.base.address import _INSTANCE  # address owns the spelling of the box's root
    env.setdefault(BOX_INSTANCE_VAR, str(_INSTANCE))
    env["HOME"] = str(home)
    env["USERPROFILE"] = str(home)
    env.update({k: str(v) for k, v in extra.items()})
    return env


def account_home() -> Path:
    """The account's own home, read where no environment variable reaches (ticket 0c2c3f53c2be):
    the password database on POSIX, the shell's profile folder (``SHGetKnownFolderPath``,
    FOLDERID_Profile) on Windows. Never HOME or USERPROFILE, which ``home_env`` points at a
    scratch folder. MEASURED 2026-11-13 on akiendell: with USERPROFILE and HOME both set to a
    fake folder, FOLDERID_Profile still answered ``C:\\Users\\akien``."""
    try:
        import pwd
    except ImportError:
        import ctypes
        import uuid
        raw = uuid.UUID("{5E6C858F-0E22-4760-9AFE-EA3317B67173}").bytes_le
        guid = (ctypes.c_byte * 16).from_buffer_copy(raw)
        out = ctypes.c_wchar_p()
        rc = ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None,
                                                         ctypes.byref(out))
        if rc != 0:
            raise OSError(f"SHGetKnownFolderPath(FOLDERID_Profile) answered {rc:#x}")
        try:
            return Path(out.value)
        finally:
            ctypes.windll.ole32.CoTaskMemFree(out)
    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def is_scratch_home() -> bool:
    """True when this process's home (``Path.home()``: HOME on POSIX, USERPROFILE on Windows)
    resolves anywhere but ``account_home()`` — the process was given a scratch HOME, as
    ``home_env`` gives one. A reader that lets its environment bend a gate's evidence asks this
    first, so the bend never reaches a live process (ticket 0c2c3f53c2be, guarding d2ecdb867bc9)."""
    return Path.home().resolve() != account_home().resolve()


def bare_temp_reach(root: str | Path) -> list[str]:
    """Every live line under ``root``'s ``proofs/test_*.py`` that reaches the system temp
    directory bare — ``mkdtemp`` or ``gettempdir`` — as ``'<relpath>:<line>: <stripped line>'``.

    It names no caller and exempts nothing: a consumer that must reach bare (a control group
    showing bare still leaks) drops its own lines from the result, in its own proof, out loud.
    The scan is public so each component holds its own proofs to the door (RULE 1); its first
    copy lived inline in one proof (e038544a9b60, after 3581 leaked entries were swept), and
    b4d39f3610f3 moved it here.

    gettempdir is here because the FIRST version grepped only for mkdtemp and missed a real
    leak of a different spelling — 18 boot-log FILES from cairn/devices/recovery/proofs/test_bootstrap.py,
    one per run. A scan narrower than its own defect is the hollow kind. Both reach the system
    temp dir; only the door may. The three sites that named a deliberately-NONEXISTENT path came
    through the door too, so there is no exemption to maintain and no judgement call about
    which reach is harmless.

    A call held in a STRING is a reach only where the string runs (b563bf636e5d): handed,
    itself or through any name bound to it, to a call that runs text or writes it where it can
    be run. A string nothing runs (a command a gate judges, a docstring, an assert message)
    is data, and is not named."""
    root = Path(root)
    out = []
    for py in sorted(root.rglob("proofs/test_*.py")):
        if "__pycache__" in py.parts:
            continue
        text = py.read_text(errors="replace")
        data = _data_string_spans(text)
        for n, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if any(not _inside(n, c, w, data) for c, w in _word_hits(line)):
                out.append(f"{py.relative_to(root).as_posix()}:{n}: {line.strip()}")
    return out


# b563bf636e5d: a temp-directory call held in a STRING reaches the temp dir only where the
# string runs. 008baf08f4d8 was a child script's text, written to a file a proof then ran;
# bin/proofs/test_delete_gate.py:187 was a measured shell command the delete gate only judges
# (2026-11-23: its one consumer is gate.verdict, and deletegate runs nothing it is given).
# So a string, or any name bound to it, counts when it is handed to a call that runs text or
# writes it where it can be run; a string that only reaches other calls, an assert, a return
# nobody runs, or a docstring is data. Everything outside a string counts as it always did.
_TEMP_WORDS = ("mkdtemp", "gettempdir")
_SINK_NAMES = frozenset({"exec", "eval", "compile", "system", "popen", "Popen", "run", "call",
                         "check_call", "check_output", "getoutput", "getstatusoutput"})
_SINK_ATTRS = _SINK_NAMES | frozenset({"write", "write_text", "write_bytes", "writelines",
                                       "run_path", "run_module", "create_subprocess_exec",
                                       "create_subprocess_shell", "execv", "execve", "execvp",
                                       "execvpe", "execl", "execle", "execlp", "execlpe",
                                       "spawnv", "spawnve", "spawnvp", "spawnl", "spawnlp",
                                       "startfile"})


def _word_hits(line: str) -> list[tuple[int, int]]:
    """(utf-8 byte column, byte length) of every temp word on the line — ast columns are bytes."""
    raw = line.encode("utf-8", "replace")
    hits = []
    for word in _TEMP_WORDS:
        w = word.encode()
        i = raw.find(w)
        while i != -1:
            hits.append((i, len(w)))
            i = raw.find(w, i + 1)
    return hits


def _inside(n: int, col: int, width: int, spans) -> bool:
    return any((sl, sc) <= (n, col) and (n, col + width) <= (el, ec) for sl, sc, el, ec in spans)


def _data_string_spans(text: str) -> list[tuple[int, int, int, int]]:
    """The spans of every string holding a temp word that reaches no call that runs it.
    A file that does not parse yields none, so every line of it reads as it always did:
    the scan errs loud, never quiet."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    parent: dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parent[child] = node
    local_sinks = {f.name for f in ast.walk(tree)
                   if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and any(isinstance(c, ast.Call) and _is_sink(c, frozenset()) for c in ast.walk(f))}
    loads: dict[str, list[ast.Name]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            loads.setdefault(node.id, []).append(node)
    spans = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr) or (
                isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes))
                and not isinstance(parent.get(node), ast.JoinedStr)):
            src = ast.get_source_segment(text, node) or ""
            if any(w in src for w in _TEMP_WORDS) and not _runs(node, parent, loads, local_sinks, set()):
                spans.append((node.lineno, node.col_offset, node.end_lineno, node.end_col_offset))
    return spans


def _is_sink(call: ast.Call, local_sinks) -> bool:
    f = call.func
    if isinstance(f, ast.Name):
        return f.id in _SINK_NAMES or f.id in local_sinks
    return isinstance(f, ast.Attribute) and f.attr in _SINK_ATTRS


def _runs(node, parent, loads, local_sinks, seen) -> bool:
    """Does the value at ``node`` reach a call that runs text? Followed upward through every
    expression that carries it, and across every name it is bound to. A binding this cannot
    follow (an attribute, a subscript, a global it cannot see) counts as running."""
    while True:
        up = parent.get(node)
        if up is None:
            return False
        if isinstance(up, ast.Call) and node is not up.func and _is_sink(up, local_sinks):
            return True
        if isinstance(up, ast.keyword):
            node = up
            continue
        if isinstance(up, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.NamedExpr)):
            targets = up.targets if isinstance(up, ast.Assign) else [up.target]
            return any(_bound_runs(t, parent, loads, local_sinks, seen) for t in targets)
        if isinstance(up, (ast.For, ast.AsyncFor, ast.comprehension)) and node is up.iter:
            if _bound_runs(up.target, parent, loads, local_sinks, seen):
                return True
            if isinstance(up, ast.comprehension):
                node = up
                continue
            return False
        if isinstance(up, (ast.withitem,)):
            return up.optional_vars is not None and _bound_runs(up.optional_vars, parent, loads, local_sinks, seen)
        if isinstance(up, ast.Return):
            fn = up
            while fn is not None and not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                fn = parent.get(fn)
            if fn is None or isinstance(fn, ast.Lambda):
                return True
            return any(_runs(n, parent, loads, local_sinks, seen) for n in loads.get(fn.name, []))
        if isinstance(up, (ast.Lambda, ast.arguments, ast.arg)):
            return True
        if isinstance(up, ast.stmt):
            return False
        node = up


def _bound_runs(target, parent, loads, local_sinks, seen) -> bool:
    if isinstance(target, ast.Name):
        if target.id in seen:
            return False
        seen.add(target.id)
        return any(_runs(n, parent, loads, local_sinks, seen) for n in loads.get(target.id, []))
    if isinstance(target, (ast.Tuple, ast.List)):
        return any(_bound_runs(t, parent, loads, local_sinks, seen) for t in target.elts)
    if isinstance(target, ast.Starred):
        return _bound_runs(target.value, parent, loads, local_sinks, seen)
    return True


_HOME_KEY = "HO" + "ME"   # spelled apart so a scan over this file does not read it as a HOME key


def _is_environ(node: ast.AST) -> bool:
    return (isinstance(node, ast.Attribute) and node.attr == "environ"
            and isinstance(node.value, ast.Name) and node.value.id == "os")


def _copies_environ(node: ast.AST) -> bool:
    """dict(os.environ ...), {**os.environ}, os.environ.copy(), or a comprehension over it."""
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Name) and f.id == "dict" and node.args and _is_environ(node.args[0]):
            return True
        if isinstance(f, ast.Attribute) and f.attr == "copy" and _is_environ(f.value):
            return True
    if isinstance(node, ast.Dict):
        return any(k is None and _is_environ(v) for k, v in zip(node.keys, node.values))
    if isinstance(node, ast.DictComp):
        it = node.generators[0].iter
        return (_is_environ(it) or (isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute)
                                    and _is_environ(it.func.value)))
    return False


def _sets_home(node: ast.AST) -> bool:
    if isinstance(node, ast.keyword) and node.arg == _HOME_KEY:
        return True
    if isinstance(node, ast.Dict):
        return any(isinstance(k, ast.Constant) and k.value == _HOME_KEY for k in node.keys)
    if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
        return isinstance(node.slice, ast.Constant) and node.slice.value == _HOME_KEY
    return False


def scratch_home_bypass(root: str | Path) -> list[str]:
    """Every function under ``root``'s ``proofs/test_*.py`` that copies ``os.environ`` and sets a
    HOME key by hand, as ``'<relpath>:<line> <function>'`` (ticket d95796cdfb9b).

    Such a function builds a scratch-HOME env around the door, so it misses whatever the door
    adds: the CAIRN_BUS_* scrub (3301915df481) and, on Windows, USERPROFILE. Measured 2026-11-13:
    18 files in 11 components did. Same stance as ``bare_temp_reach``: public, names no caller,
    exempts nothing, so each component holds its own proofs to the door (RULE 1). The predicates
    are the ones 3301915df481's proof first wrote for tools/base/proofs."""
    root = Path(root)
    out = []
    for py in sorted(root.rglob("proofs/test_*.py")):
        if "__pycache__" in py.parts:
            continue
        try:
            tree = ast.parse(py.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            out.append(f"{py.relative_to(root).as_posix()}:0 <unparseable>")
            continue
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            nodes = list(ast.walk(fn))
            if any(_copies_environ(n) for n in nodes) and any(_sets_home(n) for n in nodes):
                out.append(f"{py.relative_to(root).as_posix()}:{fn.lineno} {fn.name}")
    return out


def _owner_alive(pid: int) -> bool:
    """Is ``pid`` alive as read from this namespace — copied from isolation._pid_alive, not
    imported (RULE 1). Never ``os.kill`` on Windows: there signal 0 is CTRL_C_EVENT, and the
    probe would interrupt the very process it asks about."""
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return k32.GetLastError() == 5  # ERROR_ACCESS_DENIED: it exists, we may not look
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _sweep_dead_owners(tmp: str | None = None) -> list[str]:
    """Remove every marked scratch entry under the temp root whose owner is dead in THIS pid
    namespace, deregistering a worktree's registration too; return what was removed.

    Judges only what carries the mark and this namespace's inode: an unmarked entry, a live
    owner's entry and an entry from another namespace are never touched. Like ``_sweep``, it
    says so at the diagnostic surface and never raises.
    """
    root = Path(tmp or tempfile.gettempdir())
    try:
        entries = list(root.iterdir())
    except OSError:
        return []
    swept = []
    for entry in entries:
        try:
            m = _OWNED.search(entry.name)
            if not m or not entry.is_dir() or int(m.group(1)) != _NS:
                continue
            pid = int(m.group(2))
            if pid == os.getpid() or _owner_alive(pid):
                continue
            gitfile = entry / "worktree" / ".git"
            if gitfile.is_file():
                first = gitfile.read_text().splitlines()[0]
                if not first.startswith("gitdir:"):
                    raise ValueError(f"{gitfile} does not name a gitdir: {first!r}")
                gitdir = first[len("gitdir:"):].strip()
                _rmtree(entry)
                subprocess.run(["git", "--git-dir", str(Path(gitdir).parents[1]), "worktree", "prune"],
                               capture_output=True, text=True, env=git_env(), **windowless_kwargs())
            else:
                _remove(entry)
            swept.append(str(entry))
        except (OSError, ValueError, IndexError) as e:
            print(f"scratch: could not sweep {entry}: {type(e).__name__}: {e}", file=sys.stderr)
    return swept


def _sweep_once() -> None:
    """Sweep dead owners at this process's first scratch call — no clock, no daemon."""
    global _swept
    if _swept:
        return
    _swept = True
    _sweep_dead_owners()


def scratch_worktree(commit: str, *, repo_root: str | Path, prefix: str = "cairn-hollow-") -> Path:
    """A git worktree at ``commit``, removed AND DEREGISTERED when this process exits.

    The hollow verb (ticket d0f2b03952e3) needs a second copy of the repo it can revert files
    inside, because the alternative — reverting in the live tree and putting it back — leaves
    the operator's copy in a state he did not make the first time the run crashes between the
    two acts (Law 6: his tree is his).

    WHY THIS IS A DOOR HERE AND NOT A ``subprocess.run`` AT THE CALL SITE, and it is the same
    reason as ``scratch_dir`` above: a worktree leaks in TWO places, and the second one is
    invisible. ``shutil.rmtree`` removes the directory and leaves the registration behind in
    ``.git/worktrees``, so ``git worktree list`` goes on naming a path that is not there —
    the leak with a clean-looking tree. A caller who remembers the directory is exactly the
    caller who forgets the registration, which is what makes this physics rather than advice.

    THE SWEEP IS ``git worktree remove --force`` FIRST, because that is the one act that does
    both halves; ``prune`` afterwards is the belt for the case where the directory went away
    by some other hand and ``remove`` therefore refuses. Neither raises: an exception escaping
    an atexit hook buries the proof's verdict under a teardown traceback (see ``_sweep``).
    """
    _refuse_outside_the_seal()
    _sweep_once()
    repo_root = Path(repo_root).resolve()
    parent = Path(tempfile.mkdtemp(prefix=f"{prefix}{_MARK}{_NS}-{os.getpid()}-"))
    wt = parent / "worktree"
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "worktree", "add", "--detach", "--quiet", str(wt), commit],
        capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if proc.returncode != 0:
        _rmtree(parent, ignore_errors=True)
        raise WorktreeUnavailable(
            f"scratch_worktree: git worktree add failed for commit {commit!r} in {repo_root}: "
            f"{(proc.stderr or proc.stdout).strip()}")
    atexit.register(_sweep_worktree, repo_root, wt, parent)
    return wt


class WorktreeUnavailable(RuntimeError):
    """git could not make the worktree — said out loud, never worked around silently."""


def _sweep_worktree(repo_root: Path, wt: Path, parent: Path) -> None:
    """Remove the worktree AND its registration, and SAY SO if either half cannot be done."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_root), "worktree", "remove", "--force", str(wt)],
            capture_output=True, text=True, env=git_env(), **windowless_kwargs())
        if proc.returncode != 0:
            # The directory may already be gone by another hand; prune is what clears the
            # registration in that case, and it is a no-op when there is nothing stale.
            subprocess.run(["git", "-C", str(repo_root), "worktree", "prune"],
                           capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    except OSError as e:
        print(f"scratch: could not remove worktree {wt}: {type(e).__name__}: {e}", file=sys.stderr)
    try:
        _rmtree(parent)
    except FileNotFoundError:
        pass
    except OSError as e:
        print(f"scratch: could not remove {parent}: {type(e).__name__}: {e}", file=sys.stderr)


# FLEET SCRATCH, AND THE STRAYS UNDER AKIEN'S DIR (ticket d87f262cbb99). MEASURED 2026-12-17 on
# akiendelllinux: ~/.akien held 453,869 files, 451,587 under ~/.akien/temp, almost all CC-made
# build and worktree copies (fpx/<id>, wt-*, mktemp tmp.*). Akien's scratch dir had silently become
# the fleet's, and the census that walks it took 826 s against a 300 s budget. So fleet scratch
# has a berth of its own under the holder's tool state, and a cairn/CairnCommons copy found under
# ~/.akien is named (the probe) and, once its work is done, moved through the trash door, never
# deleted. Outline 17.21 (Akien, open-ed17398a38f8: "the scratch tool ticket stands and 17.21
# widens"): the users are the tester and the fleet sessions; what the door does not clean is swept
# after 24 h quiet.
_CHECKOUT_NAMES = ("cairn", "CairnCommons")
_STRAY_DEPTH = 4
_QUIET_S = 24 * 3600
_TRASH = Path(__file__).resolve().parents[3] / "bin" / "cmd" / "trash"


def fleet_scratch_root(home: str | Path | None = None) -> Path:
    """Where fleet scratch berths: the cc holder's scratch tool state, never ~/.akien."""
    base = Path(home) if home is not None else account_home()
    return base / ".cairn" / "devices" / "cc" / "0" / "tools" / "scratch" / "0" / "work"


def fleet_scratch(name: str, *, home: str | Path | None = None) -> Path:
    """A created dir for one piece of fleet work, ``<fleet_scratch_root>/<name>``. It is not removed
    at exit (fleet work outlives a process); what is left there is the holder's to sweep."""
    if not name or "/" in name or "\\" in name or name in (".", ".."):
        raise ValueError(f"fleet_scratch takes one plain name, got {name!r}")
    d = fleet_scratch_root(home) / name
    d.mkdir(parents=True, exist_ok=True)
    try:                                   # the creation event is the sweep's clock (outline 17.21)
        out = sweep_fleet_scratch(home, keep=(d,))
        for p, why in out["failed"]:
            print(f"scratch: could not sweep {p}: {why}", file=sys.stderr)
    except Exception as e:                 # a failed sweep never costs the caller its dir
        print(f"scratch: the fleet berth sweep failed: {type(e).__name__}: {e}", file=sys.stderr)
    return d


def _is_checkout(d: Path) -> bool:
    return d.name in _CHECKOUT_NAMES and (d / ".git").exists()


def stray_checkouts(root: str | Path, *, depth: int = _STRAY_DEPTH) -> list[Path]:
    """Each container under ``root`` (never root itself) that holds a cairn or CairnCommons git
    checkout (``.git`` a dir, or a file as a linked worktree has), the checkout at most ``depth``
    below root; outermost only, so nothing inside a named container is walked. Loose files and dirs
    without a checkout are never named. Symlinks are not followed."""
    root = Path(root)
    found: list[Path] = []

    def subdirs(d: Path) -> list[Path]:
        try:
            return sorted(e for e in d.iterdir() if not e.is_symlink() and e.is_dir())
        except OSError:
            return []

    def walk(d: Path, level: int) -> None:      # d sits ``level`` below root
        kids = subdirs(d)
        if level + 1 <= depth and any(_is_checkout(k) for k in kids):
            found.append(d)
            return
        if level + 1 < depth:
            for k in kids:
                if k.name != ".git":
                    walk(k, level + 1)

    for top in subdirs(root):
        walk(top, 1)
    return found


def _newest_change(d: Path, since: float) -> float:
    """The newest mtime under d, stopping as soon as one at or after ``since`` is met."""
    newest = 0.0
    for dirpath, dirnames, filenames in os.walk(d):
        for n in [""] + dirnames + filenames:
            try:
                m = os.lstat(os.path.join(dirpath, n) if n else dirpath).st_mtime
            except OSError:
                continue
            newest = max(newest, m)
            if newest >= since:
                return newest
    return newest


def _registered_worktrees() -> list[str]:
    """The linked worktrees the house repos know of, read from git. The two repos come from the
    one resolver (cairn.tools.base.address, ticket c7dc2ccdd9ad), never a spelled home path; from
    a linked worktree git still lists every worktree of the repo it belongs to."""
    from cairn.tools.base.address import resolve
    paths: list[str] = []
    for repo in (resolve("repo/"), resolve("commons/")):
        if not repo.is_dir():
            continue
        try:
            out = subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"],
                                 capture_output=True, text=True, env=git_env(), **windowless_kwargs())
        except OSError:
            continue
        paths += [ln[len("worktree "):] for ln in out.stdout.splitlines() if ln.startswith("worktree ")]
    return paths


def _trash(path: Path) -> None:
    subprocess.run([sys.executable, str(_TRASH), str(path)], check=True, capture_output=True,
                   text=True, **windowless_kwargs())


def sweep_strays(root: str | Path, *, worktrees=None, trash=None, now: float | None = None) -> dict:
    """Move through the trash door every stray under ``root`` whose work is done, and name the rest.

    A stray (``stray_checkouts``) is LEFT, with its reason, when a process holds it (an open file or
    its cwd under it), when it holds a registered worktree, when anything in it changed within 24 h,
    or when it holds anything besides cairn/CairnCommons checkouts (a container that is someone's
    folder is never moved whole). Every other is moved by ``trash`` (default: bin/cmd/trash, the
    recoverable delete). Nothing is deleted here. Returns ``{moved: [...], left: [[path, why], ...]}``."""
    now = time.time() if now is None else now
    wts = [Path(w).resolve() for w in (_registered_worktrees() if worktrees is None else worktrees)]
    trash = _trash if trash is None else trash
    moved: list[str] = []
    left: list[list[str]] = []
    for d in stray_checkouts(root):
        others = sorted(e.name for e in d.iterdir() if e.name not in _CHECKOUT_NAMES)
        why = (f"it holds more than a checkout: {', '.join(others[:5])}" if others
               else _why_left(d, wts, now))
        if why is None:
            trash(d)
            moved.append(str(d))
            continue
        left.append([str(d), why])
    return {"moved": moved, "left": left}


def _why_left(d: Path, wts: list[Path], now: float) -> str | None:
    """Why a quiet-sweep candidate stays, or None when its work is done and it may be moved."""
    r = d.resolve()
    if os.name == "nt":
        return "who holds it is not read on Windows"
    if _posix_holders(d):
        return "a process holds it"
    if any(w == r or r in w.parents for w in wts):
        return "it holds a registered worktree"
    if _newest_change(d, now - _QUIET_S) >= now - _QUIET_S:
        return "it changed within 24h"
    return None


def sweep_fleet_scratch(home: str | Path | None = None, *, keep=(), worktrees=None, trash=None,
                        now: float | None = None) -> dict:
    """Move through the trash door every top-level dir in the fleet berth whose work is done.

    The berth is the fleet's own (``fleet_scratch_root``), so every dir there is a candidate, a git
    checkout or not: MEASURED 2026-12-24, six bench trees with no ``.git`` stood there unswept for
    over 24 h. A dir is LEFT, with its reason, when a process holds it, when it holds a registered
    worktree, or when anything in it changed within 24 h; a dir in ``keep`` and a loose file are
    never touched. One dir's failed move is named in ``failed`` and the sweep goes on. Nothing is
    deleted here. Returns ``{moved: [...], left: [[path, why], ...], failed: [[path, why], ...]}``."""
    now = time.time() if now is None else now
    root = fleet_scratch_root(home)
    out: dict = {"moved": [], "left": [], "failed": []}
    try:
        dirs = sorted(e for e in root.iterdir() if not e.is_symlink() and e.is_dir())
    except OSError:
        return out
    kept = {Path(k).resolve() for k in keep}
    dirs = [d for d in dirs if d.resolve() not in kept]
    if not dirs:
        return out
    wts = [Path(w).resolve() for w in (_registered_worktrees() if worktrees is None else worktrees)]
    trash = _trash if trash is None else trash
    for d in dirs:
        why = _why_left(d, wts, now)
        if why is not None:
            out["left"].append([str(d), why])
            continue
        try:
            trash(d)
        except (OSError, subprocess.CalledProcessError) as e:
            out["failed"].append([str(d), f"{type(e).__name__}: {e}"])
            continue
        out["moved"].append(str(d))
    return out
