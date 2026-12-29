"""Each test run tickets every new red and orphaned file it finds (ticket 207c4074b3d5).

Outline 9.4.2.3.7.5, Akien 2026-11-13: "every test failure, every orphaned file, HAS TO BE FIXED
... reds don't get lost", "so each run writes any new bugs". The one entry point is
``ticket_what_is_new(results, scan_orphans=...)``: the tester's run_proof calls it on every red
(D5); ``scan_orphans=True`` is a whole-tree run's (the tier verbs that called it were retired by
93d96791abf7, outline 9.4.2.3.7.2-4). The adjudication ticket (aa2d42b15886) adds its call here.

KEYS (D1). A red is ``red:<proof repo-rel path>::<tooth>`` (``*`` when the run names no tooth);
an orphan is ``orphan:<repo-rel path>``. The key a ticket CARRIES is its ``fixes`` entry, and
the store's charter shapes ``fixes`` as paths that resolve to files (ticket 5defc13bfebe, read
by reseal's rung 4 and codemother's fixit rule), so each key also names the one file a ticket
fixes: the proof for a red, the orphaned file for (b), the orphaned seal for (a). One ticket
per proof, not per tooth: a second tooth reding on a proof an open ticket already fixes is
the same repair, and the keys ride the ticket's ``measured`` so none is lost.

ORPHANS (D2), CC's reading of 9.4.2.3.7.5, measured from ``git ls-files`` so the tester reaches
into no other component (RULE 1):
  (a) ``<x>/validations/test_<stem>.json`` whose ``<x>/proofs/test_<stem>.py`` is gone;
  (b) a tracked file under cairn/ or skills/ with no intention+why.json in its directory or any
      parent below the repo root. A package ``__init__.py`` is import plumbing, not a file
      anything owns (measured 2026-11-13 at 06a1e8755: 2236 tracked files, 5 such, all
      ``__init__.py`` at the namespace roots; 1 orphaned seal).

DEDUP (D3). A key is carried by a ticket not at a terminal state that lists its file in
``fixes``, or, for a red, names the proof in ``bounds.in``.

CAST (D4). Fire /sorted through skills/sorted/door.py, then cast_ticket. Either door's refusal
raises ``RedTicketRefused`` naming it (Law 7): never swallowed, and a ticket the cast door
refused never lands (cast_ticket writes nothing on a refusal).

OUTLINE CHECK (ticket a5be53f269ac). Each cast is read beside the component outline by
codemother's published ``cairn outlinecheck <id>`` (its charter's public_interface; the tester
imports none of it, RULE 1), once per cast and in sequence, before the run's one ask. The BUILDME lane
the_ticket_was_checked_against_the_outline refuses a ticket no check has read, and before this
every tester-cast ticket stalled there (133df5f7de08, 8d6936a7d080, measured 2026-11-15). The
record and the questions it opened are the outline check's own writes and land through its
own door (RULE 1). A check that fails raises a tester
trouble naming the ticket, and the cast still lands (Law 7: loud, nothing lost). Cost: one
Haiku read per cast, two when the first fails the schema; never two at once.

LAND (ticket bf21d1522d1c, outline 9.4.15). The tester runs no git in the commons and sends no
ask of its own. Each cast lands through the cast door, which under the house commons is one ask
of codemother's commons machine and one commit on main (ticket 53bc5a4f001b); under any other
root (a scratch store) it writes through the artifact door and asks nothing. The old D7 is gone
with the N-writer tree it guarded: ``_hold`` waited behind another writer's staged changes, and
with one writer there is nothing staged to wait behind. A refused ask raises that cast and every
one after it as a ``red_tickets:held:`` trouble, the kind recheck.py already clears once the red
is fixed, so none is lost.
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
import traceback
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
import uuid
from datetime import date
from pathlib import Path

from cairn.tools.base.diagnostic import DiagnosticBase
from cairn.tools.validation_store.validation_store import validations_path_for

_REPO = Path(__file__).resolve().parents[3]
CHARTER = "intention+why.json"
WORKFLOW = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
FALLBACK_OWNER = "cairn/devices/tester/intention+why.json"
_TREES = ("cairn", "skills")

# OUTLINE 9.4.2.3.7.6, WORD FOR WORD (ticket 50cb1869ad65). A red cast's how paraphrased this line
# and the outline check read the paraphrase as a conflict: 9 questions cite 9.4.2.3.7.6, n=2 on
# 03b4 and 0611 (measured 2026-12-03). The quote is pinned by
# proofs/test_a_red_cast_quotes_its_outline_line_verbatim.py, which reds when the outline's line and
# this text part by a word, so an outline edit reaches the template through a red, never a drift.
OUTLINE_9_4_2_3_7_6 = (
    "A red is first a question: is the code wrong, or is the tooth measuring the wrong thing? "
    "An LLM reads the work against the component's why, the tooth's why and CP1-CP6, because "
    "even the Laws rest finally on the core principles. Either the code or the tooth changes, "
    "and a tooth change carries that decision in the same act (corrosion, 17.11.6). A tooth a "
    "hollow build could pass is worthless at every tier (Law 8).")

# Where a cast lands. None is each door's own live default; a proof points them at scratch.
ROOTS: dict = {"repo": None, "tickets": None, "berths": None, "trace": None, "commons": None,
               "raiser": None,   # "raiser": the trouble raiser's three-root world (None: live)
               "claude": None}   # "claude": the outline check's reader binary (None: its own default)


def _lack_text(lack) -> str:
    """One lack as text: 'field: why' for a {field, why} dict, the string itself, else str()."""
    if isinstance(lack, str):
        return lack
    if isinstance(lack, dict) and "field" in lack and "why" in lack:
        return f"{lack['field']}: {lack['why']}"
    return str(lack)


class RedTicketRefused(DiagnosticBase, RuntimeError):
    """A door refused the ticket for ``key``; ``lacks`` is what it named."""

    def __init__(self, key: str, door: str, lacks):
        # EACH LACK IS TEXT (ticket 03fccf65a952): the sorted door's DoorRefused names its lacks
        # as {field, why} dicts and the cast door's CastRefused as strings. Every reader joins them
        # as text, so they are rendered once here, the way DoorRefused renders them itself.
        self.key, self.door = key, door
        self.lacks = [_lack_text(lack) for lack in (lacks or [])]
        super().__init__(f"red_tickets: the {door} door refused the ticket for {key}: {self.lacks}")


class StoreUnreachable(RedTicketRefused):
    """The ticket store is in no git tree, so no cast can land in a commit. A run
    whose checkout has no commons beside it (a hollow or build worktree) meets this; the run
    that measured the red goes on, and the red stays in its own record (FIXME 1)."""


def _repo(repo_root=None) -> Path:
    return Path(repo_root or ROOTS["repo"] or _REPO).resolve()


def _rel(path, repo: Path) -> str | None:
    """``path`` repo-relative in posix spelling, or None when it lies outside the repo (a
    scratch or hollow-worktree proof is never ticketed)."""
    try:
        return Path(path).resolve().relative_to(repo).as_posix()
    except (ValueError, OSError):
        return None


def _is_red(r: dict) -> bool:
    return str(r.get("verdict") or r.get("outcome") or "").lower() == "red"


def red_keys(results, repo: Path) -> list[dict]:
    """One entry per red proof inside ``repo``. Each result names its ``proof``: reseal's
    results do ({"proof", "outcome"}), and run_proof hands its record in with the path added."""
    out: dict[str, dict] = {}
    for r in results or []:
        if not isinstance(r, dict) or not _is_red(r):
            continue
        ev = r.get("evidence") if isinstance(r.get("evidence"), dict) else {}
        proof = r.get("proof")
        rel = _rel(repo / proof if proof and not Path(proof).is_absolute() else proof, repo) \
            if proof else None
        if rel is None or not _is_proof(rel):
            continue
        # AN UNRAN TOOTH IS NOT RED (ticket 6d27661852ff; outline 9.4.2.3.4, 9.4.8.1.4). A tooth
        # this host could not run prints UNRAN (device.unran_only reads the same word), and a
        # ticket cast for it asks a fix nobody here can make (346711ee75b6, five Windows-only
        # teeth). Only the teeth that really ran red are keyed; a result left with none casts
        # nothing. A result that named no teeth at all still reads '*'.
        named = [t for t in (ev.get("teeth_red") or r.get("teeth_red") or []) if t]
        teeth = [t for t in named if "UNRAN" not in str(t)]
        if named and not teeth:
            continue
        teeth = teeth or ["*"]
        # THE RED IS THE RUN'S (ticket 8a56a45b5460): its platform is the measuring run's own
        # evidence.platform, else this box's, which ran it; it names a record only when that run
        # wrote one. The proof's standing seal is some earlier run's, perhaps another OS's.
        e = out.setdefault(rel, {"kind": "red", "path": rel, "keys": [],
                                 "record": r.get("record"),
                                 "platform": str(ev.get("platform")
                                                 or platform.system()).lower()})
        e["keys"] += [f"red:{rel}::{t}" for t in teeth if f"red:{rel}::{t}" not in e["keys"]]
    return list(out.values())


def _is_proof(rel: str) -> bool:
    """A proof is ``<component>/proofs/test_<name>.py``: every tracked test_*.py stands there
    (measured 2026-11-13, 0 elsewhere). A fixture another proof runs to see a red
    (proofs/fixtures/red_proof.py) is not a red to fix; the first bounded run cast one."""
    p = Path(rel)
    return p.parent.name == "proofs" and p.name.startswith("test_") and p.suffix == ".py"


def orphan_keys(repo: Path) -> list[dict]:
    """The two kinds of orphan (D2) among the files git tracks under cairn/ and skills/."""
    done = subprocess.run(["git", "-C", str(repo), "ls-files", "--", *_TREES],
                          capture_output=True, text=True, check=True, **windowless_kwargs())
    files = [f for f in done.stdout.splitlines() if f.strip()]
    owned: dict[str, bool] = {}

    def has_charter(d: str) -> bool:
        if d not in owned:
            owned[d] = (repo / d / CHARTER).is_file() or (
                d not in ("", ".") and has_charter(Path(d).parent.as_posix()))
        return owned[d]

    out = []
    for f in files:
        p = Path(f)
        if p.parent.name == "validations" and p.suffix == ".json" and p.name.startswith("test_"):
            if not (repo / p.parent.parent / "proofs" / f"{p.stem}.py").is_file():
                out.append({"kind": "orphan", "path": f, "keys": [f"orphan:{f}"],
                            "why": f"a seal whose proof {p.parent.parent.as_posix()}/proofs/"
                                   f"{p.stem}.py is gone"})
                continue
        if p.name != "__init__.py" and not has_charter(p.parent.as_posix()):
            out.append({"kind": "orphan", "path": f, "keys": [f"orphan:{f}"],
                        "why": f"no {CHARTER} in its directory or any parent below the repo root"})
    return out


def carried(repo: Path, tickets_dir=None) -> tuple[set[str], set[str]]:
    """(files open tickets fix, files open tickets bound in) — tickets at a terminal state
    carry nothing."""
    from cairn.tools.base import ticket_file as tf
    from cairn.tools.base.workflow_grammar import is_terminal, parse_workflow
    fixes, bounds = set(), set()
    for plan in tf.plans(tickets_dir if tickets_dir is not None else ROOTS["tickets"]):
        try:
            doc = tf.read_ticket(plan)
            if is_terminal(parse_workflow(str(doc.get("workflow_and_state") or "")).here):
                continue
        except Exception:  # noqa: BLE001 — an unreadable ticket carries nothing; others still count
            continue
        fixes |= {_carried_rel(x, repo) for x in (doc.get("fixes") or []) if isinstance(x, str)}
        b = doc.get("bounds") if isinstance(doc.get("bounds"), dict) else {}
        bounds |= {_carried_rel(x, repo) for x in (b.get("in") or []) if isinstance(x, str)}
    return fixes, bounds


def _carried_rel(x: str, repo: Path) -> str:
    """A ticket's path as this repo spells it: an absolute one inside the repo folds to its
    repo-relative form (see ``_fixes_path``)."""
    x = x.replace("\\", "/")
    return (_rel(x, repo) or x) if Path(x).is_absolute() else x


def _fixes_path(rel: str, repo: Path) -> str:
    """The ``fixes`` entry for ``rel``: repo-relative in the live repo, which is the root the
    cast door and every fixit reader resolve against; absolute for any other repo (a proof's
    scratch repo), since a relative path there would resolve against the live one."""
    return rel if repo == _REPO else (repo / rel).as_posix()


def _owner(rel: str, repo: Path) -> str:
    d = Path(rel).parent
    while d.as_posix() not in ("", "."):
        if (repo / d / CHARTER).is_file():
            return f"{d.as_posix()}/{CHARTER}"
        d = d.parent
    return FALLBACK_OWNER


def _wording(item: dict) -> tuple[str, str, str, str]:
    """(title, saw, falsifier, aim) a cast files for a red proof or an orphan."""
    rel, keys, kind = item["path"], item["keys"], item["kind"]
    if kind == "red":
        # PROVED, NOT JUST GREEN (ticket 6d27661852ff; outline 9.4.2.3.7.5, 9.4.2.3.8, 17.11.7.2):
        # a fixit is done when its proof is sealed green AND its hollow is measured.
        return (f"the red proof {rel} is sealed green and hollow-measured",
                f"{rel} ran red; teeth red: {', '.join(k.split('::', 1)[1] for k in keys)}",
                "the proof is sealed green and its hollow is measured: with the fix taken away it reds",
                "is sealed green and hollow-measured")
    return (f"the orphaned file {rel} belongs to a component or is gone",
            f"{rel} is orphaned: {item.get('why')}",
            "the path belongs to a component or is gone", "belongs to a component or is gone")


def _cast(item: dict, repo: Path, run_record: str | None, tickets_dir) -> Path:
    from cairn.tools.base.transitions import CastRefused, cast_ticket
    from cairn.machines.learning_block.learning_block import DoorRefused
    sys_door = _sorted_door()
    rel, keys = item["path"], item["keys"]
    record = run_record or item.get("record")
    if record:
        record = Path(record)
        record = (record if record.is_absolute() else repo / record).as_posix()
    # A run that wrote no record is named by its proof (ticket 8a56a45b5460).
    run = f"run record {record}" if record else f"the run of {rel}, which wrote no seal"
    red = item["kind"] == "red"
    title, saw, falsifier, aim = _wording(item)
    # THE REASON NAMES ITS RECORD REPO-RELATIVE (ticket 4fe6ec75cfa1, measured 2026-11-28 on
    # akienasus, n=4). The sorted door asks codemother, on whichever box she runs, whether the
    # reason points at something; inspect_wire rebases Path kwargs onto her roots but a path in
    # prose crosses verbatim, so an absolute record named the asker's disk and was refused. A
    # record outside the repo (a snapshot, a worktree) falls back to the proof itself, which
    # every checkout holding the red holds. The absolute record rides after it as provenance,
    # and it is what an in-process judge on the casting box resolves when the caster's repo is
    # not the live one (a scratch fixture's): any one token that resolves is a referent, so the
    # repo-relative one answers on the judge's box and the absolute one on the caster's.
    because = (f"none, because {_rel(record, repo) or rel} is the run that found it "
               f"(recorded at {record})" if record else
               f"none, because {rel} is the proof whose run found it (at {(repo / rel).as_posix()})")
    packet = {
        "skill": "sorted", "title": title,
        "assumption_check": f"Measured by the tester: {saw}. Measured by {run}.",
        "builder_check": ((f"Find why {rel} reds. Outline 9.4.2.3.7.6: \"{OUTLINE_9_4_2_3_7_6}\" "
                           f"For this ticket: a code fix widens writes_to to the code it changes. A "
                           f"tooth change is written in the proof itself, whose why names this ticket, "
                           f"what it tests, why it changed and any tooth it removed (17.11.7.2), and it "
                           f"passes corrosion in the same act (9.4.2.3.7.6, 17.11.6). PROVED is: "
                           f"{falsifier} (9.4.2.3.7.5); a proof whose hollow is empty stands only on "
                           f"Akien's answered approval (9.4.2.3.8). The red proof carries a PROVES "
                           f"key naming this ticket, and writes_to names the red proof beside its "
                           f"validation. Keys: {', '.join(keys)}.") if red else
                          f"Find why {rel} is orphaned"
                          f" and fix it so that {falsifier}. "
                          f"Keys: {', '.join(keys)}."),
        "children": because, "collision_check": f"none: the tester dedups on fixes and bounds.in "
                                                f"before casting ({', '.join(keys)})",
        "disposition": "cast", "exit": "routed_forward",
        "falsifier_check": f"1 clause: {falsifier}",
        "gates_bound": "code-seam: BUILDME entry gate, PROVEME build gate, PROVED exit gate",
        "missing_check": f"cast by the tester (ticket 207c4074b3d5) from {run}",
        "node_class": "code-seam", "questions": because, "task_or_ticket": "ticket",
        "watchme": because, "workflow": WORKFLOW,
        "bullets": [{"text": f"Measured by the tester: {saw}.", "stratum": "code"}],
    }
    try:
        fired = sys_door.fire(packet, berths=ROOTS["berths"], trace_root=ROOTS["trace"],
                              repo=repo, commons=ROOTS["commons"])
    except DoorRefused as exc:
        raise RedTicketRefused(keys[0], "sorted", getattr(exc, "lacks", None) or [str(exc)]) from exc
    if not fired.get("berth"):
        raise RedTicketRefused(keys[0], "sorted", [f"no berth recorded: {fired}"])
    # A RED NAMES ITS WRITES (ticket f0c42d0a713b, measured 2026-11-29 on 54623b072004 and
    # 9d6a99d336bd): the fix is in the proof or in the code, and either way the proof and its
    # validation are written. A proofs-only fix is sealed {"approved": "plan"} only for a file the
    # ticket's top-level writes_to names (bf1cd5d79805), so without it hollow_ready exits 7 and
    # the builder adds it by hand. A code-side fix widens the list; nothing narrows it. An
    # orphan's fix (move, adopt, delete) is unknown here, so it names none.
    root = repo.absolute()
    writes = [rel, Path(validations_path_for((root / rel).as_posix())).relative_to(root).as_posix()
              ] if red else []
    doc = {
        "id": uuid.uuid4().hex[:12], "title": title, "date": date.today().isoformat(),
        "owner": "CC", "owning_intention": _owner(rel, repo),
        "intention": f"{rel} {aim}, "
                     "so the red the tester found is not lost.",
        "why": f"Outline 9.4.2.3.7.5 (reds don't get lost): the tester measured it. {saw}.",
        "traces_to": "Law 7 (errors are permanent in records of truth); outline 9.4.2.3.7.5",
        "how": packet["builder_check"],
        # THE PLAN IS OUTCOMES (ticket d415ab2bcf29, outline 9.3.5.1.2.1): one outcome, its claim
        # the falsifier, writing what the red names, reading the file the tester measured.
        "outcomes": [{"n": 1, "claim": falsifier, "writes_to": list(writes), "reads": [rel],
                      "after": []}],
        "bounds": {"in": writes or [rel], "out": ["every other component"]},
        # THE MEASUREMENT NAMES THE PLATFORM THAT TOOK IT (ticket aeba375b8f64): healed retires
        # the ticket only on a green from that platform. It rides inside the measured entry,
        # whose shape admits it; a top-level key is not a plan, state or log field.
        "measured": [{"when": date.today().isoformat(), "saw": saw,
                      "how": (f"the tester's run, record {record}; keys {', '.join(keys)}"
                              if record else
                              f"the tester's run of {rel}; keys {', '.join(keys)}"),
                      "platform": item.get("platform") or platform.system().lower()}],
        "fixes": [_fixes_path(item["path"], repo)], "node_class": "code-seam", "workflow_and_state": WORKFLOW,
        "watchme": because, "intent_berth": because, "sorted_berth": fired["berth"],
        **({"writes_to": writes} if red else {}),
    }
    try:
        return cast_ticket(doc, actor="tester", tickets_dir=tickets_dir), Path(fired["berth"])
    except CastRefused as exc:
        raise RedTicketRefused(keys[0], "cast", exc.lacks) from exc


def _no_hook_env() -> dict:
    """The environment minus every GIT_*. A reseal runs under a git hook and keeps that hook's
    GIT_INDEX_FILE (reseal.py, ticket ca9d380fe9d6); handed on, it made ``git -C <commons>``
    read the commons' objects against cairn's index ("unable to read 94b599b2c33f", cairn's
    README blob, measured 2026-11-15, ticket b0bb9743a5f4). The commons is asked as itself."""
    import os
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _commons_top(tickets_dir, repo: Path) -> Path:
    """The commons the store lives in.

    A store reached through the checkout's own CairnCommons when that is a symlink into another
    checkout is not this run's to write (ticket 58e242c8be4f, Law 6): measured 2026-11-19, a
    wt-93fa reseal cast a branch-only red into the house commons. The red stays in the run's
    record; device.py catches StoreUnreachable and goes on."""
    from cairn.tools.base import ticket_file as _tf
    d = Path(_tf._TICKETS if tickets_dir is None else tickets_dir)
    own = repo.parent / "CairnCommons"
    if own.is_symlink():
        target = own.resolve()
        try:
            Path(d).resolve().relative_to(target)
        except ValueError:
            pass
        else:
            raise StoreUnreachable("*", "commit", [
                f"the ticket store {d} is reached through {own}, a symlink to {target}: "
                "that commons belongs to another checkout, so this run casts nothing there"])
    # A store outside git has no commons a commit could land in: loud (Law 7, FIXME 1 of
    # 207c4074b3d5). Read from the tree's own ``.git`` entry (a directory, or a worktree's file),
    # not asked of git: the tester runs no git in the commons (ticket bf21d1522d1c), and whether
    # that commons is the house's, and so the machine's to commit, is the commons client's call.
    here = Path(d).resolve()
    for top in (here, *here.parents):
        if (top / ".git").exists():
            return top
    raise StoreUnreachable("*", "commit", [f"the ticket store {d} is in no git tree: no .git "
                                           f"at {here} or above it"])


def _held(items: list[dict], top: Path, run_record, reason: str,
          trace: str | None = None) -> None:
    """The commons machine refused a cast's ask: raise that cast and every one after it as a
    trouble so nothing is lost (ticket bf21d1522d1c). The ``red_tickets:held:`` kind is the one
    recheck.py clears once the red is fixed."""
    from cairn.tools.base.diagnostic import ModuleRaiser
    raiser = ModuleRaiser("tester", roots=ROOTS["raiser"])
    for item in items:
        raiser.raise_trouble(
            f"red_tickets:held:{item['keys'][0]}",
            why=f"the tester found {item['path']} {item['kind']} and could not land its ticket: "
                f"codemother's commons machine refused the cast's ask ({reason}) "
                "(ticket bf21d1522d1c)",
            detail={"kind": item["kind"], "path": item["path"], "keys": item["keys"],
                    "record": str(run_record or item.get("record") or item["path"]),
                    "refused": reason, "commons": str(top),
                    # everything needed to diagnose it (outline 3.4.3.1; ticket dd3cae0a86c0)
                    **({"traceback_tail": trace[-4000:]} if trace else {})})


def _held_loud(items: list[dict], top: Path, run_record, reason: str, trace: str | None = None) -> None:
    """``_held``, and if the hold itself cannot be raised, say so on stderr naming the cast's
    failure, the hold's and every unheld red, then raise (Law 7; ticket dd3cae0a86c0)."""
    try:
        _held(items, top, run_record, reason, trace=trace)
    except Exception as exc:
        print(f"tester: {len(items)} red(s) could not be cast ({reason}) and could not be held as "
              f"troubles either ({type(exc).__name__}: {exc}); unheld: "
              f"{', '.join(item['path'] for item in items)} (ticket dd3cae0a86c0)", file=sys.stderr)
        raise


def _outline_check(plan: Path, repo: Path, top: Path) -> list[Path]:
    """Run ``cairn outlinecheck`` over one cast and return the files it wrote (the record and
    each question it opened). Those writes are the check's own and land through its own door
    (ticket 86f6c0ca7e86). A check that fails raises a tester trouble and returns what it wrote;
    the cast has already landed (ticket a5be53f269ac)."""
    tid = plan.name.split("-", 1)[0]
    env = dict(_no_hook_env(), CAIRN_ARTIFACT_ROOTS=json.dumps(
        {"cairn": str(repo), "CairnCommons": str(top)}))
    if ROOTS.get("claude"):
        env["CAIRN_REHEARSAL_CLAUDE"] = str(ROOTS["claude"])
    try:
        got = subprocess.run([str(_REPO / "bin" / "cairn"), "outlinecheck", tid], cwd=str(_REPO),
                             env=env, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=900, **windowless_kwargs())
        out, rc, err = got.stdout, got.returncode, got.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        out, rc, err = "", None, f"{type(exc).__name__}: {exc}"
    wrote: list[Path] = []
    first = Path(out.splitlines()[0].strip()) if out.strip() else None
    record = {}
    if first is not None and first.is_file():
        wrote.append(first)
        try:
            record = json.loads(first.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            record = {}
        for qid in record.get("questions_opened") or []:
            q = top / "questions" / f"{qid}.json"
            if q.is_file():
                wrote.append(q)
    if rc not in (0, 1) or record.get("ran") is not True:
        from cairn.tools.base.diagnostic import ModuleRaiser
        ModuleRaiser("tester", roots=ROOTS["raiser"]).raise_trouble(
            f"red_tickets:outline_check:{tid}",
            why=f"the tester cast {tid} and its outline check did not read it (exit {rc}); the "
                f"BUILDME lane will refuse it until 'cairn outlinecheck {tid}' runs "
                "(ticket a5be53f269ac)",
            detail={"ticket": tid, "plan": str(plan), "exit": rc, "record": str(first or ""),
                    "stdout": out[-600:], "stderr": err[-600:]})
    return wrote


def _sorted_door():
    import importlib.util
    spec = importlib.util.spec_from_file_location("_sorted_door", _REPO / "skills" / "sorted" / "door.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ticket_what_is_new(results, *, scan_orphans: bool = False, repo_root=None,
                       tickets_dir=None, run_record: str | None = None) -> list[Path]:
    """Cast one ticket per red proof and per orphan no open ticket carries; return the plans
    cast. ``results`` are run_proof records or reseal results; ``scan_orphans`` is a whole-tree
    run's. A door's refusal raises RedTicketRefused (Law 7).

    LAND: each cast lands through the cast door, which makes it one ask of codemother's commons
    machine under the house commons (ticket 53bc5a4f001b); the tester sends no ask and makes no
    commit of its own (ticket bf21d1522d1c). A refused ask raises that cast and every one after
    it as a trouble, and the run goes on with what landed."""
    repo = _repo(repo_root)
    tickets_dir = tickets_dir if tickets_dir is not None else ROOTS["tickets"]
    items = red_keys(results, repo) + (orphan_keys(repo) if scan_orphans else [])
    if not items:
        return []
    fixes, bounds = carried(repo, tickets_dir)
    new = []
    for item in items:
        if item["path"] in fixes or (item["kind"] == "red" and item["path"] in bounds):
            continue
        new.append(item)
        fixes.add(item["path"])
    if not new:
        return []
    top = _commons_top(tickets_dir, repo)
    from cairn.devices.codemother.tools.commons_client.client import CommonsAskRefused
    cast = []
    try:
        for n, item in enumerate(new):
            try:
                cast.append(_cast(item, repo, run_record, tickets_dir))
            except CommonsAskRefused as exc:
                _held_loud(new[n:], top, run_record, str(exc))
                break
            except RedTicketRefused:   # a door's refusal, StoreUnreachable included: its own route
                raise
            except Exception as exc:  # noqa: BLE001 — held, never lost (ticket dd3cae0a86c0)
                # ANY OTHER FAILURE OF A CAST IS HELD TOO (ticket dd3cae0a86c0, measured 2026-12-16:
                # d3e725534993's ask failed at 06:13:30Z and no held trouble stood anywhere). A
                # bus.request that raises (ConnectionError) passes the commons client uncaught; it
                # used to leave this red and every one after it unticketed AND unheld.
                _held_loud(new[n:], top, run_record, f"{type(exc).__name__}: {exc}",
                           trace=traceback.format_exc())
                break
    finally:   # a door's refusal mid-run still checks what was cast before it
        for plan, _ in cast:   # in sequence: one read at a time (ticket a5be53f269ac)
            _outline_check(plan, repo, top)
    return [plan for plan, _ in cast]


# ── RETIRE THE HEALED (ticket 5df82631b2f6) ──────────────────────────────────────────────
# A red ticket the tester cast can never cross BUILDME once its proof is green (outline
# 17.11.7.2: a fixit enters on a proof red on disk now), so a red fixed by other work left it
# standing forever: 120 such stood at TICKETME on 2026-12-26, 119 over a green seal. The hand
# that cast them retires them, to SUPERSEDED (Akien, CairnCommons/questions/open-bb5a0ceb8991.json:
# "ANYTHING can be superceeded by proof something else works better"), superseded_by the seal.
# GREEN IS NOT ENOUGH: a coin-toss proof goes green by luck, and 12df055f9830 and f6ec4176bad3
# were cast red AFTER their green seal. So four clauses, all required. A lucky green still
# costs nothing lost: carried() counts only open tickets, so the next red re-casts (9.4.2.3.7.5).
# The write goes through codemother's commons client only. Not cross(): that journals into the
# owning component's history.json (44 components), and these tickets had no voyage under way
# in any of them (orchestrator, 2026-12-26, Law 5).
RED_TITLE = "the red proof "


def _named_teeth(doc: dict, rel: str) -> set[str]:
    """The teeth a red ticket named red: keys ``red:<rel>::<name>`` in its measured[].how. The
    whole-file key (``*``, or the proof's own stem) is the file, which the green verdict covers."""
    import re
    pat = re.compile(r"red:" + re.escape(rel) + r"::([^,\s]+)")
    names = set()
    for m in doc.get("measured") or []:
        if isinstance(m, dict):
            names |= set(pat.findall(str(m.get("how", ""))))
    return names - {"*", Path(rel).stem}


def _local(stamp: str):
    """``stamp`` as an aware local datetime, or None. A naive stamp is this box's local time
    (device.py and quorum.py seal naive, tester/cli.py seals UTC; the reseal hook runs on the box
    that wrote the seal)."""
    from datetime import datetime
    try:
        dt = datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    return dt.astimezone()


def _sealed_after_cast(seal_date: str, cast: str, cast_at: str | None = None) -> tuple[bool, str]:
    """(the seal follows the cast?, why not). ``cast`` is the ticket's date-only stamp;
    ``cast_at`` is the cast's full time from the journal's cast line, when one is on record.
    A seal on the cast day qualifies only after a known cast time: where only the day is known,
    a same-day seal does NOT qualify (12df055f9830's case on its own day, orchestrator ruling
    2026-12-26)."""
    seal = _local(seal_date)
    seal_day = seal.date().isoformat() if seal else seal_date[:10]
    day = cast[:10]
    if seal_day < day:
        return False, f"predates the ticket's cast ({cast})"
    if seal_day > day:
        return True, ""
    at = _local(cast_at) if cast_at else None
    if at is None or seal is None:
        return False, f"falls on the cast day ({day}) and the cast's time is not on record"
    if seal <= at:
        return False, f"precedes the ticket's cast on the same day ({cast_at})"
    return True, ""


def _measured_on(doc: dict) -> str | None:
    """The platform a red ticket was measured on: the ``platform`` its measured entry carries;
    for a ticket cast before the stamp, derived from the run record its measured[].how names (a
    drive-letter path is windows, a /home/ path linux); None when neither says (ticket
    aeba375b8f64)."""
    import re
    for m in doc.get("measured") or []:
        if isinstance(m, dict) and m.get("platform"):
            return str(m["platform"]).lower()
    for m in doc.get("measured") or []:
        how = str(m.get("how", "")) if isinstance(m, dict) else ""
        rec = re.search(r"record\s+(\S+)", how)
        if not rec:
            continue
        path = rec.group(1)
        if re.match(r"[A-Za-z]:[/\\]", path):
            return "windows"
        if path.startswith("/home/"):
            return "linux"
    return None


def _green_on_its_platform(doc: dict, seal: dict) -> tuple[bool, str]:
    """(the seal holds a green from the platform that measured the red?, why not). A RED IS HEALED
    WHERE IT WAS MEASURED (ticket aeba375b8f64, measured 2026-12-27: f6ec4176bad3 was retired on
    a Linux green over a Windows red, 61 such). The seal's ``evidence.platforms`` entry for that
    platform must be green at the seal's own fingerprint; a platform not on record holds (Law 9)."""
    plat = _measured_on(doc)
    if plat is None:
        return False, "the red's platform is not on record, so no green can be matched to it"
    ev = seal.get("evidence") or {}
    entry = (ev.get("platforms") or {}).get(plat)
    if not isinstance(entry, dict) or entry.get("verdict") != "green":
        return False, (f"measured red on {plat}, and the seal holds no {plat} green "
                       f"({plat}: {(entry or {}).get('verdict') if isinstance(entry, dict) else 'absent'})")
    if entry.get("source_fingerprint") != ev.get("source_fingerprint"):
        return False, f"measured red on {plat}, and its {plat} green is at another fingerprint"
    return True, ""


def healed(doc: dict, repo: Path, rel: str | None = None,
           cast_at: str | None = None) -> tuple[bool, str]:
    """(retire?, why) for one open tester red ticket over ``repo``'s seal of its proof.
    ``cast_at`` is the cast's full time when the journal holds its cast line (``_cast_times``)."""
    from cairn.tools.validation_store.validation_store import read_validations, standing
    rel = rel or _carried_rel(str((doc.get("fixes") or [""])[0]), repo)
    proof = repo / rel
    if not proof.is_file():
        return False, f"{rel} is gone: the orphan path's, not a heal"
    seals = [s for s in read_validations(str(proof)) if isinstance(s, dict)]
    if not seals or seals[-1].get("verdict") != "green":
        return False, f"{rel}'s latest seal is not green"
    seal = seals[-1]
    try:
        st = standing(str(proof))
    except Exception as exc:  # noqa: BLE001 — an unreadable standing is not proven
        return False, f"{rel}'s standing could not be read: {exc}"
    if not st.get("proven"):
        return False, f"{rel} does not read proven: {st.get('why')}"
    after, why = _sealed_after_cast(str(seal.get("date") or ""),
                                    str(doc.get("cast") or doc.get("date") or ""), cast_at)
    if not after:
        return False, f"{rel}'s green seal ({seal.get('date')}) {why}"
    green = set((seal.get("evidence") or {}).get("teeth_green") or [])
    missing = sorted(_named_teeth(doc, rel) - green)
    if missing:
        return False, f"{rel}'s seal does not cover the named teeth {', '.join(missing)}"
    ok, why = _green_on_its_platform(doc, seal)
    if not ok:
        return False, f"{rel}: {why}"
    return True, f"{rel} sealed green {seal.get('date')}, reads proven, every named tooth green"


def _open_red_tickets(tickets_dir, repo: Path):
    """(plan, doc, rel) for each open tester red ticket; the filename prefilter keeps it cheap."""
    from cairn.tools.base import ticket_file as tf
    from cairn.tools.base.workflow_grammar import is_terminal, parse_workflow
    for plan in tf.plans(tickets_dir if tickets_dir is not None else ROOTS["tickets"]):
        if "-the-red-proof-" not in plan.name:
            continue
        try:
            doc = tf.read_ticket(plan)
            if is_terminal(parse_workflow(str(doc.get("workflow_and_state") or "")).here):
                continue
        except Exception:  # noqa: BLE001 — an unreadable ticket is not retired
            continue
        fixes = doc.get("fixes") or []
        if str(doc.get("title", "")).startswith(RED_TITLE) and fixes and isinstance(fixes[0], str):
            yield plan, doc, _carried_rel(fixes[0], repo)


def _cast_times(commons_root: Path) -> dict[str, str]:
    """``tickets/<plan>`` -> the ``at`` of its journal cast line (``sha_before`` absent), for
    each plan the journal index still holds that way. The index keeps one newest line per
    path, so a ticket edited since its cast is not here and reads by its day alone."""
    try:
        from cairn.tools.artifact import artifact as door
        entries = door.read_journal(Path(commons_root))
    except Exception:  # noqa: BLE001 — no journal: every cast reads by its day alone
        return {}
    return {e["path"]: str(e.get("at") or "") for e in entries
            if isinstance(e.get("path"), str) and e.get("sha_before") == "absent" and e.get("at")}


def open_index(tickets_dir=None, repo=None) -> dict:
    """One pass over the store's red-proof plans: ``{"open": {rel: [(plan, doc, rel)]},
    "counts": {rel: n}, "commons": <root>, "cast_at": None}``. A reseal run builds it once and
    hands it to every per-proof ``retire_healed`` (measured 2026-12-26: a scan per proof cost
    7.53 s over the 145 tester proofs)."""
    from cairn.tools.base import ticket_file as tf
    repo = _repo(repo)
    # None is the live store: ticket_file's own default (measured 2026-12-26: Path(None) raised
    # on every reseal-hook call of the first land, which hands no store)
    tickets_dir = Path(tickets_dir if tickets_dir is not None
                       else ROOTS["tickets"] if ROOTS["tickets"] is not None else tf._TICKETS)
    counts: dict[str, int] = {}
    for plan in tf.plans(tickets_dir):
        if "-the-red-proof-" in plan.name:
            try:
                fx = tf.read_ticket(plan).get("fixes") or []
            except Exception:  # noqa: BLE001
                continue
            for x in fx:
                if isinstance(x, str):
                    k = _carried_rel(x, repo)
                    counts[k] = counts.get(k, 0) + 1
    open_: dict[str, list] = {}
    for x in _open_red_tickets(tickets_dir, repo):
        open_.setdefault(x[2], []).append(x)
    return {"open": open_, "counts": counts, "commons": tickets_dir.parent, "cast_at": None,
            "repo": repo, "tickets": tickets_dir}


def retire_healed(rel: str | None = None, *, repo=None, tickets_dir=None,
                  index: dict | None = None) -> list[str]:
    """Retire every open tester red ticket fixing ``rel`` (every proof when None) whose heal
    holds; return the retired ids. Each lands through codemother's commons client. ``index``
    is ``open_index``'s, built once per run; a retired ticket leaves it."""
    from cairn.tools.base import ticket_file as tf
    from cairn.tools.base.transitions import parse_workflow, render
    from cairn.tools.validation_store.validation_store import read_validations
    if index is None:
        index = open_index(tickets_dir, repo)
    repo = index["repo"]
    if rel is None:
        open_ = [x for xs in index["open"].values() for x in xs]
    else:
        open_ = list(index["open"].get(rel, ()))
    # retire only before the build starts (ticket acc06118727a, orchestrator 2026-12-27): a ticket
    # at BUILDME, PROVEME or FIXME is under build, and retiring it strands its voyage (f0e7f3a6fe28
    # retired itself at BUILDME, commons c663770b5). The dedup (carried) still counts it as open.
    open_ = [x for x in open_
             if parse_workflow(str(x[1].get("workflow_and_state") or "")).here == "TICKETME"]
    if not open_:
        return []
    counts = index["counts"]
    retired = []
    for plan, doc, r in open_:
        ok, why = healed(doc, repo, r)
        if not ok and "the cast's time is not on record" in why:   # only then read the journal
            if index["cast_at"] is None:
                index["cast_at"] = _cast_times(index["commons"])
            ok, why = healed(doc, repo, r,
                             cast_at=index["cast_at"].get(f"tickets/{Path(plan).name}"))
        if not ok:
            continue
        seal = [s for s in read_validations(str(repo / r)) if isinstance(s, dict)][-1]
        vrel = Path(validations_path_for((repo / r).as_posix())).relative_to(repo).as_posix()
        doc["workflow_and_state"] = render(parse_workflow(doc["workflow_and_state"]), "SUPERSEDED")
        doc["superseded_by"] = f"{vrel}@{seal.get('date')}"
        from cairn.devices.codemother.tools.commons_client import client
        client.write_all(tf.rewrite_writes(plan, doc, verb="cast"),
                         f"SUPERSEDED by the tester (ticket 5df82631b2f6): {why}; "
                         f"superseded_by {doc['superseded_by']}; red-ticket count {counts.get(r, 1)} "
                         f"on {r}. A recurrence re-casts (outline 9.4.2.3.7.5).")
        retired.append(str(doc["id"]))
        index["open"][r] = [x for x in index["open"].get(r, ()) if x[0] != plan]
    return retired
