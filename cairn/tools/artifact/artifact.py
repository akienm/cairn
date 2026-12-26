"""artifact — the one door a record of truth changes through, and the journal of who came.

Ticket 30531f6e1c5d; ruling 2026-09-13-records-of-truth-change-only-through-the-artifact-door.

THE LIVED SYMPTOM. Ticket 481221f45884 stood at ``[PROVED]`` with no crossing in the harbor
journal: its cursor had been moved by hand (commit 42e3db0, 2026-09-10), and nothing in the
system could say so until a reader compared two records by eye. "Records go through their
door" was a memory and a paragraph; 145 code sites in 69 files wrote record paths with
``write_text`` (census 2026-09-13). Akien: *"we have to build a machine that you must use to
update .artifacts and the job of the machine will be in part to assure that a hand edits
only happen with an explicit from me to allow that."*

WHO IS KERNEL TRUTH; WHY IS TESTIMONY. Every write journals its caller's CLASS read from the
process's cgroup ancestry (``cairn.tools.cgroup``) — a gate under a ``cairn-*.service``
unit, CC under the ``superclaude-<pid>.scope`` the launcher puts every session in, Akien at a
desktop-app or login-session scope. A caller cannot forge that from inside its own process.
The call stack Akien asked for is journaled BESIDE it as provenance — which gate, which
line — and is never used to decide trust, because a stack is a claim the caller makes and
three lines of Python could make any claim.

THE JOURNAL'S NEWEST LINE PER PATH LIVES IN THE REPO beside the records it describes: one
``.artifact-journal.jsonl`` per root, each line carrying the sha256 of the record before and
after and the sha256 of its own body. Every entry also goes to a trail of one file per UTC day
under the logs root, which the logs sweep forgets at 30 days (ticket b15da5656579; Akien,
2026-11-16: "the latest entry remains in cairn commons, and everything else broken into...
per day? per week? inside of our .cairn/logs folder"). The pre-commit check (``check_staged``) refuses
to commit any record whose STAGED bytes are not the journal's last ``sha_after`` for that
path — catching a hand edit, a git surgery, CC and Akien alike at the one point everything
passes. A record edited by hand is not forbidden; it is PARKED (``park_hand_edit``) and
waits for Akien's words, and his approval is itself measured: ``approve`` refuses a caller
whose class is not ``akien``.

A TOOL, NOT AN OWNER (Law 6). The door gates nothing at its own address: the journal is the
record repo's state, owned by whoever owns that repo's records, and every per-class door
(the validation store, the history append, the trouble device, the ruling intake, the skill
doors) keeps its own verb and calls this to do the write. A proof hands the door a scratch
world through ``set_diagnostic_roots`` — the same seam every device offers — so its fixture
records never touch the live journals.

WHAT IS NOT CLAIMED. The pre-commit check and the PreToolUse gate are policy a process can
bypass (``git commit --no-verify``; a session with hooks off). The physics — the record roots
owned by a second unix user with this door the only path through the sudo relay — is the
ticket's owed_physics, named and not paid here.
"""

from __future__ import annotations

import contextlib
import fnmatch
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import threading
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path

if os.name == "nt":       # no fcntl on Windows: a 1-byte msvcrt lock plays flock (dies with the process too)
    import msvcrt
else:
    import fcntl

from cairn.tools.cgroup.cgroup import cgroup_of
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs  # noqa: E402

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[2]
_JURISDICTION = _HERE / "jurisdiction.json"

VERBS = ("genesis", "cast", "append", "compile", "seal", "raise", "clear", "ruling", "slate", "question", "answer",
         "idea", "charter", "phase", "hand-edit", "rename", "remove", "bulk", "write",
         # ``rehearse`` joined 2026-09-15 (ticket cf80bdb57205): a rehearsal record — the cheapest
         # reader's converged build tree over a ticket, under CairnCommons/rehearsals/.
         "rehearse",
         # ``outline_check`` joined 2026-10-26 (ticket 6541ccd1594c): one read of a ticket beside
         # the component outline, under CairnCommons/outline_checks/.
         "outline_check",
         # ``certify`` joined 2026-10-28 (ticket 5dc4d8a0b4d2): a certificate, under
         # CairnCommons/certificates/, which only TransitionGate.certify writes.
         "certify")

# Caller classes, and the cgroup leaf that MEASURES each. ``akien`` is a desktop-app scope
# (Konsole, Kate, ...) or a logind session scope (a tty or ssh login): a hand at a terminal.
# Measured 2026-09-13 on this host: cairn-web-server.service, superclaude-2132130.scope,
# app-org.kde.konsole-….scope on /dev/pts/N.
_GATE = re.compile(r"^cairn-[^/]+\.service$")
_CC = re.compile(r"^superclaude-\d+\.scope$")
_AKIEN = re.compile(r"^(?:app-[^/]+|session-[^/]+)\.scope$")

CALLER_CLASSES = ("gate", "cc", "akien", "unknown")

_diagnostic_roots: dict[str, Path] | None = None
# Keys of a diagnostic world that are not roots: where the parks and the trail go instead.
_SEAMS = ("parked", "trail")


class Refused(Exception):
    """The door said no, and the message carries the way through (Law 7)."""


class JournalLineOrphaned(OSError):
    """The record landed but git replaced the journal under the append: the line went to a file
    no longer at the path. The entry is parked, never dropped (ticket 0f8aefbba1d0)."""


# ---------------------------------------------------------------------------
# WORLD: which roots, which records


def set_diagnostic_roots(roots: dict[str, Path] | None) -> None:
    """Point the door at a different WORLD — the temp-tree seam every device offers.

    ``roots`` maps a root NAME to a directory; ``None`` restores the live pair. A scratch
    root is judged by the jurisdiction rules of the live root with the same name, so a
    proof exercises the real predicate over a fixture tree instead of a substitute one."""
    global _diagnostic_roots
    _diagnostic_roots = None if roots is None else {k: Path(v).resolve() for k, v in roots.items()}


def jurisdiction() -> dict:
    return json.loads(_JURISDICTION.read_text(encoding="utf-8"))


def roots() -> dict[str, Path]:
    """Root name → directory, live or diagnostic. Only names the jurisdiction declares.

    ``CAIRN_ARTIFACT_ROOTS`` (a JSON object name → dir) is the same seam for a SUBPROCESS —
    the pre-commit hook a proof fires inside a scratch clone cannot be handed a Python
    call, so it is handed the environment."""
    if _diagnostic_roots is not None:
        return {k: v for k, v in _diagnostic_roots.items() if k not in _SEAMS}
    env = os.environ.get("CAIRN_ARTIFACT_ROOTS")
    if env:
        return {k: Path(v).resolve() for k, v in json.loads(env).items() if k not in _SEAMS}
    return {"cairn": _REPO, "CairnCommons": _REPO.parent / "CairnCommons"}


def root_name_of(path: str | os.PathLike) -> str:
    """Which declared root a directory IS (the hook asks this of its own toplevel)."""
    p = Path(path).resolve()
    for name, root in roots().items():
        if root == p:
            return name
    raise Refused(f"{p} is not a declared record root ({', '.join(roots())}) — nothing to check")


def _rule_matches(rule: dict, rel: Path) -> bool:
    if not fnmatch.fnmatchcase(rel.name, rule.get("name", "*")):
        return False
    if "under" in rule:
        return rel.parent.as_posix() == rule["under"]
    if "parent" in rule:
        return rel.parent.name == rule["parent"]
    return True


def locate(path: str | os.PathLike) -> tuple[str, Path, Path] | None:
    """``(root name, root dir, repo-relative path)`` when ``path`` is a record of truth in a
    known root; ``None`` when it is outside the door's jurisdiction. A None is a real answer:
    the door still writes such a file, it just does not journal it."""
    p = Path(path)
    p = (p if p.is_absolute() else Path.cwd() / p).resolve()
    rules = jurisdiction()["roots"]
    for name, root in roots().items():
        try:
            # Against the RESOLVED root: ``p`` is resolved, so a root reached through a symlink
            # (hollow links the commons beside its worktree, ticket 19193ff1e41e) must be too, or
            # every record under it locates as None (ticket 47995fff1c32).
            rel = p.relative_to(Path(root).resolve())
        except ValueError:
            continue
        for rule in rules.get(name, {}).get("records", []):
            if _rule_matches(rule, rel):
                return name, root, rel
        return None
    return None


def journal_path(root: Path) -> Path:
    return root / jurisdiction()["journal"]


# ---------------------------------------------------------------------------
# WHO: the caller, measured


def classify(cgroup: str | None) -> dict:
    """The caller class from a cgroup path. Pure, so a proof can pin it over text.

    The segments are walked from the leaf outward and the innermost class-naming one
    decides, so a scope a terminal nests per tab (Konsole's ``tab(N).scope``) reads as
    the terminal that holds it (ticket b63f5bbbef89)."""
    for seg in reversed((cgroup or "").rstrip("/").split("/")):
        for cls, pat in (("gate", _GATE), ("cc", _CC), ("akien", _AKIEN)):
            if pat.match(seg):
                return {"class": cls, "cgroup": cgroup, "unit": seg}
    return {"class": "unknown", "cgroup": cgroup, "unit": None}


def _windows_processes() -> dict[int, tuple[int, str]]:
    """``{pid: (ppid, name)}`` from one Toolhelp snapshot — where there is no /proc to read
    (Windows; ticket 328cdd9dd9c7). The name drops its ``.exe`` so it reads as a comm does
    (``sshd.exe`` is ``sshd``). Empty when the snapshot cannot be taken."""
    import ctypes
    from ctypes import wintypes as W

    class _Entry(ctypes.Structure):
        _fields_ = [("dwSize", W.DWORD), ("cntUsage", W.DWORD), ("th32ProcessID", W.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", W.DWORD),
                    ("cntThreads", W.DWORD), ("th32ParentProcessID", W.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", W.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = W.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = (W.DWORD, W.DWORD)
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = (W.HANDLE, ctypes.POINTER(_Entry))
    k32.CloseHandle.argtypes = (W.HANDLE,)
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if not snap or snap == W.HANDLE(-1).value:
        return {}
    out: dict[int, tuple[int, str]] = {}
    try:
        e = _Entry()
        e.dwSize = ctypes.sizeof(_Entry)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            name = e.szExeFile
            out[int(e.th32ProcessID)] = (int(e.th32ParentProcessID),
                                         name[:-4] if name.lower().endswith(".exe") else name)
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def _ppid(pid: int) -> int | None:
    """The parent pid from /proc/<pid>/stat — the field after the ')' that ends the comm;
    from a process snapshot where there is no /proc (Windows)."""
    if os.name == "nt":
        row = _windows_processes().get(int(pid))
        return row[0] if row else None
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return None
    try:
        return int(raw.rsplit(")", 1)[1].split()[1])
    except (IndexError, ValueError):
        return None


# A LOGIN OVER SSH (outline 17.2.2, Q#115). Measured 2026-11-18 on akiendelllinux: an ssh login's
# shell sits in session-<n>.scope, which classify() reads as akien, and its parent is sshd-session
# (OpenSSH 10; older OpenSSH names the per-connection child sshd). CC from another box logs in with
# the same key Akien's ssh would use, so until CC has its own key, an sshd ancestor is a caller
# approve refuses, Akien's included. The listener (also sshd) is never an ancestor of a local shell.
_SSHD = ("sshd-session", "sshd")


def _comm(pid: int) -> str | None:
    """The process name from /proc/<pid>/comm, or None when it cannot be read; from a process
    snapshot where there is no /proc (Windows)."""
    if os.name == "nt":
        row = _windows_processes().get(int(pid))
        return row[1] if row else None
    try:
        return Path(f"/proc/{pid}/comm").read_text().strip()
    except OSError:
        return None


def ancestry(pid: int | None = None, limit: int = 64) -> list[dict]:
    """``[{pid, cgroup, class, comm}]`` from this process up to pid 1 — the process tree the
    kernel keeps. Measured 2026-09-13: ``systemd-run --user --scope`` moves a child into a
    fresh scope but does NOT reparent it, so a CC session that spawns an ``app-*.scope`` to
    look like a hand at a terminal still has the claude process — in its superclaude
    scope — as an ancestor. The one escape (a scope AND a daemonising double-fork, which
    reparents to systemd) is two deliberate steps, and is the ticket's owed physics."""
    pid = os.getpid() if pid is None else int(pid)
    out, seen = [], set()
    while pid and pid > 1 and pid not in seen and len(out) < limit:
        seen.add(pid)
        cg = cgroup_of(pid)
        out.append({"pid": pid, "cgroup": cg, "class": classify(cg)["class"], "comm": _comm(pid)})
        pid = _ppid(pid)
    return out


def _env(name: str) -> str:
    """One environment variable, empty when unset: the one place caller() reads the environment (8a53046951bb)."""
    return os.environ.get(name) or ""


def caller() -> dict:
    """This process's caller record — kernel truth, read now, never cached.

    The class is decided over the ANCESTRY, not the leaf alone: a ``cc`` anywhere up the
    tree makes the caller cc, because a process CC started is CC's hand whatever scope it
    sits in; otherwise the leaf decides. The chain rides the entry so a reader can see
    how the class was reached. The environment then names whose hand it is, and can never
    turn a measured cc into akien (ticket 8a53046951bb)."""
    chain = ancestry()
    me = classify(chain[0]["cgroup"] if chain else cgroup_of("self"))
    if me["class"] != "cc" and any(a["class"] == "cc" for a in chain[1:]):
        cc = next(a for a in chain[1:] if a["class"] == "cc")
        me = {"class": "cc", "cgroup": me["cgroup"], "unit": classify(cc["cgroup"])["unit"],
              "via_ancestor": cc["pid"]}
    # WHOSE TERMINAL IT IS (8a53046951bb). Akien 2026-10-13: "if CAIRN_USER is set, then it's
    # you... if it's not, then it's me." CC evidence (a cc up the tree, CAIRN_USER, CLAUDECODE)
    # always wins: CC's shells snapshot ~/.bashrc and so carry CAIRN_OPERATOR=Akien too.
    if me["class"] == "cc":
        me["who"] = _env("CAIRN_USER") or "cc"
    elif _env("CAIRN_USER") or _env("CLAUDECODE"):
        me.update({"class": "cc", "who": _env("CAIRN_USER") or "cc", "via": "env"})
    elif me["class"] == "akien":
        me["who"] = _env("CAIRN_OPERATOR") or "akien"
    elif me["class"] == "unknown" and _env("CAIRN_OPERATOR"):
        me.update({"class": "akien", "who": _env("CAIRN_OPERATOR"), "via": "env"})
    elif me["class"] == "gate":
        me["who"] = "gate"
    else:
        me["who"] = None
    me["ancestry"] = [f"{a['pid']}:{(a['cgroup'] or '').rsplit('/', 1)[-1]}" for a in chain]
    ssh = next((a["pid"] for a in chain if a.get("comm") in _SSHD), None)
    if ssh:
        me["ssh"] = ssh       # only when found: a local caller's journal entry keeps its shape
    return me


def _stack(limit: int = 6) -> list[str]:
    """The frames above the door, innermost first — the WHY, as testimony."""
    out = []
    for fr in reversed(traceback.extract_stack()):
        if Path(fr.filename).resolve().parent == _HERE:
            continue
        out.append(f"{fr.filename}:{fr.lineno}:{fr.name}")
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# THE JOURNAL


def _sha(data: bytes | None) -> str:
    return "absent" if data is None else hashlib.sha256(data).hexdigest()


def _entry_sha(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "entry"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def read_journal(root: Path) -> list[dict]:
    """The index: one line per record path, its newest entry, in write order (ticket
    b15da5656579). Every entry ever written is in the trail (``read_trail``) for 30 days."""
    jp = journal_path(root)
    if not jp.exists():
        return []
    entries = []
    for n, line in enumerate(jp.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise Refused(f"{jp}:{n} is not a journal entry ({exc}) — the journal is a record "
                          f"of truth and a broken line is a finding, not a line to skip")
    return entries


def last_sha(entries: list[dict], rel: str) -> str | None:
    """The journal's last ``sha_after`` for ``rel``, or None when it was never journaled."""
    for e in reversed(entries):
        if e.get("path") == rel:
            return e.get("sha_after")
    return None


def stands_at(root: Path, rel: str | os.PathLike, sha: str | None) -> bool:
    """Does the record at ``root/rel`` stand at the journal's ``sha``? THE ONE ANSWER every
    reader of a working copy asks (ticket af444251c762).

    It stands when its working bytes hash to ``sha``, or when the difference is only git's
    checkout rendering: the working bytes hold CRLF, their CRLF->LF form hashes to ``sha``,
    and git's own clean filter (``hash-object --path``, which writes nothing) stages the
    working copy as exactly that form. Measured 2026-12-08 on akienlivingroom: under
    core.autocrlf=true a pull --rebase re-checked a certificate out CRLF while its committed
    blob hashed to the journal's sha_after, and every door that hashed the working copy
    called it 'changed around the door'. Git is asked rather than HEAD read, because the
    commons machine commits records HEAD does not hold yet, and an --autostash pop renders
    those too. A CRLF copy git would commit as CRLF (autocrlf off) still does not stand, and
    any git failure answers False: a record of truth never passes on a doubt (Law 7)."""
    rel = Path(rel)
    p = Path(root) / rel
    data = p.read_bytes() if p.is_file() else None
    if _sha(data) == sha:
        return True
    if data is None or b"\r\n" not in data:
        return False
    clean = data.replace(b"\r\n", b"\n")
    if _sha(clean) != sha:
        return False
    try:
        staged = _git(Path(root), "hash-object", f"--path={rel.as_posix()}", "--", str(p)).strip()
        plain = subprocess.run(["git", "-C", str(root), "hash-object", "--no-filters", "--stdin"],
                               input=clean, check=True, capture_output=True,
                               **windowless_kwargs()).stdout.strip()
    except (subprocess.CalledProcessError, OSError):
        return False
    return bool(staged) and staged == plain


def verify_journal(root: Path) -> list[str]:
    """Every fault in the index, none swallowed (ticket b15da5656579): a line that does not
    parse, a line whose ``entry`` is not the sha of its body, and a path with more than one
    line. The index's git history is its tamper record; the chain it replaces is gone."""
    jp = journal_path(root)
    if not jp.exists():
        return []
    faults: list[str] = []
    seen: dict[str, list[int]] = {}
    for n, line in enumerate(jp.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError as exc:
            faults.append(f"line {n}: not a journal entry ({exc})")
            continue
        path = e.get("path")
        want = _entry_sha(e)
        if e.get("entry") != want:
            faults.append(f"line {n} ({path}): entry sha {e.get('entry')!r} does not match its body ({want})")
        seen.setdefault(path, []).append(n)
    for path, ns in seen.items():
        if len(ns) > 1:
            faults.append(f"{path}: {len(ns)} lines (lines {', '.join(map(str, ns[:5]))}) — the index holds "
                          f"one line per path; an unmigrated journal is fixed by "
                          f"`cairn artifact migrate <root> --why '...'`")
    return faults


def _newest_per_path(entries: list[dict]) -> list[dict]:
    """One entry per path, the last that path's lines name, in the order of those last lines."""
    last: dict[str, tuple[int, dict]] = {}
    for i, e in enumerate(entries):
        last[e.get("path")] = (i, e)
    return [e for _, e in sorted(last.values(), key=lambda x: x[0])]


def _line(entry: dict) -> str:
    return json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n"


def _parse_journal(blob: bytes, side: str) -> list[dict]:
    out = []
    for n, line in enumerate(blob.decode("utf-8").splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise Refused(f"{side} journal line {n} is not an entry ({exc})")
    return out


def merge_journals(ours: bytes, theirs: bytes) -> bytes:
    """Two indexes that grew apart, met by path (tickets b7d2e05a1c93, b15da5656579).

    Each side is first read as newest-per-path by its own line order, so a pre-migration side
    carrying a path's whole history gives its last line. Then each path takes the entry with
    the newer ``at``; a tie goes to the larger ``entry`` sha, so the result is the same bytes
    whichever side git calls ours. Lines are sorted by (at, path), so the last line is still
    the newest write. Entries are never re-linked or rewritten. The merge writes no trail: the
    lines it drops were written by a door, on this box or another, and stand in that box's trail.
    """
    best: dict[str, dict] = {}
    for blob, side in ((ours, "ours"), (theirs, "theirs")):
        for e in _newest_per_path(_parse_journal(blob, side)):
            cur = best.get(e.get("path"))
            if cur is None or (e.get("at") or "", e.get("entry") or "") > (cur.get("at") or "", cur.get("entry") or ""):
                best[e.get("path")] = e
    rows = sorted(best.values(), key=lambda e: (e.get("at") or "", e.get("path") or ""))
    return "".join(_line(e) for e in rows).encode("utf-8")


def _lock(fh, tries: int = 1) -> None:
    if os.name == "nt":
        for n in range(tries):
            fh.seek(0)
            try:
                msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)   # retries ~10 s, then raises OSError
                return
            except OSError:
                if n == tries - 1:
                    raise
    else:
        fcntl.flock(fh, fcntl.LOCK_EX)


def _unlock(fh) -> None:
    if os.name == "nt":
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(fh, fcntl.LOCK_UN)


_GIT_DIRS: dict[Path, Path | None] = {}
_held = threading.local()


def git_dir(where: Path) -> Path | None:
    """The absolute git dir of the work tree at ``where`` (a worktree has its own), or None."""
    where = Path(where).resolve()
    if where not in _GIT_DIRS:
        try:
            out = subprocess.run(["git", "-C", str(where), "rev-parse", "--absolute-git-dir"],
                                 capture_output=True, text=True, timeout=30, **windowless_kwargs())
            _GIT_DIRS[where] = Path(out.stdout.strip()) if out.returncode == 0 and out.stdout.strip() else None
        except (OSError, subprocess.SubprocessError):
            _GIT_DIRS[where] = None
    return _GIT_DIRS[where]


@contextlib.contextmanager
def door_lock(where: Path):
    """Hold the repo-level door lock, ``<git dir>/cairn-door.lock``, for the work tree at ``where``.

    The door holds it across a record write and its journal append; ``cairn artifact quiet --
    <git cmd>`` holds it around a git rewrite (stash, checkout, pull --rebase --autostash), so
    the two cannot interleave. Measured 2026-11-13 (ticket 0f8aefbba1d0): a batch's autostash
    replaced the journal under an open append and the line was lost; re-landing it mid-stash
    instead jams the pop. Re-entrant within a thread; no git dir, no lock."""
    gd = git_dir(where)
    if gd is None:
        yield None
        return
    lp = gd / "cairn-door.lock"
    depth = getattr(_held, "depth", {})
    _held.depth = depth
    if depth.get(lp):
        depth[lp] += 1
        try:
            yield lp
        finally:
            depth[lp] -= 1
        return
    with open(lp, "a+", encoding="utf-8") as fh:
        _lock(fh, tries=30)
        depth[lp] = 1
        try:
            yield lp
        finally:
            depth[lp] = 0
            _unlock(fh)


def orphan_park(root: Path) -> Path:
    gd = git_dir(root)
    return (gd / "cairn-orphaned-lines.jsonl") if gd else journal_path(root).with_name(".artifact-orphaned-lines.jsonl")


@contextlib.contextmanager
def _index_lock(root: Path):
    """The door lock where there is a git dir; a lock file beside the index where there is none,
    so two writers outside git still cannot interleave a read and a replace."""
    with door_lock(root) as lp:
        if lp is not None:
            yield
            return
        jp = journal_path(root)
        jp.parent.mkdir(parents=True, exist_ok=True)
        with open(jp.with_name(jp.name + ".lock"), "a+", encoding="utf-8") as fh:
            _lock(fh, tries=30)
            try:
                yield
            finally:
                _unlock(fh)


def _name_of(root: Path) -> str:
    """The declared name of a root directory; the directory's own name when none declares it."""
    r = Path(root).resolve()
    for name, d in roots().items():
        if d == r:
            return name
    return r.name


def _read_index(jp: Path) -> bytes:
    if not jp.exists():
        return b""
    with open(jp, "rb") as fh:        # the module's open, so a proof can stand between open and read
        return fh.read()


def _append(root: Path, entry: dict) -> dict:
    return _append_many(root, [entry])[-1]


def _append_many(root: Path, entries: list[dict]) -> list[dict]:
    """Land ``entries`` in the index and the trail (ticket b15da5656579).

    Under the index lock: read the index, give each entry its ``entry`` sha, drop the lines
    whose path an entry names, put each dropped line in its day file unless it stands there
    already ("no line leaves the index without standing in the trail"), append the new lines,
    and replace the file atomically. A git rewrite that ignored the lock and changed the index
    between the read and the replace leaves the file as git made it: the entries are parked in
    ``orphan_park(root)`` and JournalLineOrphaned raises, because writing over a stash's tree
    jams its pop (measured, ticket 0f8aefbba1d0). Only ``quiet`` keeps a rewrite out of the
    window. Then the new entries are appended to today's trail file."""
    jp = journal_path(root)
    jp.parent.mkdir(parents=True, exist_ok=True)
    name = _name_of(root)
    with _index_lock(root):
        raw = _read_index(jp)
        for e in entries:
            e.pop("prev", None)
            e["entry"] = _entry_sha(e)
        paths = {e["path"] for e in entries}
        needles = [json.dumps(p, ensure_ascii=False).encode("utf-8") for p in paths]
        keep: list[bytes] = []
        dropped: list[dict] = []
        for line in raw.splitlines(keepends=True):
            if not line.strip():
                continue
            if any(n in line for n in needles):
                e = json.loads(line)
                if e.get("path") in paths:
                    dropped.append(e)
                    continue
            keep.append(line if line.endswith(b"\n") else line + b"\n")
        if dropped:
            _trail_append(name, dropped, dedupe=True)
        blob = b"".join(keep) + "".join(_line(e) for e in entries).encode("utf-8")
        tmp = jp.with_name(f".{jp.name}.{uuid.uuid4().hex[:8]}.tmp")
        with open(tmp, "wb") as fh:
            fh.write(blob)
            fh.flush()
            os.fsync(fh.fileno())
        if _read_index(jp) != raw:
            tmp.unlink()
            park = orphan_park(root)
            with open(park, "a", encoding="utf-8") as ph:
                for e in entries:
                    ph.write(_line(e))
                ph.flush()
                os.fsync(ph.fileno())
            ids = ", ".join(f"{e['entry']} for {e.get('path')}" for e in entries)
            raise JournalLineOrphaned(
                f"{jp}: git changed the journal under the write, so entry {ids} was not written over "
                f"it. The record's bytes landed; the entry is parked in {park} — re-land it once the "
                f"tree is settled: cairn artifact reland <root> --why '...' (ticket 0f8aefbba1d0)")
        os.replace(tmp, jp)
    _trail_append(name, entries)
    return entries


# ---------------------------------------------------------------------------
# THE TRAIL: every entry, one file per UTC day, under the logs root (ticket b15da5656579)

_ENTRY_ID = re.compile(rb'"entry": "([0-9a-f]{64})"')


def trail_dir(name: str) -> Path:
    """Where root ``name``'s trail lives. Live: ``log_path(operator, 0)/tools/artifact/journal/
    <name>``, so the logs sweep ages it out at 30 days. A diagnostic world (``set_diagnostic_roots``
    or ``CAIRN_ARTIFACT_ROOTS``) uses its ``trail`` key, or ``.artifact-trail`` beside its root,
    and never the live logs."""
    world = _diagnostic_roots
    if world is None and os.environ.get("CAIRN_ARTIFACT_ROOTS"):
        world = {k: Path(v).resolve() for k, v in json.loads(os.environ["CAIRN_ARTIFACT_ROOTS"]).items()}
    if world is not None:
        if "trail" in world:
            return Path(world["trail"]) / name
        root = world.get(name) or next(v for k, v in world.items() if k != "parked")
        return Path(root).parent / ".artifact-trail" / name
    from cairn.tools.base.address import log_path
    return log_path("operator", 0) / "tools" / "artifact" / "journal" / name


def _day_end(day: str) -> float:
    return datetime.fromisoformat(f"{day}T23:59:59+00:00").timestamp()


def _trail_append(name: str, entries: list[dict], *, dedupe: bool = False) -> int:
    """Append each entry to the day file of its ``at``; with ``dedupe``, skip one whose entry sha
    the file already holds. A day file before today takes the end of its day as its mtime, so the
    sweep ages it by its date. Returns the lines written. A failure raises (Law 7)."""
    d = trail_dir(name)
    by_day: dict[str, list[dict]] = {}
    for e in entries:
        by_day.setdefault((e.get("at") or "")[:10] or "undated", []).append(e)
    today = datetime.now(timezone.utc).date().isoformat()
    n = 0
    for day, rows in sorted(by_day.items()):
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{day}.jsonl"
        with open(f, "ab+") as fh:
            _lock(fh, tries=30)
            try:
                have: set[bytes] = set()
                if dedupe:
                    fh.seek(0)
                    have = set(_ENTRY_ID.findall(fh.read()))
                fh.seek(0, os.SEEK_END)
                for e in rows:
                    if dedupe and e.get("entry", "").encode() in have:
                        continue
                    fh.write(_line(e).encode("utf-8"))
                    have.add(e.get("entry", "").encode())
                    n += 1
                fh.flush()
                os.fsync(fh.fileno())
            finally:
                _unlock(fh)
        if day != "undated" and day < today:
            os.utime(f, (_day_end(day), _day_end(day)))
    return n


def read_trail(root: Path) -> list[dict]:
    """Every entry this box's doors wrote for ``root`` in the trail's horizon (30 days, the logs
    sweep), day by day in write order. History across boxes is the index's git history."""
    d = trail_dir(_name_of(root))
    out: list[dict] = []
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.jsonl")):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise Refused(f"{f}:{n} is not a trail entry ({exc}) — a broken line is a finding, "
                              f"not a line to skip")
    return out


def migrate(name: str, *, why: str) -> dict:
    """Turn root ``name``'s chained journal into the index (ticket b15da5656579): every line goes
    verbatim to the day file of its ``at`` (once; a re-run adds nothing), then the index is
    rewritten to the newest line per path, in the order of those lines. Run it once per repo,
    holding the door lock; the commit that carries the new index is the record of the act."""
    if not (why or "").strip():
        raise Refused("a migration with no why is the silent change this door exists to end — say why")
    root = roots()[name]
    jp = journal_path(root)
    with _index_lock(root):
        entries = read_journal(root)
        written = _trail_append(name, entries, dedupe=True)
        newest = _newest_per_path(entries)
        blob = "".join(_line(e) for e in newest).encode("utf-8")
        raw = _read_index(jp)
        if blob != raw:
            tmp = jp.with_name(f".{jp.name}.{uuid.uuid4().hex[:8]}.tmp")
            tmp.write_bytes(blob)
            os.replace(tmp, jp)
    return {"root": name, "why": why, "entries": len(entries), "paths": len(newest),
            "days": len({(e.get("at") or "")[:10] for e in entries}), "trail_written": written,
            "index_bytes_before": len(raw), "index_bytes_after": len(blob), "trail": str(trail_dir(name))}


def reland(name: str, *, why: str) -> dict:
    """Re-land the entries ``_append`` parked in ``orphan_park`` (ticket b80c6d5637fe).

    Each parked entry, in park order: one that already stands in the journal (as an ``entry``
    or a ``relanded_from``) is dropped; one whose ``sha_before`` is the journal's last
    ``sha_after`` for its path and whose record stands at its ``sha_after`` is appended once,
    chained on the tail, keeping its writer's why and caller and adding ``relanded_from``,
    ``relanded_why`` and ``relanded_by``; anything else stays parked with its reason, because
    the bytes it describes are not the bytes that stand. The park keeps what stayed, plus
    every line parked while this ran. Run it on a settled tree (the door lock is held)."""
    if not (why or "").strip():
        raise Refused("a re-land with no why is the silent change this door exists to end — say why")
    root = roots()[name]
    park = orphan_park(root)
    out = {"relanded": [], "dropped": [], "kept": []}
    with door_lock(root):
        if not park.exists():
            return out
        lines = [x for x in park.read_text(encoding="utf-8").splitlines() if x.strip()]
        journal = read_journal(root)
        seen = journal + read_trail(root)
        stands = {e.get("entry") for e in seen} | {e.get("relanded_from") for e in seen}
        keep: list[str] = []
        stuck = False
        for raw in lines:
            e = json.loads(raw)
            if stuck:
                keep.append(raw)
                out["kept"].append({"entry": e["entry"], "path": e.get("path"),
                                    "reason": "an earlier re-land in this run was parked again"})
                continue
            if e["entry"] in stands:
                out["dropped"].append(e["entry"])
                continue
            rel = e["path"]
            p = root / rel
            have = _sha(p.read_bytes() if p.exists() else None)
            last = last_sha(journal, rel)
            if last != e.get("sha_before") or not stands_at(root, rel, e.get("sha_after")):
                keep.append(raw)
                out["kept"].append({"entry": e["entry"], "path": rel, "reason": (
                    f"the journal's last sha_after for {rel} is {(last or 'never journaled')[:12]} "
                    f"(the entry's sha_before is {str(e.get('sha_before'))[:12]}) and the record stands "
                    f"at {have[:12]} (the entry's sha_after is {str(e.get('sha_after'))[:12]})")})
                continue
            copy = {k: v for k, v in e.items() if k not in ("prev", "entry")}
            copy.update(relanded_from=e["entry"], relanded_why=why, relanded_by=caller())
            try:
                landed = _append(root, copy)
            except JournalLineOrphaned:
                stuck = True
                keep.append(raw)
                out["kept"].append({"entry": e["entry"], "path": rel,
                                    "reason": "git replaced the journal under the re-land; parked again"})
                continue
            journal.append(landed)
            stands |= {landed["entry"], e["entry"]}
            out["relanded"].append(landed["entry"])
        now = [x for x in park.read_text(encoding="utf-8").splitlines() if x.strip()]
        rest = keep + now[len(lines):]
        if rest:
            tmp = park.with_name(f".{park.name}.{uuid.uuid4().hex[:8]}.tmp")
            tmp.write_text("".join(x + "\n" for x in rest), encoding="utf-8")
            os.replace(tmp, park)
        else:
            park.unlink()
    return out


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _entry(rel: Path, verb: str, why: str, before: bytes | None, after: bytes | None,
           *, count: int = 1, extra: dict | None = None) -> dict:
    if verb not in VERBS:
        raise Refused(f"verb {verb!r} is not one of {VERBS}")
    if not (why or "").strip():
        raise Refused("a write with no why is the silent change this door exists to end — say why")
    e = {
        "at": _now(),
        "path": rel.as_posix(),
        "verb": verb,
        "why": why,
        "count": int(count),
        "sha_before": _sha(before),
        "sha_after": _sha(after),
        "caller": caller(),
        "stack": _stack(),
    }
    if extra:
        e.update(extra)
    return e


# ---------------------------------------------------------------------------
# THE DOOR


def _atomic_write(path: Path, blob: bytes, mode: int | None) -> None:
    """Temp-then-replace in the same directory: a partial write never sits in ``git status``
    as a corrupted record. ``mode`` None keeps the existing file's mode (the validation store
    parks its seals at 0444) and gives a new file 0644."""
    if mode is None:
        mode = (path.stat().st_mode & 0o777) if path.exists() else 0o644
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    held = path.stat().st_mode if os.name == "nt" and path.exists() else None
    try:
        tmp.write_bytes(blob)
        os.chmod(tmp, mode)
        if held is not None:      # Windows: a read-only (0444) target cannot be replaced, Linux's can
            os.chmod(path, 0o666)
        os.replace(tmp, path)
    except BaseException:
        if os.name == "nt":       # ...nor can a read-only temp be unlinked; put the target's mode back
            if tmp.exists():
                os.chmod(tmp, 0o666)
            if held is not None and path.exists():
                os.chmod(path, held & 0o777)
        tmp.unlink(missing_ok=True)
        raise


def _refuse_non_canonical(p: Path, blob: bytes) -> None:
    """A JSON record lands in one canonical form (f9ba6c89844d): indent=2, with ensure_ascii
    and the trailing newline either way — the four bodies json.dumps writes. Anything else is
    refused before a byte lands or an entry journals, so the next reader never meets a shape
    it has to guess at."""
    try:
        text = blob.decode("utf-8")
        doc = json.loads(text)
    except ValueError as exc:
        raise Refused(f"{p} is a JSON record and the body does not parse ({exc}) — "
                      "nothing written (f9ba6c89844d)") from None
    forms = {json.dumps(doc, indent=2, ensure_ascii=ea) + ("\n" if nl else "")
             for ea in (False, True) for nl in (False, True)}
    if text not in forms:
        raise Refused(f"{p} is a JSON record and the body is not canonical (found {text[:60]!r}) — "
                      "write json.dumps(doc, indent=2) or use write_json; nothing written (f9ba6c89844d)")


def _refuse_history_without_floor(p: Path, blob: bytes) -> None:
    """A history row carries the projector's floor at this door too (62a57b781efc). Two rows
    without ``standing`` landed here on 2026-10-02 through verb append, past
    projector.append_entry's gate one door up. A row the body introduces — one not equal to a
    row of the standing file — must carry every key of projector.UNIVERSAL_REQUIRED; rows
    already standing are not re-judged, so keeping an old row never refuses the next append."""
    from cairn.tools.charter import projector  # at call time: projector imports this door
    body = json.loads(blob.decode("utf-8"))
    if not isinstance(body, list):
        return
    try:
        standing = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    except ValueError:
        standing = []
    if not isinstance(standing, list):
        standing = []
    for rec in body:
        if rec in standing:
            continue
        missing = [k for k in projector.UNIVERSAL_REQUIRED
                   if not (isinstance(rec, dict) and rec.get(k))]
        if missing:
            seq = rec.get("seq") if isinstance(rec, dict) else None
            raise Refused(f"{p} is a history record and the row it introduces (seq {seq!r}) lacks "
                          f"{missing}, the floor projector.UNIVERSAL_REQUIRED names — append "
                          "through projector.append_entry; nothing written (62a57b781efc)")


def _refuse_non_append(p: Path, blob: bytes) -> None:
    """A ``.jsonl`` record only grows (9df0f230a087; Akien 2026-10-10, "Flat plan + .log.jsonl").

    Judged by byte prefix, never by parsing and comparing objects (D1): the new bytes must
    start with the record's current bytes (``b''`` when absent), and what they add must be
    whole lines, ending in a newline, each a JSON object. Anything else is refused, naming the
    path, and nothing is written."""
    old = p.read_bytes() if p.exists() else b""
    if not blob.startswith(old):
        at = next((i for i, (a, b) in enumerate(zip(old, blob)) if a != b), min(len(old), len(blob)))
        raise Refused(f"{p} is an append-only record (.jsonl) and this write does not start with "
                      f"its current {len(old)} bytes (first difference at byte {at}); append "
                      "whole lines, never rewrite; nothing written (9df0f230a087)")
    tail = blob[len(old):]
    if tail and not tail.endswith(b"\n"):
        raise Refused(f"{p} is an append-only record (.jsonl) and the appended bytes do not end "
                      "in a newline; append whole lines; nothing written (9df0f230a087)")
    for n, line in enumerate(tail.splitlines(), 1):
        try:
            obj = json.loads(line)
        except ValueError as exc:
            raise Refused(f"{p}: appended line {n} is not JSON ({exc}); nothing written "
                          "(9df0f230a087)") from None
        if not isinstance(obj, dict):
            raise Refused(f"{p}: appended line {n} is a JSON {type(obj).__name__}, not an "
                          "object; nothing written (9df0f230a087)")


def _refuse_undeclared_keys(name: str, root: Path, rel: Path, p: Path, blob: bytes) -> None:
    """A record set's keys are declared once, in its store's own charter (1fc53d5d96cc).

    The matched record entry's ``keys_from`` (``<path under the root>#<field>``) names the
    list; a body key outside it is refused by name. A charter or field that cannot be read
    refuses every write to the set (gates are hard). A name starting ``_`` is the store's own
    charter, not a member, and writes freely — it is what a member's keys are read FROM."""
    rule = next((r for r in jurisdiction()["roots"].get(name, {}).get("records", [])
                 if _rule_matches(r, rel)), None)
    if not rule or "keys_from" not in rule or rel.name.startswith("_"):
        return
    where, _, field = rule["keys_from"].partition("#")
    try:
        declared = json.loads((root / where).read_text(encoding="utf-8"))[field]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Refused(f"{p}: its record set reads its keys from {rule['keys_from']} and that "
                      f"cannot be read ({type(exc).__name__}: {exc}); every write to the set is "
                      "refused until it can; nothing written (1fc53d5d96cc)") from None
    doc = json.loads(blob.decode("utf-8"))
    if not isinstance(doc, dict):
        raise Refused(f"{p}: a member of a keyed record set is a JSON object, not a "
                      f"{type(doc).__name__}; nothing written (1fc53d5d96cc)")
    extras = sorted(set(doc) - set(declared))
    if extras:
        raise Refused(f"{p}: key(s) {extras} are not declared in {rule['keys_from']} — the plan "
                      "holds the plan; a trail goes to the .log.jsonl beside it; nothing written "
                      "(1fc53d5d96cc)")


def _refuse_dropped_entries(p: Path, blob: bytes) -> None:
    """An append keeps what was there (a742af217819; 9528475c replaced a 29-entry history with
    one entry under verb ``append`` and nothing fired).

    Judged only when the record's current value is a JSON list: the new value must be a list
    beginning with every current element, unchanged and in order. A record that is absent,
    unparseable, or not a list (a state.json re-projected under append) is not judged here."""
    try:
        old = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(old, list):
        return
    new = json.loads(blob.decode("utf-8"))
    if not isinstance(new, list):
        raise Refused(f"{p} holds a list and an append must keep it one; this write is a JSON "
                      f"{type(new).__name__}; nothing written (a742af217819)")
    at = next((i for i, e in enumerate(old) if i >= len(new) or new[i] != e), None)
    if at is not None:
        raise Refused(f"{p}: this append drops or changes the entry at index {at} of the "
                      f"{len(old)} it holds; an append keeps what was there; nothing written "
                      "(a742af217819)")


def _refuse_by_rule(name: str, rel: Path, p: Path, verb: str, exists: bool,
                    depth: int = 2) -> None:
    """A record set may name the verbs it takes, the one writer it takes them from, and that
    each member is written once (5dc4d8a0b4d2). The writer is the frame ``depth`` above this
    one — the caller of ``write``/``judge``/``remove`` — read as ``<repo path>:<qualname>``, so
    a write from anywhere else bumps its nose here. A ``certify`` onto a set that does not take it is
    refused too: the verb is a claim about who wrote the record."""
    rule = next((r for r in jurisdiction()["roots"].get(name, {}).get("records", [])
                 if _rule_matches(r, rel)), None) or {}
    verbs = rule.get("verbs")
    if verbs is not None and verb not in verbs:
        raise Refused(f"{p}: this record set takes only verb(s) {verbs}, not {verb!r}; "
                      "nothing written (5dc4d8a0b4d2)")
    if verb == "certify" and not (verbs and "certify" in verbs):
        raise Refused(f"{p}: verb 'certify' writes only a record set that names it; this one "
                      "does not; nothing written (5dc4d8a0b4d2)")
    if "writer" in rule:
        frame = sys._getframe(depth)
        try:
            where = Path(frame.f_code.co_filename).resolve().relative_to(_REPO).as_posix()
        except ValueError:
            where = frame.f_code.co_filename
        who = f"{where}:{frame.f_code.co_qualname}"
        if who != rule["writer"]:
            raise Refused(f"{p}: only {rule['writer']} writes this record set; the caller is "
                          f"{who}; nothing written (5dc4d8a0b4d2)")
    if rule.get("write_once") and exists:
        raise Refused(f"{p}: a member of this record set is written once and it already "
                      "stands; nothing written (5dc4d8a0b4d2)")


def _judge(p: Path, blob: bytes, verb: str) -> tuple[str, Path, Path] | None:
    """Every refusal a write of ``blob`` to ``p`` meets, raised as Refused; the ``locate`` hit,
    or None for a path outside the jurisdiction. Called only by ``judge`` and ``write``, so the
    one-writer rule reads the frame three above ``_refuse_by_rule``: their caller."""
    hit = locate(p)
    if hit is None:
        return None
    name, root, rel = hit
    _refuse_by_rule(name, rel, p, verb, p.exists(), depth=3)
    if p.suffix == ".json":
        _refuse_non_canonical(p, blob)
        if p.name == "history.json":
            _refuse_history_without_floor(p, blob)
        _refuse_undeclared_keys(name, root, rel, p, blob)
        if verb == "append":
            _refuse_dropped_entries(p, blob)
    if p.suffix == ".jsonl":
        _refuse_non_append(p, blob)
    return hit


def judge(path: str | os.PathLike, content: str | bytes, *, verb: str) -> dict:
    """Judge a write of ``content`` to ``path`` without making it (ticket 85972dc944bd).

    Raises the very Refused ``write`` would raise, and writes and journals nothing either way,
    so an act of several writes can be judged whole before any lands (codemother's commons
    machine). Returns ``{"path", "journaled", "root"}``: what ``write`` would do now. The
    standing bytes are read as they are; a judge of the second write to one path cannot see
    the first."""
    p = Path(path)
    p = (p if p.is_absolute() else Path.cwd() / p).resolve()
    blob = content.encode("utf-8") if isinstance(content, str) else bytes(content)
    hit = _judge(p, blob, verb)
    return {"path": str(p), "journaled": hit is not None, "root": hit[0] if hit else None}


def write(path: str | os.PathLike, content: str | bytes, *, verb: str, why: str,
          count: int = 1, mode: int | None = None) -> dict:
    """Write ``content`` to ``path``; journal it when ``path`` is a record of truth.

    Returns ``{"path", "journaled", "root", "entry"}``. A write outside the jurisdiction is
    an ordinary atomic write and says so (``journaled: False``) — the door does not refuse
    to write a scratch file, it refuses to PRETEND one is a record."""
    p = Path(path)
    p = (p if p.is_absolute() else Path.cwd() / p).resolve()
    blob = content.encode("utf-8") if isinstance(content, str) else bytes(content)
    hit = _judge(p, blob, verb)
    if hit is None:
        _atomic_write(p, blob, mode)
        return {"path": str(p), "journaled": False, "root": None, "entry": None}
    name, root, rel = hit
    with door_lock(root):        # the record and its line, never split by a git rewrite (0f8aefbba1d0)
        before = p.read_bytes() if p.exists() else None
        if before == blob:
            # Nothing changed on disk; nothing to journal. A no-op that wrote an entry would let
            # the journal say "changed" about bytes that did not.
            return {"path": str(p), "journaled": False, "root": name, "entry": None,
                    "unchanged": True}
        entry = _entry(rel, verb, why, before, blob, count=count)
        _atomic_write(p, blob, mode)
        entry = _append(root, entry)
    return {"path": str(p), "journaled": True, "root": name, "entry": entry}


def write_json(path, doc, *, verb: str, why: str, indent: int = 2, ensure_ascii: bool = False,
               sort_keys: bool = False, newline: bool = True, mode: int | None = None) -> dict:
    body = json.dumps(doc, indent=indent, ensure_ascii=ensure_ascii, sort_keys=sort_keys)
    return write(path, body + ("\n" if newline else ""), verb=verb, why=why, mode=mode)


def _clear_read_only(p: Path) -> None:
    """The validation store writes seals read-only on purpose; Windows will not unlink a read-only
    file (WinError 5), so the door clears the bit before it removes one. Every OS, same act."""
    try:
        mode = p.stat().st_mode
    except FileNotFoundError:
        return
    if not mode & stat.S_IWRITE:
        os.chmod(p, mode | stat.S_IWRITE)


def remove(path: str | os.PathLike, *, why: str) -> dict:
    """Delete a record through the door: journaled with ``sha_after: absent``."""
    p = Path(path).resolve()
    hit = locate(p)
    if hit is None:
        _clear_read_only(p)
        p.unlink(missing_ok=True)
        return {"path": str(p), "journaled": False}
    name, root, rel = hit
    _refuse_by_rule(name, rel, p, "remove", p.exists())
    with door_lock(root):
        before = p.read_bytes() if p.exists() else None
        if before is None:
            raise Refused(f"{p} does not exist — nothing to remove")
        # JOURNAL FIRST, THEN UNLINK (ticket 10e514a6990b). Measured 2026-12-09 on akienlivingroom:
        # the unlink ran first, the append's os.replace raised PermissionError (WinError 5, the journal
        # held open), and a ticket log was gone with no journal row. Now a failed append raises with
        # the record still standing at its journaled sha and the journal untouched.
        entry = _append(root, _entry(rel, "remove", why, before, None))
        try:
            _clear_read_only(p)
            p.unlink()
        except OSError as exc:
            # The remove row landed and the file stands. The journal is append-only, so the row is
            # answered by a second one carrying the standing bytes; both facts are raised (Law 7).
            undo = f"the remove of {rel.as_posix()} journaled but its unlink failed ({exc}); the record stands"
            try:
                _append(root, _entry(rel, "write", undo, None, before))
            except Exception as again:  # noqa: BLE001 — both failures are said, never one
                raise Refused(f"{undo}, and the journal row answering it failed too ({again}): the "
                              f"journal says removed while {p} stands") from exc
            raise Refused(f"{undo}; the journal's last entry for it is its standing bytes again") from exc
    return {"path": str(p), "journaled": True, "root": name, "entry": entry}


def rename(src: str | os.PathLike, dst: str | os.PathLike, *, why: str) -> dict:
    """Move a record: one ``remove`` of the source and one ``rename`` write of the target, so
    the target's journal starts with the bytes it arrived with."""
    s = Path(src).resolve()
    blob = s.read_bytes()
    out_rm = remove(s, why=why)
    out_wr = write(dst, blob, verb="rename", why=why)
    return {"removed": out_rm, "written": out_wr}


# ---------------------------------------------------------------------------
# GENESIS: every record that predates the door gets its first entry


def iter_records(name: str, root: Path):
    rules = jurisdiction()["roots"].get(name, {}).get("records", [])
    for p in sorted(root.rglob("*")):
        if not p.is_file() or ".git" in p.parts:
            continue
        rel = p.relative_to(root)
        if any(_rule_matches(r, rel) for r in rules):
            yield rel, p


def genesis(name: str, *, why: str) -> dict:
    """Journal the standing bytes of every record not yet journaled in ``name``'s root.
    Re-runnable: a record already journaled is skipped, so the second run is a no-op and
    the first run after a new class enters the jurisdiction covers only the newcomers."""
    root = roots()[name]
    known = {e["path"] for e in read_journal(root)}
    new = [_entry(rel, "genesis", why, None, p.read_bytes())
           for rel, p in iter_records(name, root) if rel.as_posix() not in known]
    if new:
        _append_many(root, new)          # one index rewrite, not one per record
    return {"root": name, "journaled": len(new)}


# ---------------------------------------------------------------------------
# THE COMMIT CHECK: what the pre-commit hook asks


def _git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, **windowless_kwargs()).stdout


def _staged(root: Path) -> list[tuple[str, str, str | None]]:
    """``(status, path, old_path)`` for every staged change."""
    raw = _git(root, "diff", "--cached", "--name-status", "-z", "-M")
    parts = raw.split(b"\0")
    out, i = [], 0
    while i < len(parts) and parts[i]:
        status = parts[i].decode()
        if status[0] in "RC":
            out.append((status[0], parts[i + 2].decode(), parts[i + 1].decode()))
            i += 3
        else:
            out.append((status[0], parts[i + 1].decode(), None))
            i += 2
    return out


def check_staged(name: str) -> list[str]:
    """Every refusal for the staged tree of root ``name``, in one pass. Empty means commit.

    For each staged record: an added or modified record's STAGED blob must hash to the
    journal's last ``sha_after`` for its path; a deleted record's last entry must say
    ``absent``; a rename is a delete of the old path and an add of the new. The
    index itself is verified (verify_journal). Then the journal is staged alongside, because a commit that carried
    the records and not the journal that explains them is half a record. What is staged is
    ``_journal_for_the_commit``: the lines of the records this commit carries, never the lines
    of a record left unstaged (ticket 380b2d99901d)."""
    root = roots()[name]
    rules = jurisdiction()["roots"].get(name, {}).get("records", [])
    faults = [f"journal: {f}" for f in verify_journal(root)]
    entries = read_journal(root)
    fix = "cairn artifact hand-edit <path> --why '<what changed and why>'"
    for status, path, old in _staged(root):
        rel = Path(path)
        targets = [(status, rel)]
        if old is not None:
            targets = [("D", Path(old)), ("A", rel)]
        for st, r in targets:
            if not any(_rule_matches(rule, r) for rule in rules):
                continue
            key = r.as_posix()           # the journal's key, one form whatever os.sep is (328cdd9dd9c7)
            last = last_sha(entries, key)
            if st == "D":
                if last != "absent":
                    faults.append(f"{key}: staged for deletion but the journal's last entry says "
                                  f"it stands ({(last or 'never journaled')[:12]}) — remove it "
                                  f"through the door: cairn artifact remove {key} --why '...'")
                continue
            staged_blob = _git(root, "show", f":{key}")
            have = _sha(staged_blob)
            if last is None:
                faults.append(f"{key}: staged but NEVER journaled — it was written around the door. "
                              f"Fix: {fix}")
            elif last != have:
                faults.append(f"{key}: staged bytes {have[:12]} are not the journal's last "
                              f"sha_after {last[:12]} — changed around the door. Fix: {fix}")
    if not faults:
        jp = journal_path(root)
        if jp.exists():
            _stage_journal_for_the_commit(root, jp)
    return faults


def _lf_line(line: str) -> str:
    """A journal line as committed: LF, one trailing newline (ticket 386108baad6e). A raw CR can
    only be a checkout's rendering, because json.dumps escapes CR inside a string. Measured
    2026-12-09 on akienlivingroom: under core.autocrlf=true the working journal read CRLF, so no
    line equalled HEAD's and each spawned a git cat-file (13,232 spawns, 10-12 minutes a commit),
    and the blob staged through hash-object, which skips the clean filter, committed 13,678 CR."""
    return line.rstrip("\r\n") + "\n"


def _journal_for_the_commit(root: Path, jp: Path) -> bytes:
    """The journal a commit of the current index may carry (ticket 380b2d99901d).

    Measured at 53c5fbc1c: a reseal journaled five seals in the working tree, crashed on ENOSPC
    before staging them, and the commit still carried their five lines, because the whole working
    journal was staged. So each working line that differs from HEAD's line for its path is kept
    only when the index carries the record it names: the staged blob hashes to its ``sha_after``,
    or the path is not in the index and the line says ``absent``. Otherwise HEAD's line stands
    in its place, or no line when HEAD had none; the working line waits in the file for the
    commit that carries its record. The index is read the way ``_staged`` reads it, through the
    GIT_INDEX_FILE git hands the hook."""
    rel = jp.relative_to(root).as_posix()
    work = jp.read_bytes()
    head = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{rel}"], capture_output=True, **windowless_kwargs())
    head_line: dict[str, str] = {}
    if head.returncode == 0:
        for line in head.stdout.decode("utf-8").splitlines(keepends=True):
            if line.strip():
                head_line[json.loads(line).get("path")] = _lf_line(line)
    index: dict[str, str] = {}
    for rec in _git(root, "ls-files", "-s", "-z").decode("utf-8", "surrogateescape").split("\0"):
        if rec:
            meta, path = rec.split("\t", 1)
            _mode, oid, stage = meta.split()
            if stage == "0":
                index[path] = oid
    out: list[str] = []
    for line in work.decode("utf-8").splitlines(keepends=True):
        if not line.strip():
            continue
        line = _lf_line(line)
        e = json.loads(line)
        path = e.get("path")
        if head_line.get(path) == line:
            out.append(line)
            continue
        after = e.get("sha_after")
        if after == "absent":
            carried = path not in index
        else:
            carried = path in index and _sha(_git(root, "cat-file", "blob", index[path])) == after
        if carried:
            out.append(line)
        elif path in head_line:
            out.append(head_line[path])
    return "".join(out).encode("utf-8")


def _stage_journal_for_the_commit(root: Path, jp: Path) -> None:
    """Stage ``_journal_for_the_commit``. When it is the working file byte for byte, a plain add;
    otherwise the blob is written to the object store and set in the index under the journal's
    path, and the file on disk is not written."""
    blob = _journal_for_the_commit(root, jp)
    rel = jp.relative_to(root).as_posix()
    if blob == jp.read_bytes():
        _git(root, "add", "--", rel)
        return
    oid = subprocess.run(["git", "-C", str(root), "hash-object", "-w", "--stdin"], input=blob,
                         check=True, capture_output=True, **windowless_kwargs()).stdout.decode().strip()
    _git(root, "update-index", "--add", "--cacheinfo", f"100644,{oid},{rel}")


# A COMMIT TAKES ONLY THE PATHS ITS AUTHOR NAMES (ticket 23c822fe8095). Sessions share one
# working tree and one index, so a commit of the shared index carries whatever another session
# staged. Inside a pre-commit hook git names the index it hands over in GIT_INDEX_FILE, measured
# on Linux and git for Windows: plain commit and --amend = ``index``, -a/-i = ``index.lock``,
# ``git commit -- <paths>`` = a temp ``next-index-<pid>.lock`` built from HEAD plus the paths.
ONLY_INDEX_PREFIX = "next-index-"
_SEQUENCER_HEADS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD")
PATH_COMMIT = "git commit -m ... -- <paths>"


def _git_dir(root: Path) -> Path:
    return Path(_git(root, "rev-parse", "--absolute-git-dir").decode().strip())


def check_shared_index(root: Path, index_file: str | None) -> list[str]:
    """A fault when a hook was handed a shared index (anything but git's --only temp index),
    unless a merge, cherry-pick or revert is in progress: those commit what git itself staged.
    ``index_file`` None (a hand `cairn artifact check`, not a hook) is never a fault."""
    if not index_file or Path(index_file).name.startswith(ONLY_INDEX_PREFIX):
        return []
    gd = _git_dir(root)
    if any((gd / h).exists() for h in _SEQUENCER_HEADS):
        return []
    return [f"commit names its paths: {PATH_COMMIT}; another session's staged work is in "
            f"this index ({Path(index_file).name}), and a commit of it would carry that work"]


def _index_entries(root: Path, index_file: str | os.PathLike) -> dict[str, tuple[str, str]]:
    out = subprocess.run(["git", "-C", str(root), "ls-files", "-s", "-z"], check=True,
                         capture_output=True, env={**os.environ, "GIT_INDEX_FILE": str(index_file)}, **windowless_kwargs()).stdout
    entries = {}
    for rec in out.decode("utf-8", "surrogateescape").split("\0"):
        if not rec:
            continue
        meta, path = rec.split("\t", 1)
        mode, sha, stage = meta.split()
        if stage == "0":
            entries[path] = (mode, sha)
    return entries


def _head_entries(root: Path) -> dict[str, tuple[str, str]]:
    r = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "-z", "HEAD"], capture_output=True, **windowless_kwargs())
    if r.returncode:
        return {}  # the first commit: HEAD has no tree yet
    entries = {}
    for rec in r.stdout.decode("utf-8", "surrogateescape").split("\0"):
        if rec:
            meta, path = rec.split("\t", 1)
            mode, _kind, sha = meta.split()
            entries[path] = (mode, sha)
    return entries


def refresh_shared_index(root: Path, index_file: str | None) -> list[str]:
    """After a path commit's hook staged into the temp index, bring the shared index along.

    Under ``git commit -- <paths>`` git holds the shared index as ``index.lock`` (it becomes
    ``index`` when the commit lands) and has already written the named paths into it. A path
    the HOOK staged (the journal, a reseal's seals) went only into the temp index, so the shared
    index would keep its pre-commit blob and `git status` would show a staged change nobody made.
    Each path the commit writes (temp index differs from HEAD) whose shared entry still equals
    HEAD's is set to the temp blob. A shared entry that differs from HEAD is another session's
    staging and is left alone. It runs inside pre-commit, so nothing hangs off post-commit
    (Q#60). Returns the refreshed paths."""
    if not index_file or not Path(index_file).name.startswith(ONLY_INDEX_PREFIX):
        return []
    shared = _git_dir(root) / "index.lock"
    if not shared.exists():
        return []
    temp, head, now = _index_entries(root, index_file), _head_entries(root), _index_entries(root, shared)
    lines, done = [], []
    for path in sorted(set(temp) | set(head)):
        want = temp.get(path)
        if want == head.get(path) or now.get(path) != head.get(path) or now.get(path) == want:
            continue
        lines.append(f"{want[0]} {want[1]}\t{path}" if want else f"0 {'0' * len(head[path][1])}\t{path}")
        done.append(path)
    if lines:
        subprocess.run(["git", "-C", str(root), "update-index", "-z", "--index-info"], check=True,
                       input=("\0".join(lines) + "\0").encode("utf-8", "surrogateescape"),
                       capture_output=True, env={**os.environ, "GIT_INDEX_FILE": str(shared)}, **windowless_kwargs())
    return done


# A records commit's title is a record too: git log is read as the history of crossings, so a
# title naming a state the ticket never reached is a false record (ticket cdac80129536).
_RECORDS_TITLE = re.compile(r"^records:\s+([0-9a-f]{12})\s+([A-Z]+)\b")


def check_title(subject: str) -> list[str]:
    """Faults for a commit subject of the shape ``records: <ticket> <STATE>``. When STATE is a
    state of that ticket's workflow, the ticket's cursor (the bracketed state in its
    workflow_and_state, read from the CairnCommons root) must be STATE. A word that is no state
    of the workflow (cast, seal, hollow) and every other subject shape pass untouched."""
    m = _RECORDS_TITLE.match(subject.strip())
    if not m:
        return []
    tid, word = m.groups()
    tickets = roots()["CairnCommons"] / "tickets"
    from cairn.tools.base.ticket_file import plans_of, read_ticket
    hits = plans_of(tid, tickets)
    if len(hits) != 1:
        return [f"title names ticket {tid}, but {tickets} holds {len(hits)} plan(s) for it"]
    try:
        wf = str(read_ticket(hits[0]).get("workflow_and_state") or "")
    except (OSError, ValueError) as exc:
        return [f"title names ticket {tid}, whose plan {hits[0].name} is unreadable ({exc})"]
    if word not in re.findall(r"[A-Z]{2,}", wf.split(":", 1)[-1]):
        return []
    cur = re.search(r"\[([A-Z]+)", wf)
    cursor = cur.group(1) if cur else None
    if cursor != word:
        return [f"title says {tid} {word}, but its cursor stands at {cursor} ({wf}) — "
                f"title the commit by the state it landed, not the one it attempted"]
    return []


# ---------------------------------------------------------------------------
# HAND EDITS: parked, then approved by a measured hand


def parked_dir() -> Path:
    if _diagnostic_roots is not None and "parked" in _diagnostic_roots:
        return _diagnostic_roots["parked"]
    env = os.environ.get("CAIRN_ARTIFACT_ROOTS")
    if env and "parked" in json.loads(env):
        return Path(json.loads(env)["parked"])
    # The address is RESOLVED, never spelled (address_is_resolved_never_spelled): the parks
    # berth under the operator instance's held copy of this tool, Law 6's shape for tool state.
    from cairn.tools.base.address import tool_path
    return tool_path("operator", 0, "artifact") / "parked"


def _head_bytes(root: Path, rel: Path) -> bytes | None:
    try:
        return _git(root, "show", f"HEAD:{rel.as_posix()}")
    except subprocess.CalledProcessError:
        return None


def park_hand_edit(path: str | os.PathLike, *, why: str) -> dict:
    """A record was changed around the door. Park the changed bytes for Akien, and put the
    record back to its last journaled bytes so nothing unapproved stands as truth.

    The last journaled bytes are recovered from HEAD when the journal's last sha matches
    HEAD (the ordinary case) — the door never had the bytes, git did."""
    p = Path(path).resolve()
    hit = locate(p)
    if hit is None:
        raise Refused(f"{p} is not a record of truth — edit it as you like")
    name, root, rel = hit
    if not (why or "").strip():
        raise Refused("a parked edit with no why is the change this door exists to explain — say why")
    entries = read_journal(root)
    last = last_sha(entries, rel.as_posix())
    proposed = p.read_bytes() if p.exists() else None
    if last is not None and stands_at(root, rel, last):
        raise Refused(f"{rel} already matches the journal — nothing to park")
    head = _head_bytes(root, rel)
    if last is None:
        standing = None                       # a new record: nothing stands
    elif last == "absent":
        standing = None
    elif head is not None and _sha(head) == last:
        standing = head
    else:
        raise Refused(f"{rel}: the journal's last sha {last[:12]} matches neither HEAD nor the "
                      f"working copy — the standing bytes cannot be recovered; this is a finding "
                      f"for Akien, not a park")
    park_id = uuid.uuid4().hex[:12]
    pd = parked_dir()
    pd.mkdir(parents=True, exist_ok=True)
    record = {
        "id": park_id, "root": name, "path": rel.as_posix(), "why": why, "at": _now(),
        "parked_by": caller(), "stack": _stack(),
        "sha_standing": _sha(standing), "sha_proposed": _sha(proposed),
        "proposed": proposed.decode("utf-8", "surrogateescape") if proposed is not None else None,
        "standing": standing.decode("utf-8", "surrogateescape") if standing is not None else None,
    }
    (pd / f"{park_id}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8")
    if standing is None:
        if p.exists():
            p.unlink()
    else:
        _atomic_write(p, standing, None)
    return {"parked": park_id, "path": str(pd / f"{park_id}.json"), "record": rel.as_posix(),
            "restored_to": record["sha_standing"]}


def parked() -> list[dict]:
    pd = parked_dir()
    if not pd.is_dir():
        return []
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(pd.glob("*.json"))]


def _park(park_id: str) -> tuple[Path, dict]:
    for f in sorted(parked_dir().glob("*.json")):
        if f.stem.startswith(park_id):
            return f, json.loads(f.read_text(encoding="utf-8"))
    raise Refused(f"no parked edit with id {park_id!r} — `cairn artifact parked` lists them")


def approve(park_id: str, words: str) -> dict:
    """Akien's sign-off, MEASURED: the approving process must sit in an ``akien`` scope. His
    words ride the journal entry as the ruling; a CC session cannot type them on his behalf
    because it does not sit where he sits."""
    who = caller()
    if who.get("ssh"):
        raise Refused(f"approve refused: the caller descends from an ssh login (sshd pid {who['ssh']}), "
                      f"and until CC has its own ssh key an ssh caller cannot be told from CC, so "
                      f"approve refuses it, Akien's included (outline 17.2.2, Q#115); approve at the box")
    if who["class"] != "akien":
        raise Refused(f"approve refused: the caller is {who['class']} ({who['cgroup']}), and only "
                      f"a hand at a terminal — Akien's — may approve a hand edit")
    if not (words or "").strip():
        raise Refused("approve needs his words — they are the ruling the journal records")
    f, rec = _park(park_id)
    root = roots()[rec["root"]]
    p = root / rec["path"]
    proposed = None if rec["proposed"] is None else rec["proposed"].encode("utf-8", "surrogateescape")
    before = p.read_bytes() if p.exists() else None
    if _sha(before) != rec["sha_standing"]:
        raise Refused(f"{rec['path']} moved since it was parked ({_sha(before)[:12]} vs "
                      f"{rec['sha_standing'][:12]}) — park it again")
    extra = {"approved_by_words": words, "park": rec["id"], "parked_by": rec["parked_by"],
             "parked_why": rec["why"]}
    if proposed is None:
        entry = _entry(Path(rec["path"]), "hand-edit", rec["why"], before, None, extra=extra)
        p.unlink(missing_ok=True)
    else:
        entry = _entry(Path(rec["path"]), "hand-edit", rec["why"], before, proposed, extra=extra)
        _atomic_write(p, proposed, None)
    entry = _append(root, entry)
    f.unlink()
    return {"approved": rec["id"], "path": str(p), "entry": entry}


def refuse(park_id: str, words: str) -> dict:
    """The parked edit dies; the record already stands at its journaled bytes."""
    if not (words or "").strip():
        raise Refused("refuse needs words — a refusal with no reason teaches nobody")
    f, rec = _park(park_id)
    rec["refused"] = {"at": _now(), "by": caller(), "words": words}
    f.unlink()
    return {"refused": rec["id"], "path": rec["path"], "words": words}
