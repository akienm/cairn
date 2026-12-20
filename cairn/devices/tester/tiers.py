"""tiers — the tester's reseal tiers: the hourly reseal of what is yellow, the daily run of every proof, and the weekly run.

Ticket 810fb2fc4a15, outline 9.4.2.3.7.2 (the hourly tier). A component that passed its own
proofs at commit is in service, YELLOW, until what depends on it is resealed (ticket
ee4e874a2d61). ``reseal_yellow`` is that reseal, reached over the bus as the tester's
``reseal-yellow`` verb:

  1. it takes the run lock without waiting; a run already holding it refuses this one by name,
     and nothing runs;
  2. it asks codemother's ``yellow_set`` over the bus (ticket eea6630cd0aa; never the whole-repo
     ``inspect``, which held her ask thread ~14 min an hour) for the yellow set (both kinds: a proof whose
     reached component moved, and a component waiting on its dependents). This module keeps no
     second reading of yellow and imports nothing of codemother's (RULE 1); an absent or refusing
     codemother raises InspectRefused and nothing is resealed;
  3. per component, in seal_order (dependencies first, cycles named; ticket bf66856e64d9), it reseals that component's yellow proofs through
     ``reseal_all(..., rerun_proven=True)`` — a yellow proof mostly still stands proven by its own
     fingerprint, and only a re-run re-takes its reached digests — and COMMITS that component's
     reseals, path-limited, before starting the next. A run killed after component k leaves 1..k
     committed; there is never one commit for the whole set (a 964-file commit idles the fleet);
  4. the reds go to red_tickets.ticket_what_is_new (scan_orphans=False: a named set never walks
     the tree), and the reply names each proof with its verdict;
  5. the wall time, the sum across the batches, is recorded once at the end.

CONVERGENCE (a labeled hypothesis, the ticket's constraint): a green reseal whose own fingerprint
did not move leaves the component's seal digest where it was, so one run settles what it read.
Measured 2026-12-18 it did not: path order sealed a dependent before what it reached, and a seal
whose closure drifted (ticket 71ff46bd8f47) moved its digest mid-pass. So the pass seals in
``seal_order``, and reseal-yellow ends with ONE settle round: inspect is asked again, and a pass
member it still names as reaching another pass member that moved is resealed once more; what
inspect names after that is the reply's ``unsettled``, never looped on (ticket bf66856e64d9). The
order and the settle both read inspect's report, never a seal (RULE 1: the yellow reading is
codemother's, and tiers keeps no second one).

THE DAILY TIER (ticket cd40ac53f08a, outline 9.4.2.3.7.3: "Daily, in sleep: every proof").
``run_every_proof`` is the same run over a different set: every tracked ``*/proofs/test_*.py``
(``git ls-files``), sorted, each re-run through ``reseal_all(..., rerun_proven=True)`` — without
that lane a proof whose seal stands proven answers unchanged at rung 1 and nothing runs, which is
the hourly tier's set, not every proof. It shares this module's run: the ONE lock (a daily run and
an hourly run never seal at once; either refuses the other by name and runs nothing), one
component at a time, each component's reseals committed path-limited before the next. Its reds go
to red_tickets.ticket_what_is_new with ``scan_orphans=True`` — a whole-tree run walks the tree for
orphaned seals (outline 9.4.2.3.7.5) — and it records its wall time in its own record.
A NOTRUN tooth is not this module's: it is ticket eb27604ab267's, in the tester's run_proof, and
this run reports whatever reseal_all names.

THE WEEKLY TIER (ticket 346c75c2f8b7, outline 9.4.2.3.7.4). ``weekly_run`` holds the same lock and
runs two parts. PART 1 re-takes every standing hollow: each proof whose standing seal carries
``evidence.hollow[ticket]`` is grouped by that ticket, and the ticket's hollow is measured again over
its proofs through hollow.measure (a reading taken in a scratch worktree; it seals nothing). A
reading that names a hollow file now (a file the ticket built whose reversion reds no declared tooth:
the proof no longer refuses a hollow build; outline 9.4.2.3.8, "any other empty hollow is red", and a
plan-approved build reads green inside hollow.measure) is a red on each of those proofs. A reading
red for any other reason (a proof that never ran when its subject was taken away), or one that
cannot be taken (HollowUnmeasurable, or anything raised), is ``unmeasured``: named in the reply and the record,
never as green and never as red: "could not be measured" is not "red" either (Law 3). It is still
TICKETED (trouble weekly-run-unmeasured-hollows-are-reported-never-ticketed; outline 9.4.2.3.7.5,
nothing found is lost): each unmeasured hollow is one ticketer item of kind ``unmeasured``, keyed
``unmeasured:<ticket>`` on the hollow's first proof, so an open ticket on that proof dedups it and a
week that meets it again casts nothing new. PART 2 is
the daily run's set on this box, re-run and sealed through reseal_all, so each box's weekly run is
its own and the box's tester stays the one sealer (9.4.2.3.3.1). Then the ticketer, once, with the
orphan scan on: part 1's reds ride the same call as part 2's results, so a proof red both ways is
one red_keys entry and one ticket (red_tickets keys one ticket per proof).
COST (a labeled hypothesis, measured only in part): 182 tickets carried a standing hollow over 199
of 1112 tracked proofs on 2026-12-13, and one hollow re-take costs one baseline plus one pass per
file over its proofs, so part 1 is hours on this corpus; weekly, in sleep, is where that fits.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs

LOCK_NAME = "reseal-yellow.lock"   # the one tier lock: the daily run takes it too
RECORD_NAME = "reseal-yellow.jsonl"
DAILY_RECORD_NAME = "run-every-proof.jsonl"
TICKET = "810fb2fc4a15"
DAILY_TICKET = "cd40ac53f08a"
WEEKLY_RECORD_NAME = "weekly-run.jsonl"
WEEKLY_TICKET = "346c75c2f8b7"
JOURNAL = ".artifact-journal.jsonl"
_PROOF_ENV = "CAIRN_TESTER_TEST_ID"
_INSPECT_TIMEOUT = 600


class ResealYellowBusy(RuntimeError):
    """A tier run (reseal-yellow or run-every-proof) already holds the lock; this one ran nothing.
    The message names the run that was refused."""


TierBusy = ResealYellowBusy


def default_ticketer():
    """The run's ticketer: red_tickets.ticket_what_is_new, resolved at call time."""
    from cairn.devices.tester import red_tickets
    return red_tickets.ticket_what_is_new


def _home() -> Path:
    from cairn.devices.tester.isolation import ROOTS
    return Path(ROOTS["instance"])


def ask_yellow(root=None) -> dict:
    """codemother's yellow set, asked over the bus as ``{"yellow": [...]}``: her judge
    ``yellow_set``, never the whole-repo ``inspect`` (ticket eea6630cd0aa). Inside a proof (or a
    held scratch world) the ask rides inspect_wire's scratch codemother; otherwise the live one.
    A refusal raises.

    WHY NOT inspect. Until 2026-12-17 this asked ``inspect`` for one list of its reply: every sieve
    over every row, ~854 s CPU inside the bus process, every hour. Measured that day: envelope
    f556b3784b78 (21:00:02 UTC) held codemother's ask thread at 593 s CPU at 21:10, and she answered
    no commons ask from 20:46 to 21:14. yellow_set reads the same list (ticket 3ecc37cfc29a) in
    57.7 s over the same tree."""
    from cairn.tools.inspect_wire import inspect_wire as iw
    kwargs = {} if root is None else {"root": Path(root)}
    if "bus" in iw._HELD or os.environ.get(_PROOF_ENV):
        return {"yellow": iw.ask("yellow_set", **kwargs)}
    from cairn.tools.bus_client.bus_client import reach
    try:
        reply = reach("codemother").request(
            sender="tester", to="codemother", channel="personal", verb="inspect",
            why=f"reseal-yellow ({TICKET}): the yellow set",
            body={"judge": "yellow_set", "args": iw.wire_encode([]), "kwargs": iw.wire_encode(kwargs)},
            timeout=_INSPECT_TIMEOUT)
    except Exception as exc:  # noqa: BLE001 — every failure to reach her is the same refusal
        raise iw.InspectRefused("yellow_set", f"no answer from codemother over the bus: "
                                              f"{type(exc).__name__}: {exc}") from exc
    body = (reply or {}).get("body") or {}
    if (reply or {}).get("sender") != "codemother" or not body.get("accepted"):
        raise iw.InspectRefused("yellow_set", body.get("reason") or f"no answer from codemother: {reply}",
                                body.get("raised"))
    return {"yellow": iw.wire_decode(body["data"])}


def yellow_proofs(report: dict, root) -> list[Path]:
    """The proofs the yellow set names, deduped and sorted. ``root`` is the census root it
    read (``at`` is relative to it); ``waiting_on`` is relative to its parent, the repo."""
    root = Path(root)
    repo = root.parent
    out = set()
    for y in report.get("yellow") or []:
        at = root / y["at"]
        if y.get("kind") == "component-waits-on-dependents":
            out.update((at / "proofs").glob("test_*.py"))
            out.update(repo / w for w in y.get("waiting_on") or [])
        else:
            name = (y.get("values") or {}).get("proof") or y.get("proof")
            if name:
                out.add(at / "proofs" / name)
    return sorted(out, key=lambda p: p.as_posix())


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, **windowless_kwargs())


def _commit_component(repo: Path, comp: Path, label: str = f"{TICKET} reseal-yellow") -> str | None:
    """Commit what this component's reseal changed — its validations and the journal — by path.
    Returns the sha, or None when nothing changed. A failed commit raises (Law 7)."""
    rel = comp.relative_to(repo).as_posix()
    paths = [f"{rel}/validations"] + ([JOURNAL] if (repo / JOURNAL).exists() else [])
    changed = [line[3:] for line in _git(repo, "status", "--porcelain", "-uall", "--", *paths)
               .stdout.splitlines() if line.strip()]
    if not changed:
        return None
    add = _git(repo, "add", "--", *changed)
    if add.returncode:
        raise RuntimeError(f"reseal-yellow could not stage {rel}: {add.stderr.strip()}")
    if _git(repo, "diff", "--cached", "--quiet", "--", *changed).returncode == 0:
        return None
    done = _git(repo, "commit", "-q", "-m", f"{label}: {rel} resealed", "--", *changed)
    if done.returncode:
        raise RuntimeError(f"reseal-yellow could not commit {rel}: {(done.stderr or done.stdout).strip()}")
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def reseal_yellow(root=None, *, tester=None, raiser=None, ticketer=None, home=None,
                  commit: bool = True, timeout: int = 120, trouble_root=None) -> dict:
    """Reseal every yellow component's proofs and the dependents waiting on it (module doc).
    Returns {proofs: [{proof, verdict}], red, commits, batches, wall_seconds, refusals,
    orphans, failed}."""
    def run():
        report = ask_yellow(root)
        census = _census(root)
        return _run(yellow_proofs(report, census), census.parent, tester=tester, raiser=raiser,
                    ticketer=ticketer, home=home, commit=commit, timeout=timeout,
                    trouble_root=trouble_root, rerun_proven=True, scan_orphans=False,
                    label=f"{TICKET} reseal-yellow", record=RECORD_NAME,
                    edges=reached_edges(report, census),
                    reask=lambda: reached_edges(ask_yellow(root), census))
    return _locked("reseal-yellow", home, run)


def run_every_proof(root=None, *, tester=None, raiser=None, ticketer=None, home=None,
                    commit: bool = True, timeout: int = 120, trouble_root=None) -> dict:
    """The daily tier (ticket cd40ac53f08a, module doc): every tracked proof re-run and sealed,
    component by component, under the one tier lock; reds and orphans go to the ticketer.
    Returns the same reply as reseal_yellow."""
    def run():
        census = _census(root)
        repo = census.parent
        return _run(tracked_proofs(repo), repo, tester=tester, raiser=raiser, ticketer=ticketer,
                    home=home, commit=commit, timeout=timeout, trouble_root=trouble_root,
                    rerun_proven=True, scan_orphans=True,
                    label=f"{DAILY_TICKET} run-every-proof", record=DAILY_RECORD_NAME)
    return _locked("run-every-proof", home, run)


def weekly_run(root=None, *, tester=None, raiser=None, ticketer=None, hollower=None, home=None,
               commit: bool = True, timeout: int = 120, trouble_root=None) -> dict:
    """The weekly tier (ticket 346c75c2f8b7, module doc): part 1 re-takes every standing hollow,
    part 2 re-runs and seals every proof this box tracks, then the ticketer once with the orphan
    scan on. ``hollower(ticket, proofs) -> finding`` is hollow.measure's reading (default).
    Returns the daily run's reply plus ``hollows`` [{ticket, proofs, verdict, hollow|why}] and
    ``hollow_red`` (the proofs part 1 found red)."""
    def run():
        census = _census(root)
        repo = census.parent
        proofs = tracked_proofs(repo)
        hollows = rehollow(proofs, repo, hollower or default_hollower(repo, timeout))
        also = [{"proof": str(p), "outcome": "red",
                 "teeth_red": [f"hollow:{h['ticket']}:{f}" for f in h.get("hollow") or ["*"]]}
                for h in hollows if h["verdict"] == "red" for p in h["proofs"]]
        unmeasured = [{"kind": "unmeasured", "path": h["proofs"][0],
                       "keys": [f"unmeasured:{h['ticket']}"], "ticket": h["ticket"],
                       "proofs": list(h["proofs"]), "why": h.get("why")}
                      for h in hollows if h["verdict"] == "unmeasured" and h["proofs"]]
        reply = _run(proofs, repo, tester=tester, raiser=raiser, ticketer=ticketer, home=home,
                     commit=commit, timeout=timeout, trouble_root=trouble_root,
                     rerun_proven=True, scan_orphans=True,
                     label=f"{WEEKLY_TICKET} weekly-run", record=WEEKLY_RECORD_NAME, also=also,
                     unmeasured=unmeasured,
                     note={"hollows": len(hollows),
                           "hollow_red": sum(h["verdict"] == "red" for h in hollows),
                           "hollow_unmeasured": sum(h["verdict"] == "unmeasured" for h in hollows)})
        reply["hollows"] = hollows
        reply["hollow_red"] = sorted({_rel(r["proof"], repo) for r in also})
        return reply
    return _locked("weekly-run", home, run)


def standing_hollows(proofs) -> dict[str, list[Path]]:
    """{ticket: [proofs]} for every proof whose standing seal carries a hollow reading of that
    ticket (reseal.hollow_tickets: the reading rides the seal only while its fingerprint holds)."""
    from cairn.devices.tester.reseal import hollow_tickets
    by: dict[str, list[Path]] = {}
    for p in proofs:
        for tid in sorted(hollow_tickets(p)):
            by.setdefault(tid, []).append(Path(p))
    return by


def rehollow(proofs, repo: Path, hollower) -> list[dict]:
    """Part 1: re-take each standing hollow, ticket by ticket in sorted order. A red reading is a
    red; one that raises is ``unmeasured`` with its why, and the run goes on (Law 7: named)."""
    out = []
    for tid, group in sorted(standing_hollows(proofs).items()):
        rels = [_rel(p, repo) for p in group]
        try:
            finding = hollower(tid, group)
        except Exception as exc:  # noqa: BLE001 — named in the reply, never read as green
            out.append({"ticket": tid, "proofs": rels, "verdict": "unmeasured",
                        "why": f"{type(exc).__name__}: {exc}"})
            continue
        hollow = list(finding.get("hollow") or [])
        if hollow:   # files whose reversion reds no tooth: the proofs pass a hollow build
            out.append({"ticket": tid, "proofs": rels, "verdict": "red", "hollow": hollow})
        elif str(finding.get("verdict")).lower() == "green":
            out.append({"ticket": tid, "proofs": rels, "verdict": "green", "hollow": []})
        else:        # red for another reason (unran, all skipped): the reading says nothing
            out.append({"ticket": tid, "proofs": rels, "verdict": "unmeasured",
                        "why": "; ".join(finding.get("reasons") or []) or "red with no hollow file"})
    return out


def default_hollower(repo: Path, timeout: int = 120):
    """hollow.measure over the named proofs: a reading in a scratch worktree that seals nothing,
    resolved at call time."""
    def measure(tid: str, proofs) -> dict:
        from cairn.devices.tester import hollow
        return hollow.measure(tid, repo_root=Path(repo), timeout=timeout,
                              proofs=[str(p) for p in proofs])
    return measure


def tracked_proofs(repo) -> list[Path]:
    """Every proof git tracks in ``repo``: ``git ls-files '*/proofs/test_*.py'``, sorted. A
    failed listing raises (Law 7): a run over an empty set would read as all green."""
    repo = Path(repo)
    listed = _git(repo, "ls-files", "--", "*/proofs/test_*.py")
    if listed.returncode:
        raise RuntimeError(f"run-every-proof could not list the proofs in {repo}: "
                           f"{(listed.stderr or listed.stdout).strip()}")
    return sorted((repo / line for line in listed.stdout.splitlines() if line.strip()),
                  key=lambda p: p.as_posix())


def _census(root) -> Path:
    return Path(root) if root is not None else Path(__file__).resolve().parents[2]


def _locked(name: str, home, run):
    """Run ``run`` holding the one tier lock without waiting; a held lock refuses by name."""
    from cairn.tools.base import flock
    home = Path(home) if home is not None else _home()
    home.mkdir(parents=True, exist_ok=True)
    with open(home / LOCK_NAME, "a+") as held:
        try:
            flock.lock(held, block=False)
        except (BlockingIOError, OSError) as exc:
            raise ResealYellowBusy(f"{name} refused: a tier run is already running (lock "
                                   f"{home / LOCK_NAME} is held); this run ran no proof") from exc
        _write_run_stamp(home, name)
        try:
            return run()
        finally:
            flock.unlock(held)


# THE RUN STAMP (ticket 91a3a77c7eeb). Every tier reads its set at its own start, so a run that
# began after a reseal-yellow ask was posted covers that ask. The stamp names the last run to take
# the one tier lock and when it began, in bus.post's envelope 'date' shape (local, to the second).
RUN_STAMP_NAME = "tier-run.json"


def _write_run_stamp(home: Path, name: str) -> None:
    import uuid
    stamp = {"run": uuid.uuid4().hex, "tier": name,
             "started": datetime.now().isoformat(timespec="seconds")}
    tmp = home / (RUN_STAMP_NAME + ".tmp")
    tmp.write_text(json.dumps(stamp))
    os.replace(tmp, home / RUN_STAMP_NAME)


def last_run(home=None) -> dict | None:
    """The last tier run to take the lock: {run, tier, started}, or None if none ever has."""
    home = Path(home) if home is not None else _home()
    try:
        stamp = json.loads((home / RUN_STAMP_NAME).read_text())
    except (OSError, ValueError):
        return None
    return stamp if isinstance(stamp, dict) and stamp.get("run") and stamp.get("started") else None


def _run(proofs, repo, *, tester, raiser, ticketer, home, commit, timeout, trouble_root,
         rerun_proven, scan_orphans, label, record, also=(), note=None,
         unmeasured=(), edges=(), reask=None) -> dict:
    from cairn.devices.tester import reseal as reseal_mod
    home = Path(home) if home is not None else _home()
    groups: dict[Path, list[Path]] = {}
    for p in proofs:
        groups.setdefault(p.parent.parent, []).append(p)
    results, refusals, commits, batches, orphans, failed = [], [], [], [], [], []
    order, cycles = seal_order(groups, edges)
    settled_once: set[Path] = set()

    def one(comp: Path, proofs_of) -> None:
        nonlocal results, refusals, commits, batches, orphans, failed
        start = time.monotonic()
        rel = comp.relative_to(repo).as_posix()
        present = [p for p in proofs_of if p.is_file()]
        orphans += [_orphan(p, repo) for p in proofs_of if not p.is_file()]
        # ONE COMPONENT'S FAILURE NEVER ABORTS THE REST (ticket 13dde9c94a6f): an Exception is
        # recorded in the reply and the run goes on; a kill (BaseException) still stops it.
        try:
            if present:
                out = reseal_mod.reseal_all(present, tester=tester, raiser=raiser, timeout=timeout,
                                            trouble_root=trouble_root, rerun_proven=rerun_proven,
                                            order_root=repo)
                results += out["results"]
                refusals += out["refusals"]
        except Exception as exc:  # noqa: BLE001 — named in the reply, never swallowed
            failed.append({"component": rel, "error": f"{type(exc).__name__}: {exc}"})
        try:
            sha = _commit_component(repo, comp, label) if commit else None
        except Exception as exc:  # noqa: BLE001 — named in the reply, never swallowed
            failed.append({"component": rel, "error": f"commit: {type(exc).__name__}: {exc}"})
            sha = None
        if sha:
            commits.append(sha)
        batches.append({"component": rel, "seconds": time.monotonic() - start})

    for comp in order:
        one(comp, groups[comp])
    # THE SETTLE ROUND (ticket bf66856e64d9 outcome 3): a component sealed in this pass whose
    # recorded reach of another pass member no longer matches that member's seal is resealed once
    # more; what still moves after that round is named, never looped on.
    unsettled: list[str] = []
    if reask is not None:
        for comp in _movers(order, reask()):
            settled_once.add(comp)
            one(comp, [p for p in groups[comp] if p.is_file()])
        if settled_once:
            unsettled = [c.relative_to(repo).as_posix() for c in _movers(order, reask())]
        # a proof resealed twice is answered once, by its last run
        results = list({str(r.get("proof")): r for r in results}.values())
    red = [_rel(r["proof"], repo) for r in results if r.get("outcome") == "red"]
    # owed (ticket 4df5829e57b8): proofs this host could not measure, counted apart from red
    owed = [_rel(r["proof"], repo) for r in results if r.get("outcome") == "owed"]
    # A FAILED COMPONENT IS TICKETED, NOT ONLY REPORTED (Law 7; ticket 13dde9c94a6f outcome 3):
    # the reply names it for the asker, and the ticketer files it so it is not lost.
    raised = [{"kind": "failed", "path": f["component"], "keys": [f"failed:{f['component']}"],
               "why": f["error"]} for f in failed]
    # a whole-tree run always asks: its orphan scan is the ticketer's, and runs every time
    # ``also``: reds a run found outside reseal_all (the weekly run's hollow re-takes), handed
    # in the same call so a proof red both ways is one ticket
    # ``unmeasured``: the weekly run's hollows that could not be read (module doc), handed in
    # only when there are some, so a ticketer that predates the kind is asked as before
    # THE RECORD IS WRITTEN WHATEVER THE TICKETER DOES (ticket 5283c90876ef, Law 7): measured
    # 2026-12-14, the 10:33 hourly's ticketer raised RedTicketRefused after the last component and
    # the run left no record line, so what failed was recorded nowhere. The ticketer runs inside
    # the try; the record, carrying the failed list and the ticketer's error, is appended in the
    # finally; the raise still reaches the caller.
    ticketer_error = None
    try:
        if red or orphans or raised or scan_orphans or also or unmeasured:
            (ticketer or default_ticketer())(results + list(also), scan_orphans=scan_orphans, repo_root=repo,
                                             orphans=orphans, failed=raised,
                                             **({"unmeasured": list(unmeasured)} if unmeasured else {}))
    except Exception as exc:  # noqa: BLE001 — recorded below, then re-raised
        ticketer_error = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        wall = sum(b["seconds"] for b in batches)
        if proofs:
            with open(home / record, "a", encoding="utf-8") as rec:
                rec.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"),
                                      "proofs": len(proofs), "components": len(batches),
                                      "red": len(red), "owed": len(owed), "commits": len(commits),
                                      "orphans": len(orphans), "failed": failed,
                                      "wall_seconds": wall,
                                      **({"ticketer_error": ticketer_error} if ticketer_error else {}),
                                      **(note or {})}) + "\n")
    reply = {"proofs": [{"proof": _rel(r["proof"], repo), "verdict": _verdict(r)} for r in results],
             "red": red, "owed": owed, "refusals": refusals, "commits": commits, "batches": batches,
             "wall_seconds": wall, "orphans": orphans, "failed": failed,
             "order": [c.relative_to(repo).as_posix() for c in order], "cycles": cycles,
             "resettled": sorted(c.relative_to(repo).as_posix() for c in settled_once),
             "unsettled": unsettled}
    return reply


def reached_edges(report: dict, root) -> set[tuple[Path, Path]]:
    """{(dependent component, component it reached)}, read from inspect's yellow (RULE 1: tiers
    reads inspect's report, never a seal). Each ``component-waits-on-dependents`` names the reached
    component at ``at`` and each dependent by its proof in ``waiting_on``: the same pairs the
    dependent-side finding names, seen from the reached side. Inspect gives that kind no red
    component (red wins), so a pass never orders after a red one: it carries no edge here."""
    root = Path(root)
    repo = root.parent
    out: set[tuple[Path, Path]] = set()
    for y in report.get("yellow") or []:
        if y.get("kind") == "component-waits-on-dependents":
            out.update(((repo / w).parent.parent, root / y["at"]) for w in y.get("waiting_on") or [])
    return out


def seal_order(groups, edges=()) -> tuple[list[Path], list[list[str]]]:
    """THE ORDER ONE PASS SEALS IN (ticket bf66856e64d9, outline 9.4.2.3.7.2; Q#342).

    A component's seals record the seal digest of every component its proofs reached. Sealed
    before what it reaches, it records a digest the pass then moves, and reads yellow again the
    next hour: the tier never converged (measured 2026-12-18: 108 components, one 84-member cycle
    in the reached graph). So the pass's components are condensed into their strongly connected
    components (Tarjan) over ``edges`` (``reached_edges``: inspect's report) and the condensation
    is sealed dependencies first, ties alphabetical by the smallest member's path; inside a cycle
    the members seal alphabetically, and each cycle is returned by name. Only edges between the
    pass's own components count: the tier's reach is unchanged (that is Q#342, Akien's). Returns
    (components in order, [[cycle members, repo-relative]])."""
    comps = sorted(groups, key=lambda c: c.as_posix())
    repo = _common_repo(comps)
    rel = {c: (c.relative_to(repo).as_posix() if repo else c.as_posix()) for c in comps}
    member = set(comps)
    deps: dict[Path, list[Path]] = {c: [] for c in comps}
    for d, r in edges:
        if d in member and r in member and d != r and r not in deps[d]:
            deps[d].append(r)
    for c in comps:
        deps[c].sort(key=lambda d: d.as_posix())
    index: dict[Path, int] = {}
    low: dict[Path, int] = {}
    stack: list[Path] = []
    on: set[Path] = set()
    sccs: list[list[Path]] = []
    for root in comps:  # iterative Tarjan: an 84-member cycle is deep for recursion's comfort
        if root in index:
            continue
        work = [(root, 0)]
        while work:
            v, i = work.pop()
            if i == 0:
                index[v] = low[v] = len(index)
                stack.append(v)
                on.add(v)
            if i < len(deps[v]):
                work.append((v, i + 1))
                w = deps[v][i]
                if w not in index:
                    work.append((w, 0))
                elif w in on:
                    low[v] = min(low[v], index[w])
                continue
            if low[v] == index[v]:
                scc = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    scc.append(w)
                    if w == v:
                        break
                sccs.append(sorted(scc, key=lambda c: c.as_posix()))
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[v])
    of = {c: n for n, scc in enumerate(sccs) for c in scc}
    needs = {n: {of[d] for c in scc for d in deps[c]} - {n} for n, scc in enumerate(sccs)}
    order: list[Path] = []
    done: set[int] = set()
    while len(done) < len(sccs):
        ready = [n for n in range(len(sccs)) if n not in done and needs[n] <= done]
        n = min(ready, key=lambda k: sccs[k][0].as_posix())
        order += sccs[n]
        done.add(n)
    cycles = [[rel[c] for c in scc] for scc in sccs if len(scc) > 1]
    return order, sorted(cycles)


def _common_repo(comps):
    """The repo the components sit in: the parent of their census root (``<repo>/cairn/<dir>``)."""
    for c in comps:
        for parent in c.parents:
            if parent.name == "cairn" and (parent.parent / ".git").exists():
                return parent.parent
    return None


def _movers(order, edges) -> list[Path]:
    """The pass members inspect still names as reaching another pass member whose seal moved."""
    member = set(order)
    hit = {d for d, r in edges if d in member and r in member and d != r}
    return [c for c in order if c in hit]


def _orphan(proof: Path, repo: Path) -> dict:
    """A yellow proof whose file is gone: its seal is an orphan, in red_tickets.orphan_keys's
    shape, so the ticketer dedups it against open tickets the way a whole-tree scan does
    (outline 9.4.2.3.7.5: every orphaned file a run sees is ticketed, not raised)."""
    seal = _rel(proof.parent.parent / "validations" / f"{proof.stem}.json", repo)
    gone = _rel(proof, repo)
    return {"kind": "orphan", "path": seal, "keys": [f"orphan:{seal}"],
            "why": f"a seal whose proof {gone} is gone"}


def _rel(proof, repo: Path) -> str:
    p = Path(proof)
    if not p.is_absolute():
        return p.as_posix()
    try:
        return p.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def _verdict(result: dict) -> str:
    outcome = result.get("outcome")
    if outcome in ("resealed", "sealed", "unchanged"):
        return "green"
    return outcome or "unknown"
