"""tiers — the tester's reseal tiers: reseal every yellow component and its dependents when asked.

Ticket 810fb2fc4a15, outline 9.4.2.3.7.2 (the hourly tier). A component that passed its own
proofs at commit is in service, YELLOW, until what depends on it is resealed (ticket
ee4e874a2d61). ``reseal_yellow`` is that reseal, reached over the bus as the tester's
``reseal-yellow`` verb:

  1. it takes the run lock without waiting; a run already holding it refuses this one by name,
     and nothing runs;
  2. it asks codemother's ``inspect`` over the bus for the yellow set (both kinds: a proof whose
     reached component moved, and a component waiting on its dependents). This module keeps no
     second reading of yellow and imports nothing of codemother's (RULE 1); an absent or refusing
     codemother raises InspectRefused and nothing is resealed;
  3. per component, in sorted order, it reseals that component's yellow proofs through
     ``reseal_all(..., rerun_proven=True)`` — a yellow proof mostly still stands proven by its own
     fingerprint, and only a re-run re-takes its reached digests — and COMMITS that component's
     reseals, path-limited, before starting the next. A run killed after component k leaves 1..k
     committed; there is never one commit for the whole set (a 964-file commit idles the fleet);
  4. the reds go to red_tickets.ticket_what_is_new (scan_orphans=False: a named set never walks
     the tree), and the reply names each proof with its verdict;
  5. the wall time, the sum across the batches, is recorded once at the end.

CONVERGENCE (a labeled hypothesis, the ticket's constraint): a green reseal whose own fingerprint
did not move leaves the component's seal digest where it was, so one run settles what it read.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs

LOCK_NAME = "reseal-yellow.lock"
RECORD_NAME = "reseal-yellow.jsonl"
TICKET = "810fb2fc4a15"
JOURNAL = ".artifact-journal.jsonl"
_PROOF_ENV = "CAIRN_TESTER_TEST_ID"
_INSPECT_TIMEOUT = 600


class ResealYellowBusy(RuntimeError):
    """A reseal-yellow run already holds the lock; this one ran nothing."""


def default_ticketer():
    """The run's ticketer: red_tickets.ticket_what_is_new, resolved at call time."""
    from cairn.devices.tester import red_tickets
    return red_tickets.ticket_what_is_new


def _home() -> Path:
    from cairn.devices.tester.isolation import ROOTS
    return Path(ROOTS["instance"])


def ask_inspect(root=None) -> dict:
    """codemother's inspect report, asked over the bus. Inside a proof (or a held scratch world)
    the ask rides inspect_wire's scratch codemother; otherwise the live one. A refusal raises."""
    from cairn.tools.inspect_wire import inspect_wire as iw
    kwargs = {} if root is None else {"root": Path(root)}
    if "bus" in iw._HELD or os.environ.get(_PROOF_ENV):
        return iw.ask("inspect", **kwargs)
    from cairn.tools.bus_client.bus_client import reach
    try:
        reply = reach("codemother").request(
            sender="tester", to="codemother", channel="personal", verb="inspect",
            why=f"reseal-yellow ({TICKET}): the yellow set",
            body={"judge": "inspect", "args": iw.wire_encode([]), "kwargs": iw.wire_encode(kwargs)},
            timeout=_INSPECT_TIMEOUT)
    except Exception as exc:  # noqa: BLE001 — every failure to reach her is the same refusal
        raise iw.InspectRefused("inspect", f"no answer from codemother over the bus: "
                                           f"{type(exc).__name__}: {exc}") from exc
    body = (reply or {}).get("body") or {}
    if (reply or {}).get("sender") != "codemother" or not body.get("accepted"):
        raise iw.InspectRefused("inspect", body.get("reason") or f"no answer from codemother: {reply}",
                                body.get("raised"))
    return iw.wire_decode(body["data"])


def yellow_proofs(report: dict, root) -> list[Path]:
    """The proofs inspect's yellow names, deduped and sorted. ``root`` is the census root inspect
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


def _commit_component(repo: Path, comp: Path) -> str | None:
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
    done = _git(repo, "commit", "-q", "-m", f"{TICKET} reseal-yellow: {rel} resealed", "--", *changed)
    if done.returncode:
        raise RuntimeError(f"reseal-yellow could not commit {rel}: {(done.stderr or done.stdout).strip()}")
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def reseal_yellow(root=None, *, tester=None, raiser=None, ticketer=None, home=None,
                  commit: bool = True, timeout: int = 120, trouble_root=None) -> dict:
    """Reseal every yellow component's proofs and the dependents waiting on it (module doc).
    Returns {proofs: [{proof, verdict}], red, commits, batches, wall_seconds, refusals,
    orphans, failed}."""
    from cairn.tools.base import flock
    home = Path(home) if home is not None else _home()
    home.mkdir(parents=True, exist_ok=True)
    with open(home / LOCK_NAME, "a+") as held:
        try:
            flock.lock(held, block=False)
        except (BlockingIOError, OSError) as exc:
            raise ResealYellowBusy(f"reseal-yellow is already running (lock {home / LOCK_NAME} is "
                                   f"held); this run ran no proof") from exc
        try:
            return _run(root, tester=tester, raiser=raiser, ticketer=ticketer, home=home,
                        commit=commit, timeout=timeout, trouble_root=trouble_root)
        finally:
            flock.unlock(held)


def _run(root, *, tester, raiser, ticketer, home, commit, timeout, trouble_root) -> dict:
    from cairn.devices.tester import reseal as reseal_mod
    report = ask_inspect(root)
    census = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    repo = census.parent
    proofs = yellow_proofs(report, census)
    groups: dict[Path, list[Path]] = {}
    for p in proofs:
        groups.setdefault(p.parent.parent, []).append(p)
    results, refusals, commits, batches, orphans, failed = [], [], [], [], [], []
    for comp in sorted(groups, key=lambda c: c.as_posix()):
        start = time.monotonic()
        rel = comp.relative_to(repo).as_posix()
        present = [p for p in groups[comp] if p.is_file()]
        orphans += [_orphan(p, repo) for p in groups[comp] if not p.is_file()]
        # ONE COMPONENT'S FAILURE NEVER ABORTS THE REST (ticket 13dde9c94a6f): an Exception is
        # recorded in the reply and the run goes on; a kill (BaseException) still stops it.
        try:
            if present:
                out = reseal_mod.reseal_all(present, tester=tester, raiser=raiser, timeout=timeout,
                                            trouble_root=trouble_root, rerun_proven=True,
                                            order_root=repo)
                results += out["results"]
                refusals += out["refusals"]
        except Exception as exc:  # noqa: BLE001 — named in the reply, never swallowed
            failed.append({"component": rel, "error": f"{type(exc).__name__}: {exc}"})
        try:
            sha = _commit_component(repo, comp) if commit else None
        except Exception as exc:  # noqa: BLE001 — named in the reply, never swallowed
            failed.append({"component": rel, "error": f"commit: {type(exc).__name__}: {exc}"})
            sha = None
        if sha:
            commits.append(sha)
        batches.append({"component": rel, "seconds": time.monotonic() - start})
    red = [_rel(r["proof"], repo) for r in results if r.get("outcome") == "red"]
    # A FAILED COMPONENT IS TICKETED, NOT ONLY REPORTED (Law 7; ticket 13dde9c94a6f outcome 3):
    # the reply names it for the asker, and the ticketer files it so it is not lost.
    raised = [{"kind": "failed", "path": f["component"], "keys": [f"failed:{f['component']}"],
               "why": f["error"]} for f in failed]
    if red or orphans or raised:
        (ticketer or default_ticketer())(results, scan_orphans=False, repo_root=repo,
                                         orphans=orphans, failed=raised)
    wall = sum(b["seconds"] for b in batches)
    reply = {"proofs": [{"proof": _rel(r["proof"], repo), "verdict": _verdict(r)} for r in results],
             "red": red, "refusals": refusals, "commits": commits, "batches": batches,
             "wall_seconds": wall, "orphans": orphans, "failed": failed}
    if proofs:
        with open(home / RECORD_NAME, "a", encoding="utf-8") as rec:
            rec.write(json.dumps({"at": datetime.now().isoformat(timespec="seconds"),
                                  "proofs": len(proofs), "components": len(batches),
                                  "red": len(red), "commits": len(commits),
                                  "orphans": len(orphans), "failed": len(failed),
                                  "wall_seconds": wall}) + "\n")
    return reply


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
