"""TesterDevice — the first real device on the spine, at its minimal provable stone.

The tester is the system's **notary** and its **proving mechanism** (MAP.md:569):
it runs a proof and attests the result — the verdict comes from a hand the builder
did not guide (Law 8: nothing enters proven-space without a proof a hollow build
couldn't pass). This file is that idea at its smallest honest size.

What it does today (the stone):
  - Subclasses ``BaseDevice`` — so it carries CP1-CP6 structurally (Law 2) and
    reports the Form v0 #2 surface (intention → state → settings). It is the first
    real subject the base's armed composition trap actually bites on.
  - ``run_proof(path)`` runs a proof file as a subprocess and **produces** a
    VALIDATION record: the ratified eight fields (MAP.md:569) — ``claim, caller,
    date, method, verdict, evidence, falsifier, horizon``. ``verdict`` is read from
    the subject's exit code, not granted by the tester (an always-green tester is a
    hollow build; proofs/test_tester.py kills it with a red case).
  - The tester **owns the network** (MAP.md:333): ``run_proof(..., isolation="netns")``
    runs the subject inside a measured seal (``cairn/devices/tester/isolation.py``) and folds
    the seal's verdict into the record's ``method`` + ``evidence`` — no ninth field.
    The seal is measured from inside, never assumed; an unconfirmable seal is
    INDETERMINATE and does not earn a green on the strength of its isolation.

FRESH design, mechanism grafted (like device.py/shim.py were redesigns): UU's tester
(``unseen_university/devices/tester/`` — netpolicy 381 + isolation 183 + sandbox +
seal) is the quarry. The seal's OS plumbing crosses nearly literally (kernel truth);
its design and the programmable Router (fixture/refuse/forward) do not — see
``isolation.py`` for the graft-vs-fresh ruling and the deferred Router.

CLOSED EDGE (2026-07-22): VALIDATIONS are now **persisted**. The durable greppable home is
``cairn/tools/validation_store/validation_store.py`` — beside-code git-JSON, next to the ``proofs/`` each one
seals (Law 5; ruling in tickets/charter-state-history-split.json child b), NOT a Postgres
row. ``run_proof`` still returns the record and writes nothing itself (class-space stays
state-free by run_proof); a caller — the standing-lesson gate — persists it explicitly, which
keeps run_proof pure and testable as a table. The store refuses a drifted record, so a
non-eight-field validation cannot land and pass for a seal.

OPEN EDGES (filed, not faked — children of this stone):
  - The seal gives **no route** (the closed half of CLAUDE.md's "reached only through
    the domain" rules). The **chosen route** — a Router that serves/refuses/forwards a
    named dependency — is deferred to db_domain (FORWARD) and inferenceproxy
    (FIXTURE/REFUSE). See ``isolation.py``.
  - The verdict **method** is exit-code (+ seal) only. Quorum / review-by-N-experts
    for concept pieces (MAP.md:752) is a later method the ``method`` field names room
    for.
"""

from __future__ import annotations

import ast
import fnmatch
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

from cairn.tools.base.device import BaseDevice
from cairn.tools.scratch.scratch import git_env  # 25ee4866642e: the subject's env drops git's repo-location vars
from cairn.devices.tester.conditions import compare, measure  # f0aad0cd0f56
from cairn.devices.tester.notices import post_over_budget  # facc427a5070
from cairn.devices.tester.runs import (  # bf3c16162827: what a run owns, keyed by its test id
    ENV as TEST_ID_ENV, keep_output, kill_what_it_started, mint_test_id, returns_of, run_dir, run_owned,
)
from cairn.devices.tester.isolation import (
    _INSTANCE_ROOT, INDETERMINATE, OPEN, Seal, bwrap_available, check_instance_seal,
    get_isolation, inside_an_instance_seal,
    pristine_stats, snapshot_instance_space,
)

from cairn.tools.validation_store.validation_store import GREEN, RED  # the record vocabulary (fe1cba85cb12)

# e6b25d61abc4: run_exec exports its bound here, so a `cairn test <proof>` inside it runs at
# the exec's budget (the chart's declared timeout_s) rather than the cli's 120 s default.
PROOF_BUDGET_ENV = "CAIRN_TESTER_PROOF_BUDGET"

# THE THIRD OUTCOME, AND IT IS NOT RECORD VOCABULARY (ticket 3dfceaa272ec). A run that outlived
# its budget measured the budget, not the proof, so it is neither green nor red. It rides
# record["verdict"] out of run_proof and is never persisted, which is why it lives here and
# not beside GREEN and RED in the store: no validation on disk may carry it.
TIMEOUT = "timeout"
# A RUN THAT MEASURED NOTHING HERE IS OWED (ticket 4df5829e57b8): exit 0, no tooth green, no
# FAIL, and every tooth it named printed UNMEASURED. This host could not measure it, so the
# seal says so — which host, which teeth, why — and reads neither green nor red: a proof
# nobody ran never reads as one that passed, nor as one that failed (Law 7, outline 9.4.8.1).
# Unlike TIMEOUT it IS persisted: the owed record is the measurement this host can make.
OWED = "owed"

# WHERE A VALIDATION GOES, named at every call site. Two values, because two are what the
# corpus needs: seal through the store's door, or write nothing. There is deliberately no
# third for artifact addressing — quorum.py composes persist_validation directly for that,
# and build-minimal says a vocabulary grows against a need, not toward a symmetry.
_SINKS = frozenset({"validations", "none"})

from cairn.tools.validation_store.validation_store import VALIDATION_FIELDS  # noqa: E402  the record shape lives with the store


_CLOSURE_RUNNER = """
import atexit, json, os, runpy, sys
_out = sys.argv[1]
_proof = sys.argv[2]
sys.argv = [_proof]
# `-c` puts the CALLER's cwd first; `python <proof>` puts the proof's directory there, and
# the reading must not change (ticket cfb4cb45d85c: on Windows the live root led, not the proof).
if sys.path and sys.path[0] == "":
    sys.path[0] = os.path.dirname(os.path.abspath(_proof))


# A module loaded BY PATH (spec_from_file_location + exec_module under a name never put in
# sys.modules) is invisible to sys.modules at exit, so the closure also takes the file of every
# code object the run EXECUTED, read off the "exec" audit event (ticket 6e50ed204abc). Any real
# file, not only a ``.py``: an extensionless ``bin/cmd/<gate>`` loaded through SourceFileLoader
# is executed code too, and a ``.py``-only filter here left 9 proofs' seals blind to the gate
# they test (ticket b7d5df9919fe). An exec event is code being RUN, so a data read never enters;
# pseudo-files (``<string>``, ``<frozen ...>``) are not paths and stay out.
_executed = set()
# THE SEALS THE RUN READ (ticket a76fac6b650a): each validations/*.json opened for reading, and
# each validations directory listed, so the reader can drop a seal found by listing (a corpus scan).
_seals, _listed, _trees = set(), set(), set()
_WRITE = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT


def _audit(event, args):
    if event == "exec" and args:
        f = getattr(args[0], "co_filename", None)
        if isinstance(f, str) and f and not f.startswith("<"):
            _executed.add(f)
    elif event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        p = os.path.abspath(os.fsdecode(args[0]))
        mode, flags = (args + (None, None))[1:3]
        writes = (any(c in mode for c in "wax+") if isinstance(mode, str)
                  else bool(isinstance(flags, int) and flags & _WRITE))
        if (not writes and p.endswith(".json")
                and os.path.basename(os.path.dirname(p)) == "validations"):
            _seals.add(p)
    elif event in ("os.scandir", "os.listdir") and args and isinstance(args[0], (str, bytes, os.PathLike)):
        d = os.path.abspath(os.fsdecode(args[0]))
        if os.path.basename(d) == "validations":
            _listed.add(d)
    elif event == "subprocess.Popen" and len(args) > 1:
        # ``git ls-files`` lists a whole tree: every seal it names was found by listing (n=10,
        # test_hollow hashes each tracked file). The tree is ``-C <dir>``, else the cwd.
        argv = [os.fsdecode(a) for a in (args[1] if isinstance(args[1], (list, tuple)) else [args[1]])
                if isinstance(a, (str, bytes, os.PathLike))]
        if argv and os.path.basename(argv[0]) == "git" and "ls-files" in argv:
            cwd = args[2] if len(args) > 2 and args[2] else os.getcwd()
            if "-C" in argv[:-1]:
                cwd = os.path.join(os.fsdecode(cwd), argv[argv.index("-C") + 1])
            tree = os.path.abspath(os.fsdecode(cwd))
            # Ticket 37706818e1c2: a pathspec narrows the listing. ``*proofs/*.py`` cannot
            # name a seal, so a seal the run opened under that tree was opened BY NAME. The
            # specs ride with the tree; none (or an option that takes a value, which this
            # cannot parse) is the whole tree, as before.
            rest = argv[argv.index("ls-files") + 1:]
            if "--" in rest:
                specs = rest[rest.index("--") + 1:]
            elif any(a in _LS_VALUE_OPTS or a.split("=")[0] in _LS_VALUE_OPTS for a in rest):
                specs = []
            else:
                specs = [a for a in rest if not a.startswith("-")]
            _trees.add(tree if not specs else json.dumps({"tree": tree, "specs": specs}))


_LS_VALUE_OPTS = {"-x", "-X", "--exclude", "--exclude-from", "--exclude-per-directory",
                  "--format", "--with-tree", "--abbrev"}

sys.addaudithook(_audit)


def _dump():
    files = list(_executed)
    for mod in list(sys.modules.values()):
        f = getattr(mod, "__file__", None)
        if f:
            files.append(f)
    try:
        with open(_out, "w") as fh:
            json.dump(files, fh)
        with open(_out + ".seals", "w") as fh:
            json.dump({"opened": sorted(_seals), "listed": sorted(_listed),
                       "trees": [json.loads(t) if t.startswith("{") else t for t in sorted(_trees)]}, fh)
    except OSError:
        pass


atexit.register(_dump)
runpy.run_path(_proof, run_name="__main__")
"""
"""The subject, run so that it says what it loaded.

WHY A WRAPPER AND NOT ``python <proof>``: the closure is ``sys.modules`` at exit, and only
the subject's own interpreter can read that. ``runpy.run_path(..., run_name="__main__")``
is what ``python <proof>`` does — same ``__file__``, same ``__name__``, same
``if __name__ == "__main__":`` — so a proof cannot tell the difference, which is the whole
requirement: the instrument may not change the reading. ``sys.argv`` is rewritten to what
the proof would have seen, so the two channel arguments are invisible to it.

``atexit`` rather than a line after the call, because a proof that fails is still a proof
that imported things: an exception or ``sys.exit(1)`` propagates out of ``run_path`` and the
dump still fires.

``sys.modules`` is not the whole closure. Measured 2026-11-19 (ticket 6e50ed204abc): the sail
proof loads cairn/devices/cc/scripts/sail.py by ``spec_from_file_location`` + ``exec_module``
under a name it never registers, and its seal's closure held only the proof, so an edit to
sail.py could not expire it. Every module body runs through ``exec``, and the ``exec`` audit
event carries the code object, so the runner also records each executed ``co_filename``. An
audit hook only observes, and the reading does not change. A proof KILLED — the timeout — reports nothing at all, and that absence is
handled where the seal is taken, by falling back to the directory recipe rather than guessing.

The channel is a file, not stdout: stdout is parsed for tooth names and tailed to twenty
lines (Law 7, a diagnostic surface), and a two-hundred-module closure written there would
push the teeth out of the reading it shares.
"""


def _read_closure(path: str, proof_path: str, extra=()) -> list[str] | None:
    """The runner's report, filtered to the repo — or ``None`` when it reported nothing.

    ``None`` and ``[]`` are different answers and the seal treats them differently: nothing
    reported means fall back to the directory recipe (we do not know what was loaded), while
    an empty repo closure would mean the proof loaded no repo file at all.

    AND THE SECOND IS NOT IMPOSSIBLE — it was called impossible here for one afternoon, on
    the reasoning that ``repo_relative_closure`` unions the proof in unconditionally. It
    unions it in and then DROPS it, because the filter keeps only files under this repo and
    a proof run from a fixture directory is not one. Measured 2026-09-08 by
    ``test_tester.py``: a stand-in proof under ``/tmp`` sealed a 0-file closure digesting to
    the sha256 of no input, and ``sealed_fingerprint_now`` — which discards a closure that
    does not name its own proof — then re-checked it under the DIRECTORY recipe and read a
    mismatch the code had never moved to earn. The two halves disagreed about the recipe, and
    a seal whose taking and whose re-checking disagree is a false red for a reason no reader
    can find.

    So the guard is the same predicate at both ends: a closure that does not name the proof
    it was taken for is not about this proof, and the honest report is ``None`` — fall back
    to the directory, which is what the re-check would have done anyway.
    """
    from cairn.tools.validation_store.validation_store import repo_relative_closure
    try:
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(raw, list):
        return None
    # ``extra`` is what the run's OTHER python processes loaded (the reach log, ticket
    # 734b22d09f2e, decision D1): a meta-proof's seal covers the proof it runs as a subprocess.
    closure = repo_relative_closure(raw + list(extra), proof_path)
    mine = repo_relative_closure([], proof_path)
    if not mine or mine[0] not in closure:
        return None
    return closure


def read_scans(proof_path) -> tuple[list[str] | None, list[dict]]:
    """The proof's module-level ``SCANS``, read by ``ast.literal_eval`` and never by import
    (ticket 76a5e369f7b6) — or ``(None, [])`` when it declares none.

    A proof that reads files as text imports none of them, so its closure cannot see them and
    a repair to one leaves its seal standing over bytes it never re-read (measured 2026-11-20
    on the two tester sieves, and 2026-12-02 on test_a_proof_declares_its_own_time_limit,
    which read the hollow proofs' time limits as text and stayed sealed green for a day after
    they changed). SCANS is the proof saying what it reads. Returns ``(globs, refused)``:
    ``globs`` are the ones that match a repo file and are recorded; ``refused`` names every
    glob that was not, and why, so the run says so rather than recording a scan that can
    never move the fingerprint. A SCANS that is not a literal list of strings is refused
    whole: importing the proof to evaluate it would run it."""
    from cairn.tools.validation_store.validation_store import scan_matches
    try:
        tree = ast.parse(Path(proof_path).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return None, []
    bindings = []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else (
            [node.target] if isinstance(node, ast.AnnAssign) and node.value is not None else [])
        if any(isinstance(t, ast.Name) and t.id == "SCANS" for t in targets):
            bindings.append(node)
    # ONE BINDING ONLY (ticket b1a374460d47). Python keeps the last binding, and this reader
    # once kept the first: measured 2026-12-22, a second SCANS line in two inferenceproxy proofs
    # shadowed the first with no word said, and a declaration went dead. Neither first nor last
    # is chosen here; the whole SCANS is refused by name, so the run says it.
    if len(bindings) > 1:
        lines = ", ".join(str(n.lineno) for n in bindings)
        return None, [{"glob": "SCANS",
                       "why": f"SCANS bound {len(bindings)} times (lines {lines}); one binding only"}]
    for node in bindings:
        try:
            value = ast.literal_eval(node.value)
        except (ValueError, SyntaxError, TypeError):
            return None, [{"glob": "SCANS", "why": "not a literal; read by literal_eval, never by import"}]
        if not isinstance(value, (list, tuple)):
            return None, [{"glob": "SCANS", "why": "not a list of globs"}]
        kept, refused = [], []
        for g in value:
            matches, why = scan_matches([g])
            if matches:
                kept.append(g)
            refused.extend(why)
        return kept, refused
    return None, []


def _listing_names(p: Path, tree: Path, specs: list[str]) -> bool:
    """Whether a ``git ls-files`` over ``tree`` under ``specs`` could have named ``p``
    (ticket 37706818e1c2). No specs is the whole tree. Pathspec magic (``:(...)``) is not
    parsed and counts as naming it — the n=10 drop, the safe side. A plain spec matches as
    git's default does: a wildcard spec by fnmatch (``*`` crosses ``/``), a literal one as
    the path or a directory above it."""
    if not p.is_relative_to(tree):
        return False
    if not specs:
        return True
    rel = p.relative_to(tree).as_posix()
    for spec in specs:
        if spec.startswith(":"):
            return True
        if any(c in spec for c in "*?["):
            if fnmatch.fnmatchcase(rel, spec):
                return True
        else:
            lit = spec.rstrip("/")
            if lit in ("", ".") or rel == lit or rel.startswith(lit + "/"):
                return True
    return False


def _read_seals_read(path: str, proof_path: str) -> list[str] | None:
    """The repo seals the run opened BY NAME, repo-relative and sorted — or ``None`` when the
    runner reported nothing (ticket a76fac6b650a).

    A seal whose validations directory the same run listed is dropped: it was found by a
    corpus scan, and counting a scan as a read makes two scanning proofs a cycle by
    construction (measured n=9: test_validation_store and the census tooth of
    test_a_change_reseals_only_its_own_components_proofs). A seal under a tree the run listed
    with ``git ls-files`` is dropped for the same reason (n=10: test_hollow hashes every tracked
    file and read the hollow readers' seals that way). The proof's own seal is dropped too —
    a proof reading its own last seal is no order against anyone. ``reseal.order_by_seals_read``
    is the reader."""
    try:
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    root = Path(__file__).resolve().parents[3]
    listed = {Path(d).resolve() for d in raw.get("listed") or [] if isinstance(d, str)}
    trees: list[tuple[Path, list[str]]] = []
    for d in raw.get("trees") or []:
        if isinstance(d, str):                       # unfiltered, or a seals file from before
            trees.append((Path(d).resolve(), []))
        elif isinstance(d, dict) and isinstance(d.get("tree"), str):
            trees.append((Path(d["tree"]).resolve(), [x for x in d.get("specs") or [] if isinstance(x, str)]))
    own = Path(proof_path).resolve()
    own = own.parent.parent / "validations" / (own.stem + ".json")
    out = set()
    for s in raw.get("opened") or []:
        if not isinstance(s, str):
            continue
        p = Path(s).resolve()
        if (p.parent in listed or any(_listing_names(p, t, specs) for t, specs in trees)
                or p == own or not p.is_relative_to(root)):
            continue
        out.add(p.relative_to(root).as_posix())
    return sorted(out)


_REACH_DIR = Path(__file__).resolve().parent / "reach"
_REACH_LOG_ENV = "CAIRN_TESTER_REACH_LOG"


def _read_reach(path: str) -> list[str] | None:
    """Every file the run's python processes logged through ``reach/sitecustomize.py``, or
    ``None`` when the log cannot be read. A line that does not parse is skipped, not fatal:
    a process killed mid-write loses its own line and nobody else's."""
    return _reach_reading(path)[0]


def _reach_reading(path: str) -> tuple[list[str] | None, list[int]]:
    """``(files, unread)``: the files as ``_read_reach`` gives them, and the pids that wrote a start
    line (in the sibling ``<path>.start``) and no exit line in the log (ticket 71ff46bd8f47). An unread pid is a process the run started whose
    loads nobody recorded (killed, or ended in ``os._exit``): its reach is unknown, so the seal
    names it rather than recording a closure smaller than what ran."""
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return None, []
    try:
        with open(path + ".start", encoding="utf-8") as fh:
            start_lines = fh.read().splitlines()
    except OSError:
        start_lines = []
    files, ended = [], set()
    for row in _rows(lines):
        if isinstance(row.get("files"), list):
            files.extend(f for f in row["files"] if isinstance(f, str))
            ended.add(row.get("pid"))
    started = {row["pid"] for row in _rows(start_lines) if isinstance(row.get("pid"), int)}
    return files, sorted(started - ended)


def _rows(lines: list[str]):
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            yield row


def _reached(files: list[str], proof_path) -> dict | None:
    """``{component dir relative to the proof's checkout: seal_digest(dir)}`` for every component
    other than the proof's own that a file in ``files`` belongs to (ticket 734b22d09f2e, D2/D5).

    The mapper is ``address.component_of`` — path in, deepest owning component out — over the
    proof's OWN checkout, so a hollow worktree's run is mapped against the worktree. A file no
    component owns (the stdlib, ``bin/``, the package root) is dropped. ``None`` for a proof
    outside any checkout: there is no tree to map against, and an empty map would claim it
    reached nothing.
    """
    from cairn.tools.base.address import components_of
    from cairn.tools.validation_store.validation_store import seal_digest
    root = _tree_root(proof_path)
    if root is None:
        return None
    pkg = root / "cairn"
    # Each DISTINCT real path once (ticket aa7a1d7fa671): the reach log repeats each file once
    # per python process; measured 2026-11-06, 68,388 entries over 278 files. And ONE walk of
    # the component tree for all of them (ticket 73caa3ab76f6): component_of re-walked it per
    # call, ~8.5 ms each.
    seen: set[Path] = set()
    for f in files:
        full = Path(os.path.realpath(f[:-1] if f.endswith(".pyc") else f))
        if pkg in full.parents:
            seen.add(full)
    proof = Path(proof_path).resolve()
    owners = components_of([proof, *seen], pkg_root=pkg)
    own = owners[proof]
    dirs = {o for o in owners.values() if o is not None and o != own}
    return {os.path.relpath(d, root).replace(os.sep, "/"): seal_digest(str(d))
            for d in sorted(dirs)}


def _tail(text: str, n: int = 20) -> str:
    """Last ``n`` lines of captured output — enough to see a failure, not a flood."""
    return "\n".join((text or "").splitlines()[-n:])


def _tree_root(proof_path) -> Path | None:
    """The checkout the proof lives in — the nearest ancestor that is a git checkout (``.git``
    is a directory in the live tree and a FILE in a worktree) AND holds the ``cairn`` package.

    Both marks, because ``cairn/__init__.py`` alone matched ``cairn/devices/`` first: the
    ``cairn`` DEVICE is a package named ``cairn`` inside ``devices/``, and pinning that put a
    second, hollow ``cairn`` ahead of the real one (measured 2026-09-09, first cut of this).
    ``None`` for a proof outside any checkout (a fixture repo under /tmp with its own
    packages), which then runs with the environment it was given.
    """
    for parent in Path(proof_path).resolve().parents:
        if (parent / ".git").exists() and (parent / "cairn" / "__init__.py").is_file():
            return parent
    return None


def _env_pinned_to(proof_path) -> dict:
    """The subject's environment, with ITS OWN checkout first on ``PYTHONPATH``.

    MEASURED 2026-09-09 (ticket fc93d8cd5961, the first hollow run over a proof that does
    not ``sys.path.insert`` its root): the subject inherits this process's ``PYTHONPATH``,
    which every launcher points at the LIVE tree — so a proof run in a scratch worktree
    imported the live ``cairn`` and the worktree's reverts were invisible to it. The same
    reverted tree read 5/5 green under the live path and 4/5 under the worktree's. 29 of 204
    proofs pin nothing themselves, and ``test_hollow.py``'s guard tooth measured a probe
    that DID pin — the convention, not the instrument. This is the instrument: whatever the
    caller's environment, ``import cairn`` inside a subject resolves to the tree the subject
    sits in. A proof's own ``sys.path.insert(0, root)`` still agrees with it.

    AND IT STARTS FROM ``git_env()``, NOT THE RAW ENVIRONMENT (ticket 25ee4866642e). Measured
    2026-10-13 on a135bdb13646's build commit: a ``git commit -- <paths>`` hook exports
    GIT_INDEX_FILE=<abs>/.git/next-index-*.lock, the subject inherited it, and
    test_rehearsal.py's own scratch-repo commits wrote through the caller's index and sealed
    RED ('invalid object ... Error building trees'); rerun bare it sealed green. A verdict that
    depends on who called the tester is a verdict about the caller, so the subject gets the
    same scrub the tester's own git calls take.
    """
    env = git_env()
    root = _tree_root(proof_path)
    if root is not None:
        prior = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(root) + (os.pathsep + prior if prior else "")
    return env


def _text(captured) -> str:
    """A TimeoutExpired's partial capture: bytes even under text=True, or None."""
    if captured is None:
        return ""
    return captured.decode(errors="replace") if isinstance(captured, bytes) else captured


def unran_only(stdout: str) -> list[str]:
    """The names of the teeth a RED run did not run, or ``[]`` when any failure is a real one.

    Ticket 64ae0df3f1f3 (outline 9.4.8.1: a tooth this host cannot run reads not-run, never
    red). Read from the FULL stdout: every ``FAIL`` line must say UNRAN, and at least one must
    exist. One real FAIL among them means the run measured a failure, and it writes red."""
    import re
    fails = [ln for ln in stdout.splitlines() if re.match(r"\s*FAIL\s", ln)]
    if not fails or not all("UNRAN" in ln for ln in fails):
        return []
    return [re.match(r"\s*FAIL\s+(\S+?):?(?:\s|$)", ln).group(1) for ln in fails]


def unmeasured_only(stdout: str, returncode, teeth_green) -> dict:
    """``{tooth: reason}`` for an exit-0 run that named no green tooth and no FAIL, and printed
    at least one ``UNMEASURED  <tooth>: <reason>`` line; ``{}`` for every other run.

    Ticket 4df5829e57b8. The shape is the one seven proofs print for a tooth only another
    host can run. Exit non-zero, a FAIL line, or any green tooth means the run measured
    something here, and the existing verdict stands."""
    import re
    if returncode != 0 or teeth_green:
        return {}
    lines = stdout.splitlines()
    if any(re.match(r"\s*FAIL\s", ln) for ln in lines):
        return {}
    owed = {}
    for ln in lines:
        m = re.match(r"\s*UNMEASURED\s+([^\s:]+):?\s*(.*)$", ln)
        if m:
            owed[m.group(1)] = m.group(2).strip(" —-")
    return owed


def _teeth(stdout: str) -> dict:
    """``{"teeth_green": [...], "teeth_red": [...]}`` from a proof's full stdout.

    The extraction lives in cairn/tools/proof_coverage (a tool has users, not an owner) so
    the sieve that JUDGES coverage and the notary that RECORDS it read the same names by
    the same rule — two implementations of "which teeth printed green" would diverge in the
    one direction nobody would notice, toward more green.

    A proof whose output names no teeth records empty lists rather than nothing: absent and
    empty are different claims, and only one of them is measurable.
    """
    from cairn.tools.proof_coverage import teeth_printed
    printed = teeth_printed(stdout)
    return {"teeth_green": printed["green"], "teeth_red": printed["red"]}


# How many written paths ride in the record before it is summarised. A proof that writes
# thousands of files has said what it needs to say in the first few dozen, and a VALIDATION
# is read by a mind — but the COUNT is never capped, so the cap can never hide the scale.
_WRITES_LISTED = 40


def _manifest(root: str) -> dict:
    """``{relative path: (size, mtime_ns)}`` for every regular file under ``root``.

    Size+mtime rather than a hash: it is ~200x cheaper across 872 files and this is taken
    twice per proof. The failure mode it cannot see — a rewrite to the identical size within
    the same nanosecond — is not a failure mode that produces a *misleading* answer, because
    a proof that rewrote a file byte-identically seeded nothing.
    """
    out = {}
    base = Path(root)
    for p in base.rglob("*"):
        if p.is_symlink() or not p.is_file():
            continue
        try:
            st = p.stat()
        except OSError:
            continue  # vanished between walk and stat — nothing to compare, and not a write
        out[str(p.relative_to(base))] = (st.st_size, st.st_mtime_ns)
    return out


def _scratch_cost(root: str | None) -> dict:
    """What this proof's private instance world cost — apparent bytes, DISK bytes, entries.

    DISK, NOT APPARENT, IS THE HEADLINE, and the gap between them is the whole reason both
    are recorded. Measured 2026-09-08: the old full snapshot was 136MB of file content
    sitting in 424MB of 4KB blocks across 81,599 entries — so a report of apparent size
    would understate the real cost 3x, and a report of disk size alone would hide that the
    cost is entry COUNT rather than payload. The temp root is a tmpfs on this box, which
    makes these bytes RAM; a 93-proof sweep at the old figure moved ~79G of it.

    ``st_blocks`` is in 512-byte units by POSIX, whatever the filesystem's block size.
    Never raises: a cost we could not measure is reported as unmeasured (CP1), because a
    seal must not fail over its own odometer.
    """
    if root is None:
        return {"measured": False, "why": "no instance swap was built for this run"}
    apparent = disk = entries = 0
    try:
        for p in Path(root).rglob("*"):
            entries += 1
            try:
                st = p.lstat()
            except OSError:
                continue
            apparent += st.st_size
            disk += st.st_blocks * 512
    except OSError as exc:
        return {"measured": False, "why": f"{type(exc).__name__}: {exc}"}
    return {"measured": True, "bytes": apparent, "disk_bytes": disk, "entries": entries,
            # The batch's own counter: `builds` is how many times THIS PROCESS has read the
            # live instance root. A sweep of N proofs that reads it once reports 1 here on
            # every one of the N records — which is the falsifier "one snapshot per batch",
            # read off the record instead of off a docstring.
            **pristine_stats()}


def _instance_writes(swap: str | None, before: dict | None) -> dict:
    """What the subject wrote into the sealed instance world — the seal's free measurement.

    This is the answer to a question that had no instrument before the seal existed: *does
    this proof write to instance-space, and where?* It costs one directory walk, because the
    swap must be held for the run anyway. An unsealed run answers ``null`` rather than ``[]``
    — CP1: "we did not measure" and "we measured zero" are different facts, and collapsing
    them is how an unsealed run comes to read like a clean one.
    """
    if swap is None or before is None:
        return {"measured": False, "why": "the run was not sealed, so its writes went "
                                          "un-witnessed — this is not a claim that it wrote nothing"}
    after = _manifest(swap)
    changed = sorted(k for k, v in after.items() if before.get(k) != v)
    return {
        "measured": True,
        "count": len(changed),
        "paths": changed[:_WRITES_LISTED],
        "elided": max(0, len(changed) - _WRITES_LISTED),
    }


def declared_timeout(proof_path) -> int | None:
    """The proof's own time limit: a top-level ``PROOF_TIMEOUT_S`` integer literal, or None.

    Ticket 8383a32d20c5 (Akien, 2026-10-04: per-proof time limits). Read from the SOURCE by
    AST, never by import — importing a proof runs it. Only module-level statements count, and
    the last assignment wins, as it would at runtime. A proof that cannot be read or parsed
    declares nothing (the run itself reports why). A declaration that is not a positive integer
    literal raises ValueError: a budget the reader cannot see without evaluating code is not a
    declaration, and falling back to the caller's budget would hide the mistake.
    """
    try:
        tree = ast.parse(Path(proof_path).read_text(encoding="utf-8"))
    except (SyntaxError, OSError, UnicodeDecodeError, ValueError):
        return None
    value = None
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "PROOF_TIMEOUT_S" for t in node.targets):
                value = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            if isinstance(node.target, ast.Name) and node.target.id == "PROOF_TIMEOUT_S":
                value = node.value
    if value is None:
        return None
    if (isinstance(value, ast.Constant) and isinstance(value.value, int)
            and not isinstance(value.value, bool) and value.value > 0):
        return value.value
    raise ValueError(f"PROOF_TIMEOUT_S must be a positive integer literal at the top level of "
                     f"the proof; got {ast.unparse(value)!r}")


# THE BUDGET A COMPLETED RUN IS HELD TO (ticket facc427a5070): its declared PROOF_TIMEOUT_S,
# else this, the reseal door's and the cli's default. A module attribute so a proof can stand it
# down to make a 2 s fixture run past it.
DEFAULT_BUDGET_S = 120


def suggested_budget(wall_s: float) -> int:
    """1.5x the wall, rounded up to 10 s: the rule 96bbadca3c0b sized the four tester budgets by."""
    return int(-(-wall_s * 1.5 // 10)) * 10


def over_budget(wall_s, ran_under: int, declared: int | None, verdict: str) -> dict | None:
    """The mark a run past its budget carries in ``evidence.over_budget``, or None (facc427a5070).

    A TIMEOUT always carries it: the budget is the one it ran under (declared, else the caller's).
    A completed run carries it only when its wall passed its declared PROOF_TIMEOUT_S, else
    ``DEFAULT_BUDGET_S``, which a caller's bigger --timeout does not raise: a proof that needs
    more than the default declares it. Marked at the measurement, so every caller of run_proof
    (the hand seal, the hollow, the reseal door) reads it off the record, never off a list.
    """
    if not isinstance(wall_s, (int, float)) or isinstance(wall_s, bool):
        return None
    if verdict == TIMEOUT:
        budget, source = ran_under, ("declared" if declared else "caller")
    else:
        budget, source = (declared, "declared") if declared else (DEFAULT_BUDGET_S, "default")
        if wall_s <= budget:
            return None
    # A TIMEOUT's wall is the kill time, not the proof's length, so its suggestion is a floor
    # (ticket 4d1f9c9f5b55): the mark says so, and a completed run's says it is not.
    return {"wall_s": wall_s, "budget": budget, "source": source,
            "suggested_budget": suggested_budget(wall_s), "floor": verdict == TIMEOUT}


def _carry_run_log(made: str | None, test: str) -> dict:
    """Carry this run's own log directory out of the swap it made, before the swap is removed.

    TICKET bdd46aec0789. Under the instance seal every write the subject makes lands in the
    swap — its run log under runs/<test>/ included — and the swap is removed when the run ends.
    Measured 2026-11-14 (2a6adebdd79b): a bounce line read back inside the run never reached
    the live logs. The WHOLE directory is carried, never a named file, so the tester knows no
    device's filenames (RULE 1: the provider does not know its consumers). It lands under
    run_dir(test)/sealed/, beside the stdout and stderr the tester itself kept there.

    Only a swap this run MADE is carried; an inherited swap is the outer run's to carry. A
    failure is reported, never raised: the carry must not cost the run its verdict (Law 7 —
    the record says what was lost).
    """
    if not made:
        return {"carried": [], "skipped": "this run made no swap"}
    to = run_dir(test) / "sealed"
    try:
        src = Path(made) / run_dir(test).relative_to(_INSTANCE_ROOT)
        if not src.is_dir():
            return {"carried": [], "to": str(to)}
        shutil.copytree(src, to, dirs_exist_ok=True)
        return {"carried": sorted(p.relative_to(src).as_posix()
                                  for p in src.rglob("*") if p.is_file()), "to": str(to)}
    except (OSError, ValueError) as exc:
        return {"error": f"{type(exc).__name__}: {exc}", "to": str(to)}

class _BadBudget(Exception):
    """A proof's PROOF_TIMEOUT_S declaration is malformed; the run is refused, red."""


class SealUnavailable(ValueError):
    """The network seal a proof asks for cannot be built here, so the proof is not run (67af8b743a63)."""


# The sealed exec on the bus face (ticket 21f9628872da): the record's tail, in characters, the
# same bound codemother's verdict.run_instrument keeps, so a caller reads one shape from both.
_EXEC_TAIL_CHARS = 2000
_EXEC_REFUSED = "cairn test --exec: refused"
_EXEC_TIMED_OUT = "cairn test --exec: timed out after"


def _exec_record(command: str, timeout: int) -> dict:
    """Run ``cairn test --exec <command>`` as a child, output captured; reply the run record.

    Never raises: a run that could not happen is a recorded reading (Law 7). The door's own two
    lines are read by their prefix, because a command may exit 2 or 124 for reasons of its own."""
    import time
    from cairn.tools.base.script_argv import bash_script_argv
    cairn = Path(__file__).resolve().parents[3] / "bin" / "cairn"
    started = time.time()

    def chars(text) -> str:
        if isinstance(text, bytes):
            text = text.decode("utf-8", "replace")
        return (text or "")[-_EXEC_TAIL_CHARS:] if isinstance(text, str) else ""

    base = {"command": command, "timeout_s": timeout}
    try:
        # run_owned, not subprocess.run: on Windows the child and all it starts die with the run
        # in a kill-on-close job, windowless, like every other tester run (ticket 78bdddf8cafc)
        done = run_owned([*bash_script_argv(str(cairn)), "test", "--exec", command,
                          "--timeout", str(timeout)], cwd=str(cairn.parents[1]),
                         capture_output=True, text=True, encoding="utf-8", errors="replace",
                         timeout=timeout + 120)
    except subprocess.TimeoutExpired as exc:
        return {**base, "exit": None, "timed_out": True, "seconds": round(time.time() - started, 3),
                "tail": chars(chars(exc.stdout) + chars(exc.stderr)), "fail_lines": []}
    except OSError as exc:
        return {**base, "exit": None, "timed_out": False, "seconds": round(time.time() - started, 3),
                "error": f"{type(exc).__name__}: {exc}", "tail": "", "fail_lines": []}
    record = {**base, "exit": done.returncode, "timed_out": False,
              "seconds": round(time.time() - started, 3),
              "tail": chars(chars(done.stdout) + chars(done.stderr)),
              "fail_lines": [ln for ln in (done.stdout or "").splitlines()
                             if ln.strip().startswith("FAIL")]}
    said = (done.stderr or "").splitlines()
    if done.returncode == 124 and any(ln.startswith(_EXEC_TIMED_OUT) for ln in said):
        record.update(exit=None, timed_out=True)
    elif done.returncode == 2:
        refused = [ln for ln in said if ln.startswith(_EXEC_REFUSED)]
        if refused:
            record["seal_refused"] = refused[-1]
    return record


def refuse_unbuildable(iso) -> None:
    """Refuse, before anything runs or persists, a network seal that cannot be cut from here.

    Measured 2026-10-06: inside ``cairn test --exec`` the instance seal inherits but the network
    is open, and this host refuses a namespace inside a namespace. Running the subject anyway
    let bwrap die on the namespace and ``--seal`` persist that harness failure as the proof's
    RED — a false verdict in a record of truth (Law 7). A refusal is the honest shape."""
    available, why = iso.available()
    if iso.seals_network and not available:
        raise SealUnavailable(f"cairn test: refused — the {iso.name} seal this proof asks for cannot be "
                              f"built here ({why}); the proof was not run")


# Ticket 0da92a7c054a: a red whose checkout has no commons to ticket it in is a trouble of
# this identity prefix + the proof's path relative to its checkout. The clear is sent AS the
# recipient it discharges, as reseal.CLEARS_FOR is (reseal imports this module, so the one word
# is copied here rather than imported).
UNTICKETED_PREFIX = "tester-red-unticketed:"
UNTICKETED_CLEARS_FOR = "cc"


def _standing_seal(proof_path) -> dict | None:
    """The seal a run of ``proof_path`` replaces, read through the store (None if never sealed)."""
    from cairn.tools.validation_store.validation_store import read_validations
    try:
        trail = read_validations(str(proof_path))
    except Exception:  # noqa: BLE001 — an unreadable trail is no seal to union with; the store names it
        return None
    return trail[-1] if trail else None


def _union_with_holding(proof_path, closure: list, prior: dict | None) -> tuple[list, dict | None]:
    """A green run's closure, widened to the closure of the seal it replaces while that seal holds.

    Ticket 4a2ea166a202, precedent 71ff46bd8f47 (an incomplete reading is named, never sealed
    smaller). MEASURED 2026-12-20: cairn/tools/base test_console_pane sealed 14 files in 11 of 12
    seals, 15 (cairn/tools/base/scheduler.py too) at 2026-12-19T17:39, 14 again at 00:26, on a
    tree with no code moved; each flip moved base's seal_digest and re-yellowed the 80 components
    whose seals reached base. A complete reading that happened to read less is the same lie in
    the other direction: the code the old seal measured has not changed, so the new seal keeps
    measuring it. The union holds only while the replaced seal HOLDS (green, and its fingerprint
    recomputes equal over its own closure now): once any file of it changes, this run's closure
    is sealed alone, so the union never outlives a code change. Returns (closure, kept), kept
    naming the replaced seal's date and the files it added, or None when nothing was added.
    """
    from cairn.tools.validation_store.validation_store import sealed_fingerprint_now
    if not isinstance(prior, dict) or prior.get("verdict") != GREEN:
        return closure, None
    evidence = prior.get("evidence") or {}
    old = evidence.get("fingerprint_closure")
    if not isinstance(old, list) or not evidence.get("source_fingerprint"):
        return closure, None
    try:
        holds = sealed_fingerprint_now(str(proof_path), prior) == evidence["source_fingerprint"]
    except Exception:  # noqa: BLE001 — a closure file gone or unreadable: the old seal does not hold
        holds = False
    if not holds:
        return closure, None
    added = sorted(set(old) - set(closure))
    if not added:
        return closure, None
    return sorted(set(closure) | set(old)), {"date": prior.get("date"), "files": added}


class TesterDevice(BaseDevice):
    """Runs proofs and attests verdicts — the spine's notary, minimal version.

    Composes the Form (via BaseDevice → CoreValuesMixin): carries CP1-CP6 and
    reports intention → state → settings. Its one capability today is
    ``run_proof``; everything the full tester will own (network ownership, a
    durable VALIDATIONS store, richer verdict methods) is a filed open edge.
    """

    def __init__(self, device_id: str = "tester") -> None:
        super().__init__()
        self._device_id = device_id
        self._proofs_run = 0
        self._last_verdict: str | None = None

    @property
    def device_id(self) -> str:
        return self._device_id

    # --- Form v0 #2 surface -------------------------------------------------

    def intention(self) -> dict:
        return {
            "what": "Run proofs and attest the result — the system's notary and its proving mechanism.",
            "why": "A build is not done until a proof a hollow build couldn't pass says so (Law 8); "
            "the verdict must come from a hand the builder did not guide.",
        }

    def state(self) -> dict:
        # Honest, live condition — no faked node-state vocabulary (``PROVED``, the one
        # rest since ticket watchme-emits-a-probe dissolved the second one on 2026-07-30,
        # lands with the emit-chokepoint; not wired here yet).
        return {
            "proofs_run": self._proofs_run,
            "last_verdict": self._last_verdict,  # None until it has run one
        }

    def settings(self) -> dict:
        return {
            "interpreter": Path(sys.executable).name,
            "isolation": "owned — run_proof takes isolation='netns' to run under a measured "
            "seal (cairn/devices/tester/isolation.py); default 'none' (bare) must be asked for by name. "
            "The chosen-route Router (serve/refuse/forward) is deferred to db/inference domains.",
            "validations_sink": "beside-code git-JSON — validation_store.py persists each "
            "VALIDATION to validations/<stem>.json next to the proofs/ it seals (Law 5). "
            "run_proof takes a REQUIRED sink ('validations' | 'none') and, when told to seal, "
            "persists through persist_validation — the store's door, never around it. It was "
            "state-free with no sink at all until 2026-08-16, and that is exactly what made "
            "writing around the door attractive (ticket standing-gates-the-newest-link-and-"
            "run-proof-names-its-sink): every caller had to remember the door on its own, and "
            "six trails' worth of callers did not.",
        }

    def receive(self, envelope: dict) -> dict:
        """Accept an incoming bus envelope — probe findings addressed to the tester."""
        self.emit("received", pointer=envelope.get("sender", "unknown"),
                  values={"why": (envelope.get("why") or "")[:120]})
        return {"accepted": True, "device": self.device_id}

    def declared_verbs(self) -> dict:
        """``run`` — the tester's public surface on the bus (ticket 67b78ae59c1d, RULE 1).

        Every component outside the tester that wants a proof's verdict asks this verb rather
        than importing ``TesterDevice``: a device's public interface is the bus. The verb runs
        ONE proof with ``sink="none"`` and hands the record back; a caller that seals lands it
        through ``validation_store.persist_validation`` itself, so the store's guards meet
        every sealer at the same door.

        ``notices`` and ``notice-seen`` (df05d93da4c0, b5871526384a) — the operator's read of
        the unvouched greens the hollow run completed and told: the unseen notices plus the
        rate, and marking one seen. The inbox asks these verbs, never the store (RULE 1)."""
        return {**super().declared_verbs(), "run": self._handle_run,
                "notices": self._handle_notices, "notice-seen": self._handle_notice_seen,
                "exec": self._handle_exec, "reseal-yellow": self._handle_reseal_yellow,
                "run-every-proof": self._handle_run_every_proof,
                "weekly-run": self._handle_weekly_run}

    def _handle_reseal_yellow(self, envelope: dict) -> dict:
        """``reseal-yellow {root?}`` — reseal every yellow component and the dependents waiting
        on it (ticket 810fb2fc4a15, outline 9.4.2.3.7.2; ``tiers.reseal_yellow``). The yellow set
        is codemother's ``inspect`` asked over the bus; each component's reseals commit before
        the next starts. A run already holding the lock, or a refusing codemother, replies
        ``{refused}`` and resealed nothing."""
        from cairn.devices.tester import tiers
        from cairn.tools.inspect_wire.inspect_wire import InspectRefused
        root = (envelope.get("body") or {}).get("root")
        try:
            return tiers.reseal_yellow(root=root)
        except (tiers.ResealYellowBusy, InspectRefused) as refused:
            return {"refused": f"{type(refused).__name__}: {refused}"}

    def _handle_run_every_proof(self, envelope: dict) -> dict:
        """``run-every-proof {root?}`` — the daily tier (ticket cd40ac53f08a, outline 9.4.2.3.7.3;
        ``tiers.run_every_proof``): every tracked proof re-run and sealed, one component at a
        time, each committed before the next; reds and orphans go to the ticketer. It shares
        reseal-yellow's lock, so a tier run already holding it replies ``{refused}`` and this
        run ran nothing."""
        from cairn.devices.tester import tiers
        root = (envelope.get("body") or {}).get("root")
        try:
            return tiers.run_every_proof(root=root)
        except tiers.ResealYellowBusy as refused:
            return {"refused": f"{type(refused).__name__}: {refused}"}

    def _handle_weekly_run(self, envelope: dict) -> dict:
        """``weekly-run {root?}`` — the weekly tier (ticket 346c75c2f8b7, outline 9.4.2.3.7.4;
        ``tiers.weekly_run``): every standing hollow re-taken (a hollow build that now passes its
        proof is a red), then every proof this box can run re-run and sealed through reseal_all,
        then the ticketer with the orphan scan on. It shares the one tier lock, so a tier run
        already holding it replies ``{refused}`` and this run ran nothing."""
        from cairn.devices.tester import tiers
        root = (envelope.get("body") or {}).get("root")
        try:
            return tiers.weekly_run(root=root)
        except tiers.ResealYellowBusy as refused:
            return {"refused": f"{type(refused).__name__}: {refused}"}

    def _handle_exec(self, envelope: dict) -> dict:
        """``exec {command, timeout?}`` — the sealed exec on the bus face (ticket 21f9628872da).

        Replies the run record a bus caller can read: ``{command, exit, timed_out, timeout_s,
        seconds, tail, fail_lines}``, the shape codemother's verdict.run_instrument already keeps,
        plus ``seal_refused`` carrying the door's own refusal line when the seal could not be
        confirmed (exit 2, and the command was not run). An ask with no command, or a
        non-string one, is ``{"refused": why}`` and runs nothing.

        WHY A CHILD AND NOT run_exec IN-PROCESS (decision D1). run_exec hands the command the
        caller's own stdio, and inside a bus handler that is the server's fd 1 and 2: capturing
        it in-process would redirect the whole server under concurrent asks. The child
        ``cairn test --exec`` is the capture boundary, and it is the one sealed door, so this
        verb builds no seal of its own."""
        body = envelope.get("body") or {}
        command = body.get("command")
        if not isinstance(command, str) or not command.strip():
            return {"refused": f"exec needs a command as a non-empty string, got {command!r}; "
                               f"nothing was run"}
        try:
            timeout = int(body.get("timeout") or 3600)
        except (TypeError, ValueError):
            return {"refused": f"exec timeout {body.get('timeout')!r} is not whole seconds; "
                               f"nothing was run (the command was {command!r})"}
        return _exec_record(command, timeout)

    def _handle_notices(self, envelope: dict) -> dict:
        """``{"unseen": [...], "rate": {total, first, days, per_day}}``."""
        from cairn.devices.tester import notices
        return {"unseen": notices.unseen(), "rate": notices.rate()}

    def _handle_notice_seen(self, envelope: dict) -> dict:
        """``{"seen": id}``, or ``{"refused": why}`` naming an id no notice carries."""
        from cairn.devices.tester import notices
        nid = str((envelope.get("body") or {}).get("id") or "")
        if notices.seen(nid):
            return {"seen": nid}
        return {"refused": f"no notice {nid!r} — nothing was marked"}

    def _handle_run(self, envelope: dict) -> dict:
        """``{"record": <VALIDATION>}`` for a proof file, or ``{"refused": why}`` for a path
        that is not one — refused by name, never run into a red that reads like a verdict."""
        body = envelope.get("body") or {}
        path = str(body.get("path") or "")
        if not path or not os.path.isfile(path):
            return {"refused": f"no proof file at {path!r} — nothing was run and no "
                               f"verdict was read"}
        caller = str(body.get("caller") or envelope.get("sender") or "unknown")
        timeout = int(body.get("timeout") or 120)
        return {"record": self.run_proof(path, sink="none", caller=caller, timeout=timeout)}

    # --- the one capability: prove and attest -------------------------------

    def run_proof(
        self,
        proof_path,
        *,
        sink: str,
        caller: str | None = None,
        timeout: int = 120,
        isolation: str = "none",
        scratch_sweep: dict | None = None,
    ) -> dict:
        """Run ``proof_path`` as a subprocess; produce a VALIDATION of the outcome.

        The verdict is the subject's exit code (0 → green, else red) — read, not
        granted. With ``isolation="netns"`` the subject runs inside a measured network
        seal (``cairn/devices/tester/isolation.py``): the seal is probed from inside and its
        verdict is folded into the record's ``method`` + ``evidence`` — never a ninth
        field. An unconfirmable seal is INDETERMINATE and is reported as such, not
        laundered into a green. Returns the ratified eight-field record.

        ``sink`` IS REQUIRED AND HAS NO DEFAULT, which is the whole point of it (ticket
        standing-gates-the-newest-link-and-run-proof-names-its-sink, 2026-08-16):

          - ``"validations"`` — persist the record through ``persist_validation``, the
            store's single write door, beside the proof it seals.
          - ``"none"`` — write nothing; return the record and let the caller decide.

        Until this existed, run_proof produced the ratified record and DROPPED it, so every
        caller had to independently remember the door — and the callers who forgot are how
        six trails came to hold seven entries that never came through it. A DEFAULTED sink
        would have preserved that exactly: the caller who forgets is the caller who gets the
        default. Requiring it makes the choice appear at the call site, where the reader is.

        run_proof MINTS NOTHING. Sealing is the door's act, and this hands it the same
        eight-field record it hands back to the caller — nothing composed on the way in.
        """
        if sink not in _SINKS:
            raise ValueError(
                f"run_proof: sink={sink!r} is not one of {sorted(_SINKS)} — a sink is named, "
                f"never guessed. Use 'validations' to seal through persist_validation, or "
                f"'none' to run the proof and write nothing.")
        # A SEAL SWEEPS FIRST (ticket 201a37bf1613). The sweep itself lives in
        # cairn/devices/tester/scratch_sweep.py, not here — the inspector's fire path reaches
        # this module and may not reach a database — so the caller runs it and hands the
        # result in, and a seal without one is refused the way a seal without a sink is.
        # A run that seals nothing records that nothing was swept, never a made-up zero.
        if sink == "validations" and not isinstance(scratch_sweep, dict):
            raise ValueError(
                "run_proof: sink='validations' seals, and a seal sweeps scratch first — pass "
                "scratch_sweep=cairn.devices.tester.scratch_sweep.sweep() (ticket 201a37bf1613). "
                f"got scratch_sweep={scratch_sweep!r}")
        if scratch_sweep is None:
            scratch_sweep = {"skipped": "the caller sealed nothing and swept nothing"}
        # Resolve to an absolute path BEFORE anything downstream uses proof_path.parent
        # as a cwd. The netns seal runs the subject under `bwrap --chdir <parent>`, and a
        # RELATIVE parent resolves against the namespace root (/), not the host cwd — so a
        # relative call silently breaks the chdir, failing the proof (false RED) and
        # downgrading the seal to INDETERMINATE. The seal must be measured the same way no
        # matter how the caller spelled the path (Law 4: the guarantee is physics, not a
        # "remember to pass an absolute path" convention).
        proof_path = Path(proof_path).resolve()
        # THE PROOF'S OWN BUDGET (ticket 8383a32d20c5). A declared PROOF_TIMEOUT_S beats the
        # caller's timeout — hand seal, reseal door and hollow alike, since all three run
        # here. A malformed declaration is held and refuses the run below, red, inside the
        # same record shape as every other run.
        bad_budget = None
        try:
            declared = declared_timeout(proof_path)
        except ValueError as exc:
            declared, bad_budget = None, str(exc)
        if declared:
            timeout = declared
        iso = get_isolation(isolation)
        # A network seal that cannot be built refuses here, before the subject runs or anything
        # persists (67af8b743a63) — never an `indeterminate` seal over a run that dies in bwrap.
        refuse_unbuildable(iso)

        # Measure the seal before trusting it (isolation.py: measured, never assumed).
        # NoIsolation reports OPEN with no subprocess; netns probes from inside.
        seal = iso.check_seal(str(proof_path.parent))

        # THE BEFORE HALF OF THE HORIZON. The record PROMISES "valid until the proof file or
        # the code it proves changes", and this is the description that makes the promise
        # checkable. Taken here, before the run, it is no longer the number that gets sealed —
        # it is the WITNESS that the tree held still while the subject ran, read again after
        # the run and compared. The number that gets sealed is taken below, over the import
        # closure the subject reports, because "the code it proves" was always the files the
        # proof loads and never every file that shares its directory.
        #
        # It rides inside `evidence`, never as a ninth field (the eight are ratified). The
        # store is a tool now (ticket fe1cba85cb12) and imports nothing from this module, so
        # this import no longer has to be lazy; it stays here, beside its one use.
        from cairn.tools.validation_store.validation_store import source_fingerprint
        dir_fp_before = source_fingerprint(str(proof_path))
        # The runner's channel back. A host temp file, deliberately not instance-space: the
        # instance seal swaps that root out from under the subject, so a closure written there
        # would be discarded with the swap AND would show up in `wrote_to_instance` as
        # something the proof did — an instrument contaminating its own reading.
        _closure_fd, closure_out = tempfile.mkstemp(prefix="cairn-tester-closure-", suffix=".json")
        os.close(_closure_fd)
        # WHAT EVERY OTHER PYTHON PROCESS OF THE RUN LOADED (ticket 734b22d09f2e). The same
        # host-temp reasoning as closure_out (D3): run_dir sits under the root the instance
        # seal swaps. reach/sitecustomize.py appends one line per process at its exit.
        _reach_fd, reach_out = tempfile.mkstemp(prefix="cairn-tester-reach-", suffix=".jsonl")
        os.close(_reach_fd)

        # THE INSTANCE SEAL — ALWAYS ON, AND DELIBERATELY NOT A PARAMETER (ticket
        # a-proof-cannot-seed-the-tree-it-reads). Every other knob on this method is named at
        # the call site because a reader should see the choice; this one is not a choice. The
        # network seal can honestly be declined — a proof that needs no network loses nothing
        # by running bare. Declining THIS seal has no upside to trade against: it only lets a
        # proof write into the store every later measurement is read from. So there is no
        # `instance=` argument to forget, and no exemption roster to adjudicate at the moment
        # someone is least equipped to (the same reasoning bin/cmd/deletegate carries).
        #
        # The swap is a full copy of the live instance root, so READS answer exactly as they
        # would on the host and only WRITES are discarded — see isolation.py for why an empty
        # room was the wrong shape and which seven proofs measured that.
        # ONE copy per proof, not two. `made` is what this run built and must sweep; `swap`
        # is what the subject gets, and it is None unless the seal was actually confirmed —
        # they are separate names because an unconfirmed seal still leaves a directory to
        # sweep. Until 2026-09-08 these were two full copies of the instance root (424M, 4.6s
        # each), the second one taken purely so the seal's probe had somewhere disposable to
        # write its marker; the probe now removes that marker itself, which buys the same
        # no-contamination guarantee for one unlink (see isolation.check_instance_seal).
        made = swap = None
        before = None
        # WHAT THE INSTANCE-SPACE COPY COST (ticket 3b1b9f8272eb): cp -a is a true copy on an
        # ext4/tmpfs host (isolation.py, no reflink), never timed per run until now. 0.0 when
        # nothing was copied: an inherited outer swap, or no bwrap.
        snapshot_s = 0.0
        try:
            available, why = bwrap_available()
            if not available:
                instance_seal = Seal(
                    INDETERMINATE,
                    f"cannot build the instance seal: {why} — this run MAY have written to the "
                    f"live instance root, and the record says so rather than implying it did not")
            elif inside_an_instance_seal():
                # INHERITED (c54d744aa9ac): an outer tester run bound the swap this process
                # sees at _INSTANCE_ROOT, and this host refuses a second namespace. Nothing is
                # made, so the finally sweeps nothing — the outer swap is the outer run's.
                instance_seal = check_instance_seal(iso, _INSTANCE_ROOT, str(proof_path.parent))
                if instance_seal.sealed:
                    swap = _INSTANCE_ROOT
                    before = _manifest(swap)
            else:
                copy_started = time.monotonic()
                made = snapshot_instance_space()
                snapshot_s = round(time.monotonic() - copy_started, 3)
                instance_seal = check_instance_seal(iso, made, str(proof_path.parent))
                if instance_seal.sealed:
                    swap = made
                    # AFTER the probe, so its marker (already unlinked by the probe) is on
                    # neither side of the comparison — and if that unlink failed, it is on
                    # BOTH sides and still reads as nothing the proof did.
                    before = _manifest(swap)

            # THE RUN'S TEST ID (ticket bf3c16162827). Handed to the subject only: the measured
            # conditions digest every CAIRN_ variable, and a per-run id there would read as
            # conditions moved on every run. A run started inside another run inherits the
            # outer id, so it is dropped from the pinned env too (measured: the first seal of
            # the ticket's proof read red on exactly that). What carries the id after the
            # subject exits is the run's to kill; what returns marked with it is its to report.
            pinned = {k: v for k, v in _env_pinned_to(proof_path).items() if k != TEST_ID_ENV}
            test = mint_test_id()
            # The reach channel rides the subject's env only, like the test id: the conditions
            # digest is taken over `pinned`, and a per-run log path there would read as moved.
            run_env = {**pinned, TEST_ID_ENV: test, _REACH_LOG_ENV: reach_out,
                       "PYTHONPATH": os.pathsep.join(
                           [str(_REACH_DIR)] + [p for p in [pinned.get("PYTHONPATH")] if p])}
            argv = iso.wrap([sys.executable, "-c", _CLOSURE_RUNNER, closure_out, str(proof_path)],
                            cwd=str(proof_path.parent), instance_swap=swap)
            base_evidence = {
                "test": test,
                "seal": {"verdict": seal.verdict, "detail": seal.detail},
                "scratch_sweep": scratch_sweep,
                "snapshot_s": snapshot_s,
                # WHAT THIS RUN WAS MEASURED UNDER (ticket f0aad0cd0f56). Rides both the normal
                # and the timeout branch, so a red at a short timeout says so — the motivating
                # case. Env values are digests; the eight ratified fields are untouched.
                "conditions": measure(proof_path, iso_name=iso.name, seal_verdict=seal.verdict,
                                      instance_seal_verdict=instance_seal.verdict,
                                      timeout=timeout, env=pinned),
            }
            # HOW LONG THE PROOF RAN (df5bc66e8afa): wall_s rides the completed and the timed-out
            # evidence, so a proof slower than the reseal default is read off its own seal, never
            # off a hand-kept list. A refused budget never ran, so it carries none.
            started = time.monotonic()
            try:
                if bad_budget:
                    raise _BadBudget(bad_budget)
                proc = run_owned(argv, capture_output=True, text=True, timeout=timeout,
                                      env=run_env)
                # THE WHOLE OUTPUT GOES TO LOGGING (bf3c16162827): the record keeps a tail and
                # the teeth; the rest is kept 30 days in the run's log directory, never here.
                keep_output(test, proc.stdout, proc.stderr)
                verdict = GREEN if proc.returncode == 0 else RED
                teeth = _teeth(proc.stdout)
                stderr = proc.stderr
                # A GREEN SEAL NAMES AT LEAST ONE TOOTH (ticket 77f15efd5a96, 2026-09-16).
                # Exit 0 with no tooth named on stdout is a run that proved nothing that can
                # be named — measured 2026-09-15 as 31 of 224 standing green seals, every one
                # leaned on by a peer (Law 8: a hollow green is worse than a red). Same path
                # as a timeout: the verdict is RED, teeth_green stays an EMPTY list, never
                # absent, and the detail rides stderr_tail — never a ninth field.
                owed = unmeasured_only(proc.stdout, proc.returncode, teeth["teeth_green"])
                if owed:
                    verdict = OWED
                elif verdict == GREEN and not teeth["teeth_green"]:
                    verdict = RED
                    stderr = (stderr.rstrip("\n") + "\n" if stderr else "") + \
                        "zero teeth printed: exit 0 with no tooth named on stdout\n"
                # WHICH TEETH RAN GREEN — read from the FULL stdout, here, before it is
                # tailed. Ticket feeb4c786b14: a green seal used to say only "exit 0", so a
                # ticket could name any passing proof and nothing could tell whether that
                # proof contained a tooth about this ticket at all — measured 2026-09-07 on
                # four of twelve PROVEME tickets naming proofs that never mention their
                # subject. The tooth names are what a coverage claim joins on.
                #
                # IT MUST READ proc.stdout AND NOT stdout_tail. The tail is twenty lines by
                # design (a diagnostic surface, Law 7); a forty-tooth proof would report
                # twenty and the missing twenty would read as "not proved" — a red for the
                # wrong reason, which is worse than no reading at all. Inside `evidence`,
                # never a ninth field: the eight are ratified.
                evidence = {
                    "returncode": proc.returncode,
                    "wall_s": round(time.monotonic() - started, 3),
                    "stdout_tail": _tail(proc.stdout),
                    "stderr_tail": _tail(stderr),
                    **teeth,
                    **base_evidence,
                }
                if verdict == OWED:
                    from cairn.devices.system_rackmount.tools.host import host as _host
                    evidence["owed_teeth"] = owed
                    evidence["unmeasured_on"] = {"host": _host.host_name(), "os": os.name}
                if verdict == RED:
                    not_run = unran_only(proc.stdout)
                    if not_run:
                        evidence["not_run_teeth"] = not_run
            except _BadBudget as exc:
                # A MALFORMED BUDGET IS A RED, NOT A FALLBACK (8383a32d20c5): the proof never
                # ran, and the record says why instead of quietly using the caller's budget.
                verdict = RED
                evidence = {
                    "returncode": None,
                    "stdout_tail": "",
                    "stderr_tail": f"refused to run: {exc}",
                    "teeth_green": [],
                    "teeth_red": [],
                    **base_evidence,
                }
            except subprocess.TimeoutExpired as exc:
                keep_output(test, _text(exc.stdout), _text(exc.stderr))
                # A proof that hangs is a TIMEOUT — the door ran out of budget; nothing was
                # measured about the proof (ticket 3dfceaa272ec). Not a red: a record of truth
                # fed a red the budget manufactured is the same lie as a hollow green (Law 7).
                verdict = TIMEOUT
                evidence = {
                    "returncode": None,
                    "stdout_tail": "",
                    "stderr_tail": f"timed out after {timeout}s",
                    "timeout_s": timeout,
                    "wall_s": round(time.monotonic() - started, 3),
                    # EMPTY, NOT ABSENT. A timed-out proof proved no teeth, and saying so
                    # is a measurement; leaving the keys out would make "we did not look"
                    # and "we looked and found none" the same reading downstream.
                    "teeth_green": [],
                    "teeth_red": [],
                    **base_evidence,
                }
            # A RUN PAST ITS BUDGET IS NAMED AT ITS OWN MEASUREMENT (ticket facc427a5070): the
            # at-rest tooth that read seals for this went stale, because a timeout writes no seal.
            _over = over_budget(evidence.get("wall_s"), timeout, declared, verdict)
            if _over:
                evidence["over_budget"] = _over
            # WHAT THE RUN STARTED, KILLED; WHAT CAME BACK, REPORTED (bf3c16162827). After the
            # subject has exited or been timed out, anything still carrying its test id is a
            # leftover of this run — a setsid'd child, or the subject itself orphaned by a
            # timed-out wrapper. Returns taken by the shim so far ride the record; a return that
            # lands later is still in the run's log.
            evidence["killed"] = kill_what_it_started(test)
            evidence["returns"] = returns_of(test)
            evidence["run_log"] = str(run_dir(test))
            # WHAT WAS PROVED, PINNED — and now pinned to the files the proof LOADED rather
            # than to every neighbour that happens to share its directory. The fingerprint
            # moved from before the run to after it because the closure cannot be known until
            # the subject has run; the property the old placement bought — that the number
            # describes the tree the subject actually executed — is bought back here by
            # re-walking the directory and comparing. If the tree moved UNDER the run, the
            # closure is not trustworthy (the proof read one version and the seal would
            # record another), so the seal falls back to the PRE-run directory hash, which
            # cannot match the tree now and therefore reads expired the instant anyone asks.
            # A run raced by an edit seals nothing green; that is the conservative direction,
            # and it is a real case — this session's own 22-minute re-seal batch overlapped
            # edits to the very files it was sealing.
            reach, unread = _reach_reading(reach_out)
            closure = _read_closure(closure_out, str(proof_path), extra=reach or ())
            if unread and closure is not None:
                # AN INCOMPLETE READING IS NAMED, NEVER SEALED SMALLER (ticket 71ff46bd8f47, Law 7):
                # a process that started and logged no loads read files nobody knows.
                evidence["reach_unread"] = unread
                closure = None
            tree_moved = source_fingerprint(str(proof_path)) != dir_fp_before
            # WHAT THE PROOF READS AS TEXT (ticket 76a5e369f7b6): its SCANS globs join the
            # closure, and the globs ride the seal so closure_of re-expands them on each read.
            scans, scans_refused = read_scans(proof_path)
            if scans_refused:
                evidence["scans_refused"] = scans_refused
                print(f"  scans refused in {Path(proof_path).name}: " + "; ".join(
                    f"{r['glob']!r} ({r['why']})" for r in scans_refused), file=sys.stderr)
            if closure is not None and scans:
                from cairn.tools.validation_store.validation_store import scan_matches
                closure = sorted(set(closure) | set(scan_matches(scans)[0]))
                evidence["scans"] = scans
            if closure is not None and not tree_moved and verdict == GREEN:
                # NEVER A SMALLER CLOSURE THAN A SEAL THAT STILL HOLDS (ticket 4a2ea166a202).
                closure, kept = _union_with_holding(proof_path, closure, _standing_seal(proof_path))
                if kept:
                    evidence["closure_kept_from"] = kept
            if closure is not None and not tree_moved:
                evidence["source_fingerprint"] = source_fingerprint(
                    str(proof_path), closure=closure)
                evidence["fingerprint_closure"] = closure
                # WHAT THE RUN REACHED BEYOND ITS OWN COMPONENT, and how sealed each one was
                # at this moment — what the yellow reading (50e0581737e8) compares against.
                # Unset under the same conditions the closure is: an unread log or a moved
                # tree says nothing, rather than a confident empty map (D5).
                reached = _reached(reach, proof_path) if reach is not None else None
                if reached is not None:
                    evidence["reached"] = reached
                # THE SEALS THIS RUN READ BY NAME (ticket a76fac6b650a): what the reseal orders by.
                # Unset under the same conditions as the closure, never a confident empty list.
                seals_read = _read_seals_read(closure_out + ".seals", str(proof_path))
                if seals_read is not None:
                    evidence["seals_read"] = seals_read
            else:
                # STATED, NEVER SILENT. A seal with no closure is re-checked against the whole
                # directory, and a reader asking why this one expires more eagerly than its
                # neighbours gets the answer out of the record instead of out of the source.
                evidence["source_fingerprint"] = dir_fp_before
                evidence["fingerprint_closure_absent"] = (
                    "the tree moved under the run — sealed against the pre-run directory hash, "
                    "so this seal reads expired until the proof is re-run" if tree_moved else
                    f"{len(evidence['reach_unread'])} process(es) the run started wrote no reach line "
                    "(killed, or ended in os._exit), so what they loaded is unknown — sealed against "
                    "the component directory, never a smaller closure" if evidence.get("reach_unread") else
                    "the runner reported no closure it could attribute to this proof (a "
                    "killed or timed-out proof imports nothing it can report, and a proof "
                    "outside the repo cannot appear in a repo-relative closure) — sealed "
                    "against the component directory")

            # WHAT THE PROOF WROTE, kept as a measurement rather than thrown away with the
            # swap. Before this, "does this proof write to instance-space?" was a question
            # nobody could answer without instrumenting by hand; now every run answers it for
            # free, because the seal already has to hold the writes somewhere to discard them.
            evidence["instance_seal"] = {
                "verdict": instance_seal.verdict,
                "detail": instance_seal.detail,
                "wrote_to_instance": _instance_writes(swap, before),
                # WHAT THE SEAL COST, ON EVERY SEAL. The watch on ticket 1c4ae8f053fe is this
                # figure and nothing else: without it "the sandbox got cheaper" is a story
                # somebody told once, and the next thing that quietly doubles it is invisible
                # again. Taken BEFORE teardown because after teardown there is nothing to
                # measure — and it is the number the ticket's falsifier is read against.
                "scratch": _scratch_cost(made),
            }
            # THE RUN'S OWN LOG DIRECTORY, OUT OF THE SWAP (bdd46aec0789), before it goes.
            evidence["run_log_carried"] = _carry_run_log(made, test)
        finally:
            if made:
                shutil.rmtree(Path(made).parent, ignore_errors=True)
            for channel in (closure_out, closure_out + ".seals", reach_out, reach_out + ".start"):
                try:
                    os.unlink(channel)
                except OSError:
                    pass

        # The method names HOW the verdict was reached AND how trustworthy the seal
        # under it is — so a reader sees seal-backing without opening the evidence.
        seal_note = f"seal={seal.verdict}" if seal.verdict != OPEN else "unsealed (isolation='none')"
        record = self._validation(
            claim=f"proof {proof_path.name} passes under {Path(sys.executable).name}",
            caller=caller or self._device_id,
            method=f"ran the proof as a subprocess ({seal_note}, instance-seal="
                   f"{instance_seal.verdict}); verdict = exit code (0 → green, else red)",
            verdict=verdict,
            evidence=evidence,
            falsifier="the same proof exits non-zero on re-run, or the code it proves changes underneath it",
            horizon="valid until the proof file or the code it proves changes (Law 3: a VALIDATION expires)",
        )
        # A TIMEOUT IS NEVER PERSISTED, under any sink (ticket 3dfceaa272ec): the standing seal
        # stays byte-identical, so its source_fingerprint goes on saying whether it still
        # describes this code. The run is still counted, and still emitted below.
        # A SEAL OVER BYTES NO CHECKOUT WRITES IS REFUSED (ticket 8cc2a5752b6a): a closure file
        # git calls unchanged whose raw bytes are not what a checkout of its index blob writes
        # today (a CRLF copy left by a checkout taken before an eol pin) would land a fingerprint
        # no other box reproduces. Nothing persists; the refusal names the files.
        # A RUN THAT COULD NOT RUN A TOOTH WRITES NO RED (ticket 64ae0df3f1f3): every failing
        # tooth read UNRAN, so this host measured nothing about them. The standing seal stays
        # byte-identical, and the run says by name which teeth were not run.
        not_run = evidence.get("not_run_teeth") if verdict == RED else None
        if verdict == OWED:
            print(f"tester: {proof_path} OWED — every tooth it named is unmeasured on "
                  f"{evidence['unmeasured_on']['host']} ({', '.join(evidence['owed_teeth'])}); "
                  f"its run is owed by a host that can measure it, neither green nor red", file=sys.stderr)
        if not_run:
            print(f"tester: {proof_path} NOT SEALED — every failing tooth was not run on this host "
                  f"({', '.join(not_run)}); the standing seal is untouched", file=sys.stderr)
        if sink == "validations" and verdict != TIMEOUT and not not_run and evidence.get("fingerprint_closure"):
            from cairn.devices.tester.working_bytes import UnnormalizedClosure, unnormalized
            from cairn.tools.validation_store import validation_store as _vs
            stale = unnormalized(evidence["fingerprint_closure"], _vs._REPO_ROOT)
            if stale:
                raise UnnormalizedClosure(stale)
        if sink == "validations" and verdict != TIMEOUT and not not_run:
            # THROUGH THE DOOR, and only through it. persist_validation decides what lands
            # and announces a changed verdict before it does; nothing here writes bytes, which
            # is what keeps the store's "one write door" true while giving run_proof a way to
            # seal at all.
            # Lazy import for the same reason as source_fingerprint above: validation_store
            # imports this module, so the dependency only runs one way at import time.
            # A GREEN OVER A RED MEASURED ELSEWHERE completes AND tells the operator (ticket
            # f0aad0cd0f56, Akien's answer to open-ed0a56ce6357) — read before the door
            # replaces the standing red, which is why it sits here and nowhere later.
            if verdict == GREEN:
                compare(record, proof_path)
                post_over_budget(record, proof_path)  # facc427a5070: a notice, never a trouble
            from cairn.tools.validation_store.validation_store import (
                persist_validation, with_platform_verdicts)
            # THE SEALER MERGES EACH PLATFORM'S VERDICT, the door persists it verbatim (ticket
            # 9319e731c0b7): a green over another OS's red at the same code comes back red.
            record = with_platform_verdicts(record, str(proof_path))
            persist_validation(record, proof_path=str(proof_path))
        # EACH RUN TICKETS ITS NEW RED (ticket 207c4074b3d5, outline 9.4.2.3.7.5: "reds don't
        # get lost"). Every sink and caller: a red measured is a red to fix, whoever ran it. A
        # proof outside the repo (a hollow worktree's, a fixture's in scratch) is skipped inside
        # ticket_what_is_new, and a red an open ticket already fixes or bounds casts nothing. A
        # door's refusal raises (Law 7), so the run exits non-zero rather than lose the red.
        # A STORE IN NO GIT TREE IS NOT A DOOR'S REFUSAL (FIXME 1, measured 2026-11-14 on the
        # Dell): a checkout with no commons beside it (a hollow or build worktree) derives a
        # store that does not exist, and raising there killed every run from such a checkout.
        # The red is already in this run's record; the run says, by name, that it was not
        # ticketed and why, and goes on.
        if verdict == RED and not not_run:
            from cairn.devices.tester import red_tickets
            try:
                red_tickets.ticket_what_is_new([{**record, "proof": str(proof_path)}])
            except red_tickets.StoreUnreachable as unreachable:
                print(f"tester: {proof_path} is red and was NOT ticketed: {unreachable}",
                      file=sys.stderr)
                self.emit("red_unticketed", pointer=str(proof_path),
                          values={"reason": str(unreachable)})
                self._raise_unticketed(proof_path, unreachable)
            # A DOOR THAT REFUSES A RED'S TICKET IS A DEFECT AGAINST 9.4.2.3.7.5, NOT AN EXCEPTION
            # TO IT (ticket 150133a3ca74, measured 2026-11-23 on akiendell: three sorted berths, no
            # ticket, the lacks on an uncaptured console). The refusal still raises, so the run
            # fails loud; the trouble names the door and every lack, so an inbox shows why. The
            # red stays new, the next run tries again, and a later ticket or green clears it.
            except red_tickets.RedTicketRefused as refused:
                self.emit("red_unticketed", pointer=str(proof_path),
                          values={"reason": str(refused)})
                self._raise_unticketed(proof_path, refused)
                raise
            else:
                self._clear_unticketed(proof_path, "was ticketed by a later run")
        elif verdict == GREEN and not not_run:
            self._clear_unticketed(proof_path, "reads green")
        self._proofs_run += 1
        self._last_verdict = verdict
        # GATE CONTACT (DiagnosticBase): the notary ACTED — a proof ran and a verdict was
        # attested. One breadcrumb per run (the crossing), red or green alike: a red is not
        # an anomaly of the notary, it is the notary working. Thin: pointer is the proof;
        # values are the two facts a reader wants without opening the eight-field record
        # (which the caller holds and the store persists — the record of truth is not here).
        self.emit("run_proof", pointer=str(proof_path),
                  values={"verdict": verdict, "seal": seal.verdict})
        return record

    # --- a red nobody could ticket is a trouble (ticket 0da92a7c054a) --------------------
    #
    # A stderr line in a worktree's run log is a red nobody's inbox shows. When the store is in
    # no git tree, or belongs to another checkout (58e242c8be4f), the red is raised as a trouble
    # under one identity per proof, through this device's own raiser, and never cast into the
    # house commons. The proof's next green, or a later run that does ticket it, clears that
    # trouble if it still stands, read through the trouble store's published live() as
    # reseal.run_or_record does. A raise or clear that fails prints and never kills the run.

    @staticmethod
    def _unticketed_identity(proof_path) -> str:
        p = Path(proof_path)
        for top in p.parents:
            if (top / ".git").exists():
                return UNTICKETED_PREFIX + p.relative_to(top).as_posix()
        return UNTICKETED_PREFIX + str(proof_path)

    def _raise_unticketed(self, proof_path, unreachable) -> None:
        """Raise the one unticketed trouble for ``proof_path``, worded by why it went unticketed:
        a store unreachable from its checkout, or a door that refused the ticket (150133a3ca74)."""
        from cairn.devices.tester import red_tickets
        identity = self._unticketed_identity(proof_path)
        if isinstance(unreachable, red_tickets.RedTicketRefused) and not isinstance(
                unreachable, red_tickets.StoreUnreachable):
            why = (f"tester: {proof_path} measured red and was not ticketed, because the "
                   f"{unreachable.door} door refused the ticket: {'; '.join(unreachable.lacks)}. "
                   f"The run failed loud; the red stays new, so the next run tries its ticket again.")
            detail = {"proof": str(proof_path), "door": unreachable.door,
                      "lacks": list(unreachable.lacks)}
        else:
            why = (f"tester: {proof_path} measured red and could not be ticketed, because the ticket "
                   f"store is unreachable from its checkout ({unreachable}). The red stands only in "
                   f"this run's record and its stderr; this trouble is what puts it in an inbox.")
            detail = {"proof": str(proof_path), "store_reason": str(unreachable)}
        try:
            self.raise_trouble(identity, why=why, detail=detail)
        except Exception as exc:  # noqa: BLE001 — the stderr line above is still on the surface
            print(f"tester: and the trouble {identity} could not be raised either: "
                  f"{type(exc).__name__}: {exc}", file=sys.stderr)

    def _clear_unticketed(self, proof_path, because: str) -> None:
        identity = self._unticketed_identity(proof_path)
        try:
            from cairn.devices.trouble.tools.store.store import live
            if identity not in {t.get("id") for t in live()}:
                return
        except Exception:  # noqa: BLE001 — an unreadable holder leaves the trouble standing
            return
        try:
            self.clear_trouble(identity, by=UNTICKETED_CLEARS_FOR, what_changed=(
                f"tester: {proof_path} {because}, so the unticketed red this trouble stood "
                f"under no longer measures true"))
        except Exception as exc:  # noqa: BLE001 — a lane we cannot reach leaves it standing
            print(f"tester: the trouble {identity} could not be cleared: "
                  f"{type(exc).__name__}: {exc}", file=sys.stderr)

    # --- the sealed exec: any command, same instance seal (ticket 2c9eeab2da87) ----------

    def run_exec(self, command: str, *, timeout: int = 3600, cwd: str | None = None) -> int:
        """Run ``bash -c command`` under the instance seal; return its exit code.

        WHY A SECOND ENTRY AND NOT run_proof (ticket 2c9eeab2da87, child of dda0e72b9c67).
        run_proof takes a proof PATH and mints a record. Two hands run proofs some other way —
        CC's tool calls (``python3 <proof> | grep ...`` is a pipeline, not a path) and
        codemother's verdict (chart instruments are ``bash -c`` strings) — and measured
        2026-10-06, 88 of 290 proofs write live ~/.cairn when run that way. This is the one
        sealed door both are rewritten onto (1af0564c0db3, 68cef2ddd8ef), so neither builds a
        seal of its own.

        IT COMPOSES THE SAME PRIMITIVES run_proof DOES and mints nothing: no record, no
        validation, no teeth. stdin, stdout and stderr are the caller's own, untouched, so a
        pipeline inside the command reads exactly as it would bare. The run carries a test id,
        and anything still carrying it afterwards is killed, as run_proof's leftovers are.

        NEVER BARE. A seal that cannot be confirmed — no bwrap and nothing inherited, or a
        probe that does not read SEALED — exits 2 with the reason on stderr, before the
        command has run at all. Running it anyway is the exact leak this exists to close.
        Timeout exits 124, the code timeout(1) uses.
        """
        cwd = cwd or os.getcwd()
        iso = get_isolation("none")
        made = swap = None
        try:
            if inside_an_instance_seal():
                # INHERITED (c54d744aa9ac): this host refuses a namespace inside a namespace, so
                # the outer run's swap is the seal — measured, never taken on the marker's word.
                seal = check_instance_seal(iso, _INSTANCE_ROOT, cwd)
                if seal.sealed:
                    swap = _INSTANCE_ROOT
            else:
                available, why = bwrap_available()
                if not available:
                    seal = Seal(INDETERMINATE, f"cannot build the instance seal: {why}")
                else:
                    made = snapshot_instance_space()
                    seal = check_instance_seal(iso, made, cwd)
                    if seal.sealed:
                        swap = made
            if swap is None:
                print(f"cairn test --exec: refused — the instance seal is not confirmed "
                      f"({seal.verdict}: {seal.detail}); the command was not run",
                      file=sys.stderr)
                return 2
            test = mint_test_id()
            env = {k: v for k, v in os.environ.items() if k != TEST_ID_ENV}
            env[TEST_ID_ENV] = test
            if timeout is not None:
                env[PROOF_BUDGET_ENV] = str(timeout)  # e6b25d61abc4
            argv = iso.wrap(["bash", "-c", command], cwd=cwd, instance_swap=swap)
            try:
                rc = run_owned(argv, env=env, cwd=cwd, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                print(f"cairn test --exec: timed out after {timeout}s", file=sys.stderr)
                rc = 124
            kill_what_it_started(test)
            # THE RUN'S OWN LOG DIRECTORY, OUT OF THE SWAP (bdd46aec0789), before it goes.
            carry = _carry_run_log(made, test)
            if carry.get("error"):
                print(f"cairn test --exec: the run log was not carried out of the swap: "
                      f"{carry['error']}", file=sys.stderr)
            return rc
        finally:
            if made:
                shutil.rmtree(Path(made).parent, ignore_errors=True)

    def _validation(self, *, claim, caller, method, verdict, evidence, falsifier, horizon) -> dict:
        """Assemble the ratified eight-field VALIDATION record (MAP.md:569)."""
        return {
            "claim": claim,
            "caller": caller,
            "date": datetime.now().isoformat(timespec="seconds"),
            "method": method,
            "verdict": verdict,
            "evidence": evidence,
            "falsifier": falsifier,
            "horizon": horizon,
        }
