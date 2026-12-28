"""Is this ticket's build LOAD-BEARING, or does its proof pass over it?

Law 8 says nothing enters proven-space without a proof a hollow build could not pass, and
until now that was a sentence a builder read and then judged themselves against. This module
is the measurement: it takes the build the ticket claims (its decompose berth's ``writes_to``),
puts each of those files back the way it was BEFORE the build, re-runs the proof the crossing
names, and reads which of the proof's DECLARED teeth went red. A file whose reversion reds no
declared tooth is a file the proof does not actually check — the ticket's green would survive
its absence, which is precisely what "hollow" means.

WHY THE REVERSION AND NOT A MUTATION. A mutation operator (flip a comparison, drop a return)
measures whether the proof is sensitive to a *plausible defect*; this measures whether it is
sensitive to *the change the ticket was cast to make*. Those are different questions and only
the second one answers "did this voyage earn its crossing". Mutation testing is explicitly out
of the ticket's bounds for that reason, not because it is harder.

TWO THINGS THIS DELIBERATELY REFUSES TO MEASURE, and both refusals are named on the record
rather than silently skipped, because a skip list is the natural home of a hollow green:

  1. **The instrument: a proof this ticket's crossings name, or a ``proofs/`` module one of
     them imports.** Reverting the instrument makes the reading meaningless — the
     reverted proof either errors out or simply no longer contains the teeth, so every declared
     tooth reads "red" and the check passes trivially. Any OTHER file under ``proofs/`` the
     build wrote is the build's subject and is measured like source (ticket 763379e32e3b,
     measured on 580ad3b46cd0: its build moved two checks out of another component's proof,
     every file it wrote sat under ``proofs/``, and the run measured nothing). That is a hollow check inside the hollow
     checker, which is the one defect this module has no standing to ship. So proofs are
     skipped, LISTED, and — the part that keeps the list from becoming the escape hatch — a run
     in which EVERY file was skipped is a RED, not a pass over an empty set.
  2. **A file outside this repo AND outside the commons.** There is no worktree of it to revert
     in. A CairnCommons file is no longer one of these (ticket b312ff041558, Akien's answer to
     open-90d38cb2bdca, "a agreed"): node classes are read as code by transitions, so they are
     proved like code. The commons gets a worktree of its own at its HEAD, linked beside the
     repo's worktree under the name every reader spells (``_REPO_ROOT.parent / "CairnCommons"``),
     and a commons file is reverted there to the commons repo's OWN pre-build commit — the same
     anchor rule, asked of the commons history.

AND ONE THING IT CANNOT MEASURE, MEASURED RATHER THAN GUESSED AT: a proof that is not
WORKTREE-PORTABLE. A worktree is a checkout of this repo at another path, so a proof that
reaches outside the repo by a RELATIVE path resolves somewhere that does not exist there.
Measured 2026-09-09 on ``cairn/devices/trouble/proofs/test_trouble.py``, one of the proofs
ticket 9579a6f9cec6's crossings name: 37/37 green in the live tree, 36/37 in a worktree, the
one red being ``test_the_inspector_troubles_were_cleared_through_the_door`` — which looked for
``CairnCommons/troubles`` beside the repo root and found nothing beside a /tmp worktree. THAT
ONE IS FIXED (the proof now resolves the commons through ``git rev-parse --git-common-dir``,
37/37 both ways), but the CLASS is not, and the bound is what this paragraph is about. It
surfaces HONESTLY and never as a wrong number: the declared tooth is not green at HEAD, so the
baseline refuses with ``HollowUnmeasurable`` and no reading is attributed to any file (Law 3 —
"the measurement could not be taken" may not travel through the same return as "clean"). It is
a real bound on the verb's reach, not a bug in it, and the fix belongs to the PROOF each time.
    -> ticket a-proof-that-reaches-a-sibling-repo-by-relative-path-cannot-be-reproven-elsewhere

AND THE VERB'S COST IS THE CORPUS'S COST, NOT THE VERB'S — measured 2026-09-09 on 9579a6f9cec6
because the ticket's own WRONG INTENT clause fired at 364s against a 300s bound. Ten writes_to
files, two skipped, so nine passes (one baseline plus one per measured file) over the three
proofs that declare a tooth for it. The arithmetic is the whole finding, and it survived the
fix that followed: floor = passes x (cost of the declaring proofs), and the verb's own share is
the remainder.

  measured 2026-09-09, BEFORE     41.9 + 0.3 + 0.4 = 42.6s  ->  floor 9 x 42.6 = 383.4s
                                  whole run 364.0s           ->  verb's share -19.4s
  measured 2026-09-09, AFTER      10.8 + 0.3 + 0.4 = 11.5s  ->  floor 9 x 11.5 = 103.1s
                                  whole run 114.0s           ->  verb's share +10.9s

THE RED WAS NEVER THE LOOP, AND THE TICKET'S OWN REMEDY CLAUSE GUESSED THAT IT WAS. The clause
prescribed "the per-file loop shares one worktree and one instance swap" — both of which this
verb already did on the day the clause fired, so the named fix was already in place while the
threshold it named was right. What actually cost 35 of those 42.6 seconds was ONE TOOTH in
``cairn/devices/trouble/proofs/test_trouble.py`` calling the whole build_inspector nest to read
a single sieve: ~20 settled answers re-derived to obtain one (Law 1 at its plainest), paid nine
times over by a loop that was innocent. Asking the sieve directly took that proof from 45.4s to
10.5s with the same 0 findings over the same 54 rows, and the run from 364.0s to 114.0s.

So the verb's overhead is ~10% of a run and rises as the corpus shrinks around it: what looked
like ZERO before was the corpus drowning it. The levers, in order of size, are still not in
this file — fewer proof runs (the silent filter above, which took this from 501.7s), then a
cheaper proof, and that second one belongs to whoever owns the proof. What IS worth stating
here is the reflex to distrust: the obvious reading of a slow run is that the loop is wasteful,
and twice now the loop has been the cheapest thing in the measurement.

AND THE HEADROOM IS THIN AND SHRINKS BY GROWTH, NOT BY DEFECT. 114.0s against the ticket's 300s
bound is 2.6x, but the dominant term is a walk over ``device_census``'s 54 component rows, nine
times — so the bound is re-crossed by adding components, with nothing about this verb having
got worse. That is a measurement to re-take, not a margin to bank.

THE LIVE TREE IS NEVER TOUCHED. Every revert happens inside a scratch git worktree
(``scratch.scratch_worktree``) that removes itself and its registration at exit. The obvious
cheaper shape — revert in place, run, restore — leaves the operator's own tree in a state he
did not make the first time a run dies between the two acts, and his tree is his (Law 6).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from collections import Counter
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
from datetime import datetime
from pathlib import Path

from cairn.tools.scratch.scratch import git_env, scratch_dir, scratch_worktree
from cairn.tools.proof_coverage.proof_coverage import declared

from cairn.tools.base.crossings import buildme_crossing, proven_by_since_buildme
from cairn.tools.base.crossings import crossings_for
from cairn.tools.chain.chain import chain_for_ticket
from cairn.tools.base.transitions import ask_inspector  # codemother answers resolves_to (RULE 1)

REPO_ROOT = Path(__file__).resolve().parents[3]
from cairn.tools.base.address import ROOTS  # noqa: E402  (the one commons resolver)

COMMONS = ROOTS["commons"]

SKIP_INSTRUMENT = "under proofs/ — reverting the instrument makes the reading meaningless"
SKIP_OUTSIDE = "not a path in this repo — nothing to revert in a worktree of it"
SKIP_COMMONS_UNTRACKED = ("a commons path, and the commons is not a git repository — there is "
                          "no commit to revert it to")
COMMONS_NAME = "CairnCommons"  # the name every repo-relative reader spells beside the repo
COMMONS_KEY = COMMONS_NAME + "/"  # how a commons file is named in the finding
SKIP_RECORD = ("a record, not source — the system writes it and no proof asserts over it, "
               "so reverting it can only ever red nothing")

# THE THREE RECORD NAMES, and the list is closed on purpose. `history.json` (append-only, the
# voyage's own trail), `state.json` (compiled from the component's tickets, never hand-edited)
# and anything under `validations/` (written BY the tester about a proof) are the three files
# CLAUDE.md's Law 5 names as the component's records, beside its charter and its code. Every
# other .json in the tree stays measured, because plenty of them ARE source a proof reads —
# `machines/corrosion/constraint_set.json` is the constraint set the corrosion sieve walks, and
# a charter is read by the inspector. A broad "skip the json" would have swallowed those.
_RECORD_NAMES = frozenset({"history.json", "state.json"})
_RECORD_DIRS = frozenset({"validations"})


class HollowUnmeasurable(RuntimeError):
    """The measurement could not be TAKEN — said out loud, never reported as a pass.

    Law 3's distinction, held as a type: "we have not measured this" and "this measured clean"
    are different answers, and the only way to keep them different is for the first one to be
    unable to travel through the same return value as the second.
    """


def _ticket_path(ticket_id: str, commons: Path = COMMONS) -> Path:
    from cairn.tools.base.ticket_file import plans_of
    hits = plans_of(ticket_id, Path(commons) / "tickets")  # the plan, never its state
    if not hits:
        raise HollowUnmeasurable(f"hollow: no ticket file matches {ticket_id!r} in {commons}/tickets")
    return hits[0]


def _roots(repo_root: Path = REPO_ROOT, commons: Path = COMMONS) -> dict:
    """The world this measurement's CROSSINGS are derived from — built from the two roots
    ``measure`` is already handed, never from the live table.

    No new parameter was needed and none was added: ``repo_root`` and ``commons`` have always
    been how a caller says which world to measure, and the journals live in exactly those two
    places. Reaching past them to ``address.ROOTS`` would make a fixture run read the live
    corpus's journals for its own ticket id and derive nothing — a hollow reading of a world
    nobody asked about.
    """
    return {"repo": Path(repo_root), "commons": Path(commons), "instance": Path(commons)}


def _buildme_crossing(ticket: dict, roots: dict | None = None) -> dict:
    """The LATEST FORWARD crossing into BUILDME — latest, because a kicked-back ticket
    re-crosses, and the pre-build state that matters is the one before the build that stands.

    DERIVED FROM THE JOURNALS since 2026-09-10 (ruling crossings-are-derived-never-written).
    The rule is unchanged; ``direction`` is now actually checked, which the stored array could
    not do — it carried no direction field, so a disposition into BUILDME and a forward crossing
    into it were the same record and hollow would have reverted to the wrong world.
    """
    crossing = buildme_crossing(str(ticket.get("id") or ""), roots)
    if crossing is None:
        raise HollowUnmeasurable(
            "hollow: no journal in either root records a forward crossing into BUILDME for "
            f"ticket {ticket.get('id')!r}, so there is no 'before the build' to revert to. "
            "A ticket that never crossed BUILDME has no build to call hollow.")
    return crossing


def _buildme_at(ticket: dict, crossing: dict, repo_root: Path = REPO_ROOT) -> str:
    """When the build began, TO THE SECOND — and there is no longer a coarser branch to fall to.

    THE DAY-GRANULAR FALLBACK IS RETIRED, not patched. It existed because the crossing record on
    the ticket carried only a ``date``, and ``git rev-list -1 --before=2026-09-07`` resolves to
    the last commit before that day STARTED — so a ticket built and committed on one day
    silently reverted to a whole day earlier and hollow measured the wrong world. The journal
    entry has always carried an ``at`` with a time; deriving the crossing from the journal means
    every crossing now has one, so the branch that could be wrong no longer has anything to be
    wrong about. An entry with no ``at`` is unmeasurable and says so (Law 3).
    """
    at = str(crossing.get("at") or "")
    if not at:
        raise HollowUnmeasurable(
            "hollow: the derived BUILDME crossing carries no 'at', so the pre-build commit "
            "cannot be resolved to the second. A day is not close enough — rev-list --before "
            "resolves a bare date to the last commit before that day STARTED.")
    return at


def prebuild_commit(at: str, *, repo_root: Path = REPO_ROOT) -> str:
    proc = subprocess.run(["git", "-C", str(repo_root), "rev-list", "-1", f"--before={at}", "HEAD"],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    commit = proc.stdout.strip()
    if proc.returncode != 0 or not commit:
        raise HollowUnmeasurable(
            f"hollow: no commit precedes the BUILDME crossing at {at!r} — "
            f"{(proc.stderr or 'rev-list named nothing').strip()}")
    return commit


def _when(at: str) -> datetime:
    """A journal ``at`` (local, naive) or git's ``%cI`` (with offset) as one comparable instant."""
    t = datetime.fromisoformat(at)
    return t if t.tzinfo is not None else t.astimezone()


def _build_commits(tid: str, files: list[str], repo_root: Path) -> list[tuple[str, str]]:
    """[(sha, committer_iso)] oldest first: the commits whose SUBJECT names the ticket AND that
    change a writes_to file.

    The subject, never the body (ticket 38a790293259). Measured 2026-11-12: 0115dfff (a scrub
    commit) names 96f71a89a0fa only in its body and touched a charter that ticket later rewrote,
    so a whole-message grep anchored the hollow at 2cc799a6 and reverted two months of other
    work. A body mention is a passing mention; a build names its ticket in its subject
    ('<id>: ...'). A build that does not is named in the ticket's ``build_commits``."""
    if not files:
        return []
    proc = subprocess.run(["git", "-C", str(repo_root), "log", "--reverse", "--format=%H %cI %s",
                           "-F", f"--grep={tid}", "HEAD", "--", *files],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    out = []
    for line in proc.stdout.splitlines():
        sha, _, rest = line.strip().partition(" ")
        when, _, subject = rest.partition(" ")
        if sha and when and tid in subject:
            out.append((sha, when))
    return out


def _git_ok(repo_root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo_root), *args],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())


def _at_anchor(repo_root: Path, commit: str, rel: str) -> bool:
    """True when ``commit`` holds ``rel`` as a file: the build deleted what was there."""
    return _git_ok(repo_root, "cat-file", "-t", f"{commit}:{rel}").stdout.strip() == "blob"


def _unrestore(worktree: Path, rel: str) -> None:
    """Undo a deletion's restore: the file goes, and so does every folder it brought back.

    Checkout cannot restore an absence, so this is the deletion's half of ``_restore``. The
    folders matter: an empty ``gone/`` still imports as a namespace package, so leaving one
    would red the NEXT file's teeth for this file's reason (the corruption ``_restore`` raises
    to prevent). And it raises like ``_restore`` when the path is still there afterwards."""
    target = worktree / rel
    if target.exists():
        target.unlink()
    d = target.parent
    while d != worktree and worktree in d.parents and d.is_dir() and not any(d.iterdir()):
        d.rmdir()
        d = d.parent
    if target.exists():
        raise HollowUnmeasurable(f"hollow: could not take the restored {rel} away again")


def _named_build_commits(ticket: dict, files: list[str], repo_root: Path) -> list[tuple[str, str]]:
    """[(full_sha, committer_iso)] for each sha the ticket's ``build_commits`` names (ticket 217c82fe7b57).

    A ticket built before hex ids names no id in its commits, so ``_build_commits`` finds none.
    Each named sha must resolve to a commit AND change one of ``files`` (the measured writes_to);
    either failure refuses, naming the sha, so a wrong name reds instead of greening (Law 8).
    """
    out = []
    # A charted path the build MOVED is read where it lives now too (ticket 5e1b73029444): the
    # chart names files as they stood before, and the revert loop already follows the move.
    here = set(files) | {m for f in files
                         if (m := moved_to(f, ticket.get("id", ""), repo_root=repo_root,
                                           worktree=repo_root))}
    for name in ticket.get("build_commits") or []:
        name = str(name).strip()
        proc = _git_ok(repo_root, "rev-parse", "--verify", "-q", f"{name}^{{commit}}")
        sha = proc.stdout.strip()
        if proc.returncode != 0 or not sha:
            raise HollowUnmeasurable(
                f"hollow: build_commits names {name[:12]!r} on ticket {ticket.get('id')!r}, and it "
                f"does not resolve to a commit.")
        changed = set(_git_ok(repo_root, "show", "--format=", "--name-only", sha).stdout.split())
        if not changed & here:
            raise HollowUnmeasurable(
                f"hollow: build_commits names {sha[:12]} on ticket {ticket.get('id')!r}, and it "
                f"changes no measured writes_to file ({', '.join(files) or 'none measured'}).")
        when = _git_ok(repo_root, "show", "-s", "--format=%cI", sha).stdout.strip()
        out.append((sha, when))
    return out


def _with_named(builds: list[tuple[str, str]], named: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """The union of two build-commit lists, deduped by sha, oldest first."""
    seen: dict[str, str] = {}
    for sha, when in builds + named:
        seen.setdefault(sha, when)
    return sorted(seen.items(), key=lambda b: _when(b[1]))


def build_anchor(ticket: dict, files: list[str], *, roots: dict, repo_root: Path,
                 instrument: frozenset[str] = frozenset(), read_by: str = "") -> dict:
    """The commit the reversion lands on: BEFORE THE BUILD THAT STANDS (ticket 06f0445e7a63).

    THE RULE. Two candidates, and the earlier one wins:
      - the journal's: the last commit before the latest forward BUILDME crossing — CLAMPED to
        the bounding back-edge, because a kick-back INTO BUILDME has no forward re-cross, so the
        latest forward crossing predates the rebuild it is supposed to stand before;
      - the build's: the parent of the first commit after that bound that names the ticket id
        and changes a writes_to file — one ``_classify`` measures, never an instrument or a
        record (ticket 479f75cc0917).
    The bound is the latest back-edge out of BUILDME or PROVEME that has a build commit after
    it; a back-edge with no build after it is a retreat-and-recross and bounds nothing.
    A back-edge INTO FIXME bounds nothing either: a repair stands on the build it repairs
    (ticket e08c996f939c).
    "Earlier" is ancestry (``merge-base --is-ancestor``), never a clock: a build committed
    before its own journal crossing (the journal lags the hand) would otherwise anchor AFTER
    the build and read every file as unwritten — blamed on the chart.

    MEASURED LIVE (2026-10-02): 68f563403c8f anchors at edb4e137^ and c691e19d5464 at
    448601ca^, both by rule 'first-build-commit'.

    NO JOURNALED CROSSING (ticket f8d58aff88f9). When no journal records a forward crossing into
    BUILDME at all, the anchor is the parent of the first build commit after the bound (rule
    'first-build-commit-no-crossing', ``_anchor_without_a_crossing``). Measured 2026-10-12 on
    4ddc9df3369e: its forward BUILDME predated the journals (they begin 2026-09-06) and its later
    BUILDME stood by a back-edge, so this function refused a build committed as 3024a302
    "4ddc9df3369e: build" that a hand measured at n=1. The fallback runs ONLY when
    ``buildme_crossing`` returns None (the peer's reading, 2026-10-12): read as "no crossing
    after the first build commit" it would switch nearly every ticket onto it, because the
    normal order is crossing first, build commit after.

    NAMED BUILD COMMITS (ticket 217c82fe7b57). A ticket built before hex ids names no id in its
    commits, so the grep finds none and a fresh BUILDME anchors AFTER the build. Its
    ``build_commits`` field names them; each must resolve and change a measured writes_to file
    or the run refuses naming the sha (``_named_build_commits``), and the named commits join the
    counted ones in both rules above. Grepping the title slug was rejected: an auto-commit carries
    no slug, and a slug is prose other commits can contain.
    """
    tid = str(ticket.get("id") or "")
    crossing = buildme_crossing(tid, roots)
    if crossing is None:
        return _anchor_without_a_crossing(ticket, files, roots=roots, repo_root=repo_root,
                                          instrument=instrument, read_by=read_by)
    at = _buildme_at(ticket, crossing, repo_root)
    # A build commit changes a file this run would MEASURE. A commit that names the ticket but
    # touches only instruments or records (whatever _classify skips) is a repair of the proof,
    # not a new build, so it neither bounds nor anchors (ticket 479f75cc0917, measured on
    # 7cb1989e7825: its proofs-only repair c3f72a3f anchored the hollow after the build).
    measured_files = [f for f in files if _classify(f, instrument=instrument, read_by=read_by) is None]
    builds = _with_named(_build_commits(tid, measured_files, repo_root),
                         _named_build_commits(ticket, measured_files, repo_root))
    # A back-edge INTO FIXME repairs the standing build and does not replace it, so it bounds
    # nothing (ticket e08c996f939c, measured on efb670ff1dd8: its PROVEME->FIXME back-edge
    # anchored the hollow at the repair's parent, and the build itself fell outside the window).
    bound = _bound(tid, roots, builds)
    journal_at = bound if bound is not None and _when(at) < _when(bound) else at
    anchor_journal = prebuild_commit(journal_at, repo_root=repo_root)
    after = [sha for sha, w in builds if bound is None or _when(w) > _when(bound)]
    first = after[0] if after else None
    parent = None
    if first is not None:
        proc = _git_ok(repo_root, "rev-parse", f"{first}^")
        parent = proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
    if (parent is not None and parent != anchor_journal
            and _git_ok(repo_root, "merge-base", "--is-ancestor", parent, anchor_journal).returncode == 0):
        commit, rule = parent, "first-build-commit"
    else:
        commit, rule = anchor_journal, "journal"
    return {"commit": commit, "anchor_rule": rule, "anchor_journal": anchor_journal,
            "anchor_first_build": first, "anchor_first_build_parent": parent,
            "buildme_at": at, "bound": bound, "build_commits": after}


def _bound(tid: str, roots: dict, builds: list[tuple[str, str]]) -> str | None:
    """The 'at' of the latest back-edge out of BUILDME or PROVEME with a build commit after it
    (a back-edge INTO FIXME bounds nothing — ticket e08c996f939c), else None."""
    backs = [c for c in crossings_for(tid, roots)
             if c.get("direction") in ("back", "backward")
             and c.get("from") in ("BUILDME", "PROVEME") and c.get("at")
             and c.get("to") != "FIXME"]
    for c in sorted(backs, key=lambda c: _when(str(c["at"])), reverse=True):
        if any(_when(w) > _when(str(c["at"])) for _, w in builds):
            return str(c["at"])
    return None


def _anchor_without_a_crossing(ticket: dict, files: list[str], *, roots: dict, repo_root: Path,
                               instrument: frozenset[str] = frozenset(), read_by: str = "") -> dict:
    """The anchor when no journal records a forward crossing into BUILDME (ticket f8d58aff88f9).

    The build commits are the union of the commits whose subject starts '<tid>: build' and the
    commits ``_build_commits`` counts (naming the ticket and changing a measured file), after the
    same bound build_anchor uses. The anchor is the parent of the first, and every later one must
    descend from it, so a later build commit cannot hide. The measured file set stays writes_to:
    each file a counted commit wrote is pre-build at the anchor because the anchor precedes them all.
    """
    tid = str(ticket.get("id") or "")
    proc = _git_ok(repo_root, "log", "--reverse", "--format=%H %cI", f"--grep=^{tid}: build", "HEAD")
    named = []
    for line in proc.stdout.splitlines():
        sha, _, when = line.strip().partition(" ")
        if sha and when:
            named.append((sha, when))
    measured_files = [f for f in files if _classify(f, instrument=instrument, read_by=read_by) is None]
    builds = _with_named(named + _build_commits(tid, measured_files, repo_root),
                         _named_build_commits(ticket, measured_files, repo_root))
    bound = _bound(tid, roots, builds)
    counted = [sha for sha, w in builds if bound is None or _when(w) > _when(bound)]
    if not counted:
        raise HollowUnmeasurable(
            f"hollow: no journal in either root records a forward crossing into BUILDME for "
            f"ticket {tid!r}, and no '{tid}: build' commit (nor a commit naming the ticket that "
            f"changes a measured file) exists after the bound, so there is no 'before the "
            f"build' to revert to.")
    first = counted[0]
    proc = _git_ok(repo_root, "rev-parse", "--verify", "-q", f"{first}^")
    anchor = proc.stdout.strip()
    if proc.returncode != 0 or not anchor:
        raise HollowUnmeasurable(
            f"hollow: the first build commit {first[:12]} for ticket {tid!r} has no parent, so "
            f"there is no 'before the build' to revert to.")
    for sha in counted[1:]:
        if _git_ok(repo_root, "merge-base", "--is-ancestor", anchor, sha).returncode != 0:
            raise HollowUnmeasurable(
                f"hollow: build commit {sha[:12]} for ticket {tid!r} does not descend from the "
                f"anchor {anchor[:12]} (the parent of the first build commit {first[:12]}), so "
                f"one anchor cannot stand before the whole build.")
    return {"commit": anchor, "anchor_rule": "first-build-commit-no-crossing",
            "anchor_journal": None, "anchor_first_build": first,
            "anchor_first_build_parent": anchor, "buildme_at": None, "bound": bound,
            "build_commits": counted}


def writes_to(ticket: dict, *, berths_root=None) -> list[str]:
    """Every file the ticket's decompose berth says this build writes, in berth order, deduped.

    THE CHART IS THE CLAIM AND THIS IS WHAT CHECKS IT. The list is not re-derived from the
    diff: a diff says what changed, and the question here is whether what the ticket SAID it
    would build is load-bearing. A build that quietly wrote elsewhere is a different finding
    (against the chart leg), and reading the diff instead would hide it by construction.

    AND THE BERTH IS DERIVED FROM THE BERTHS, NEVER READ OFF THE TICKET. hollow is an
    instrument whose reading gates a crossing, and until 2026-09-10 it took the address of
    its own evidence from a ``chart_chain`` field on the very ticket it was judging — a
    field with ONE reader (this line) and ZERO writers anywhere in the tree, meaning all 24
    carriers were typed by a hand. That is the shape Akien ruled on for ``crossings`` the
    same day: a gate may not read evidence the judged thing supplies about itself. The
    BUILDME entry gate had already been deriving this exact chain from the berth store for
    months (``a_berthed_chart_chain_claims_the_ticket``), so the two mouths were reading one
    field two ways. This one now calls the same resolver, and the disagreement is gone by
    construction rather than by anyone keeping the copy fresh.

    Measured before the change, over all 22 dict carriers at the key this reads: derived ==
    stored, 22 of 22, none lost, none gained. The stored field was a cache of a fact the system
    already computed. (The whole-mapping reading is not that clean and is recorded at
    ``cairn/tools/chain/proofs/evidence-2026-09-10-derived-equals-stored.json`` — four stored
    values across two tickets that the derivation does not reproduce, none of them a decompose
    berth, all carried into those tickets' notes rather than dropped.)

    ``berths_root`` EXISTS BECAUSE THE SANDBOX CONTRACT WAS TWO ROOTS AND THIS MADE IT THREE.
    ``measure`` has always let a caller supply its own repo and its own commons, which is what
    makes the fixture world in the proofs possible. Reading the berth off the ticket needed
    neither, so the change quietly introduced a third root that only the live store could
    satisfy — and six fixture teeth went red naming a ticket the real berth store has never
    heard of. The parameter is not a convenience: an instrument that can only be measured
    against production cannot be measured at all.
    """
    tid = ticket.get("id")
    berth = chain_for_ticket(tid, berths_root=berths_root)["decompose"] if tid else None
    if not berth:
        # NO CHART, THE PLAN IS THE CLAIM (ticket 81cf5c78799b). bf742e22957d took the chart
        # off the build path; the plan is outcomes (outline 9.3.5.1.2.1), each naming its writes.
        out = _outcome_writes(ticket)
        if out:
            return out
        raise HollowUnmeasurable(
            f"hollow: ticket {tid} names no decompose berth and no outcome writes_to, so "
            f"nothing declares which files the build writes. There is no list to check the "
            f"proof against.")
    try:
        packet = json.loads(Path(berth).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise HollowUnmeasurable(f"hollow: decompose berth {berth} is unreadable: {e}") from e
    out: list[str] = []
    for piece in packet.get("sub_problems") or []:
        for f in piece.get("writes_to") or []:
            if f not in out:
                out.append(str(f))
    if not out:
        raise HollowUnmeasurable(
            f"hollow: the decompose berth {berth} lists no writes_to on any sub_problem — the "
            f"chart never said what this build writes, so there is nothing to revert.")
    return out


def moved_to(rel: str, ticket_id: str, *, repo_root: Path, worktree: Path) -> str | None:
    """Where a charted file the build MOVED now lives, or ``None``.

    Added 2026-10-02 (ticket d65fe3aa96e2), measured at 9245b9cbce53's PROVEME: a chart names
    the files a build will write as they stand BEFORE it, so a move's writes_to is its SOURCE —
    and the source is exactly the path that is gone at HEAD. The loop used to skip it as "the
    build is not committed" with the build sitting committed in front of it, so a move-only
    build read "measured nothing" and a move co-listed with any other file read as measured on
    the other file alone. The successor is asked of the inspector's ``resolves_to`` over codemother's ``inspect`` verb (the
    ticket's forwarding order first, git's rename record second), which that machine publishes
    for exactly this; a second spelling of the precedence here is the defect
    one-owner-for-the-instance-address was born of. Existence is asked of THIS repo, so a
    fixture repo is not read through the live tree's eyes.
    """
    root = Path(repo_root)
    succ = ask_inspector("resolves_to", rel, ticket_id, repo_root=str(root), exists_in_repo=True)
    if not succ:
        return None
    succ = _inside(succ, root)
    return succ if succ != rel and (Path(worktree) / succ).is_file() else None


def proven_by(ticket: dict, roots: dict | None = None) -> list[str]:
    """EVERY proof this ticket's crossings name, unioned — deliberately NOT ``_proven_by``.

    THE SHARED READER ANSWERS A DIFFERENT QUESTION, and reusing it here produced WRONG
    ANSWERS, not merely thin ones. ``proof_coverage._proven_by`` returns the proofs named by
    the LATEST crossing that names any, and its docstring's reason is sound for the question
    IT is asked — the clearance gate wants "which proof stands behind the crossing being made
    now?", and a ticket kicked back to BUILDME and re-crossed must not be checked against the
    proof it abandoned. This verb asks a different question: "what is the TOTAL declared
    coverage this ticket claims?" A ticket's build is one build; its evidence may be spread
    across every crossing that ever named a proof, and evidence is not superseded by being
    older.

    MEASURED 2026-09-09 on ticket 9579a6f9cec6, this verb's first live fire. That ticket has
    FIVE PROVED crossings each naming a different proof, and its five declared teeth are
    spread across two of them. Read latest-only, the verb reported FIVE of its eight
    ``writes_to`` files hollow. Read as the union, it reports NONE — every file reds at least
    one declared tooth. Those five were not an incomplete reading; they were a false accusation
    against a build that is in fact load-bearing, produced by an instrument whose whole purpose
    is to catch false greens. A hollow-checker that manufactures hollow findings is worse than
    none, for exactly the reason Law 8 gives about a false green: it gets leaned on.

    Corpus census the same day: 11 ticket/terminal pairs name a proof on more than one
    crossing — 2 at PROVED (9579a6f9cec6 x5, 675ab0daa171 x4) and 8 at BUILDME. Every one of
    them would have been misread.

    NOTHING IS CHANGED IN THE SHARED TOOL, and that is the point rather than caution: its
    latest-only rule is CORRECT for the gate, this verb needed the other rule, and the honest
    act is two readers with their reasons written down — not one reader bent to serve two
    questions.
        -> ticket proven-by-answers-two-questions-and-one-reader-serves-both
    """
    seen = proven_by_since_buildme(str(ticket.get("id") or ""), roots)
    if not seen:
        raise HollowUnmeasurable(
            f"hollow: no crossing on ticket {ticket.get('id')} names a proof, so there is no "
            f"instrument to run against the reverted build.")
    return seen


def _module_files(name: str, repo_root: Path, here: Path) -> list[str]:
    """The repo files a dotted module name can resolve to, from the repo root or from the
    importing file's own directory (a proof that puts its directory on sys.path)."""
    out = []
    parts = [x for x in name.split(".") if x]
    if not parts:
        return out
    for base in (Path(repo_root), here):
        p = base.joinpath(*parts)
        for f in (p.parent / (p.name + ".py"), p / "__init__.py"):
            if f.is_file():
                rel = _inside(str(f.resolve()), repo_root)
                if not Path(rel).is_absolute():
                    out.append(rel)
    return out


def instrument_set(proofs: list[str], repo_root: Path) -> frozenset[str]:
    """THE TICKET'S INSTRUMENT: its proven_by proofs, plus every file under ``proofs/`` they
    import, transitively (ticket 763379e32e3b). Only these are skipped as the instrument; any
    other ``proofs/`` file the build wrote is reverted and watched like source.

    The import closure is part of the instrument because reverting a helper the proof imports
    breaks the proof the same way reverting the proof does. Measured 2026-10-05: proofs import
    bus/proofs/bus_proof_echo, proof_coverage/proofs/fixtures and rehearsal/proofs/test_rehearsal.
    Read by AST from the files at HEAD; an import by string the AST cannot resolve is missed.
    """
    import ast
    root = Path(repo_root)
    seen: set[str] = set()
    todo = [_inside(p, root) for p in proofs]
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        seen.add(rel)
        path = root / rel
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError):
            continue
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                if node.level:
                    pkg = path.parent
                    for _ in range(node.level - 1):
                        pkg = pkg.parent
                    try:
                        prefix = ".".join(pkg.resolve().relative_to(root.resolve()).parts)
                    except ValueError:
                        continue
                    mod = ".".join(x for x in (prefix, mod) if x)
                names = [mod] + [f"{mod}.{a.name}" if mod else a.name for a in node.names]
            for name in names:
                for f in _module_files(name, root, path.parent):
                    if "proofs" in Path(f).parts and f not in seen:
                        todo.append(f)
    return frozenset(seen)


def instrument_text(instrument: frozenset[str], repo_root: Path) -> str:
    """The instrument's source, joined — what ``_classify`` asks whether a record is NAMED in
    (ticket 45000a1642cb). A proof that reads a record spells its repo-relative path; one that
    composes the path at runtime is not seen, and that record stays skipped as before."""
    out = []
    for rel in sorted(instrument):
        try:
            out.append((Path(repo_root) / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return "\n".join(out)


def _inside(f: str, repo_root: Path) -> str:
    """An absolute path under the repo is the same address written another way — the chart
    is free to spell it either way, and the reversion is of the file, not the spelling.
    Measured 2026-09-15 on cf80bdb57205: its decompose berth named all 15 writes_to files
    absolutely (81 of 1194 across the berth store do), and every one was skipped as "not a
    path in this repo", which was false for 15 of 15 — the run measured nothing and said so,
    but the skip reason lied. A path outside the repo stays as it came and is skipped by
    ``_classify`` for the true reason."""
    p = Path(f)
    if not p.is_absolute():
        return f
    try:
        return str(p.resolve().relative_to(Path(repo_root).resolve()))
    except ValueError:
        return f


def _commons_rel(f: str, commons: Path) -> str | None:
    """The path of ``f`` inside the commons, or None when it is not a commons path.

    The chart spells a commons file two ways, both measured in the berth store (2026-10-05):
    ``CairnCommons/<rel>`` (relative to the directory both repos sit in) and absolutely."""
    p = Path(f)
    if p.is_absolute():
        try:
            return p.resolve().relative_to(Path(commons).resolve()).as_posix()
        except ValueError:
            return None
    parts = p.parts
    if parts[:1] == (COMMONS_NAME,) and len(parts) > 1:
        return Path(*parts[1:]).as_posix()
    if parts[:2] == ("..", COMMONS_NAME) and len(parts) > 2:
        return Path(*parts[2:]).as_posix()
    return None


def _is_repo(root: Path) -> bool:
    proc = _git_ok(Path(root), "rev-parse", "--show-toplevel")
    return proc.returncode == 0 and Path(proc.stdout.strip()).resolve() == Path(root).resolve()


def _classify(rel: str, *, instrument: frozenset[str] = frozenset(), read_by: str = "") -> str | None:
    """Why this file is not measured, or None when it is. One place, so the run and the
    report cannot disagree about which files were skipped and for what.

    ``instrument`` is ``instrument_set()`` for the ticket. A file under ``proofs/`` outside it
    is the build's subject, not its instrument, and is measured (ticket 763379e32e3b).

    ``read_by`` is ``instrument_text()``. A record whose path it names is one a proof asserts
    over, so SKIP_RECORD's premise is false for it and it is measured (ticket 45000a1642cb)."""
    p = Path(rel)
    if p.is_absolute() or rel.startswith("..") or "CairnCommons" in p.parts:
        return SKIP_OUTSIDE
    if "proofs" in p.parts and rel in instrument:
        return SKIP_INSTRUMENT
    # A RECORD CANNOT BE PINNED BY A PROOF, SO ITS REVERSION IS NOT EVIDENCE OF A HOLLOW BUILD.
    # This is the same reasoning the line above already makes about the instrument, applied to
    # the other class of file a build honestly writes. A decompose berth that names
    # `history.json` in `writes_to` is telling the truth — the voyage does append to it — and
    # until this line the truth cost the ticket its crossing: the file reverts, no declared
    # tooth reds (none could), and the run reported it under `hollow`, which is the word for a
    # build whose CODE nothing checks. Law 7: a diagnostic surface may not collapse two errors
    # into one shape, and "unpinnable by construction" and "possibly hollow" send a builder to
    # opposite work — one to nothing, one to go write a tooth that cannot exist.
    #
    # MEASURED 2026-09-11, through this module's OWN resolver rather than over the berth
    # directory — the first count walked every decompose packet ever berthed and read 43 of 286,
    # which is a fact about the store and not about what hollow would revert. Asking
    # `writes_to()` per ticket, the way the verb does: 194 tickets have a standing `writes_to`,
    # and 34 of them (17%) name at least one record — 21 `history.json`, 7 `state.json`, 24
    # under `validations/`, 52 entries in all. So this was never one ticket's slip; it was a
    # standing tax on honest charting, and the cheapest way past it was to under-declare what
    # the build writes, which is the opposite of what `writes_to` is for.
    #
    # AND IT IS NOT AN ESCAPE HATCH: `measure` already reds a run in which every `writes_to`
    # file was skipped ("a measurement of the empty set is not a pass"), so a build that names
    # nothing but records still cannot buy a green with this line.
    #
    # AND IT HOLDS ONLY WHERE ITS PREMISE DOES (ticket 45000a1642cb): a record the instrument
    # names is one a proof asserts over. Measured 2026-10-06 on ba8c62b8203e — its whole build is
    # two history.json rows its own proof reads, and this line left the hollow nothing to revert.
    if (_RECORD_DIRS & set(p.parts) or p.name in _RECORD_NAMES) and rel not in read_by:
        return SKIP_RECORD
    return None


def _purge_bytecode(worktree: Path) -> None:
    """Delete every ``__pycache__`` in the worktree — MEASURED NECESSARY, not hygiene.

    THE DEFECT THIS EXISTS TO STOP, and it made this instrument report the OPPOSITE of the
    truth. CPython invalidates a cached ``.pyc`` on the source's (mtime, size), and the mtime
    it stores is whole SECONDS. This verb reverts a file, runs the proof, restores the file and
    runs again — three writes that routinely land inside one second. When the reverted and the
    standing version are the same LENGTH, both fields match and Python reuses bytecode compiled
    from the version that is no longer on disk. The proof then reads a tree that does not exist.

    Measured 2026-09-09, and it is not a corner: a scratch module written ``VALUE = 2`` ->
    ``VALUE = 1`` -> ``VALUE = 2`` within one second reported ``2`` on all three runs, including
    the run where the file said ``1``. Inside this verb that surfaced as a fixture whose
    uncovered file read as COVERED — the reversion of the PREVIOUS file was still in the cache,
    so the proof redded and the wrong file was credited for it. It reproduced 3 times in 14 runs,
    which is exactly what a same-second collision should look like.

    WHY A PURGE AND NOT ``PYTHONDONTWRITEBYTECODE``. The env var is the smaller act, but it
    reaches only the children that inherit it — a proof that re-execs, or spawns under a cleaned
    environment, silently opts out and the wrong answer comes back with nothing said. Removing
    the caches is a fact about the tree, and every reader of that tree is covered by it whatever
    environment it runs under. This is a measuring instrument; it may not have an opt-out it
    cannot see. The cost is a walk of a worktree that is one checkout old.
    """
    for cache in worktree.rglob("__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)


def _revert(worktree: Path, commit: str, rel: str, *, repo_root: Path) -> str:
    """Put ``rel`` back the way it was at ``commit``, inside the worktree only.

    A file that did not EXIST at that commit is removed, not emptied. An emptied file still
    imports (as nothing) and still satisfies a path check, so emptying would measure a weaker
    counterfactual than "the build had not happened" while looking like the same act.
    """
    target = worktree / rel
    probe = subprocess.run(["git", "-C", str(repo_root), "cat-file", "-e", f"{commit}:{rel}"],
                           capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if probe.returncode != 0:
        if target.exists():
            target.unlink()
        # THE FOLDER GOES TOO, where the anchor had none: a clean checkout of the anchor has no
        # empty directory, and a directory can BE the thing a proof reads (measured 2026-10-02 on
        # efb670ff1dd8 — an empty probes/ kept ground_loop registered, so its file read HOLLOW).
        d = target.parent
        while d != worktree and worktree in d.parents and d.is_dir() and not any(d.iterdir()):
            had = subprocess.run(["git", "-C", str(repo_root), "cat-file", "-e",
                                  f"{commit}:{d.relative_to(worktree).as_posix()}"],
                                 capture_output=True, text=True, env=git_env(), **windowless_kwargs())
            if had.returncode == 0:
                break
            d.rmdir()
            d = d.parent
        return "removed (absent before the build)"
    blob = subprocess.run(["git", "-C", str(repo_root), "show", f"{commit}:{rel}"],
                          capture_output=True, env=git_env(), **windowless_kwargs())
    if blob.returncode != 0:
        raise HollowUnmeasurable(f"hollow: could not read {rel} at {commit}: {blob.stderr.decode()!r}")
    # A BUILD CAN CHANGE ONLY A FILE'S MODE (ticket bfcb0d1cab45). Measured 2026-11-23 at
    # 846b6ca0eaf7's PROVEME: its build set superclaude.py 100644 -> 100755 with the bytes
    # untouched, and this function, comparing bytes alone, called it "unchanged", so the file
    # read UNWRIT and the hollow measured nothing. The mode is part of what the build wrote, and
    # a proof can read it (git's index), so it is reverted with the bytes and in the index.
    was_mode = _tree_mode(repo_root, commit, rel)
    # a file the worktree's index does not hold (a deletion being restored) has no mode to revert:
    # it is written as bytes, as before, and its mode is whatever the checkout of HEAD left
    now_mode = _index_mode(worktree, rel) or was_mode
    if was_mode == _LINK_MODE:
        return _revert_to_link(worktree, commit, rel, blob.stdout, now_mode, repo_root=repo_root)
    # NEVER WRITE THROUGH A LINK (ticket 2c94bb60a6ab): write_bytes follows a symlink, so a build
    # that made a file into a link would have its revert land in whatever the link names
    if target.is_symlink():
        target.unlink()
    # THE CHECKOUT'S LINE ENDINGS ARE NOT THE BUILD'S (ticket 7c0a7bc40e90). Measured 2026-12-28 on
    # Windows: under core.autocrlf=true a file git stores LF is checked out CRLF, so raw bytes
    # called an untouched file "reverted" and it read HOLLOW. git diff compares through the same
    # conversion. hash-object --path does not serve: it calls an untouched CRLF blob changed.
    same_bytes = target.is_file() and (
        target.read_bytes() == blob.stdout
        or subprocess.run(["git", "-C", str(worktree), "diff", "--quiet", commit, "--", rel],
                          capture_output=True, env=git_env(), **windowless_kwargs()).returncode == 0)
    if same_bytes and was_mode == now_mode:
        # A NO-OP REVERSION IS NOT A HOLLOW READING, and telling them apart is not optional.
        # If the file is identical to its pre-build self, bytes and mode, nothing was reverted,
        # so of course no tooth reds — and reporting that as "the proof does not check this
        # file" would be a red arrived at for entirely the wrong reason. It is a different
        # finding and a real one: the chart's writes_to named a file this build did not write.
        return "unchanged"
    if not same_bytes:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(blob.stdout)
    if was_mode != now_mode:
        _set_mode(worktree, rel, was_mode)
        return f"reverted (mode {now_mode} -> {was_mode})" if same_bytes \
            else f"reverted (and mode {now_mode} -> {was_mode})"
    return "reverted"


_LINK_MODE = "120000"


def _revert_to_link(worktree: Path, commit: str, rel: str, link_text: bytes, now_mode: str, *,
                    repo_root: Path) -> str:
    """Put back a symlink the build replaced (ticket 2c94bb60a6ab, follow-on to bfcb0d1cab45).

    MEASURED 2026-12-25 at 67edff8efd4d's close: its build turned a tracked symlink into a 100755
    file, and the hollow refused the whole close ("mode 120000; only 100644/100755 are
    reverted"). The counterfactual "this build never happened" is the link itself, so the base
    blob is written as the link's text, in the worktree and in its index (the worktree shares
    the repo's object store, so the base blob's sha is valid there). A link that dangles INSIDE
    the worktree is still the honest counterfactual.

    NEVER FOLLOWED OUT OF THE TREE (ticket 17bc1106e33f). MEASURED 2026-12-25: 67edff8efd4d's
    first hollow reading called reboot-ready hollow because the base link was absolute, into
    wt-67edff8efd4d, which still existed; the laid link led the tooth to the build's own bytes.
    With that worktree gone the tooth redded (7386bd81b). So a laid link whose target resolves
    outside the hollow worktree is taken away and the subject is unmeasurable, named. Location
    decides, not existence: a target that dangles today may be live tomorrow.
    """
    target = worktree / rel
    text = os.fsdecode(link_text)
    if target.is_symlink() and os.readlink(target) == text and now_mode == _LINK_MODE:
        return "unchanged"
    sha = subprocess.run(["git", "-C", str(repo_root), "rev-parse", f"{commit}:{rel}"],
                         capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if sha.returncode != 0 or not sha.stdout.strip():
        raise HollowUnmeasurable(f"hollow: could not read the link blob of {rel} at {commit} "
                                 f"({sha.stderr.strip()!r})")
    if target.is_symlink() or target.exists():
        target.unlink()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(text, target)
    except OSError as exc:
        raise HollowUnmeasurable(f"hollow: could not lay the link {rel} -> {text} in {worktree} "
                                 f"({exc})") from exc
    lands = Path(os.path.realpath(target))
    root = Path(os.path.realpath(worktree))
    if lands != root and root not in lands.parents:
        target.unlink()
        raise HollowUnmeasurable(f"hollow: {rel} at {commit[:12]} is a link to {text}, which resolves "
                                 f"outside the hollow worktree ({lands}); a tooth would read a live "
                                 f"tree, so {rel} is not measured (ticket 17bc1106e33f)")
    proc = subprocess.run(["git", "-C", str(worktree), "update-index", "--add", "--cacheinfo",
                           f"{_LINK_MODE},{sha.stdout.strip()},{rel}"],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if proc.returncode != 0:
        raise HollowUnmeasurable(f"hollow: could not set {rel} to a link in {worktree}'s index "
                                 f"({proc.stderr.strip()!r})")
    return f"reverted (mode {now_mode} -> {_LINK_MODE})"


def _tree_mode(repo_root: Path, commit: str, rel: str) -> str:
    """The git mode ``rel`` has in ``commit``'s tree; a git failure is unmeasurable, never a guess."""
    proc = subprocess.run(["git", "-C", str(repo_root), "ls-tree", commit, "--", rel],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    mode = proc.stdout.split(None, 1)[0] if proc.returncode == 0 and proc.stdout.strip() else ""
    if not mode:
        raise HollowUnmeasurable(f"hollow: could not read the mode of {rel} at {commit} "
                                 f"(rc={proc.returncode}, {proc.stderr.strip()!r})")
    return mode


def _index_mode(worktree: Path, rel: str) -> str:
    """The mode the worktree's own index holds for ``rel`` ('' when the index holds none)."""
    proc = subprocess.run(["git", "-C", str(worktree), "ls-files", "-s", "--", rel],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if proc.returncode != 0:
        raise HollowUnmeasurable(f"hollow: could not read the index mode of {rel} in {worktree} "
                                 f"({proc.stderr.strip()!r})")
    return proc.stdout.split(None, 1)[0] if proc.stdout.strip() else ""


def _set_mode(worktree: Path, rel: str, mode: str, *, index_only: bool = False) -> None:
    """Put ``rel``'s exec bit at ``mode`` in the worktree's index AND its working file."""
    if mode not in ("100644", "100755"):
        raise HollowUnmeasurable(f"hollow: {rel} has mode {mode}; only 100644/100755 are reverted")
    flag = "+x" if mode == "100755" else "-x"
    proc = subprocess.run(["git", "-C", str(worktree), "update-index", f"--chmod={flag}", "--", rel],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if proc.returncode != 0:
        raise HollowUnmeasurable(f"hollow: could not set {rel} to {mode} in {worktree} "
                                 f"({proc.stderr.strip()!r})")
    if index_only:
        return
    target = worktree / rel
    bits = target.stat().st_mode
    target.chmod(bits | 0o111 if flag == "+x" else bits & ~0o111)


def _revert_hunks(worktree: Path, rel: str, commits: list[str], *, repo_root: Path,
                  later: list[str] | None = None) -> str | None:
    """Take away only the build commits' own hunks to ``rel`` from HEAD's bytes (ticket ce92eb562cf9).

    THE COUNTERFACTUAL IS "THIS BUILD NEVER HAPPENED", NOT "THIS FILE AS IT STOOD AT THE ANCHOR".
    Measured 2026-10-13 on 6890cf7e4053: the anchor's domain.py died at its own import line (a
    store module moved since), so the proof printed no teeth and the reading was UNRAN — while
    removing only the build's hunk by hand redded clause 2. Each commit that touched ``rel`` is
    reverse-applied, newest first, onto the worktree's bytes. Returns ``None`` when no build
    commit touched ``rel`` (there is nothing to take away this way). A hunk that will not
    reverse-apply raises, naming the file and the commit: a later change overlapping the build
    is a reading this instrument cannot take, never an UNRAN (Law 7).
    """
    def blob(spec):
        got = subprocess.run(["git", "-C", str(repo_root), "show", spec], capture_output=True, env=git_env(), **windowless_kwargs())
        return got.stdout if got.returncode == 0 else b""
    touched = []
    for c in commits:
        names = subprocess.run(["git", "-C", str(repo_root), "show", "--format=", "--name-only", c, "--", rel],
                               capture_output=True, text=True, env=git_env(), **windowless_kwargs())
        if names.returncode != 0:
            raise HollowUnmeasurable(f"hollow: could not read build commit {c[:12]}'s change to {rel}: "
                                     f"{names.stderr!r}")
        if names.stdout.strip():
            touched.append(c)
    if not touched:
        return None
    # A three-way merge per commit, newest first: HEAD's bytes are "ours", the commit's own
    # version the base, its parent's the side being merged in. Line drift in the years since
    # moves a hunk without stopping it (6890's domain.py hunk sits 180 lines lower at HEAD,
    # where `git apply -R` refused it); only a later change to the build's own lines conflicts.
    target, tmp = worktree / rel, scratch_dir("cairn-hollow-hunks-")
    base, other = tmp / "base", tmp / "other"
    for c in reversed(touched):
        base.write_bytes(blob(f"{c}:{rel}"))
        other.write_bytes(blob(f"{c}^:{rel}"))
        proc = subprocess.run(["git", "merge-file", "-p", "-q", str(target), str(base), str(other)],
                              capture_output=True, env=git_env(), **windowless_kwargs())
        if proc.returncode != 0:
            shutil.rmtree(tmp, ignore_errors=True)
            if later:
                # THE REFUSAL LEADS WITH WHAT HAD TO STAY (ticket 9fbffaad248a): the later
                # commits by other tickets are why the whole file cannot be reverted, so they
                # are named first, then the build commit whose hunks will not come off.
                raise HollowUnmeasurable(
                    f"hollow: {rel} was changed after the anchor by other tickets' commits "
                    f"{', '.join(o[:12] for o in later)}, which must stay, and build commit "
                    f"{c[:12]}'s hunks to it will not reverse-apply over them, so only a "
                    f"whole-file revert could be taken and it would take their change away too")
            raise HollowUnmeasurable(
                f"hollow: {rel}'s whole-file revert printed no teeth, and build commit {c[:12]}'s "
                f"hunks to it will not reverse-apply onto HEAD (a later change overlaps them), so "
                f"neither counterfactual can be taken")
        target.write_bytes(proc.stdout)
    shutil.rmtree(tmp, ignore_errors=True)
    return f"build hunks taken away ({', '.join(c[:12] for c in reversed(touched))}, newest first)"


def _later_by_others(repo_root: Path, anchor: str, rel: str, builds: list[str]) -> list[str]:
    """The non-merge commits in ``anchor..HEAD`` that changed ``rel`` and are not one of
    ``builds`` (the ticket's own build commits), oldest first (ticket 9fbffaad248a).

    Non-empty means the file as it stood at the anchor is not "this build never happened": a
    whole-file revert would take these commits' changes away with the build's."""
    proc = subprocess.run(["git", "-C", str(repo_root), "log", "--reverse", "--no-merges",
                           "--format=%H", f"{anchor}..HEAD", "--", rel],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if proc.returncode != 0:
        raise HollowUnmeasurable(f"hollow: could not list the commits since {anchor[:12]} that "
                                 f"changed {rel}: {proc.stderr!r}")
    own = set(builds)
    return [c for c in proc.stdout.split() if c not in own]


def _oldest_touch_had_it(repo_root: Path, rel: str, commits: list[str]) -> bool:
    """Whether the oldest of ``commits`` (oldest first) that touches ``rel`` found it already there.

    True means another commit, between the anchor and the build, first wrote the file, so the
    build only edited it (ticket 6beb45934ebd). False when no build commit touches it, or the
    oldest that does created it.
    """
    for c in commits:
        names = subprocess.run(["git", "-C", str(repo_root), "show", "--format=", "--name-only", c, "--", rel],
                               capture_output=True, text=True, env=git_env(), **windowless_kwargs())
        if names.returncode != 0:
            raise HollowUnmeasurable(f"hollow: could not read build commit {c[:12]}'s change to {rel}: "
                                     f"{names.stderr!r}")
        if names.stdout.strip():
            had = subprocess.run(["git", "-C", str(repo_root), "cat-file", "-e", f"{c}^:{rel}"],
                                 capture_output=True, text=True, env=git_env(), **windowless_kwargs())
            return had.returncode == 0
    return False


def _patch_files(worktree: Path, patch: str) -> list[str]:
    """The files a counterfactual patch touches, as repo-relative paths (ticket e82df9037b9d).

    ``git apply --numstat`` reads the patch without applying it; a rename's ``a => b`` reads as
    one path no writes_to names, so it is refused rather than half-measured.
    """
    proc = subprocess.run(["git", "-C", str(worktree), "apply", "--numstat", patch],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if proc.returncode != 0:
        raise HollowUnmeasurable(f"hollow: the counterfactual {patch} cannot be read as a patch "
                                 f"({proc.stderr.strip()!r}).")
    return [ln.split("\t", 2)[2] for ln in proc.stdout.splitlines() if ln.count("\t") >= 2]


def _restore(worktree: Path, rel: str) -> None:
    """Back to the worktree's own HEAD — checkout restores a removed file as well as a changed one.

    AND IT RAISES WHEN IT CANNOT, because a silent failure here does not fail this file — it
    CORRUPTS EVERY FILE AFTER IT. The run reverts one file at a time on top of HEAD and undoes
    each before the next, so an unperformed undo leaves file N reverted while file N+1 is being
    measured; N+1's teeth then red for a reason that has nothing to do with N+1, that red is
    read as "a declared tooth checks this file", and a file that really is hollow is reported
    ``ok``. **That is a hollow read as green, inside the verb whose whole job is catching one**
    — the failure Law 8 calls worse than a red, because a peer leans on it.

    MEASURED 2026-09-09 and that is why it raises now: under a git hook's environment
    (``GIT_INDEX_FILE=.git/index``, relative) this checkout resolved against the CALLER's index
    instead of the worktree's, did nothing, said nothing, returned nothing to look at — and
    ``test_a_proof_declaring_no_tooth_for_this_ticket_is_dropped_and_never_run`` asserted one
    hollow file and got none. The env scrub below is the fix for that cause; this raise is the
    fix for the CLASS, because the next thing that stops a checkout will not be an env var and
    the verb must not go on measuring past it (Law 3: a measurement that could not be taken may
    not travel home through the same return as a clean one).

    A MODE SET IN THE INDEX IS UNDONE FIRST (ticket bfcb0d1cab45): checkout copies the index to
    the working file, so an index entry left at the anchor's mode would survive it, and every
    file after this one would be read against a tree whose mode is still reverted.
    """
    head = subprocess.run(["git", "-C", str(worktree), "ls-tree", "HEAD", "--", rel],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    head_mode = head.stdout.split(None, 1)[0] if head.returncode == 0 and head.stdout.strip() else ""
    index_mode = _index_mode(worktree, rel)
    if head_mode and index_mode not in ("", head_mode) and _LINK_MODE in (head_mode, index_mode):
        # A LINK IS NOT AN EXEC BIT (ticket 2c94bb60a6ab): the index entry goes back to HEAD's
        # (mode, blob) whole, and the link is taken away so the checkout below writes HEAD's file
        parts = head.stdout.split(None, 3)
        proc = subprocess.run(["git", "-C", str(worktree), "update-index", "--cacheinfo",
                               f"{head_mode},{parts[2]},{rel}"],
                              capture_output=True, text=True, env=git_env(), **windowless_kwargs())
        if proc.returncode != 0:
            raise HollowUnmeasurable(f"hollow: could not put {rel}'s index entry back in {worktree} "
                                     f"({proc.stderr.strip()!r})")
        if (worktree / rel).is_symlink():
            (worktree / rel).unlink()
    elif head_mode and index_mode not in ("", head_mode):
        _set_mode(worktree, rel, head_mode, index_only=True)  # the checkout below writes the file
    proc = subprocess.run(["git", "-C", str(worktree), "checkout", "--", rel],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    if proc.returncode != 0:
        raise HollowUnmeasurable(
            f"hollow: could not restore {rel} in {worktree} after reverting it "
            f"({proc.stderr.strip()!r}). Every file measured after this one would be read "
            f"against a tree still carrying the last reversion, so the run stops here.")


def seal_isolation(proof: Path) -> str:
    """The isolation a proof is MEASURED at: always ``none``, since the network seal is retired
    (ticket d80360545e91); before that, ``netns`` for a sealed standing seal (ticket
    054bcbe02f12). The instance seal is not an isolation choice and still binds every run.
    """
    return "none"


_JOURNAL_NAME = ".artifact-journal.jsonl"


def _unplanned(tid: str, commit: str, root: Path, planned: list[str], *,
               instrument: frozenset[str] = frozenset()) -> dict[str, str]:
    """{path: build sha} for each path a '<tid>: build' commit after ``commit`` changed that
    writes_to does not name (trouble build-commit-touches-a-file-outside-writes-to).

    NOTHING ELSE MEASURES SUCH A FILE. This module reverts writes_to and nothing more, and the
    build commits place the anchor without widening the revert set — so a build that edits a
    file its plan never named walks through green (measured 2026-10-18: 20 of 111 tickets since
    2026-09-15). Records, the artifact journal and the instrument are what an honest build also
    writes without a proof able to pin them, so they are not read; only build commits are, since
    a records commit or a repair is not what the build did."""
    proc = subprocess.run(["git", "-C", str(root), "log", "--reverse", "--format=@%H", "--name-only",
                           "-E", f"--grep=^{tid}: build", f"{commit}..HEAD"],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs())
    dirs = [p.rstrip("/") + "/" for p in planned]
    out: dict[str, str] = {}
    sha = ""
    for line in proc.stdout.splitlines():
        if line.startswith("@"):
            sha = line[1:]
            continue
        rel = line.strip()
        if not rel or rel in out or rel in planned or any(rel.startswith(d) for d in dirs):
            continue
        p = Path(rel)
        if p.name == _JOURNAL_NAME or _RECORD_DIRS & set(p.parts) or p.name in _RECORD_NAMES \
                or rel in instrument:
            continue
        out[rel] = sha
    return out


def _expand_dirs(files: list[str], commit: str, repo_root: Path, *, tid: str) -> tuple[list[str], list[dict]]:
    """A writes_to entry naming a directory is measured file by file over the files THIS TICKET'S
    OWN build commits (those naming ``tid`` after the anchor) changed under it (ticket e08c996f939c).
    A plain anchor..HEAD diff is not that: measured 2026-10-02 on efb670ff1dd8, it pulled in four
    files other tickets edited after the anchor, and each read HOLLOW — the proof blamed for
    another hand's edit. Measured 2026-10-02 on efb670ff1dd8:
    its chart named cairn/devices/cairn/machines/ground_loop/, a directory present at HEAD and
    holding the repair, and the file loop skipped it as "not present at HEAD" — a reason that
    was false. A directory the build left unchanged comes back as a skip, never silently.

    A DIRECTORY THE BUILD DELETED IS EXPANDED THE SAME WAY (ticket 7bd839827172): absent at HEAD
    but a tree at the anchor, it is read over the files this ticket's build commits removed from
    under it, each of which the file loop then restores from the anchor. Measured 2026-11-08 on
    80df7712b8c5: the retired machine's folder was skipped whole as 'not present at
    HEAD', so a deletion's proof could not be measured at all."""
    out: list[str] = []
    skips: list[dict] = []
    for rel in files:
        deleted_dir = (not (Path(repo_root) / rel).exists()
                       and _git_ok(repo_root, "cat-file", "-t", f"{commit}:{rel}").stdout.strip() == "tree")
        if not (Path(repo_root) / rel).is_dir() and not deleted_dir:
            out.append(rel)
            continue
        # ONLY A COMMIT WHOSE SUBJECT BEGINS '<tid>:' IS THIS TICKET'S BUILD (ticket 2cf3329694e5),
        # agreeing with _build_commits. Measured 2026-12-01: of 18 commits git log --grep found for
        # f942a413f26d, 6 cited it in the subject and 3 only in the body; a whole-message grep let
        # each add its files to the expansion, and each would read HOLLOW for another hand's edit.
        proc = _git_ok(repo_root, "log", "--format=\x01%s", "--name-only", "-F",
                       f"--grep={tid}", f"{commit}..HEAD", "--", rel)
        changed, own = [], False
        for ln in proc.stdout.splitlines():
            if ln.startswith("\x01"):
                own = ln[1:].startswith(f"{tid}:")
            elif own and ln.strip():
                changed.append(ln.strip())
        changed = [c for c in dict.fromkeys(changed)
                   if (Path(repo_root) / c).is_file() or _at_anchor(repo_root, commit, c)]
        if changed:
            out.extend(changed)
        else:
            skips.append({"file": rel, "why": "a directory no build commit of this ticket changed since the anchor"})
    return list(dict.fromkeys(out)), skips


def _outcome_writes(ticket: dict) -> list[str]:
    """Every outcome's ``writes_to``, in outcome order, deduped (ticket 81cf5c78799b), read
    through the one plan reader clearance also uses (ticket b19e287d0989)."""
    from cairn.tools.plan_writes import plan_writes
    return plan_writes.of_outcomes(ticket)


def _outcome_reads(ticket: dict) -> list[str]:
    """Every outcome's ``reads``, in outcome order, deduped: the files a proofs-only build's
    teeth say they depend on, which its named counterfactual may take away (ticket ac4800fd6fd1)."""
    out: list[str] = []
    outcomes = ticket.get("outcomes") if isinstance(ticket, dict) else None
    for o in outcomes if isinstance(outcomes, list) else []:
        reads = o.get("reads") if isinstance(o, dict) else None
        for f in reads if isinstance(reads, list) else []:
            if isinstance(f, str) and f not in out:
                out.append(f)
    return out


def approval(ticket: dict, files: list[str]) -> str | None:
    """``'plan'`` when this ticket's plan names every skipped file of a proofs-only build, else None.

    THE PLAN IS THE APPROVAL (ticket bf1cd5d79805). Akien approves a ticket's plan before it
    is built; a build that wrote only the proofs its plan named has nothing left for him to
    approve, so asking him again per build was a second gate on a decision already made. A file
    is named when its repo-relative path is an element of the plan's top-level ``writes_to``
    list — a field, never prose. A file the plan does not name stays red: the red is the record,
    and no question is opened on any path.
    """
    # One reader of the plan, the one clearance reads by (ticket b19e287d0989; cause 4877ec2b6cfb):
    # the top-level writes_to, then every outcome's (81cf5c78799b).
    from cairn.tools.plan_writes import plan_writes
    named = plan_writes.of(ticket)
    if files and all(f in named for f in files):
        return "plan"
    return None


def _link_dir(link: Path, target: Path) -> None:
    """``link`` -> ``target``, a directory symlink; on Windows without the symlink privilege, a
    directory junction (no admin needed; rmtree removes it as a link, never its target)."""
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        import _winapi
        _winapi.CreateJunction(str(target), str(link))


# ── the deletion-only build (ticket 7d2c7178ee9f) ────────────────────────────────────────────
RETIRE_RECORDS = "measurements/retire"


def _deletions(files: list[str], commit: str, repo_root: Path, *, instrument=frozenset(),
               read_by: str = "") -> dict[str, str] | None:
    """{file: "whole"|"within"} when every measured change from ``commit`` to HEAD is a deletion,
    else None. A file gone at HEAD is a whole deletion; one still there whose diff adds no line
    and removes some is a within-file one. A file absent at both ends changed nothing and is
    passed over; any added line, or a file the anchor lacks and HEAD holds, is not a deletion."""
    out: dict[str, str] = {}
    for rel in files:
        if _classify(rel, instrument=instrument, read_by=read_by) is not None:
            continue
        was, now = _at_anchor(repo_root, commit, rel), (Path(repo_root) / rel).is_file()
        if not was:
            if now:
                return None
            continue
        if not now:
            out[rel] = "whole"
            continue
        stat = _git_ok(repo_root, "diff", "--numstat", commit, "HEAD", "--", rel).stdout.split()
        if len(stat) < 2 or not stat[0].isdigit() or not stat[1].isdigit():
            return None
        added, removed = int(stat[0]), int(stat[1])
        if not removed or (added and not _only_lost_words(repo_root, commit, rel)):
            return None
        out[rel] = "within"
    return out or None


_TOKEN = re.compile(r"\w+|[^\w\s]")


def _only_lost_words(repo_root: Path, commit: str, rel: str) -> bool:
    """True when every line ``rel`` gained from ``commit`` to HEAD only lost words (ticket
    eda3b1f8492c; outline 9.4.2.3.2.3.1): its tokens are a strictly smaller sub-multiset of ONE
    removed line's tokens in the same hunk, each removed line answering for one added line. Order
    is not asked: "a, b or c" cut to "a or b" moves the words that stay. And the file must still
    lose a whole line: a build whose every change only trims words is an edit, not a cut, so the
    hollow reverts it as before (the fixture of 763379e32e3b drops one marker comment)."""
    diff = _git_ok(repo_root, "diff", "-U0", "--no-color", commit, "HEAD", "--", rel)
    if diff.returncode != 0:
        return False
    hunks: list[tuple[list, list]] = []
    for line in diff.stdout.splitlines():
        if line.startswith("@@"):
            hunks.append(([], []))
        elif hunks and line.startswith("-") and not line.startswith("---"):
            hunks[-1][0].append(Counter(_TOKEN.findall(line[1:])))
        elif hunks and line.startswith("+") and not line.startswith("+++"):
            hunks[-1][1].append(Counter(_TOKEN.findall(line[1:])))
    whole = 0
    for removed, added in hunks:
        free = list(removed)
        for got in added:
            hit = next((i for i, had in enumerate(free)
                        if not (got - had) and sum(got.values()) < sum(had.values())), None)
            if hit is None:
                return False
            free.pop(hit)
        whole += len(free)
    return whole > 0


def latest_retire_record(tid: str, commons: Path) -> Path | None:
    """The newest ``measurements/retire/<tid>-<UTC stamp>.json`` (the stamp sorts), or None."""
    d = Path(commons) / RETIRE_RECORDS
    hits = sorted(d.glob(f"{tid}-*.json")) if d.is_dir() else []
    return hits[-1] if hits else None


def _covers(targets: list[str], rel: str) -> bool:
    return any(rel == t.rstrip("/") or rel.startswith(t.rstrip("/") + "/") for t in targets)


def _judged_as_retirement(tid: str, ticket: dict, anchor: dict, record: Path | None,
                          retiring: dict[str, str], commons: Path, proofs: list[str],
                          unplanned: dict, dir_skips: list[dict]) -> dict:
    """The finding for a deletion-only build: ``measured`` IS the reading the seal carries,
    ``{judged_as: retirement, record: <commons-relative path>, callers: [...]}``. Green only on a
    record that parses, covers every deleted file, ran clean and named no caller."""
    files = sorted(retiring)
    command = (f"cairn codemother retire --restored {anchor['commit'][:12]} --ticket {tid} "
               + " ".join(files))
    reasons: list[str] = []
    callers: list[str] = []
    rel = None
    if record is None:
        reasons.append(f"hollow: {tid}'s build only deletes ({', '.join(files)}) and no retire "
                       f"record stands for it under {RETIRE_RECORDS}/. Measure the deletion: {command}")
    else:
        rel = record.relative_to(commons).as_posix()
        try:
            body = json.loads(record.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            body = None
            reasons.append(f"hollow: the retire record {rel} does not parse ({exc}). Re-run: {command}")
        if isinstance(body, dict):
            callers = [str(c) for c in body.get("callers") or []]
            missing = [f for f in files if not _covers(list(body.get("targets") or []), f)]
            if callers:
                reasons.append(f"hollow: the retire record {rel} names callers {callers}; the "
                               f"deletion turned them red. Fix them, then re-run: {command}")
            if missing:
                reasons.append(f"hollow: the retire record {rel} does not cover {missing}. "
                               f"Re-run naming every deleted file: {command}")
            if body.get("exit") not in (0, None) and not callers:
                reasons.append(f"hollow: the retire record {rel} exited {body.get('exit')} "
                               f"(missing {body.get('missing')}). Re-run: {command}")
    reading = {"judged_as": "retirement", "record": rel, "callers": callers}
    return {"ticket": tid, "commit": anchor["commit"], "buildme_at": anchor["buildme_at"],
            "worktree": None, "proofs": proofs, "declared": {}, "silent_proofs": [],
            "isolation": {}, "baseline_green": {}, "measured": reading,
            "skipped": dir_skips, "hollow": [], "unseen": {}, "unran": {}, "unchanged": [],
            "unplanned": unplanned, "moved": {}, "move_units": [], "revert_mode": {},
            "approved": {}, "hollow_not_run": {}, "patches": {}, "commons_commit": None,
            "commons_worktree": None, "commons_anchor_rule": None,
            "anchor_rule": anchor["anchor_rule"], "anchor_journal": anchor["anchor_journal"],
            "anchor_first_build": anchor["anchor_first_build"], "judged_as": "retirement",
            "deletions": retiring, "verdict": "red" if reasons else "green", "reasons": reasons}


# A PROOFS-ONLY HOLLOW MEASURES WHAT ITS PROOF PROVES (ticket 8c1999f78ca5). Measured 2026-12-16:
# d46b6964c093 and c30e678ac12b each crossed PROVED on "0 file(s) measured · 0 hollow · 2 skipped",
# verdict green, the plan approval (bf1cd5d79805, af394c12b62a) standing as the whole reading. A
# proofs-only build never touches its subject, so reverting this ticket's own build changes
# nothing; the counterfactual that does is the subject as it stood before the ticket the proof's
# PROVES certifies was built. Each declared tooth must red under at least one such revert. With
# nothing to revert the run is UNMEASURED and red, unless an answered question bound to this
# ticket says why (the deterministic-red rule: fixed, or a decision, never a paragraph).
UNMEASURED = ("unmeasured: a proofs-only build, and no subject of its proof could be reverted to "
              "before a ticket its PROVES names was built, so no reading says its teeth catch "
              "anything, and no seal of its proof records a red-first pair (a declared tooth red, "
              "then green). A measurement of nothing is not a pass: name the subject in SCANS, "
              "seal the red-first proof before the fix, or bind an answered question to this "
              "ticket saying why it cannot be measured")


def _module_level(tree, name: str):
    """The module-level ``name = ...`` assignment node, or None."""
    import ast
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name
                                                for t in node.targets):
            return node
    return None


def subject_files(proofs: list[str], instrument: frozenset[str], repo_root: Path) -> list[str]:
    """What the proofs read and do not own: each proof's SCANS files and the ``cairn`` modules it
    imports, minus the instrument and anything under ``proofs/``. Read by AST at HEAD."""
    import ast
    root = Path(repo_root)
    out: set[str] = set()
    for rel in proofs:
        path = root / rel
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (OSError, SyntaxError, ValueError):
            continue
        node = _module_level(tree, "SCANS")
        if node is not None:
            try:
                val = ast.literal_eval(node.value)
            except ValueError:
                val = []
            for f in val if isinstance(val, (list, tuple)) else []:
                if isinstance(f, str) and "*" not in f and (root / f).is_file():
                    out.add(_inside(f, root))
        for n in ast.walk(tree):
            names: list[str] = []
            if isinstance(n, ast.Import):
                names = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                names = [n.module] + [f"{n.module}.{a.name}" for a in n.names]
            for name in names:
                if name.split(".", 1)[0] == "cairn":
                    out.update(_module_files(name, root, path.parent))
    return sorted(f for f in out if f not in instrument and "proofs" not in Path(f).parts)


def proves_anchor(rel: str, tickets: list[str], repo_root: Path) -> tuple[str, str] | None:
    """``(parent, ticket)``: of the tickets whose commits touch ``rel``, the one built most
    recently, and the parent of its oldest commit there; None when no ticket touched it."""
    best = None
    for t in tickets:
        log = _git_ok(repo_root, "log", "--format=%H %ct", f"--grep={t}", "--", rel).stdout
        rows = [r.split() for r in log.splitlines() if len(r.split()) == 2]
        if not rows:
            continue
        oldest, ct = rows[-1]
        parent = _git_ok(repo_root, "rev-parse", "--verify", "-q", oldest + "^").stdout.strip()
        if parent and (best is None or int(ct) > best[2]):
            best = (parent, t, int(ct))
    return (best[0], best[1]) if best else None


def splice_proves(head_text: str, old_text: str) -> str | None:
    """``head_text`` with its PROVES block replaced by ``old_text``'s, or None when either has
    none or the two blocks are the same."""
    import ast
    try:
        hn = _module_level(ast.parse(head_text), "PROVES")
        on = _module_level(ast.parse(old_text), "PROVES")
    except (SyntaxError, ValueError):
        return None
    if hn is None or on is None:
        return None
    hl, ol = head_text.splitlines(keepends=True), old_text.splitlines(keepends=True)
    old_block = ol[on.lineno - 1:on.end_lineno]
    if old_block == hl[hn.lineno - 1:hn.end_lineno]:
        return None
    return "".join(hl[:hn.lineno - 1] + old_block + hl[hn.end_lineno:])


def answered_question(ticket: dict, tid: str, commons: Path) -> str | None:
    """The id of a question the ticket's ``questions`` field names, bound to this ticket and
    answered by Akien, else None. The rule is clearance's ``_approval_holds`` (ticket
    ec4ca415f43d), which re-reads the sealed id at PROVED; holding the same rule here keeps a
    green hollow from becoming a red crossing. Read through the question tool's ``read``."""
    from cairn.tools.question import question as question_mod
    qs = ticket.get("questions")
    for q in qs if isinstance(qs, list) else []:
        qid = q if isinstance(q, str) else (q.get("id") if isinstance(q, dict) else None)
        if not isinstance(qid, str) or not qid.strip() or "/" in qid:
            continue
        try:
            rec = question_mod.read(qid, Path(commons) / "questions")
        except (question_mod.Refused, OSError, ValueError):
            continue
        if (rec.get("resolved") is True and rec.get("ticket") == tid
                and str(rec.get("answered_by") or "").startswith("Akien")):
            return str(rec.get("id") or qid)
    return None


def _last_record(repo_root: Path, sha: str, rel: str) -> dict | None:
    shown = _git_ok(repo_root, "show", f"{sha}:{rel}")
    if shown.returncode != 0:
        return None
    try:
        records = json.loads(shown.stdout)
    except ValueError:
        return None
    last = records[-1] if isinstance(records, list) and records else None
    return last if isinstance(last, dict) else None


def red_first_pair(rel: str, teeth, repo_root: Path) -> dict | None:
    """A RECORDED RED-FIRST PAIR IS THE MEASUREMENT (ticket fd515be1da4b; Akien's answer
    open-3b931bbc451f, 'option A', 2026-12-21). When the fix is the tooth itself, reverting it
    restores an old tooth that also passes, so no revert can read it. The pair was taken anyway,
    and git keeps it: a seal of this proof red on a tooth ``teeth`` names, then a later green
    seal in which that tooth is no longer red, the red commit an ancestor of the green one.
    Returns ``{proof, validation, tooth, red, green}`` (the two commits), else None."""
    proof = Path(rel)
    val = (proof.parent.parent / "validations" / f"{proof.stem}.json").as_posix()
    wanted = {t for t in teeth or [] if isinstance(t, str)}
    log_ = _git_ok(repo_root, "log", "--reverse", "--format=%H", "--", val)
    if not wanted or log_.returncode != 0:
        return None
    reds: list[tuple[str, set[str]]] = []
    for sha in log_.stdout.split():
        rec = _last_record(repo_root, sha, val)
        if rec is None:
            continue
        ev = rec.get("evidence") if isinstance(rec.get("evidence"), dict) else {}
        red = {t for t in ev.get("teeth_red") or [] if isinstance(t, str)}
        if rec.get("verdict") == "red" and red & wanted:
            reds.append((sha, red & wanted))
        elif rec.get("verdict") == "green":
            for rsha, caught in reds:
                gone = sorted(caught - red)
                if gone and _git_ok(repo_root, "merge-base", "--is-ancestor", rsha, sha).returncode == 0:
                    return {"proof": rel, "validation": val, "tooth": gone[0], "red": rsha, "green": sha}
    return None


def measure_subject(tid: str, ticket: dict, proofs: list[str], declared_teeth: dict[str, list[str]],
                    instrument: frozenset[str], wt: Path, repo_root: Path, commons: Path,
                    commit: str, run_all, baseline: dict[str, set[str]],
                    log=lambda _msg: None) -> dict:
    """Revert each subject of a proofs-only build to before the ticket its proof certifies, and
    its own PROVES block to before this build; ``reasons`` is empty only when every declared tooth
    redded under some reading, or nothing could be read and an answered question says why."""
    teeth = {t for p in proofs for t in declared_teeth[p]}
    tickets = sorted({k for p in proofs for k in declared(Path(repo_root) / p) if k != tid})
    readings: dict[str, dict] = {}

    def read(key: str, anchor: str, by: str, *, only_if_redded: bool = False) -> None:
        after, after_ran, _ = run_all()
        redded = sorted({x for p in proofs for x in (baseline[p] - after[p]) if x in declared_teeth[p]})
        broke = sorted(p for p in proofs if after_ran.get(p, 0) == 0)
        if only_if_redded and not redded:
            # a PROVES block no tooth reads is not a subject; it neither covers nor counts
            log(f"  (PROVES of {key} reverted, no declared tooth reads it)")
            return
        readings[key] = {"anchor": anchor, "ticket": by, "redded": redded, "unran": broke}
        log(f"  {'ok    ' if redded else 'HOLLOW'} subject {key} (before {by}, {anchor[:12]}) → "
            + (", ".join(redded) if redded else "no declared tooth redded"))

    for rel in subject_files(proofs, instrument, repo_root):
        anchor = proves_anchor(rel, tickets, repo_root)
        if anchor is None:
            continue
        try:
            if _revert(wt, anchor[0], rel, repo_root=repo_root) == "unchanged":
                continue
            read(rel, anchor[0], anchor[1])
        finally:
            _restore(wt, rel)
    for rel in proofs:
        old = _git_ok(repo_root, "show", f"{commit}:{rel}")
        new = splice_proves((wt / rel).read_text(encoding="utf-8"), old.stdout) \
            if old.returncode == 0 else None
        if new is None:
            continue
        try:
            (wt / rel).write_text(new, encoding="utf-8")
            read(f"{rel}::PROVES", commit, tid, only_if_redded=True)
        finally:
            _restore(wt, rel)
    caught = {t for r in readings.values() for t in r["redded"]}
    reasons: list[str] = []
    answered = None
    pair = None
    pairs: list[dict] = []
    if not readings:
        for rel in proofs:
            pair = red_first_pair(rel, declared_teeth.get(rel), repo_root)
            if pair:
                log(f"  ok     red-first pair {rel}: {pair['tooth']!r} red at {pair['red'][:12]}, "
                    f"green at {pair['green'][:12]}")
                break
        if pair is None:
            answered = answered_question(ticket, tid, commons)
        if pair is None and answered is None:
            reasons.append(UNMEASURED)
    elif teeth - caught:
        # A tooth no revert reached is still measured when its red-first pair is on record
        # (ticket 305ed2ee6202): the pair is the measurement whether the readings were none or some.
        unmeasured = []
        for tooth in sorted(teeth - caught):
            hit = next((p for rel in proofs if tooth in (declared_teeth.get(rel) or [])
                        for p in [red_first_pair(rel, [tooth], repo_root)] if p), None)
            if hit:
                pairs.append(hit)
                log(f"  ok     red-first pair {hit['proof']}: {tooth!r} red at {hit['red'][:12]}, "
                    f"green at {hit['green'][:12]}")
            else:
                unmeasured.append(tooth)
        pair = pairs[0] if pairs else None
        if unmeasured:
            reasons.append(
                f"hollow subject: declared teeth {unmeasured} redded under none of the "
                f"{len(readings)} subject reading(s) ({', '.join(sorted(readings))}) and carry no "
                f"recorded red-first pair, so nothing shows they catch the code they guard")
    if pair and not pairs:
        pairs.append(pair)
    return {"readings": readings, "answered": answered, "red_first_pair": pair,
            "red_first_pairs": pairs, "reasons": reasons}


def measure(ticket_id: str, *, repo_root: Path = REPO_ROOT, commons: Path = COMMONS,
            berths_root=None, timeout: int = 120, tester=None, log=lambda _msg: None,
            proofs: list[str] | None = None, patches: list[str] | None = None) -> dict:
    """Revert this ticket's build file by file and report which declared teeth each one reds.

    Returns the finding as data — ``verdict`` green|red, ``measured`` {file: [teeth]},
    ``hollow`` the files that redded nothing, ``skipped`` with a reason each. The caller
    decides what to print and what to seal; nothing is written here.

    ``proofs`` NAMES THE INSTRUMENT BY HAND, and it is the builder's prediction (ticket
    fb47d26f7a43). Before PROVEME no crossing names a proof, so the builder used to predict in a
    worktree built by hand, and peer F18 (2026-10-07) measured the two constructions apart: a
    CairnCommons sat beside the hand-built one and nothing sits beside this one, so 11cd253f10bc
    predicted green and its hollow refused. Given, these proofs replace
    ``proven_by_since_buildme()`` and nothing else changes — the same worktree, the same
    commons-beside rule — so a prediction cannot be green where the hollow will refuse.
    """
    from cairn.devices.tester.device import TesterDevice
    tester = tester or TesterDevice()

    from cairn.tools.base.ticket_file import read_ticket
    ticket = read_ticket(_ticket_path(ticket_id, commons))
    tid = str(ticket.get("id") or ticket_id)
    roots = _roots(repo_root, commons)
    commons = Path(commons)
    files: list[str] = []
    cfiles: list[str] = []  # commons files, as paths inside the commons (ticket b312ff041558)
    for f in writes_to(ticket, berths_root=berths_root):
        c = _commons_rel(f, commons)
        if c is None:
            files.append(_inside(f, repo_root))
        elif c not in cfiles:
            cfiles.append(c)
    # The instrument is read before the anchor, through the reader that does not raise, so a
    # ticket with no BUILDME is still refused by build_anchor for THAT reason (test_hollow.py).
    named = [_inside(str(p), repo_root) for p in proofs] if proofs else None
    instrument = instrument_set(named if named is not None
                                else (proven_by_since_buildme(tid, roots) or []), repo_root)
    read_by = instrument_text(instrument, repo_root)
    anchor = build_anchor(ticket, files, roots=roots, repo_root=repo_root, instrument=instrument,
                          read_by=read_by)
    commit, at = anchor["commit"], anchor["buildme_at"]
    builds_in = {Path(repo_root): list(anchor.get("build_commits") or [])}
    unplanned = _unplanned(tid, commit, Path(repo_root), files, instrument=instrument)
    files, dir_skips = _expand_dirs(files, commit, repo_root, tid=tid)
    # THE COMMONS HAS ITS OWN HISTORY, so its anchor is asked of it: the same rule over the
    # commons commits that name the ticket and change a commons writes_to file.
    c_tracked = bool(cfiles) and _is_repo(commons)
    canchor, ccommit = None, None
    if c_tracked:
        canchor = build_anchor(ticket, cfiles, roots=roots, repo_root=commons)
        ccommit = canchor["commit"]
        builds_in[commons] = list(canchor.get("build_commits") or [])
        unplanned.update({COMMONS_KEY + f: s for f, s in _unplanned(tid, ccommit, commons, cfiles).items()})
        cfiles, cdir_skips = _expand_dirs(cfiles, ccommit, commons, tid=tid)
        dir_skips += [{**s, "file": COMMONS_KEY + s["file"]} for s in cdir_skips]
    proofs = named if named is not None else proven_by(ticket, roots)

    # A DELETION-ONLY BUILD IS JUDGED ON ITS RETIRE RECORD (ticket 7d2c7178ee9f; outline
    # 9.4.2.3.2.3). The only tooth that reds when a deletion is reverted is a proof that the
    # thing stays gone, which 1.3.7.1.1 calls history kept as code; what retire measured in the
    # act (the namers' proofs green with the bytes, and still green without them) is the reading.
    retiring = _deletions(files, commit, Path(repo_root), instrument=instrument, read_by=read_by)
    if retiring is not None and not cfiles:
        record = latest_retire_record(tid, commons)
        within = [f for f, how in retiring.items() if how == "within"]
        # A WHOLE-FILE DELETION WITH NO RECORD keeps the reversion it always had (ticket
        # 7bd839827172's teeth): restoring a file is a reversion its own tooth can read. A
        # within-file deletion has no such tooth to earn, and a record names the act either way.
        if record is not None or within:
            return _judged_as_retirement(tid, ticket, anchor, record, retiring, commons,
                                         proofs, unplanned, dir_skips)

    # THE DECLARED TEETH ARE THE ONLY ONES THAT COUNT, and they are read from the proof's own
    # PROVES map for THIS ticket. A proof holding teeth for three tickets would otherwise let a
    # reversion "red something" by reddening a neighbour ticket's tooth, which says nothing
    # about whether this build is load-bearing.
    declared_teeth: dict[str, list[str]] = {}
    for rel in proofs:
        by_ticket = declared(repo_root / rel)
        declared_teeth[rel] = sorted(set((by_ticket.get(tid) or {}).values()))
    if not any(declared_teeth.values()):
        raise HollowUnmeasurable(
            f"hollow: none of the proofs {proofs} declares a PROVES entry for ticket {tid}, so "
            f"there are no declared teeth to watch. Undeclared coverage cannot be measured — "
            f"that is the proof_coverage lack, not a hollow build.")

    # A PROOF DECLARING NO TOOTH FOR THIS TICKET IS DROPPED, AND SAYS SO. Only declared teeth
    # are counted (the filter below), so a proof holding none for this ticket cannot contribute
    # a red no matter what its reversion does — running it is a cost with no possible effect on
    # the answer. This is not a tidy-up: it is what keeps the verb inside its own bound.
    # MEASURED 2026-09-09 on 9579a6f9cec6 — 5 named proofs, of which THREE declare zero teeth
    # for it, over 8 files: 5 x (1 baseline + 8) = 45 proof runs, 501.7s wall-clock against the
    # ticket's stated WRONG INTENT threshold of 5 minutes. Dropping the three that cannot speak
    # leaves 2 x 9 = 18 runs of the same 18 that carry every tooth the answer is made of, so the
    # reading is IDENTICAL and the cost is 40%. The dropped names ride the finding rather than
    # vanishing, because "we did not run it" and "it had nothing to say" must stay legible apart.
    #
    # RE-READ THE SAME DAY, AFTER THE TICKET GAINED A SIXTH NAMED PROOF: 6 named, 3 declaring,
    # 3 silent — so 27 of 54 runs, and the filter's saving is 50% rather than 40%. The counts
    # move with the corpus and this comment will go stale again; what does not move is the
    # shape, which is why it is stated as an equation above and not as a headline number.
    # (The proof of the filter itself does not read these figures — it reverts a fixture whose
    # silent proof would have changed the answer, and watches it not be run.)
    silent = [rel for rel in proofs if not declared_teeth[rel]]
    if silent:
        proofs = [rel for rel in proofs if declared_teeth[rel]]
        declared_teeth = {rel: declared_teeth[rel] for rel in proofs}
        log(f"  dropped {len(silent)} proof(s) declaring no tooth for {tid}: {', '.join(silent)}")

    # A SEAL THAT CANNOT BE BUILT HERE REFUSES THE WHOLE MEASUREMENT, UP FRONT (67af8b743a63):
    # before any proof runs, and before the scratch worktree exists, so nothing is left to sweep.
    # Each proof is measured at the depth its seal was taken (seal_isolation, a name string).
    from cairn.devices.tester.device import SealUnavailable, refuse_unbuildable
    from cairn.devices.tester.isolation import get_isolation
    for name in sorted({seal_isolation(repo_root / rel) for rel in proofs}):
        try:
            refuse_unbuildable(get_isolation(name))
        except SealUnavailable as e:
            raise HollowUnmeasurable(f"hollow: {e}") from e

    # THE WORKTREE IS AT HEAD, NOT AT THE PRE-BUILD COMMIT, and the difference is the whole
    # design. Checking the whole tree out to before the build would revert every file at once
    # and answer a question nobody asked ("does the proof notice the last month of work?").
    # What is wanted is one counterfactual at a time: everything as it stands, except this one
    # file as it was. So HEAD is the ground and each revert is a single edit on top of it,
    # undone before the next.
    head = subprocess.run(["git", "-C", str(repo_root), "rev-parse", "HEAD"],
                          capture_output=True, text=True, env=git_env(), **windowless_kwargs()).stdout.strip()
    wt = scratch_worktree(head, repo_root=repo_root)
    # THE COMMONS BESIDE THE WORKTREE, FOR EVERY RUN (ticket 19193ff1e41e). Readers find the
    # commons at ``<repo>.parent/CairnCommons`` and a scratch worktree has nothing there. A ticket
    # that names a commons file gets a commons worktree of its own, where that file is reverted
    # (b312ff041558). Every other ticket gets the standing commons, linked and never reverted:
    # measured 2026-11-14, ad6f3d0b265c's hollow refused ("no reversion reading can be attributed
    # to a file") because two teeth that read ../CairnCommons failed at HEAD in a worktree with
    # nothing beside it. A hollow that cannot see what the house checkout sees measures a
    # missing sibling, not the build. The link is removed with the worktree's parent and never
    # followed (rmtree unlinks a link), so the standing commons is only ever read.
    cwt = None
    beside = wt.parent / COMMONS_NAME
    if cfiles and c_tracked:
        chead = _git_ok(commons, "rev-parse", "HEAD").stdout.strip()
        cwt = scratch_worktree(chead, repo_root=commons, prefix="cairn-hollow-commons-")
        _link_dir(beside, cwt)
    else:
        _link_dir(beside, commons.resolve())
    depth = {rel: seal_isolation(repo_root / rel) for rel in proofs}
    # A LONG HOLLOW IS WATCHABLE (ticket 3b1b9f8272eb). Measured 2026-12-23: f942a413f26d's
    # hollow ran 11:29-16:13 with its log empty until it returned, and the lander checkpointed by
    # guess. Every proof run below goes through _run, which logs one line as it finishes, and the
    # bound is logged before the first: each reading reruns every proof (the baseline, a patch or
    # each written file twice -- whole-file and the hunk retry -- and the subject readings), and a
    # proof file this build edits is also run on its own, before and after its revert.
    readings = (len(patches) if patches else 2 * (len(files) + len(cfiles))) \
        + len(subject_files(proofs, instrument, Path(repo_root))) + len(proofs)
    own_runs = 0 if patches else 2 * (len(files) + len(cfiles))
    planned = len(proofs) * (1 + readings) + own_runs
    runs = [0]
    log(f"planned: at most {planned} runs ({len(proofs)} proofs x (1 + {readings} readings) "
        f"+ {own_runs} own-proof runs)")

    def _run(path: Path, isolation: str) -> dict:
        """One proof run, logged as it finishes with what it cost: its wall and its copy seconds."""
        record = tester.run_proof(path, sink="none", caller="cairn test --hollow",
                                  timeout=timeout, isolation=isolation)
        runs[0] += 1
        ev = record.get("evidence") or {}
        try:
            rel = path.relative_to(wt).as_posix()
        except ValueError:
            rel = str(path)
        log(f"run {runs[0]}/<={planned} {rel}: {len(ev.get('teeth_green') or [])} green "
            f"{len(ev.get('teeth_red') or [])} red rc={ev.get('returncode')} "
            f"wall {ev.get('wall_s')}s copy {ev.get('snapshot_s')}s")
        return record

    log(f"worktree {wt} at HEAD {head[:12]}; reverting to pre-build {commit[:12]} ({anchor['anchor_rule']}; BUILDME at {at})")

    def run_all() -> tuple[dict[str, set[str]], dict[str, int], dict[str, str]]:
        """Each named proof's green teeth, how many teeth it printed at all, and why it printed none.

        THE SECOND NUMBER IS NOT BOOKKEEPING — it is what keeps this instrument from reading
        green for the wrong reason. A reverted file can red a tooth two ways: the tooth ran and
        its assertion failed (the file is load-bearing, which is the finding), or the proof died
        on import and printed nothing at all (the file is merely IMPORTED somewhere upstream,
        which says nothing about coverage). Both look identical in `teeth_green` — the tooth is
        simply absent — so without a count of what ran, every reversion that breaks an import
        reads as perfect coverage. That is the coin-toss green: the right answer arrived, and
        not for the reason claimed.

        Sink is 'none': a measurement run must not land a VALIDATION — the code under it is
        deliberately wrong, and a seal is a claim about code that stands.
        """
        green: dict[str, set[str]] = {}
        ran: dict[str, int] = {}
        why_none: dict[str, str] = {}
        not_run_seen.clear()
        red_seen.clear()
        rc_seen.clear()
        for rel in proofs:
            path = wt / rel
            if not path.is_file():
                green[rel], ran[rel] = set(), 0
                why_none[rel] = "the proof file does not exist at this commit"
                continue
            _purge_bytecode(wt)
            record = _run(path, depth[rel])
            ev = record["evidence"]
            green[rel] = set(ev.get("teeth_green") or [])
            ran[rel] = len(green[rel]) + len(ev.get("teeth_red") or [])
            # THE TESTER ALREADY SAID WHICH TEETH THIS HOST DID NOT RUN (ticket 64ae0df3f1f3:
            # every failing tooth printed UNRAN, so it wrote no red). Kept, never dropped one
            # line later — the baseline reads it (ticket 09f5cc38e16f).
            not_run_seen[rel] = set(ev.get("not_run_teeth") or [])
            # WHICH TEETH PRINTED RED, AND THE EXIT, kept beside the greens (ticket 99b45158b389):
            # a declared tooth missing from the greens either ran and failed or was never printed
            # at all, and only the red set tells the two apart.
            red_seen[rel] = set(ev.get("teeth_red") or [])
            rc_seen[rel] = ev.get("returncode")
            if not ran[rel]:
                # A PROOF THAT PRINTED NO TOOTH AT ALL DID NOT FAIL — IT NEVER RAN, and the
                # two are a different finding with a different fix. The record already knows
                # which: a timeout comes back returncode None with the seconds in its stderr
                # tail (device.py's TimeoutExpired arm), an import error or crash comes back
                # with a real returncode and a traceback. Reaching into the record for it here
                # is the whole of the repair — the information was always present and this
                # function was discarding it one line later.
                rc = ev.get("returncode")
                tail = (ev.get("stderr_tail") or "").strip()
                if rc is None:
                    budget = (ev.get("conditions") or {}).get("timeout", timeout)
                    why_none[rel] = (f"the proof did NOT fail — it never finished: {tail or 'killed'}. "
                                     f"Declare PROOF_TIMEOUT_S in the proof, or re-run with a "
                                     f"larger --timeout (this run's budget: {budget}s).")
                else:
                    why_none[rel] = (f"the proof did NOT fail — it never reached a check "
                                     f"(exit {rc}, a broken import or a crash): "
                                     f"{tail.splitlines()[-1] if tail else 'no output'}")
        return green, ran, why_none

    def _own_green(rel: str) -> set[str]:
        """The green teeth of one proof file outside the instrument, run in the worktree as it
        stands, at the depth its own seal was taken."""
        _purge_bytecode(wt)
        record = _run(wt / rel, seal_isolation(repo_root / rel))
        return set(record["evidence"].get("teeth_green") or [])

    not_run_seen: dict[str, set[str]] = {}
    red_seen: dict[str, set[str]] = {}
    rc_seen: dict[str, int | None] = {}
    baseline, baseline_ran, baseline_why = run_all()
    # A TOOTH THIS HOST DID NOT RUN MEASURED NOTHING, so it is neither green nor red at HEAD
    # (ticket 09f5cc38e16f; outline 9.4.8.1). Measured 2026-11-23: 8c829d9b38b8's Linux hollow
    # refused here because its Windows-only tooth printed UNRAN, and the two teeth that DID run
    # never measured the revert. Such a tooth leaves the declared set every later reading
    # watches — it could only ever add a green under a revert, never fake a red — and is named
    # in the finding as ``hollow_not_run``, beside the reading and never inside it, because the
    # PROVED gate reads any non-list value in the reading as an unreadable file. A tooth that RAN
    # and failed carries no not_run_teeth (unran_only), so it still refuses below, as before.
    not_run = {rel: sorted(set(declared_teeth[rel]) & not_run_seen.get(rel, set())) for rel in proofs}
    not_run = {rel: t for rel, t in not_run.items() if t}
    none_ran = {rel: t for rel, t in not_run.items() if set(t) == set(declared_teeth[rel])}
    if none_ran:
        raise HollowUnmeasurable(
            f"hollow: no reversion reading can be taken — every declared tooth of these proofs "
            f"was not run on this host, so nothing here measured the build. Hollow it on a host "
            f"that runs them: {json.dumps(none_ran, indent=2)}")
    declared_teeth = {rel: [t for t in teeth if t not in not_run.get(rel, [])]
                      for rel, teeth in declared_teeth.items()}
    missing = {rel: sorted(set(declared_teeth[rel]) - baseline[rel]) for rel in proofs}
    missing = {k: v for k, v in missing.items() if v}
    if missing:
        # A DECLARED TOOTH THAT IS NOT GREEN AT HEAD makes every later reading unreadable: it
        # would show up red under every reversion and name every file load-bearing. Loud, and
        # the run stops — this is a red about the proof, not a finding about a file.
        #
        # AND THE MESSAGE NAMES *WHICH* RED. Until 2026-09-10 this said "these declared teeth
        # are not green at HEAD" for both of the two ways a tooth can be missing, and those
        # two send a reader to opposite places. A tooth that RAN and FAILED is a broken proof
        # to repair. A proof that printed NO tooth at all ran out of time or died on import —
        # nothing is broken and the fix is a flag. The measured case that exposed it: ticket
        # 95e3b9911dd0's own live fire, where test_hollow.py needs ~250s and the default
        # timeout is 120s, so all nine declared teeth read "not green" and the finding pointed
        # at nine healthy teeth instead of at one number. Law 7 — a diagnostic surface may not
        # collapse an error into a coherent shape, and "not green" was exactly that shape:
        # true as far as it went, and wrong about what to do next.
        #
        # AND PER TOOTH, ONCE THE PROOF PRINTED ANY (ticket 99b45158b389). Measured 2026-12-06 on
        # 67e4fe740c19: two teeth were reported "ran at HEAD and its assertion failed" while the
        # proof exited 0 with both passing — its runner printed only FAIL lines, so neither name
        # appeared at all. A tooth in the proof's red set ran and failed; any other missing tooth
        # was never named, and the cause says so with the exit it came with.
        def _cause(rel: str, tooth: str) -> str:
            if tooth in red_seen.get(rel, set()):
                return "the tooth ran at HEAD and its assertion failed"
            return (f"not named in the proof's output at HEAD (exit {rc_seen.get(rel)}): neither "
                    f"green nor red, so its runner never printed it")

        detail = {rel: ({"teeth_not_green": lost,
                         "of_declared": len(declared_teeth[rel]),
                         "teeth_that_ran_at_all": baseline_ran[rel],
                         "cause": "see causes",
                         "causes": {t: _cause(rel, t) for t in lost}}
                        if baseline_ran[rel] else
                        {"teeth_not_green": lost,
                         "of_declared": len(declared_teeth[rel]),
                         "teeth_that_ran_at_all": baseline_ran[rel],
                         "cause": baseline_why.get(rel, "the tooth ran at HEAD and its assertion failed")})
                  for rel, lost in missing.items()}
        raise HollowUnmeasurable(
            f"hollow: no reversion reading can be attributed to a file — "
            f"{json.dumps(detail, indent=2)}")

    measured: dict[str, list[str]] = {}
    unran: dict[str, list[str]] = {}
    revert_mode: dict[str, str] = {}  # file -> 'whole-file' | 'hunks' (ticket ce92eb562cf9)
    unchanged: list[str] = []
    skipped: list[dict] = list(dir_skips)
    for s in dir_skips:
        log(f"  skip   {s['file']}  ({s['why']})")
    moved: dict[str, str] = {}
    # Each file is reverted in ITS repo's worktree to ITS repo's anchor; a commons file is named
    # in the finding as ``CairnCommons/<rel>`` so the two roots cannot collide on one key.
    where: dict[str, tuple[Path, Path | None, str | None, str]] = {}  # key -> (root, worktree, commit, rel)
    sides = [(rel, repo_root, wt, commit, "") for rel in files]
    sides += [(rel, commons, cwt, ccommit, COMMONS_KEY) for rel in cfiles]
    # A NAMED COUNTERFACTUAL REPLACES THE PER-FILE REVERT (ticket e82df9037b9d). Measured
    # 2026-11-29: 74aded3d7606's build could not be read at all. Its whole-file revert took a
    # later ticket's code in the same file, and its hunks would not reverse-apply because that
    # later commit overlapped them. A builder can still say exactly what the build added, as a
    # patch over HEAD. The patch is the counterfactual; its sha256 rides the finding, so the
    # reader can open exactly what was taken away. It may touch only files this build writes
    # and the per-file rules would revert; anything else is refused before a tooth runs.
    patch_sha: dict[str, str] = {}
    patch_text: dict[str, str] = {}  # file -> the patch text(s) that took it away: its unseen diff
    if patches:
        sides = []
        # A PROOFS-ONLY BUILD'S WORK IS A TOOTH, SO ITS COUNTERFACTUAL TAKES AWAY WHAT THE TOOTH
        # READS (ticket ac4800fd6fd1). Measured 2026-12-27: 3213aed6b00c writes only its proof,
        # its tooth is green from birth and its PROVES names only itself, so the only hollow is a
        # patch over its subject. Admitting writes_to alone made its plan list reseal.py as written
        # though the build never writes it (outline 9.3.5.1.2.1, question open-8ea50ca1cf33). When
        # every file the build writes is the instrument or a record, the admitted set is every
        # outcome's ``reads``; a code build stays limited to writes_to.
        proofs_only = bool(files) and all(_classify(f, instrument=instrument, read_by=read_by)
                                          in (SKIP_INSTRUMENT, SKIP_RECORD) for f in files)
        admitted = _outcome_reads(ticket) if proofs_only else list(files)
        for pp in patches:
            pp = str(Path(pp).resolve())
            text = Path(pp).read_bytes()
            touched = _patch_files(wt, pp)
            outside = [f for f in touched if f not in admitted or _classify(
                f, instrument=instrument, read_by=read_by) is not None]
            if not touched or outside:
                if proofs_only:
                    raise HollowUnmeasurable(
                        f"hollow: the counterfactual {pp} touches "
                        f"{', '.join(outside) if outside else 'no file'}, which is not a file this "
                        f"proofs-only build's outcomes read (reads: {', '.join(admitted) or 'none'}). "
                        f"A proofs-only build's named counterfactual may take away only what its "
                        f"teeth read, never the instrument.")
                raise HollowUnmeasurable(
                    f"hollow: the counterfactual {pp} touches "
                    f"{', '.join(outside) if outside else 'no file'}, which is not a file this "
                    f"build writes and the hollow reverts (repo writes_to: {', '.join(files)}). A "
                    f"named counterfactual may take away only this build's own work.")
            check = subprocess.run(["git", "-C", str(wt), "apply", "--check", pp], capture_output=True,
                                   text=True, env=git_env(), **windowless_kwargs())
            if check.returncode != 0:
                raise HollowUnmeasurable(
                    f"hollow: the counterfactual {pp} does not apply over HEAD {head[:12]} "
                    f"({check.stderr.strip()!r}); it was written against another tree.")
            subprocess.run(["git", "-C", str(wt), "apply", pp], check=True, capture_output=True,
                           env=git_env(), **windowless_kwargs())
            try:
                after, after_ran, _ = run_all()
            finally:
                for f in touched:
                    tracked = subprocess.run(["git", "-C", str(wt), "ls-tree", "HEAD", "--", f],
                                             capture_output=True, text=True, env=git_env(),
                                             **windowless_kwargs()).stdout.strip()
                    if tracked:
                        _restore(wt, f)
                    elif (wt / f).exists():
                        (wt / f).unlink()  # the patch created it; checkout cannot restore an absence
            redded = sorted({t for p in proofs for t in (baseline[p] - after[p]) if t in declared_teeth[p]})
            broke = sorted(p for p in proofs if baseline_ran[p] and after_ran[p] == 0)
            patch_sha[pp] = hashlib.sha256(text).hexdigest()
            for f in touched:
                measured[f] = sorted(set(measured.get(f, [])) | set(redded))
                revert_mode[f] = "patch"
                where[f] = (repo_root, wt, commit, f)
                patch_text[f] = patch_text.get(f, "") + text.decode("utf-8", "replace")
                if broke:
                    unran[f] = sorted(set(unran.get(f, [])) | set(broke))
            log(f"  {'HOLLOW' if not redded else ('UNRAN ' if broke else 'ok    ')} "
                f"{', '.join(touched)}  (counterfactual {Path(pp).name}, sha256 {patch_sha[pp][:12]}) → "
                + (", ".join(redded) if redded else "no declared tooth redded"))
    # A MOVE IS ONE ACT, SO IT IS REVERTED AS ONE (ticket 2cf3329694e5). Measured 2026-12-01:
    # f942a413f26d's hollow (the proxy move) reverted 227 moved files one at a time, each with
    # both proofs rerun at 2-3 min, and ran 3h24m of an estimated 8-11 h before SIGTERM. Two or
    # more charted files the build moved are taken back together (each successor reverted, each
    # source restored), the proofs run once, and one reading names the move's files. A single
    # moved file, and every file that was not moved, keeps the per-file loop below.
    move_units: list[dict] = []
    in_unit: set[str] = set()
    candidates = []
    for rel, root, wtree, at_commit, prefix in sides:
        if (prefix and not c_tracked) or (wtree / rel).is_file():
            continue
        inst, rb = (instrument, read_by) if not prefix else (frozenset(), "")
        if _classify(rel, instrument=inst, read_by=rb) is not None:
            continue
        succ = moved_to(rel, tid, repo_root=root, worktree=wtree)
        if succ is None or _classify(succ, instrument=inst, read_by=rb) is not None \
                or any(c[4] == succ and c[3] == prefix for c in candidates):
            continue
        candidates.append((root, wtree, at_commit, prefix, succ, rel))
    if len(candidates) >= 2:
        unit, undo = [], []
        try:
            for root, wtree, at_commit, prefix, succ, source in candidates:
                in_unit.add(prefix + source)
                src_was = (wtree / source).exists()
                how = _revert(wtree, at_commit, succ, repo_root=root)
                src_how = _revert(wtree, at_commit, source, repo_root=root)
                undo.append((wtree, succ, source, src_was))
                if how == "unchanged" and (src_how == "unchanged"
                                           or (src_how.startswith("removed") and not src_was)):
                    unchanged.append(prefix + succ)
                    log(f"  UNWRIT {prefix + succ}  (identical at the pre-build commit — the build did not write it)")
                    continue
                unit.append((root, wtree, at_commit, prefix, succ, source))
            if unit:
                after, after_ran, _ = run_all()
        finally:
            for wtree, succ, source, src_was in undo:
                _restore(wtree, succ)
                if not src_was and (wtree / source).exists():
                    (wtree / source).unlink()  # absent at HEAD; checkout cannot restore an absence
        if unit:
            redded = sorted({t for p in proofs for t in (baseline[p] - after[p]) if t in declared_teeth[p]})
            broke = sorted(p for p in proofs if baseline_ran[p] and after_ran[p] == 0)
            keys = [prefix + succ for _, _, _, prefix, succ, _ in unit]
            for root, wtree, at_commit, prefix, succ, source in unit:
                key = prefix + succ
                where[key] = (root, wtree, at_commit, succ)
                moved[key] = prefix + source
                measured[key] = redded
                revert_mode[key] = "move-unit"
                if broke:
                    unran[key] = broke
            move_units.append({"files": keys, "from": [moved[k] for k in keys], "teeth": redded})
            mark = "HOLLOW" if not redded else ("UNRAN " if broke else "ok    ")
            log(f"  {mark} move of {len(keys)} file(s) as one unit ({', '.join(keys)}) → "
                + (", ".join(redded) if redded else "no declared tooth redded")
                + (f"  [{len(broke)} proof(s) printed no teeth at all]" if broke else ""))
    for rel, root, wtree, at_commit, prefix in sides:
        key = prefix + rel
        if key in in_unit:
            continue
        if prefix and not c_tracked:
            skipped.append({"file": key, "why": SKIP_COMMONS_UNTRACKED})
            log(f"  skip   {key}  ({SKIP_COMMONS_UNTRACKED})")
            continue
        why = _classify(rel, instrument=instrument if not prefix else frozenset(),
                        read_by=read_by if not prefix else "")
        source = None
        deleted = False
        if why is None and not (wtree / rel).is_file():
            succ = moved_to(rel, tid, repo_root=root, worktree=wtree)
            if succ is None and at_commit and _at_anchor(root, at_commit, rel):
                # A DELETION IS A MOVE WITH NO SUCCESSOR (ticket 7bd839827172): its
                # counterfactual is the file back as the anchor held it, so it is restored,
                # read, and taken away again, never skipped as having nothing to revert.
                deleted = True
            elif succ is None:
                why = "not present at HEAD and no recorded successor — there is nothing to revert"
            elif (prefix + succ) in measured or (prefix + succ) in moved \
                    or _classify(succ, instrument=instrument if not prefix else frozenset(),
                                 read_by=read_by if not prefix else "") is not None:
                continue  # already read under its own name, or the successor is itself skippable
            else:
                source, rel = rel, succ
                key = prefix + rel
                moved[key] = prefix + source
        if why is not None:
            skipped.append({"file": key, "why": why})
            log(f"  skip   {key}  ({why})")
            continue
        where[key] = (root, wtree, at_commit, rel)
        how = _revert(wtree, at_commit, rel, repo_root=root)
        if deleted:
            how = "restored (deleted by the build)"
        # A FILE A LATER BUILD COMMIT FIRST WRITES IS NOT THIS BUILD'S TO REMOVE (ticket
        # 6beb45934ebd). Absent at the anchor yet present before the oldest build commit that
        # touches it, it was made by another ticket in between (a FIXME repair's first write to a
        # neighbour's file); removing it deletes that ticket's work too, so the counterfactual is
        # only the build's own hunks taken away.
        by_hunks = False
        if how.startswith("removed") and not deleted and source is None \
                and _oldest_touch_had_it(root, rel, builds_in.get(Path(root), [])):
            _restore(wtree, rel)
            hunks = _revert_hunks(wtree, rel, builds_in.get(Path(root), []), repo_root=root)
            if hunks is not None:
                by_hunks = True
                how = f"absent at the anchor but written before the build touched it, so {hunks}"
        # A FILE OTHER TICKETS CHANGED AFTER THE ANCHOR LOSES ONLY THIS BUILD'S HUNKS (ticket
        # 9fbffaad248a). Measured 2026-11-14 on 852b and 2026-12-27 on 924eaff8ad37 (its
        # whole-file revert of outline_check.py took eleven later commits by ten other tickets
        # with it): the file as it stood at the anchor is not "this build never happened" once
        # someone else has written to it since. So when the ticket's build commits are known
        # and the file stood at the anchor, the build's own hunks come off first. A hunk that
        # will not come off over the later change refuses by name (never a whole-file
        # fallback), and a file no build commit touched reads UNWRIT. With no later change by
        # others the whole-file revert stands, since it produces the same bytes.
        builds_here = builds_in.get(Path(root), [])
        if (not by_hunks and not deleted and source is None and builds_here
                and how not in ("unchanged",) and not how.startswith("removed")):
            later = _later_by_others(root, at_commit, rel, builds_here)
            if later:
                _restore(wtree, rel)
                hunks = _revert_hunks(wtree, rel, builds_here, repo_root=root, later=later)
                if hunks is None:
                    how = "unchanged"
                else:
                    by_hunks = True
                    how = (f"changed since the anchor by {len(later)} other commit(s), so "
                           f"{hunks}")
        src_noop = True
        if source is not None:
            # THE COUNTERFACTUAL OF A MOVE IS BOTH HALVES: the successor as it was before the
            # build (usually absent — removed, not emptied) AND the source back where it stood.
            # A no-op on both halves stays "unchanged" and reads UNWRIT (ticket e08c996f939c: the
            # suffix used to be added first, so a no-op move read HOLLOW).
            src_was = (wtree / source).exists()
            src_how = _revert(wtree, at_commit, source, repo_root=root)
            src_noop = src_how == "unchanged" or (src_how.startswith("removed") and not src_was)
            if not (how == "unchanged" and src_noop):
                how = f"{how}; moved from {prefix + source}, restored there"
        if how == "unchanged":
            unchanged.append(key)
            _restore(wtree, rel)
            if source is not None and not src_was and (wtree / source).exists():
                (wtree / source).unlink()
            log(f"  UNWRIT {key}  (identical at the pre-build commit — the build did not write it)")
            continue
        # A PROOF FILE OUTSIDE THE INSTRUMENT IS STILL AN INSTRUMENT, so it is also read by its
        # OWN teeth (ticket ee0a8e836cdb; troubles hollow-reads-an-edited-neighbour-proof-as-
        # hollow, hollow-reads-a-sibling-proof-as-source). A build that re-points a neighbour's
        # proof at the new code cannot be seen by this ticket's declared teeth, so it read HOLLOW,
        # and naming it as the instrument cost PROVED at proof_declares_the_ticket. Its pre-build
        # text failing against today's code, where its HEAD text passes, is what shows the edit
        # was load-bearing. A proof the build created (absent before) is not read this way:
        # removing a file loses every tooth it holds and would vouch for any proof at all.
        own = (not prefix and source is None and not deleted and "proofs" in Path(rel).parts
               and rel.endswith(".py") and (wtree / rel).is_file())
        try:
            after, after_ran, _ = run_all()
            own_reverted = _own_green(rel) if own else set()
        finally:
            if deleted:
                _unrestore(wtree, rel)  # absent at HEAD; checkout cannot restore an absence
            else:
                _restore(wtree, rel)
            if source is not None and (wtree / source).exists():
                (wtree / source).unlink()  # absent at HEAD; checkout cannot restore an absence
        own_lost = sorted(f"{rel}::{t}" for t in _own_green(rel) - own_reverted) if own else []
        revert_mode[key] = "hunks" if by_hunks else "whole-file"
        # A WHOLE-FILE REVERT THAT CANNOT RUN IN TODAY'S TREE IS RETRIED AS THE BUILD'S HUNKS
        # (ticket ce92eb562cf9). Only this file, and only when some proof printed no teeth. A
        # moved file is retried at the path it lives now: a build commit that wrote it there
        # carries hunks to take away, one that only moved it carries none (None, reading kept).
        # A file whose whole-file revert ran keeps today's reading, untouched.
        if not deleted and not by_hunks and any(baseline_ran[p] and after_ran[p] == 0 for p in proofs):
            try:
                hunks = _revert_hunks(wtree, rel, builds_in.get(Path(root), []), repo_root=root)
                if hunks is not None:
                    after, after_ran, _ = run_all()
                    revert_mode[key] = "hunks"
                    how = f"{how}; printed no teeth whole-file, so {hunks}"
            finally:
                _restore(wtree, rel)
        # DECLARED TEETH ONLY, and the filter is the ticket's bound rather than a nicety.
        # Without it, the reading counts any tooth in the file that went red — including the
        # 55 teeth these three proofs hold for OTHER tickets. A neighbour's tooth reddening
        # says the file is load-bearing for SOMETHING; it says nothing about whether THIS
        # ticket's build earned THIS ticket's crossing, which is the only question here.
        redded = sorted({t for p in proofs for t in (baseline[p] - after[p])
                         if t in declared_teeth[p]}) + own_lost
        # Which proofs stopped RUNNING under this reversion, rather than running and failing.
        broke = sorted(p for p in proofs if baseline_ran[p] and after_ran[p] == 0)
        measured[key] = redded
        if broke:
            unran[key] = broke
        mark = "HOLLOW" if not redded else ("UNRAN " if broke else "ok    ")
        log(f"  {mark} {key}  ({how}) → " +
            (", ".join(redded) if redded else "no declared tooth redded")
            # WHAT WAS SEEN, NOT WHY. This line used to read "the import broke", which is a
            # cause nothing here observed: all that was measured is a tooth count of zero, and
            # a proof reaches zero by a broken import, by a timeout (120s per proof, and a
            # reverted file can make a proof HANG rather than fail), or by any crash before
            # its first check. Naming one of the three at a diagnostic surface sends the
            # builder to look in the wrong place — Law 7 is about what a diagnostic surface
            # may not collapse, and a guess wearing a fact's clothes is a collapse.
            + (f"  [{len(broke)} proof(s) printed no teeth at all — did not reach a check: a "
               f"broken import, a timeout, or a crash before the first tooth]" if broke else ""))

    if unchanged and not measured:
        # THE ANCHOR'S FAULT IS NAMED AS THE ANCHOR'S. Every eligible file identical at the
        # anchor means the anchor postdates the build; calling each file "unwritten" would put
        # the blame on the chart's writes_to in a record a later reader trusts (Law 7).
        raise HollowUnmeasurable(
            f"hollow: the anchor {commit[:12]} (rule {anchor['anchor_rule']}; journal "
            f"{(anchor['anchor_journal'] or 'none')[:12]}, first build commit "
            f"{(anchor['anchor_first_build'] or 'none')[:12]}) postdates the build — every one of "
            f"the {len(unchanged)} eligible file(s) is byte-identical there, so no file can be "
            f"reverted. This is the anchor's fault, not the chart's writes_to: commit the build "
            f"with the ticket id in its message, or re-cross BUILDME before building.")

    hollow_files = [f for f, teeth in measured.items() if not teeth]
    reasons: list[str] = []
    # AN UNSEEN REVERT COMPLETES AND NOTIFIES; IT IS NOT A RED (df05d93da4c0, b5871526384a).
    # Akien's answer to open-ed0a56ce6357: a green the measurement cannot vouch for — this
    # file's revert redded no declared tooth — "we let it complete AND notify me". So the file
    # stays named in `hollow` and rides out in `unseen` with its diff; the sealing run turns
    # each into one operator notice. A file whose proof never ran is NOT unseen: it is
    # unreadable below, and that red stands.
    def _diff(f: str) -> str:
        root, _, at_commit, rel = where[f]
        prefix = COMMONS_KEY if root == commons and f.startswith(COMMONS_KEY) else ""
        extra = [moved[f][len(prefix):]] if f in moved else []
        return subprocess.run(["git", "-C", str(root), "diff", at_commit, "HEAD", "--", rel] + extra,
                              capture_output=True, text=True, env=git_env(), **windowless_kwargs()).stdout
    unseen = {f: patch_text.get(f) or _diff(f) for f in hollow_files if f not in unran}
    for f in unchanged:
        reasons.append(
            f"unwritten: {f} is byte-identical at the pre-build commit — the decompose berth "
            f"names it as written by this build and the build did not write it (a finding "
            f"against the chart's writes_to, not against the proof)")
    for f, sha in unplanned.items():
        reasons.append(
            f"unplanned: {f} was changed by build commit {sha[:12]} but the decompose berth's "
            f"writes_to does not name it, so nothing here reverts it and nothing measures it (a "
            f"finding against the chart's writes_to: name the file, or take it out of the build)")
    for f, broke in unran.items():
        # NOT COUNTED AS HOLLOW, AND NOT COUNTED AS COVERED. The reading is unreadable: the
        # teeth went absent because the proof never ran, so this file is neither shown
        # load-bearing nor shown unchecked. Reporting it as a pass would be the hollow green
        # this whole module exists to catch, so it reds and says exactly what it saw.
        reasons.append(
            f"unreadable: {f} reverted and {', '.join(broke)} printed no teeth at all — the "
            f"proof never reached a check (a broken import, a timeout, or a crash) rather "
            f"than failing a tooth, so nothing here says whether a tooth checks this file. "
            f"THE FIX BELONGS TO THE PROOF: it must survive its subject being taken away — "
            f"resolve the names this build ADDED at call time rather than binding them at "
            f"import, and keep the reverted world reachable enough to run")
    approved: dict[str, str] = {}
    if not measured:
        # AN APPROVED PROOFS-ONLY BUILD IS MEASURED BY ITS PLAN (ticket bf1cd5d79805, which
        # retired f5bba1daa72a's per-build question). When every skip is the instrument and no
        # file went unwritten, nothing here CAN be reverted; the plan naming those files is the
        # approval. Every other empty run stays red, plan or not.
        #
        # RECORD SKIPS BESIDE THE INSTRUMENT ARE ADMITTED (ticket af394c12b62a, F19). An honest
        # writes_to lists the build's own validation record, and that is SKIP_RECORD, so the
        # instrument-only rule shut this branch on every proofs-only build that told the truth
        # (measured on 41202d4c8d3b). Records alone, or beside any other skip or an unwritten
        # file, stay red: at least one skip must be the instrument.
        only = [s["file"] for s in skipped]
        if only and not unchanged \
                and all(s["why"] in (SKIP_INSTRUMENT, SKIP_RECORD) for s in skipped) \
                and any(s["why"] == SKIP_INSTRUMENT for s in skipped):
            if approval(ticket, only):
                approved = {f: "plan" for f in only}
    subject: dict = {}
    if not measured and approved:
        # THE PLAN APPROVES THE WRITES; IT DOES NOT MEASURE THE PROOF (ticket 8c1999f78ca5).
        subject = measure_subject(tid, ticket, proofs, declared_teeth, instrument, wt,
                                  Path(repo_root), commons, commit, run_all, baseline, log=log)
        reasons.extend(subject["reasons"])
        if subject["answered"]:
            # sealed as {"approved": <qid>}, which clearance re-reads as his answer on this ticket
            approved = {f: subject["answered"] for f in approved}
    if not measured and not approved:
        # THE SKIP LIST IS NOT AN ESCAPE HATCH. Every file skipped and none measured is a run
        # that proved nothing, and reporting it green would make "add it to the skip list" the
        # cheapest way past this check forever.
        reasons.append(
            f"hollow: every writes_to file was skipped ({len(skipped)} of {len(files) + len(cfiles)}), so this "
            f"run measured nothing. A measurement of the empty set is not a pass.")

    return {"ticket": tid, "commit": commit, "buildme_at": at, "worktree": str(wt),
            "proofs": proofs, "declared": declared_teeth, "silent_proofs": silent,
            "isolation": depth,
            "baseline_green": {k: sorted(v) for k, v in baseline.items()},
            "measured": measured, "skipped": skipped, "hollow": hollow_files, "unseen": unseen, "unran": unran,
            "unchanged": unchanged, "unplanned": unplanned, "moved": moved, "move_units": move_units, "revert_mode": revert_mode,
            "approved": approved, "subject": subject, "hollow_not_run": not_run, "patches": patch_sha,
            "commons_commit": ccommit, "commons_worktree": str(cwt) if cwt else None,
            "commons_anchor_rule": canchor["anchor_rule"] if canchor else None,
            "anchor_rule": anchor["anchor_rule"], "anchor_journal": anchor["anchor_journal"],
            "anchor_first_build": anchor["anchor_first_build"],
            "verdict": "red" if reasons else "green", "reasons": reasons}
