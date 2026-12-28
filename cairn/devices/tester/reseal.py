"""THE RESEAL DOOR — the four-rung ladder a seal rides when it stops reproducing.

Charter + why: cairn/devices/tester/intention+why.json
Ticket:        CairnCommons/tickets/4d9115eb04cd-a-seal-that-cannot-be-reproven-rides-the-ruled-ladder.json
Ruling:        CairnCommons/decisions/2026-09-06-a-seal-that-cannot-be-reproven-is-red-then-repaired-then-a-trouble-then-design.json

WHY THIS EXISTS. Akien, 2026-09-06: *"if it cannot be reproven, that means something is no
longer functioning correctly."* A peer leans on a green it did not check (Law 8), so the
moment a green stops being reproducible it has to stop being green **without anyone having
to notice**. Rung 1 of that — the noticing — has been physics since 2026-08-04:
``build_inspector.component_color`` reds a component whose seal fingerprint no longer
matches the working tree, and files an ``inspector-new-finding`` trouble for it. Rungs 2,
3 and 4 were a paragraph in a ruling, which is exactly the shape CLAUDE.md's rule names:
*a deterministic red is fixed, or it carries a ruling from Akien — never a paragraph.*
This module is the three missing rungs.

THE LADDER, AND EACH RUNG'S ONE JOB

  1. RED AT MEASUREMENT — not ours. ``standing()`` is the reader; the inspector already
     fires it on every pass. This door reuses that same reader rather than growing a second
     opinion about whether a seal still holds (one recipe, one answer — see
     ``sealed_fingerprint_now``'s docstring for what the three-answer version cost).
  2. BOUNDED REPAIR — the door reruns the proof. If it is red, ANY change that leaves the
     proof file byte-identical may be made and the door will reseal green on the next pass.
     The bound is the proof file's own sha256, recorded at the first red.
  3. TROUBLE — a red that is not repaired lands ONE trouble per component carrying the
     stderr tail, and self-clears on the pass where the seal goes green.
  4. DESIGN — "the proof's claim no longer matches the spec" is Akien's ruling, never CC's
     declaration. A reseal whose proof file has moved is REFUSED, and the refusal lifts only
     for a ruling id that resolves to a CONFIRMED record in the ruling store.

WHAT THE DOOR MAY NEVER DO, and the ticket says it as a WRONG INTENT: write a seal for a
proof it did not just run, or restore green at any rung without a run. So there is exactly
one call to ``persist_validation`` per ``run_proof`` in this file, and it is downstream of
it in both branches. A rung is a DISPOSITION of a measurement, never a substitute for one.

WHERE THE LADDER'S STATE LIVES — AND WHY IT IS NOT THE FILE THE CAST NAMED. The ticket's
``watchme`` field (cast 2026-09-06) named the operational record as
``<component>/validations/*.red.json``. MEASURED 2026-09-09, before writing a line of it:
six live readers glob ``validations/*.json`` — ``tools/orient/orient.py:222``, three tester
probes (``a_proof_cannot_seed_the_tree_it_reads``, ``seal_measurements_are_not_dropped``,
``the_collapse_holds_in_live_traffic``) and ``test_validation_store.py:540`` — and a file
named ``x.red.json`` matches that glob. Every one of them would have ingested the ladger as
a VALIDATION and judged it against the ratified eight fields. So the ladder rides
``evidence.reseal_ladder`` on the standing validation instead: co-located (Law 5), inside
the record of truth it is about, in the exact shape ``record_hollow`` established the day
before for the same reason. The ticket's watchme text is repaired to name this address —
the reason has to carry a RESOLVABLE referent or it is a hollow pass, and it now does.

AND THE LADDER CLOSES ON THE GREEN RECORD RATHER THAN VANISHING. A green reseal writes
``evidence.reseal_closed`` carrying the whole ladder it just ended — when it opened, how
many red passes it took, the hash the repair was bounded by. ``read_ladder`` returns
``None`` for a green seal, so a closed ladder gates nothing; it is provenance, not state.
Erasing it would have made the one interesting thing about a repaired seal — that it WAS
repaired, under a bound — unreadable a week later.

THE RESIDUE, STATED RATHER THAN HIDDEN. ``cairn test --seal`` is a different door and this
one cannot gate it: a hand that edits a proof and runs ``--seal`` lands green with no ruling
and drops the ladder, because the store REPLACES. That hole is real and is deliberately not
closed here — the ticket bounds "the seal mechanism itself" and "the validation store" OUT,
and closing it means a rule inside ``persist_validation``, which is that other ticket's
work. What this door guarantees is that ITS act never launders a changed proof into a green.

FIRED FROM A GIT PRE-COMMIT HOOK, NEVER FROM THE BEAT (the ticket's third constraint). The
hook is at ``cairn/devices/tester/hooks/pre-commit`` and installs with
``cairn test --reseal-install``. It is deliberately NON-BLOCKING: the physics that stops a
false green is the seal not going green, which ``component_color`` then reds forever — not a
refused commit. A hook that blocked would make "commit often" (a standing instruction) and
"a red is fixed or ruled" fight each other, and the loser would be the hook, uninstalled.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
import sys
from datetime import datetime
from pathlib import Path

from cairn.devices.tester.conditions import compare
from cairn.devices.tester.notices import post_over_budget  # facc427a5070
from cairn.devices.tester.device import GREEN, OWED, RED, TIMEOUT, TesterDevice
from cairn.devices.tester.scratch_sweep import sweep as sweep_scratch
from cairn.tools.base.address import component_of
from cairn.tools.validation_store.validation_store import (
    closure_of,
    component_root_for,
    persist_validation,
    read_validations,
    seal_trouble_identity,
    sealed_fingerprint_now,
    standing,
    validations_path_for,
    with_platform_verdicts,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
CALLER = "cairn test --reseal"

# WHO THE SELF-CLEAR SPEAKS FOR. A trouble is cleared PER RECIPIENT (trouble.py: `outstanding`
# is every notified name with no clear in its name), and this door's troubles are notified to
# the lane's default recipient, `cc`. Measured 2026-09-13: 11 of 12 seal-red troubles in the
# store carried up to three clears `by="cairn test --reseal"` — the fold appended each one,
# read `cc` as still outstanding, and left the trouble OPEN. A green reseal announced its fix
# into a record nobody's inbox ever left. So the clear is sent AS the recipient it discharges
# (the build inspector's reconcile does the same, `by="cc"`), and CALLER rides in
# `what_changed` where it is provenance rather than a name the fold has to match. The
# literal is a copy of trouble.DEFAULT_RECIPIENTS on purpose: a device may not import another
# (device_isolation_holds), and a seam that has to agree on one word does not need a door.
CLEARS_FOR = "cc"



class ResealRefused(Exception):
    """RUNG 4 SPOKE. The proof file moved under an open ladder and no confirmed ruling
    rode in the same act, so the door will not turn this red into a green.

    Carries the two hashes verbatim, because the ticket demands it: *"the refusal names the
    hash it saw."* A refusal that only said "the proof changed" would leave the reader
    unable to tell a real spec change from a whitespace edit without re-deriving both
    numbers by hand — Law 1 charging a re-derivation at the one moment the reader is
    already stuck."""


class ProvesShapeRefused(ResealRefused):
    """THE PROOF'S PROVES IS NOT {ticket_id: {clause: tooth}} (ticket 395b97633146). Refused
    before the run and before any write, so the wrong shape never earns a seal and no ladder
    opens over it: the re-key that follows is a first seal, not a rung-4 ruling."""

    kind = "proves shape"


PROVES_SHAPE = "{ticket_id: {clause: tooth}}"


def proves_shape_refusal(proof_path) -> str | None:
    """Why the proof's module-level PROVES is the wrong shape, or None when it is right or absent.

    Read by ast, as ``proof_coverage.declared`` reads it, so nothing is imported. declared()
    keeps its contract (a flat value reads as declaring nothing); this names that same value
    while it is still one edit away, at the commit (measured on 71ff46bd8f47: a flat PROVES
    sealed red-first and cost a rung-4 ruling to re-key)."""
    import ast
    path = Path(proof_path)
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (OSError, SyntaxError, ValueError):
        return None
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else \
            [node.target] if isinstance(node, ast.AnnAssign) and node.value is not None else []
        if not any(isinstance(t, ast.Name) and t.id == "PROVES" for t in targets):
            continue
        head = f"{_rel(path)}: PROVES must be {PROVES_SHAPE}"
        try:
            value = ast.literal_eval(node.value)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            return f"{head}; it is not a literal the coverage check can read. No seal was written."
        if not isinstance(value, dict):
            return f"{head}; it is a {type(value).__name__}. No seal was written."
        bad = [k for k, m in value.items()
               if not isinstance(k, str) or not isinstance(m, dict)
               or not all(isinstance(c, str) and isinstance(t, str) for c, t in m.items())]
        if bad:
            shown = ", ".join(repr(k) for k in bad[:5]) + (" …" if len(bad) > 5 else "")
            return (f"{head}; these keys do not map a ticket id to {{clause: tooth}}: {shown}. "
                    f"Key it by the ticket it proves, e.g. {{\"<ticket id>\": {{\"1\": \"test_...\"}}}}. "
                    f"No seal was written.")
        return None
    return None


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _rel(path) -> str:
    p = Path(path).resolve()
    return str(p.relative_to(REPO_ROOT)) if p.is_relative_to(REPO_ROOT) else str(p)


def proof_sha256(proof_path) -> str:
    """The proof FILE's own bytes — not its closure, not its component.

    ``source_fingerprint`` cannot answer rung 2's question. It is one hash over the proof
    AND everything the proof imports, so it moves when a repair moves the code, which is
    the very act rung 2 is meant to permit. The bound is "the assertions did not change",
    and the closest deterministic reading of that is the proof file's own bytes.

    THE HOLE, NAMED: byte-identity is stricter than assertion-identity. Reformatting a
    comment in a proof trips the bound and costs a ruling. That is the conservative
    direction (a false refusal is loud and cheap; a false acceptance is a green nobody
    checked), and it is the reading the ticket's own assumption_check declared
    load-bearing."""
    digest = hashlib.sha256()
    with open(proof_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


# ONE KEY PER PROOF, spelled by the store (ticket 87f0fc7b3514): the ladder's raises and
# clears and the store's announce and round-trip clear all name a red seal the same way.
trouble_identity = seal_trouble_identity

# THE KEYS THIS PROCESS RAISED, for a raiser with no trail to read (a fixture's). A raiser
# that has one (ModuleRaiser: ``diagnostic_trail()``) is asked through its trail instead,
# because the store's round-trip clear lands on disk before the ladder asks.
_RAISED_THIS_RUN: set[str] = set()


def _raise(raiser, identity: str, **kw) -> None:
    raiser.raise_trouble(identity, **kw)
    _RAISED_THIS_RUN.add(identity)


def _stands_raised(raiser, identity: str, ladder) -> bool:
    """Does ``identity`` stand raised, so a green may clear it? (ticket 87f0fc7b3514, D2/D7).

    Measured 2026-11-05: 5054 seal-red clears in ~/.cairn/logs/tester/0 had no standing raise —
    every green cleared whether or not anything had been raised. An open ladder on the seal is
    the record that a rung-3 raise stood; otherwise the raiser's own trail says (the newest
    raise/clear naming the key), and a raiser with no trail falls back to this process's set.
    Reads only; writes nothing."""
    if ladder:
        return True
    trail_of = getattr(raiser, "diagnostic_trail", None)
    trail = trail_of() if callable(trail_of) else None
    if trail is not None and Path(trail).is_dir():
        names = sorted((n for n in os.listdir(trail)
                        if n.endswith(".raise_trouble.json") or n.endswith(".clear_trouble.json")),
                       reverse=True)
        for name in names:
            try:
                rec = json.loads((Path(trail) / name).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if rec.get("pointer") == identity:
                return name.endswith(".raise_trouble.json")
        return False
    return identity in _RAISED_THIS_RUN


def unreproduced_siblings(proof_path) -> list[str]:
    """The OTHER proofs in this proof's component that carry a seal ``standing()`` no longer
    reads proven — what still holds the component's one trouble open (ticket 86b6bf19ed2a).
    A proof with no validations file was never sealed, so it is not counted."""
    proof = Path(proof_path).resolve()
    out = []
    for sib in sorted((Path(component_root_for(str(proof))) / "proofs").glob("*.py")):
        if sib.resolve() == proof or not Path(validations_path_for(str(sib))).is_file():
            continue
        if not standing(str(sib))["proven"]:
            out.append(_rel(sib))
    return out


def read_ladder(proof_path) -> dict | None:
    """The OPEN ladder on this proof's standing seal, or ``None``.

    A green seal closes the ladder by definition, so it returns ``None`` even when the
    record carries a ``reseal_closed`` history — provenance is not state. A red seal that
    carries no ladder (one landed by ``cairn test --seal``, say) is an honest ``None``:
    this door records what IT measured, and it has not measured anything here yet."""
    trail = read_validations(str(proof_path))
    if not trail:
        return None
    seal = trail[-1]
    if not isinstance(seal, dict) or seal.get("verdict") == GREEN:
        return None
    ladder = (seal.get("evidence") or {}).get("reseal_ladder")
    return ladder if isinstance(ladder, dict) else None


def ruling_refusal(ruling_id: str, *, question_root: Path | None = None) -> str | None:
    """``None`` if ``ruling_id`` names Akien's decision; else the sentence saying why not.

    Two stores, one per era. An ``open-`` id is a question (ticket 9adc6fddf185: since
    2026-09-14 a decision IS an answered question), read through the question tool's declared
    interface, and it lifts rung 4 when it is resolved, whoever answered it: outline 19.14.8.3
    (Akien, 2026-10-31) — *"rung 4 no longer asks who answered"* (ticket e8be83a46ea9; until
    then a measured answer was refused for not being his). Any other id is a legacy ruling in the frozen decisions/ store,
    which must be CONFIRMED (ticket 37ddc47686c2). ``question_root`` points the question read
    at a scratch store for a proof; ``None`` is the live one.

    Read directly and read-only. The ruling store is Akien's record, frozen since the ruling
    intake's code was deleted (ticket 640a7a48e1c5, outline Q#43: "decisions/ stays
    read-only"), and this door only ever asks it a question — rung 4 is his, and a door that
    could write there would be CC declaring the spec changed, which is the one thing the
    ticket's owner line forbids. ``CAIRN_ROOTS_PARENT`` points the read at a scratch world
    for a proof, the seam the intake carried; otherwise the store is the commons beside the
    repo this file stands in.

    ``confirmed`` is the field the retired intake DERIVED from his own RULED marker, never
    one an author could type — so leaning on it here is leaning on his words, not on a
    packet's self-report."""
    if not (ruling_id or "").strip():
        return "no ruling id was given"
    if ruling_id.startswith("open-"):
        from cairn.tools.question import question as question_mod
        try:
            record = question_mod.read(ruling_id, root=question_root)
        except question_mod.Refused:
            return (f"no question {ruling_id!r} exists — rung 4 is Akien's, and an id that "
                    f"resolves to nothing is a paragraph wearing an id")
        if not record.get("resolved"):
            return f"question {ruling_id!r} is still open — rung 4 waits on its answer"
        if record.get("withdrawn"):  # ticket e1fb0e0bc945: withdrawn unanswered, it decided nothing
            return (f"question {ruling_id!r} was withdrawn as a duplicate of "
                    f"{record['withdrawn'].get('duplicate_of')!r}; cite that one, whose answer is the decision")
        return None
    store = _decisions_dir()
    for record in _rulings(store):
        if record.get("id") != ruling_id:
            continue
        if not record.get("confirmed"):
            return (f"ruling {ruling_id!r} is on disk but NOT CONFIRMED — it carries no RULED "
                    f"marker in Akien's own words, so it is CC's reading of a ruling and not "
                    f"the ruling (the retired intake derived `confirmed` from his marker)")
        return None
    return (f"no ruling {ruling_id!r} in {store} — rung 4 is Akien's, and a "
            f"ruling id that resolves to nothing is a paragraph wearing an id")


def _decisions_dir() -> Path:
    """The frozen decisions/ store: under ``CAIRN_ROOTS_PARENT`` when set, else beside this repo."""
    parent = os.environ.get("CAIRN_ROOTS_PARENT")
    base = Path(parent) if parent else Path(__file__).resolve().parents[4]
    return base / "CairnCommons" / "decisions"


def _rulings(store: Path) -> list[dict]:
    """Every ``kind: "ruling"`` record in the store; an unreadable file is not a ruling."""
    out = []
    for p in sorted(store.glob("*.json")) if store.is_dir() else []:
        try:
            record = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(record, dict) and record.get("kind") == "ruling":
            out.append(record)
    return out


def census(root: Path | None = None) -> list[dict]:
    """Every proof carrying a standing validation, with what ``standing()`` says of it now.

    The door's rung-1 reader, and the thing a pre-commit narrows down FROM. Ordered by
    path so two runs over an unchanged tree report in the same order (a diagnostic surface
    that reshuffles is a diagnostic surface nobody diffs)."""
    base = Path(root or REPO_ROOT)
    rows = []
    for val in sorted(base.rglob("validations/*.json")):
        comp = val.parent.parent
        proof = comp / "proofs" / (val.stem + ".py")
        if not proof.is_file():
            continue                       # a human-proved artifact's seal, or a stale file
        trail = read_validations(path=str(val))
        if not trail:
            continue
        rows.append({
            "proof": proof,
            "component": comp,
            "seal": trail[-1] if isinstance(trail[-1], dict) else {},
            "standing": standing(str(proof)),
        })
    return rows


def staged_files(root: Path | None = None) -> list[str]:
    """Repo-relative paths git has in the index. The pre-commit's whole input.

    ``--diff-filter=d`` drops deletions: a staged deletion has no content to reprove and
    the seal it breaks will red at ``component_color`` on the next inspector pass anyway,
    which is rung 1 doing its job without this door guessing."""
    base = Path(root or REPO_ROOT)
    proc = subprocess.run(
        ["git", "-C", str(base), "diff", "--cached", "--name-only", "--diff-filter=d"],
        capture_output=True, text=True, **windowless_kwargs())
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


_RECORD_NAMES = ("history.json", "state.json", ".artifact-journal.jsonl")


def _closure_names(proof, wanted: set[str]) -> bool:
    """Whether ``proof``'s latest sealed closure names any of ``wanted`` (repo-relative, posix)."""
    from cairn.tools.validation_store.validation_store import closure_of, read_validations
    seals = read_validations(str(proof))
    closure = closure_of(seals[-1]) if seals else None
    return bool(closure) and any(Path(f).as_posix() in wanted for f in closure)


def proofs_left_stale(staged: list[str], ran, *, root: Path | None = None,
                      rows: list[dict] | None = None) -> list[dict]:
    """The standing GREEN seals a staged change leaves stale without re-running them (ticket
    420b962c6080): ``[{proof, names}]`` for every censused proof outside ``ran`` whose latest
    seal is green and whose sealed closure names a staged file, ``names`` being those files.

    NAMED, NEVER RUN. ``proofs_touching`` re-runs only the owner's proofs, Akien's answer of
    2026-10-05 (above), and that stands. But a user's seal whose closure holds the changed file
    went on reading green until a later ticket tripped on it: measured 2026-12-26, a738aabc7bf7's
    gate.py land left test_codemother.py stale, and it surfaced as a red two tickets later
    (04545be8e035), with a park round-trip between. Naming it on the land that caused it puts
    the red where the cause is; the builder reports each STALE line before PROVEME, as it does
    RED and TIMEOUT. Measured cost on 1,189 census rows: 0.29 s beyond the census."""
    from cairn.tools.validation_store.validation_store import closure_of
    base = Path(root or REPO_ROOT)
    rows = rows if rows is not None else census(base)
    wanted = {Path(s).as_posix() for s in staged}
    done = {Path(p).resolve() for p in ran}
    out = []
    for row in rows:
        proof = Path(row["proof"])
        seal = row.get("seal") or {}
        if proof.resolve() in done or seal.get("verdict") != "green":
            continue
        names = sorted(wanted.intersection(Path(f).as_posix() for f in closure_of(seal) or ()))
        if names:
            out.append({"proof": proof, "names": names})
    return out


def proofs_touching(staged: list[str], *, root: Path | None = None,
                    rows: list[dict] | None = None) -> list[Path]:
    """Which censused proofs a staged change re-runs: the proofs of the component that OWNS
    a staged file, and no one else's.

    AKIEN'S ANSWER, 2026-10-05 (~/.cairn/foreground-decisions.md item 7): "tool proofs:
    agreed" — when a tool changes, the proofs of the components that use it do not re-run;
    only the tool's own do. This door used to ask each seal under its own recipe — touched
    when a staged file sat in its import closure, or under its directory for a pre-closure
    seal — and both crossed components: one line in liveness.py re-ran 55 proofs across 19
    components (b9a7d9e5), and a diagnostic.py commit reached 64 components and ran past 30
    minutes without landing (be4a7b3c7caa). The owner of a path is the deepest component
    ancestor (``component_of``), so a nested machine's change does not reach its holder
    either. A user whose ground did move is still told by ``component_color`` reading its
    seal; this door only decides what the commit re-runs.

    A FILE UNDER NO COMPONENT IS OWNED BY ITS HOME (ticket 38dc3a0f93b1). ``component_of``
    knows only the cairn rungs, and a staged file it could not place used to be dropped — so
    the 70 proofs under skills/, bin/ and press_office/ (measured 2026-11-16) never resealed at
    a commit, not even one editing their own door.py. Such a file's owner is the deepest census
    home holding it (a row's ``component``, the directory beside its validations/), the same
    address ``validation_store`` narrows those proofs' closures to, so the two cannot disagree."""
    base = Path(root or REPO_ROOT)
    rows = rows if rows is not None else census(base)
    homes = {Path(row["component"]).resolve() for row in rows}
    owners = set()
    # A STAGED RECORD REACHES ONLY ITS READERS (ticket 98f63bf6667f). A crossing commit stages a
    # component's history.json and state.json and nothing else; measured 2026-12-08, that made a
    # tools/base crossing rerun all 131 of its proofs though only test_transitions' sealed closure
    # names a record. A record owns only those of its owner's proofs whose closure names it.
    # It stays inside its owner (Akien's rule above): a reader elsewhere is not rerun.
    def owner_of(s):
        owner = component_of(base / s)
        if owner is None:
            target = (base / s).resolve()
            held = [h for h in homes if h in target.parents and component_of(h) is None]
            owner = max(held, key=lambda h: len(h.parts)) if held else None
        return owner
    read: dict = {}
    for s in staged:
        owner = owner_of(s)
        if owner is None:
            continue
        if Path(s).name in _RECORD_NAMES:
            read.setdefault(owner, set()).add(Path(s).as_posix())
        else:
            owners.add(owner)
    out = []
    for row in rows:
        home = Path(row["component"]).resolve()
        if home in owners:
            out.append(row["proof"])
        elif home in read and _closure_names(row["proof"], read[home]):
            out.append(row["proof"])
    # A STAGED PROOF WITH NO SEAL YET (ticket a76fac6b650a, outcome 1). ``census`` reads
    # validations/*.json, so a proof committed before its first seal was in no row and its own
    # commit sealed nothing for it. A staged ``proofs/test_*.py`` of an owning component that has
    # no validations file joins the run, and the list keeps census order (by seal address).
    sealed = {Path(p).resolve() for p in out}
    fresh = []
    for s in staged:
        p = (base / s).resolve()
        if (p.parent.name == "proofs" and p.name.startswith("test_") and p.suffix == ".py"
                and p.is_file() and p not in sealed and p.parent.parent in owners
                and not (p.parent.parent / "validations" / (p.stem + ".json")).exists()):
            fresh.append(p)
    if fresh:
        out = sorted([*out, *fresh], key=lambda p: Path(p).resolve().parent.parent.joinpath(
            "validations", Path(p).stem + ".json").as_posix())
    return out


# A RED THE WORLD FIXED IS RE-RUN BY NAME (ticket a52f0742edda). Measured 2026-12-16: bus
# test_serve_returns_after_its_threads read red ~5 h over a world d575633a4bc3 had fixed, because the
# settled lane skips a red whose closure has not moved and the fix lay outside that closure. A fix
# inside the closure already moves the fingerprint; this is the key for one outside it. A ticket's
# plan and a red seal's tail share an identifier (bus_proc_1766394_1713453607 in both); an
# identifier is a token of 10+ characters carrying a digit, an underscore, a dot or a slash, and not a
# date, so plain words never match. Measured over the live house 2026-12-17: at 8+ with dates, d575's
# plan reached 3 reds through '2026-11-08', 'db_domain' and 'bin/cairn', none of them its fault.
# And a token MANY tickets carry is the house's vocabulary, not a fault's name: over 2014 plans the
# fault tokens stood in 1-2 (cairn_scratch_pkey 1, bus_proc_1766394_1713453607 2) and the noise in 24+
# (the inference proxy's old device name 115, json.dumps 109, web_server 41), so a token more than HOUSE_WORD_OVER
# tickets carry selects nothing. Every match is RE-RUN, never re-labelled: its verdict comes from
# the run.
HOUSE_WORD_OVER = 10
_IDENT_TOKEN = re.compile(r"[A-Za-z0-9_./-]+")
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def identifiers(text: str) -> set[str]:
    """The identifier tokens in ``text``: 10+ characters, carrying a digit, ``_``, ``.`` or ``/``,
    and not a date."""
    out = set()
    for tok in _IDENT_TOKEN.findall(text or ""):
        tok = tok.strip("./-")
        if (len(tok) >= 10 and any(c.isdigit() or c in "_./" for c in tok)
                and not _DATE.match(tok)):
            out.add(tok)
    return out


def ticket_text(doc) -> str:
    """Every string VALUE a ticket carries, one per line. Keys stay out: a plan's own field names
    (``writes_to``, ``owning_intention``) are identifiers by shape and name nothing in the world."""
    if isinstance(doc, dict):
        return "\n".join(ticket_text(v) for v in doc.values())
    if isinstance(doc, (list, tuple)):
        return "\n".join(ticket_text(v) for v in doc)
    return doc if isinstance(doc, str) else ""


def house_words(texts, *, over: int = HOUSE_WORD_OVER) -> set[str]:
    """The identifiers more than ``over`` of ``texts`` carry: vocabulary, not a fault's name."""
    from collections import Counter
    seen = Counter()
    for t in texts:
        seen.update(identifiers(t))
    return {tok for tok, n in seen.items() if n > over}


def reds_named_by(text: str, *, root: Path | None = None, common=()) -> list[Path]:
    """The proofs whose LATEST seal is red and whose red tail (stdout_tail, stderr_tail,
    teeth_red) carries an identifier ``text`` also carries and ``common`` does not, in
    seal-path order."""
    base = Path(root or REPO_ROOT)
    wanted = identifiers(text) - set(common)
    out = []
    if not wanted:
        return out
    for val in sorted(base.rglob("validations/*.json")):
        proof = val.parent.parent / "proofs" / (val.stem + ".py")
        if not proof.is_file():
            continue
        try:
            trail = read_validations(path=str(val))
        except (OSError, ValueError):
            continue
        last = trail[-1] if isinstance(trail, list) and trail else None
        if not isinstance(last, dict) or last.get("verdict") != RED:
            continue
        ev = last.get("evidence") if isinstance(last.get("evidence"), dict) else {}
        tail = "\n".join(str(ev.get(k) or "") for k in ("stdout_tail", "stderr_tail", "teeth_red"))
        if identifiers(tail) & wanted:
            out.append(proof)
    return out


_TICKET_ID = re.compile(r"[0-9a-f]{12}")


def _teeth(source) -> set[str]:
    """The top-level ``def test_*`` names in a proof's source; an unparseable one has none."""
    import ast
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return set()
    return {n.name for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")}


def _proof_log(proof: Path):
    """The commits that touched ``proof``, newest first, as ``(root, commit, path, subject)``
    with ``path`` the name the file had in THAT commit; ``None`` when git cannot say.

    --follow, so a proof renamed since its ladder opened is read under its old name too
    (ticket 6eb235ee813d — test_host.py, moved and edited by f942a413f26d, was refused here).
    The caller's GIT_* is dropped (a pre-commit hook carries GIT_INDEX_FILE and friends), so
    the repo asked is the one the proof sits in."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(*args: str, cwd: Path, text: bool = True):
        return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=text, env=env, **windowless_kwargs())

    top = git("rev-parse", "--show-toplevel", cwd=proof.parent)
    if top.returncode != 0:
        return None
    root = Path(top.stdout.strip())
    try:
        rel = proof.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None
    log = git("log", "--follow", "--format=%x00%H %s", "--name-only", "--", rel, cwd=root)
    if log.returncode != 0:
        return None
    out = []
    for entry in log.stdout.split("\x00")[1:]:
        lines = [line for line in entry.splitlines() if line.strip()]
        if not lines:
            continue
        commit, _, subject = lines[0].partition(" ")
        out.append((root, commit, lines[1] if len(lines) > 1 else rel, subject))
    return out, git


def _bound_walk(proof: Path, sha: str):
    """``(bytes, changers)``: the committed bytes of ``proof`` whose sha256 is ``sha`` — the
    file the ladder bounded the repair to — and the ticket ids leading the subjects of the
    commits that touched the proof after the newest commit holding those bytes, newest first.
    ``(None, None)`` when git holds no such blob of it.

    The ladder stores only the hash, and git already holds the bytes, so the teeth a moved
    proof removed are read back from history rather than stored twice. The changers are
    measured the same way (ticket 6fc14bbead55): who moved the proof is read off the commits,
    never claimed in the act. Every id in the comma-separated list at the head of the
    subject is credited (ticket 948ea93389e7: "A, B: ..." moved the proof for both); an
    id later in the subject is prose. A non-merge commit with no leading id is a changer
    named ``untagged:<sha9>``, so rung 4 refuses it by name instead of crediting nobody."""
    walked = _proof_log(proof)
    if walked is None:
        return None, None
    log, git = walked
    changers: list[str] = []
    for root, commit, path, subject in log:
        blob = git("show", f"{commit}:{path}", cwd=root, text=False)
        if blob.returncode == 0 and hashlib.sha256(blob.stdout).hexdigest() == sha:
            return blob.stdout, changers
        lead = re.match(r"([0-9a-f]{12}(?:, ?[0-9a-f]{12})*)\b", subject)
        if lead:
            for tid in _TICKET_ID.findall(lead.group(1)):
                if tid not in changers:
                    changers.append(tid)
            continue
        parents = git("rev-list", "--parents", "-n", "1", commit, cwd=root)
        if parents.returncode == 0 and len(parents.stdout.split()) > 2:
            continue  # a merge carries its parents' changes; they were walked
        tag = f"untagged:{commit[:9]}"
        if tag not in changers:
            changers.append(tag)
    return None, None


def _recorded_bytes(proof: Path, sha: str) -> bytes | None:
    """The committed bytes of ``proof`` whose sha256 is ``sha``, or ``None`` (see _bound_walk)."""
    return _bound_walk(proof, sha)[0]


def _names_path(listed, proof: Path) -> bool:
    """True when the list ``listed`` holds ``proof``, a relative entry read from the repo root."""
    here = proof.resolve()
    return isinstance(listed, list) and any(
        (Path(str(f)) if Path(str(f)).is_absolute() else REPO_ROOT / str(f)).resolve() == here
        for f in listed)


def _kind_refusal(proof: Path, tid: str, ticket: dict) -> str | None:
    """``None`` when ticket ``tid``'s kind admits a change to ``proof``; else why not.

    y — a bug whose ``fixes`` lists this proof; x — a code-seam whose proof's PROVES names it,
    or whose cast-time ``bounds.in`` names the proof (ticket 6fc14bbead55: a code-seam that
    declared at cast that it would write the proof is a recorded reason for the change, which
    is rung 4's why)."""
    from cairn.tools.proof_coverage.proof_coverage import declared

    kind = str(ticket.get("node_class") or "").strip().lower()
    if kind == "code-seam":
        if tid in declared(proof) or _names_path((ticket.get("bounds") or {}).get("in"), proof):
            return None
        return (f"ticket {tid} is a code-seam and names {_rel(proof)} in neither the proof's "
                f"PROVES nor its own bounds.in (x: a code-seam changes a proof it declares)")
    if kind == "bug":
        if _names_path(ticket.get("fixes"), proof):
            return None
        return f"ticket {tid} is a bug and its fixes does not list {_rel(proof)} (y: a fixit names the red it fixes)"
    return f"ticket {tid} is a {kind or 'kindless'} ticket; rung 4 admits a code-seam (x) or a bug (y)"


def _ticket_refusal(proof: Path, tids, ladder: dict, *, tickets_dir=None) -> str | None:
    """``None`` when the tickets ``tids`` together admit the change to ``proof``; else why not.

    OUTLINE 19.14.8.2-3 (Akien, 2026-10-31): *"for new/changed code tickets the rule is x, for
    fixit tickets the rule is y"*, and *"the fix may change the test case itself without a
    ruling: the proof's why names the ticket and says what it tests and why it changed, and
    names any tooth it removed."* Read off the tickets, the bytes and git, so it stays
    deterministic. Each id admits by its own kind (``_kind_refusal``) and is named in the
    proof. Every ticket that led a commit moving the proof since the bound bytes is given, or
    is named by a given bug ticket — so one ticket cannot carry another's change. Then the
    proof names every tooth removed since the bound, over the union. A ticket cannot call
    itself a fixit to get y: the kind and ``fixes`` are read here, never claimed in the act.
    Tickets e8be83a46ea9, 6fc14bbead55."""
    from cairn.tools.base.ticket_file import find_ticket, read_ticket

    tids = [tids] if isinstance(tids, str) else list(tids)
    now_text = proof.read_text(encoding="utf-8")
    bugs_text = []
    for tid in tids:
        plan = find_ticket(tid, tickets_dir)
        if plan is None:
            return f"no ticket {tid!r} — a ticket id that resolves to nothing is a paragraph wearing an id"
        ticket = read_ticket(plan)
        why = _kind_refusal(proof, tid, ticket)
        if why:
            return why
        if tid not in now_text:
            return f"the proof does not name ticket {tid} — its why names the ticket that changed it"
        if str(ticket.get("node_class") or "").strip().lower() == "bug":
            bugs_text.append(json.dumps(ticket))
    given = ", ".join(tids)
    old, changers = _bound_walk(proof, ladder.get("proof_sha256") or "")
    if old is None:
        return (f"git holds no blob of {_rel(proof)} hashing {ladder.get('proof_sha256')}, so "
                f"the teeth ticket {given} removed cannot be measured")
    untagged = [c.split(":", 1)[1] for c in changers if c.startswith("untagged:")]
    if untagged:
        return (f"commit {', '.join(untagged)} moved the proof since the bound bytes and "
                f"names no ticket at the head of its subject, so no ticket given can cover "
                f"it — re-land the change under its ticket ('<id>: ...'), or answer it with a "
                f"ruling (ticket 948ea93389e7)")
    uncovered = [c for c in changers if c not in tids and not any(c in t for t in bugs_text)]
    if uncovered:
        return (f"ticket {', '.join(uncovered)} also changed the proof since the bound bytes "
                f"(read from git) and is not given — give it beside {given}, or a bug ticket "
                f"that names it")
    for name in sorted(_teeth(old) - _teeth(now_text)):
        if name not in now_text:
            return f"ticket {given} removed tooth {name} and the proof does not name it"
    return None


_LANDING_CURSORS = ("BUILDME", "FIXME")


def landing_ruling(value: str | None, *, tickets_dir=None) -> tuple[str | None, str | None]:
    """``(id, None)`` when ``value`` names the ticket a land is landing; else ``(None, why)``.

    THE COMMIT'S RESEAL CARRIES THE LANDING TICKET (ticket 1515f3b2ee29). The pre-commit hook
    hands on what the landing hand put in CAIRN_RESEAL_RULING. A land happens at BUILDME or
    FIXME, so only one 12-hex ticket id whose cursor stands at one of those is carried: a stale
    export naming a ticket that has moved on is refused, and so is anything a hand must type
    itself (a question, a legacy ruling, a union). This is admission only. rung4_refusal still
    judges the id that arrives, so a carried ticket admits a change only if the proof names it
    and every commit that moved the proof since the bound leads with it."""
    from cairn.tools.base.ticket_file import find_ticket, read_ticket
    from cairn.tools.base.workflow_grammar import parse_workflow

    tid = (value or "").strip()
    if not tid:
        return None, "empty"
    if not _TICKET_ID.fullmatch(tid):
        return None, (f"{tid!r} is not one ticket id; a question, a ruling or a union is given "
                      f"by hand with --ruling")
    plan = find_ticket(tid, tickets_dir)
    if plan is None:
        return None, f"no ticket {tid} resolves"
    try:
        here = parse_workflow(str(read_ticket(plan).get("workflow_and_state") or "")).here
    except Exception as exc:  # noqa: BLE001 — an unreadable cursor carries nothing (Law 7: said)
        return None, f"ticket {tid}'s cursor does not parse: {type(exc).__name__}: {exc}"
    if here not in _LANDING_CURSORS:
        return None, (f"ticket {tid} stands at {here}, and a land happens at "
                      f"{' or '.join(_LANDING_CURSORS)}")
    return tid, None


def ladder_moved(ladder: dict | None, now_hash: str) -> bool:
    """True when the proof's bytes have moved past an open ladder's bound: the one case rung 4
    gates, so the one case a ruling lifts anything. rung4_refusal asks it before it reads a
    ruling, and the green paths ask it before they stamp one (ticket 26f844105380)."""
    return bool(ladder and ladder.get("proof_sha256") and ladder["proof_sha256"] != now_hash)


def rung4_refusal(proof_path, ruling_id: str | None, *, tickets_dir=None) -> str | None:
    """``None`` when rung 4 lets a seal land on this proof; else the refusal, naming the proof.

    ONE GATE FOR BOTH SEAL WRITERS (ticket 2dd69b2ba087). Measured 2026-10-08 on
    test_scratch.py: this door refused at rung 4, and ``cairn test --seal`` on the same proof
    then landed a seal with the ladder gone — the second writer never asked. So the check is
    a function the reseal and the plain seal both call before they run anything."""
    proof = Path(proof_path).resolve()
    ladder = read_ladder(proof)
    now_hash = proof_sha256(proof)
    if not ladder_moved(ladder, now_hash):
        return None
    ids = [i.strip() for i in (ruling_id or "").split(",")]
    if len(ids) > 1 and not all(_TICKET_ID.fullmatch(i) for i in ids):
        why = (f"{ruling_id!r} lists more than one id and not every one is a ticket id — a "
               f"union is of tickets, each admitted by its own kind (ticket 6fc14bbead55)")
    elif all(_TICKET_ID.fullmatch(i) for i in ids):
        why = _ticket_refusal(proof, ids, ladder, tickets_dir=tickets_dir)
    else:
        why = ruling_refusal(ruling_id or "")
    if why is None:
        return None
    return (f"{_rel(proof)}: the ladder opened {ladder.get('opened')} bounded the repair to a "
            f"proof file hashing {ladder['proof_sha256']}, and the file on disk now hashes "
            f"{now_hash}. The assertions moved, so this is not a repair — it is 'the "
            f"proof's claim no longer matches the spec', which needs a resolved question, a "
            f"confirmed ruling, or a ticket whose kind admits the change (outline 19.14.8; "
            f"ruling 2026-09-06-a-seal-that-cannot-be-reproven-is-red-then-repaired-"
            f"then-a-trouble-then-design). Refused: {why}. The component stays red until "
            f"it is reproven under one.")


def carry_ladder(record: dict, proof_path, ladder: dict, *, ruling_id: str | None = None) -> dict:
    """Land a plain seal's ``record`` over an OPEN ladder without dropping it (2dd69b2ba087).

    A green closes the ladder as rung 2 does (``reseal_closed``, plus ``reseal_ruling`` when
    one rode along); a red carries it forward, bound to the bytes on disk — the same bytes
    when nothing moved, and the re-based bytes when rung 4 was lifted, because re-basing is
    what a ruling MEANS (see rung 3 below). Returns the record that landed."""
    proof = Path(proof_path).resolve()
    now_hash = proof_sha256(proof)
    evidence = dict(record.get("evidence") or {})
    if evidence.get("fingerprint_closure"):   # the same refusal run_proof makes (8cc2a5752b6a)
        from cairn.devices.tester.working_bytes import UnnormalizedClosure, unnormalized
        from cairn.tools.validation_store import validation_store as _vs
        stale = unnormalized(evidence["fingerprint_closure"], _vs._REPO_ROOT)
        if stale:
            raise UnnormalizedClosure(stale)
    if record.get("verdict") == GREEN:
        if ruling_id and ladder_moved(ladder, now_hash):  # stamped only where it lifted (26f844105380)
            evidence["reseal_ruling"] = ruling_id
        evidence["reseal_closed"] = {**ladder, "closed_at": _now(), "closed_by": "cairn test --seal",
                                     "closed_proof_sha256": now_hash}
        sealed = {**record, "evidence": evidence}
        compare(sealed, proof)
        post_over_budget(sealed, proof)  # facc427a5070: a notice, never a trouble
    else:
        carried = {**ladder, "proof_sha256": now_hash}
        if ruling_id:
            carried["ruling"] = ruling_id
        evidence["reseal_ladder"] = carried
        sealed = {**record, "evidence": evidence}
    sealed = with_platform_verdicts(sealed, str(proof))  # ticket 9319e731c0b7: the sealer merges
    persist_validation(sealed, proof_path=str(proof))
    return sealed


_RUN_INDEX: dict = {}   # reseal_all's open red-ticket index for the run (ticket 5df82631b2f6)


def _retire_a_heal(rel: str) -> list[str] | None:
    """Retire the open tester red tickets this green heals (ticket 5df82631b2f6); the ids, or
    None when the retire raised. A failure prints one line and never changes the reseal's
    outcome: the seal is the measurement, the retirement only follows it (Law 7: loud)."""
    from cairn.devices.tester import red_tickets
    try:
        if _RUN_INDEX.get("index") is not None:   # a reseal_all run: one scan for the whole run
            return red_tickets.retire_healed(rel, index=_RUN_INDEX["index"])
        return red_tickets.retire_healed(rel)
    except Exception as exc:  # noqa: BLE001 — loud, and the reseal's outcome stands
        print(f"reseal: retire_healed {rel} failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return None


def _clear_a_raise_a_green_settles(proof: Path, rel: str, raiser, trouble_root=None) -> str | None:
    """Clear ``proof``'s seal-red when it stands live at the holder; the cleared identity or None.

    Rung 1's half of "one identity from raise to clear" (ticket b65e965237f3). A seal that reads
    proven over today's bytes settles every raise filed under its identity, and before this
    lane nothing said so. validation_store clears only on a verdict CHANGE, so a raise filed
    while the standing verdict stayed green (a timeout, a settled-red lane re-raise) outlived
    every later green. Measured: seal-red-...-test-codemother stood at 5x after its proof
    resealed green (2026-11-10), and -test-clearance-reaches-trouble-through-its-tool stood live
    over a proven seal (2026-11-11).

    THE HOLDER'S LIVE LIST, NOT THE TRAIL. The run lane's ``_stands_raised`` scans the raiser's
    trail newest first, and that trail held 80,880 records on 2026-11-11. Rung 1 fires for
    every proof on every commit, and a never-raised proof would read the whole trail, so this
    lane asks the trouble device's published tool for its standing ids instead (RULE 1: the
    tool is ``published_by_device``). Only an id that stands is cleared, never a blind clear
    (ticket 87f0fc7b3514). A holder this lane cannot read leaves the trouble standing:
    loud and wrong beats quiet and wrong (Law 7)."""
    identity = trouble_identity(proof)
    try:
        from cairn.devices.trouble.tools.store.store import live
        standing_ids = {t.get("id") for t in live(root=trouble_root)}
    except Exception:  # noqa: BLE001 — an unreadable holder leaves the trouble standing
        return None
    if identity not in standing_ids:
        return None
    if raiser is None:
        from cairn.tools.base.diagnostic import ModuleRaiser
        raiser = ModuleRaiser("tester")
    try:
        raiser.clear_trouble(identity, by=CLEARS_FOR, what_changed=(
            f"{CALLER}: {rel} reads proven at rung 1 — its green seal still reproduces over "
            f"today's bytes, so the raise it stood under no longer measures true"))
    except Exception:  # noqa: BLE001 — a lane we cannot reach leaves the trouble standing
        return None
    _RAISED_THIS_RUN.discard(identity)
    return identity


def reseal(proof_path, *, ruling_id: str | None = None, tester=None, raiser=None,
           skip_settled: bool = False,
           timeout: int = 120, isolation: str | None = None,
           index_only: bool = False, trouble_root=None, rerun_proven: bool = False,
           written=None) -> dict:
    """ONE proof through the ladder. Runs it, then disposes of what the run measured.

    Raises ``ResealRefused`` at rung 4 — BEFORE the run, before any write — when the proof
    file has moved under an open ladder without a confirmed ruling. Refusing before the run
    is deliberate: a run whose result can only be discarded is a minute spent to learn
    nothing, and worse, its green would sit in the caller's return value looking like a
    verdict the door had merely declined to record.

    Returns ``{proof, outcome, rung, ran, why, ...}``. ``outcome`` is one of
    ``unchanged`` (rung 1 says the seal still holds — nothing ran, nothing was written),
    ``resealed`` (a run went green over an open ladder or a closed horizon),
    ``sealed`` (a first seal — the proof had none), ``red`` (rung 3; the trouble is filed), or
    ``held`` (``index_only``: the closure differs from the index, so nothing ran or was written).

    ``rerun_proven`` (ticket 810fb2fc4a15, the yellow lane) runs a proof rung 1 would leave
    ``unchanged``: a yellow dependent still stands proven by its own fingerprint, and only a
    re-run re-takes the seal digests it reached. Everything after rung 1 is unchanged.
    """
    proof = Path(proof_path).resolve()
    rel = _rel(proof)
    ladder = read_ladder(proof)
    now_hash = proof_sha256(proof)

    # ── RUNG 4: the gate, and it is the first thing that happens ──────────────────────
    refusal = rung4_refusal(proof, ruling_id)
    if refusal is not None:
        raise ResealRefused(refusal)
    # THE SHAPE, BEFORE THE FIRST RUN (ticket 395b97633146): after rung 4, which it never lifts
    # or narrows, and before anything runs or is written.
    shape = proves_shape_refusal(proof)
    if shape is not None:
        raise ProvesShapeRefused(shape)

    before = standing(str(proof))
    if before["proven"] and not rerun_proven:
        cleared = _clear_a_raise_a_green_settles(proof, rel, raiser, trouble_root)
        return {"proof": rel, "outcome": "unchanged", "rung": 1, "ran": False,
                "cleared": cleared, "retired": _retire_a_heal(rel),
                "why": before["why"] + (f" — cleared the standing {cleared}" if cleared else "")}

    # THE COMMIT IS WHAT IS MEASURED (ticket 42075a49c121): under the hook (index_only), a
    # proof whose closure differs from the index is held BEFORE it runs — no seal, no trouble —
    # because a run over the working tree would describe bytes this commit does not carry.
    if index_only:
        # GIT_DIR and GIT_WORK_TREE are dropped for THIS question only (ticket ca9d380fe9d6): a commit made in a
        # linked worktree carries GIT_DIR, under which `rev-parse --show-toplevel` answers the proofs directory and
        # `git diff` from there lists every tracked file, so every proof was held on unmodified files. GIT_INDEX_FILE
        # stays, so the index asked about is the commit's own.
        _ask = {k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE")}
        top = subprocess.run(["git", "-C", str(proof.parent), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, env=_ask, **windowless_kwargs())
        if top.returncode == 0:
            base = Path(top.stdout.strip())
            trail = read_validations(str(proof))
            closure = closure_of(trail[-1]) if trail else None
            dirty = dirty_against_index(os.path.relpath(proof, base), closure, base)
            # A SEAL THIS SAME RUN WROTE IS NOT A CLOSURE THE COMMIT LACKS (ticket c51bda971407).
            # Measured 2026-12-16: 12 of 63 red-first lands held the new proof for a sibling's
            # validation the same hook run had just resealed (and then staged). A new proof has no
            # seal, so its closure is the whole component root, and an earlier proof's write lands
            # inside it. ``written`` holds the seals earlier proofs of this run wrote (absolute
            # paths); stage_clean_seals stages each one whose own closure is clean, so the commit
            # carries it. Any other dirty file, a seal dirty before the run included, still holds.
            if written:
                dirty = [f for f in dirty if str((base / f).resolve()) not in written]
            if dirty:
                return {"proof": rel, "outcome": "held", "rung": 1, "ran": False,
                        "because": dirty,
                        "why": "the commit does not carry " + ", ".join(dirty[:3]) + " — this "
                               "proof measures what is committed, so it waits for the commit "
                               "that carries them"}

    # RESOLVED ONCE, HERE, because BOTH rung-1 lanes below can raise and the runner-side
    # lanes can too. It used to be defaulted after the run, which was fine while nothing
    # before the run had anything to say; the settled-red lane does.
    if raiser is None:
        from cairn.tools.base.diagnostic import ModuleRaiser
        raiser = ModuleRaiser("tester")

    # A SETTLED RED IS RUNG 1 TOO — and leaving it out cost 417 SECONDS PER COMMIT, measured
    # on this door's own first live fire, 2026-09-09. `standing()` has four outcomes and only
    # one is proven, so the line above sends the other three to the runner alike. Two of them
    # belong there: never sealed, and sealed-green-but-the-fingerprint-moved are both open
    # questions, and the only way to close them is to run. THE THIRD IS NOT A QUESTION AT ALL.
    # A seal that reads red over a closure that has not moved since is an answer already
    # taken, from these exact bytes; re-running it is guaranteed to reproduce it, and Law 1
    # calls re-deriving a settled answer a defect. The hook fires on EVERY commit, so the
    # defect was not academic: test_hollow.py is red at 417s and would have been re-run, in
    # full, before every commit in the repo, forever.
    #
    # THE FINGERPRINT IS WHAT MAKES THIS SAFE, and it is why the check is not merely
    # `verdict != GREEN`. A repair necessarily edits code inside the closure the red was
    # taken over, so a repair MOVES the fingerprint and this lane cannot fire — rung 2 still
    # sees every real repair. What the lane skips is the case where nothing whatsoever has
    # changed, which is exactly the case where running teaches nothing. Re-taken under the
    # SEAL'S OWN recipe (`sealed_fingerprint_now`), never today's, for the reason
    # `standing()` gives at its own line: asking the new question of an old seal would expire
    # the whole corpus at once and call it drift.
    #
    # AND IT IS OFF BY DEFAULT, because a red is not always the code's fault. A proof that
    # failed because the database was down moves no bytes when the database comes back, so a
    # door that skipped every settled red unconditionally would pin that proof red until
    # somebody edited something — a trap with no key in it. The escape had to be a real path
    # rather than a paragraph (Law 4), and the shape was already sitting in the verb: the
    # HOOK calls with no targets and is the automatic caller Law 1 is about, while a hand
    # typing `cairn test --reseal <proof>` is asking, explicitly, for that proof to run. So
    # `_reseal_run` passes skip_settled=not args.targets and the two callers get what each
    # is actually asking for. This is also what keeps rung 3's own tooth honest: it names
    # its proof, so it still measures two real failing passes folding to one trouble.
    #
    # THE TROUBLE IS RE-RAISED RATHER THAN ASSUMED, because skipping the run must never
    # quiet the red. The component IS red and rung 3 says a red is one standing trouble; if
    # a hand cleared that trouble while the red persisted, silence here would be the door
    # laundering a red into nothing. Raising folds on identity, so the standing case costs
    # one no-op and the cleared case is corrected.
    stale = before["seal"] or {}
    if skip_settled and stale.get("verdict") and stale["verdict"] != GREEN:
        recorded = (stale.get("evidence") or {}).get("source_fingerprint")
        try:
            current = sealed_fingerprint_now(str(proof), stale)
        except Exception:
            current = None
        if recorded and current and recorded == current:
            identity = trouble_identity(proof)
            try:
                _raise(raiser, identity, why=(
                    f"{rel} is sealed RED and nothing in the closure that red was taken over "
                    f"has moved since, so the door did not re-run it — the answer is already "
                    f"taken from these exact bytes (Law 1). It will run again the moment a "
                    f"repair moves the fingerprint. Standing red: {stale.get('date')}."),
                    detail={"proof": rel, "component": _rel(component_root_for(str(proof))),
                            "rung": 1, "settled": True, "sealed": stale.get("date"),
                            "source_fingerprint": recorded})
            except Exception:
                pass
            return {"proof": rel, "outcome": "settled-red", "rung": 1, "ran": False,
                    "trouble": identity, "why": (
                        f"sealed red on {stale.get('date')} and the closure has not moved "
                        f"since — re-running would re-derive a settled answer (Law 1)")}

    tester = tester or TesterDevice()
    iso = isolation or "none"
    # THE RUN. Everything below disposes of THIS record; nothing below can produce a seal
    # without it (the ticket's WRONG INTENT clause, in one line of control flow).
    # this door seals (persist_validation below), so it sweeps first (ticket 201a37bf1613)
    record = tester.run_proof(proof, sink="none", caller=CALLER, timeout=timeout,
                             isolation=iso, scratch_sweep=sweep_scratch())
    evidence = dict(record.get("evidence") or {})
    identity = trouble_identity(proof)

    # ── A TIMEOUT IS NOT A RED THE DOOR MAY RECORD ────────────────────────────────────
    # Measured 2026-09-09, on this door's own component: `test_hollow.py`'s live tooth takes
    # 364s and the door's default budget is 120s. The tester correctly reads a hang as RED —
    # "we measured a timeout, we did not measure a pass" — and for `cairn test --seal` that is
    # the whole answer. Here it is not, because THIS door does four more things with a red:
    # it replaces the standing record, bounds a repair to the proof's current bytes, opens a
    # ladder, and files a trouble. Doing all four off the door's own impatience would
    # manufacture the exact defect the door exists to detect, and the repair it demanded
    # would be for a proof that was never broken.
    #
    # No seal records how long its run took (measured: 177 records, zero durations), so the
    # door cannot size a budget from the standing green. What it CAN do is tell a timeout
    # apart — the runner returns verdict TIMEOUT for it (ticket 3dfceaa272ec) — and decline to write.
    #
    # DECLINING TO WRITE IS NOT LAUNDERING. The stale green stays on disk and `standing()`
    # keeps reading it not-proven, because the fingerprint that expired is what brought us
    # here; the component stays red at rung 1 either way. The only thing that does not happen
    # is the door adding a verdict it did not earn. The trouble still fires, saying which of
    # the two things happened (Law 7: loud at a diagnostic surface).
    #   -> ticket: a-seal-record-carries-how-long-its-run-took
    timed_out = record["verdict"] == TIMEOUT  # the runner says it outright (ticket 3dfceaa272ec)
    if timed_out:
        # the budget the run actually used: a proof's own PROOF_TIMEOUT_S beats --timeout
        budget = (evidence.get("conditions") or {}).get("timeout", timeout)
        # the size to declare is a floor: the wall is the kill time (ticket 4d1f9c9f5b55)
        mark = evidence.get("over_budget") or {}
        size = (f" of at least {mark['suggested_budget']}s"
                if isinstance(mark, dict) and mark.get("suggested_budget") else "")
        try:
            _raise(raiser, identity, why=(
                f"the reseal door could not REPROVE {rel} inside its {budget}s budget — it "
                f"timed out. This is the door's impatience, not the proof's verdict, so no "
                f"seal was written and no repair was bounded: the standing record is "
                f"untouched and the component stays red at rung 1 because its fingerprint "
                f"moved. Declare PROOF_TIMEOUT_S{size} in the proof (ticket 8383a32d20c5), or "
                f"re-run an undeclared proof with a bigger --timeout, to learn what the proof "
                f"actually says."),
                detail={"proof": rel, "component": _rel(component_root_for(str(proof))),
                        "isolation": iso, "timeout": budget, "rung": 3,
                        "wall_s": evidence.get("wall_s"),
                        "over_budget": evidence.get("over_budget"),  # facc427a5070
                        "stderr_tail": evidence.get("stderr_tail")})
        except Exception:  # noqa: BLE001 — see the raise/clear lanes below
            pass
        return {"proof": rel, "outcome": "timeout", "rung": 3, "ran": True,
                "trouble": identity, "stderr_tail": evidence.get("stderr_tail"),
                "wall_s": evidence.get("wall_s"), "over_budget": evidence.get("over_budget"),
                "why": f"timed out after {budget}s under isolation {iso!r}; nothing was written"}

    # A RUN THAT COULD NOT RUN A TOOTH WRITES NO RED (ticket 64ae0df3f1f3; outline 9.4.8.1): every
    # failing tooth read UNRAN, so this host measured nothing about it. Nothing is written, no
    # trouble is raised, and the result names the teeth that were not run.
    if record["verdict"] == RED and evidence.get("not_run_teeth"):
        return {"proof": rel, "outcome": "not-run", "rung": 1, "ran": True,
                "not_run_teeth": evidence["not_run_teeth"],
                "why": ("every failing tooth was not run on this host ("
                        + ", ".join(evidence["not_run_teeth"]) + "); the standing seal is untouched")}

    # ── A SEAL OVER BYTES NO CHECKOUT WRITES IS REFUSED, green or red (ticket 8cc2a5752b6a) ──
    # Either verdict would land a fingerprint of working bytes git calls unchanged but no commit
    # carries, which no other box reproduces. Nothing is written; the refusal names the files.
    _closure = evidence.get("fingerprint_closure")
    if _closure:
        from cairn.devices.tester.working_bytes import refusal_text, unnormalized
        _top = subprocess.run(["git", "-C", str(proof.parent), "rev-parse", "--show-toplevel"],
                              capture_output=True, text=True, **windowless_kwargs())
        _stale = unnormalized(_closure, Path(_top.stdout.strip())) if _top.returncode == 0 else []
        if _stale:
            raise ResealRefused(f"{rel}: " + refusal_text(_stale))

    # AN OWED RUN SEALS OWED (ticket 4df5829e57b8): this host measured nothing about the proof,
    # so the seal says which host and which teeth, neither green nor red, and no trouble fires.
    if record["verdict"] == OWED:
        persist_validation({**record, "evidence": evidence}, proof_path=str(proof))
        owed = evidence.get("owed_teeth") or {}
        return {"proof": rel, "outcome": "owed", "rung": 1, "ran": True, "owed_teeth": owed,
                "unmeasured_on": evidence.get("unmeasured_on"),
                "why": ("every tooth it named is unmeasured on this host (" + ", ".join(owed)
                        + "); sealed owed — its run is owed by a host that can measure it")}

    if record["verdict"] == GREEN:
        # ── RUNG 2 CLOSES (or rung 4 does, when a ruling lifted it) ───────────────────
        # A RULING IS STAMPED ONLY WHERE IT LIFTED RUNG 4 (ticket 26f844105380). Measured
        # 2026-12-27 on 6ef51a7d1: one admitted ruling stamped four validations and reported
        # rung 4 on all of them, though no ladder was open on any, so it gated nothing.
        lifted = bool(ruling_id) and ladder_moved(ladder, now_hash)
        if lifted:
            evidence["reseal_ruling"] = ruling_id
        if ladder:
            evidence["reseal_closed"] = {**ladder, "closed_at": _now(), "closed_by": CALLER,
                                         "closed_proof_sha256": now_hash}
        # this door seals greens too, so a green over a red measured under other conditions
        # notifies here exactly as it does through run_proof (ticket f0aad0cd0f56, D9)
        sealed = {**record, "evidence": evidence}
        compare(sealed, proof)
        post_over_budget(sealed, proof)  # facc427a5070: a notice, never a trouble
        sealed = with_platform_verdicts(sealed, str(proof))  # ticket 9319e731c0b7: the sealer merges
        persist_validation(sealed, proof_path=str(proof))
        # ONE KEY PER PROOF, CLEARED ONLY WHERE IT STANDS (ticket 87f0fc7b3514). Siblings
        # carry their own keys now, so 86b6bf19ed2a's sibling gate has nothing to hold; the
        # unreproduced siblings are still named in the result, as information.
        still = unreproduced_siblings(proof)
        if _stands_raised(raiser, identity, ladder):
            try:
                raiser.clear_trouble(identity, by=CLEARS_FOR, what_changed=(
                    f"{CALLER}: {rel} ran green and its seal was landed through the store's "
                    f"door"))
                _RAISED_THIS_RUN.discard(identity)
            except Exception:  # noqa: BLE001 — a lane we cannot reach leaves the trouble standing
                pass           #   (loud and wrong beats quiet and wrong; Law 7)
        retired = _retire_a_heal(rel)
        return {"proof": rel, "outcome": "resealed" if ladder or before["seal"] else "sealed",
                "retired": retired,
                "rung": 4 if lifted else (2 if ladder else 1), "ran": True,
                "ruling": ruling_id if lifted else None, "ladder_closed": bool(ladder),
                "still_unreproduced": still, "over_budget": evidence.get("over_budget"),
                "why": f"ran green under isolation {iso!r}; the seal was replaced"
                       + (f" — unreproduced siblings: {', '.join(still)}"
                          if still else "")}

    # ── RUNG 3: the red stands, and it becomes attention ──────────────────────────────
    # THE BOUND IS TODAY'S HASH, AND THE CARRY-FORWARD IT REPLACED WAS DEAD CODE — told
    # apart by a mutation test, 2026-09-09. This line first read
    # `bound = (ladder or {}).get("proof_sha256") or now_hash`, on the reasoning that the
    # store REPLACES so a re-bound repair is no bound at all. Both halves of that were
    # wrong, and neither could be seen by reading:
    #
    #   Unruled: rung 4 above has ALREADY REFUSED every case where the proof moved, so
    #     reaching here without a ruling guarantees `now_hash == ladder["proof_sha256"]`.
    #     The carry-forward and the re-take are the same number — the branch never differed.
    #   Ruled: Akien said the proof's claim may change, and it did. Carrying the OLD hash
    #     forward makes the NEXT pass refuse over a change he has already ruled on, so his
    #     ruling buys exactly one pass and then evaporates. Re-basing is what a ruling MEANS.
    #
    # So the bound the ladder needs is "the bytes the next repair must leave alone", and on
    # every reachable path that is the bytes on disk right now. A conditional whose other
    # branch cannot be taken is not a safeguard, it is a claim about the design that the
    # design does not make (the proof's tooth 4 pins the ruled half so this cannot silently
    # revert).
    #
    # `opened` is the opposite kind of thing and is carried forward explicitly: it is WHEN
    # the component stopped reproducing, which is provenance, not state. A ruling changes
    # what the repair is bounded TO; it never changes when the trouble started.
    opened = (ladder or {}).get("opened") or _now()
    bound = now_hash
    evidence["reseal_ladder"] = {
        "proof_sha256": bound,
        "opened": opened,
        "last_red": _now(),
        "passes": int((ladder or {}).get("passes", 0)) + 1,
        "rung": 3,
        "trouble": identity,
        "ruling": ruling_id,
    }
    persist_validation({**record, "evidence": evidence}, proof_path=str(proof))
    tail = evidence.get("stderr_tail") or evidence.get("stdout_tail") or ""
    try:
        _raise(raiser, identity, why=(
            f"a sealed green stopped reproducing and the reseal did not repair it: {rel} exited "
            f"{evidence.get('returncode')} under isolation {iso!r}. The repair is bounded to a "
            f"proof file hashing {bound[:12]}… — any change leaving those bytes alone reseals "
            f"green on the next pass. A change to the proof itself needs a ruling from Akien "
            f"(rung 4). Opened {opened}."),
            detail={"proof": rel, "component": _rel(component_root_for(str(proof))),
                    "returncode": evidence.get("returncode"), "isolation": iso,
                    "proof_sha256": bound, "opened": opened, "rung": 3,
                    "stderr_tail": tail})
    except Exception:  # noqa: BLE001 — see clear_trouble above; the seal is the record of truth
        pass
    return {"proof": rel, "outcome": "red", "rung": 3, "ran": True, "trouble": identity,
            "proof_sha256": bound, "stderr_tail": tail,
            "why": f"ran red (exit {evidence.get('returncode')}) under isolation {iso!r}"}


# A RESEAL THAT COULD NOT RUN IS A RECORD, NOT A SCROLLED TRACEBACK. The hook never blocks on
# what the reseal measures (Akien 2026-09-30), so it runs the reseal under `|| true`; that also
# swallowed a crash of the run itself. Measured 2026-11-12: a full /tmp crashed it and the commit
# landed rc 0 with no seals staged and nothing anywhere saying why. Law 7 wants the crash
# permanent in a record, and a trouble is the record this door already raises; the commit still
# lands. ONE key for the whole run: a crash is the run's, not any proof's.
RUN_CRASH_IDENTITY = "tester-reseal-could-not-run"


def run_or_record(run, *, raiser=None, standing=None) -> int:
    """``run()``'s exit code, or 3 when it raised — after printing the traceback and raising
    ``RUN_CRASH_IDENTITY``. A run that completes clears that trouble if it stands.

    ``standing`` answers "does the crash trouble stand?"; it defaults to the trouble store's
    published ``live()``. A holder it cannot read leaves the trouble standing (loud and wrong
    beats quiet and wrong). KeyboardInterrupt and SystemExit pass through: a kill is
    143e3974647b's, and the next run adopts what it left."""
    import traceback
    if raiser is None:
        from cairn.tools.base.diagnostic import ModuleRaiser
        raiser = ModuleRaiser("tester")
    try:
        code = run()
    except Exception as exc:  # noqa: BLE001 — this IS the record of an unexpected failure
        tail = traceback.format_exc()
        print(tail, file=sys.stderr, end="")
        print(f"reseal: COULD NOT RUN — {type(exc).__name__}: {exc}. No seal was staged; trouble "
              f"{RUN_CRASH_IDENTITY} raised. The commit is not blocked (Akien 2026-09-30).",
              file=sys.stderr)
        try:
            _raise(raiser, RUN_CRASH_IDENTITY, why=(
                f"{CALLER} could not run: {type(exc).__name__}: {exc}. The commit it was "
                f"attached to landed without the seals it would have staged, so the components "
                f"it touched read red until a reseal completes."),
                detail={"error": type(exc).__name__, "message": str(exc),
                        "traceback_tail": tail[-4000:]})
        except Exception:  # noqa: BLE001 — the traceback above is still on the surface
            print(f"reseal: and the trouble could not be raised either", file=sys.stderr)
        return 3
    if standing is None:
        def standing():
            try:
                from cairn.devices.trouble.tools.store.store import live
                return RUN_CRASH_IDENTITY in {t.get("id") for t in live()}
            except Exception:  # noqa: BLE001 — unreadable holder: leave it standing
                return False
    if standing():
        try:
            raiser.clear_trouble(RUN_CRASH_IDENTITY, by=CLEARS_FOR, what_changed=(
                f"{CALLER} ran to completion again"))
            _RAISED_THIS_RUN.discard(RUN_CRASH_IDENTITY)
        except Exception:  # noqa: BLE001 — a lane we cannot reach leaves the trouble standing
            pass
    return code


def hollow_tickets(proof_path) -> set[str]:
    """The tickets whose hollow reading rides this proof's STANDING validation."""
    trail = read_validations(str(proof_path))
    hollow = ((trail[-1].get("evidence") or {}).get("hollow") if trail else None)
    return set(hollow) if isinstance(hollow, dict) else set()


def voided_hollows(proof_path, before: set[str]) -> list[str]:
    """The tickets in ``before`` whose hollow reading the seal just taken no longer carries.

    WHY IT IS SAID AND NOT REFUSED (ticket d5a05b6d1752). ``persist_validation`` carries
    ``evidence.hollow`` forward only while the fingerprint is unchanged, so a seal over moved
    code drops the reading, and that is right (Law 3: the code it measured is gone). Refusing
    would block a legitimate reseal. What was missing, measured 2026-11-12 at n=5, is the ticket
    being told: its next PROVED crossing bounced to FIXME on ``hollow_evidence_absent`` with
    nobody having said the reading was gone."""
    return sorted(before - hollow_tickets(proof_path))


def hollow_voided_lines(rel, tickets: list[str]) -> list[str]:
    """The lines a seal writer prints for a proof whose seal voided ``tickets``' hollow."""
    return [f"\n─── HOLLOW VOIDED: {rel} " + "─" * 20,
            f"    this seal replaced the one the hollow reading of {', '.join(tickets)} was taken "
            f"over, and the code moved, so the reading expired with it (Law 3).",
            *(f"    {t}: its PROVED crossing will bounce on hollow_evidence_absent; after PROVEME, "
              f"retake it: cairn test --hollow {t} --seal" for t in tickets)]


def _reads_of(proofs, root: Path) -> dict:
    """For each proof, the proofs in ``proofs`` whose seals its STANDING seal read
    (``evidence.seals_read``, repo-relative to ``root``); itself and outsiders are no edge."""
    by_seal = {(Path(p).resolve().parent.parent / "validations" / (Path(p).stem + ".json")): p
               for p in proofs}
    reads = {}
    for p in proofs:
        trail = read_validations(str(p))
        seal = trail[-1] if trail and isinstance(trail[-1], dict) else {}
        named = (seal.get("evidence") or {}).get("seals_read") or []
        hit = {by_seal.get((root / r).resolve()) for r in named if isinstance(r, str)}
        reads[p] = [q for q in proofs if q in hit and q is not p]
    return reads


def order_by_seals_read(proofs, *, root: Path | None = None) -> list:
    """``proofs`` with each one after every proof whose seal its standing seal read (ticket
    a76fac6b650a, outcome 2); ties keep the order given, which is census order.

    A READER RUN BEFORE THE SEAL IT READS SEALS RED over a seal this same reseal was about to
    renew (n=5..8: the hollow readers ran before test_hollow et al. in sorted order). The reads
    are measured, not named: the closure runner records each seal a run opened by name. The set
    is unchanged — only the order moves, so the commit tier still reruns only the changed
    component's proofs (open-4d8b5f2c0810). A cycle cannot be ordered, and guessing an order
    would seal one of the two over a stale read, so it raises ``ResealRefused`` naming both."""
    base = Path(root or REPO_ROOT).resolve()
    proofs = list(proofs)
    reads = _reads_of(proofs, base)
    done, out = set(), []
    while len(out) < len(proofs):
        ready = next((p for p in proofs if id(p) not in done
                      and all(id(q) in done for q in reads[p])), None)
        if ready is None:
            stuck = [p for p in proofs if id(p) not in done]
            a = stuck[0]
            seen = [a]
            while True:                      # walk unfinished reads until one repeats: a cycle
                nxt = next(q for q in reads[seen[-1]] if id(q) not in done)
                if nxt in seen:
                    cycle = seen[seen.index(nxt):]
                    break
                seen.append(nxt)
            x, y = cycle[0], cycle[-1]
            err = ResealRefused(
                f"{_rel(x)} and {_rel(y)} read each other's seals (through "
                f"{' -> '.join(_rel(c) for c in cycle)}): no order reseals both over a fresh read, "
                f"so neither is resealed (ticket a76fac6b650a, outcome 3)")
            err.members = cycle
            raise err
        done.add(id(ready))
        out.append(ready)
    return out


def reseal_all(proofs, *, ruling_id: str | None = None, tester=None, raiser=None,
               skip_settled: bool = False, timeout: int = 120,
               index_only: bool = False, trouble_root=None, order_root=None,
               rerun_proven: bool = False) -> dict:
    """Every proof in ``proofs`` through the ladder; a refusal on one does not end the run.

    The same lean as a batch run: one proof whose reseal is refused is not a reason to lose
    the readings of the fifty after it. The refusals come back as data and the caller decides
    the exit code.

    THE ORDER IS THE SEALS READ (ticket a76fac6b650a): a proof runs after every proof in the
    list whose seal it read. Proofs in a read cycle are refused, each naming both, and the rest
    are ordered without them. ``order_root`` is the root ``seals_read`` is relative to."""
    results, refusals = [], []
    proofs = list(proofs)
    while True:
        try:
            proofs = order_by_seals_read(proofs, root=order_root)
            break
        except ResealRefused as cycle:
            for member in cycle.members:
                refusals.append({"proof": _rel(member), "refusal": str(cycle)})
            gone = {id(m) for m in cycle.members}
            proofs = [p for p in proofs if id(p) not in gone]
    written = set()   # the seals this run wrote, so a later proof's hold does not count them (c51bda971407)
    _RUN_INDEX["index"] = _open_index_or_none()
    try:
        return _reseal_each(proofs, results, refusals, written, ruling_id=ruling_id, tester=tester,
                            raiser=raiser, skip_settled=skip_settled, timeout=timeout,
                            index_only=index_only, trouble_root=trouble_root,
                            rerun_proven=rerun_proven)
    finally:
        _RUN_INDEX.pop("index", None)


def _open_index_or_none():
    """The run's open red-ticket index, or None (each proof then scans for itself): loud, and
    never the reason a reseal run fails."""
    from cairn.devices.tester import red_tickets
    try:
        return red_tickets.open_index()
    except Exception as exc:  # noqa: BLE001
        print(f"reseal: open red-ticket index failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return None


# THE OUTCOMES THAT WROTE A SEAL (tickets c51bda971407, 295af4e6589f): one tuple, read by the
# hold before the run and the stage after, so the two cannot disagree about which seals
# this run wrote. ``unchanged`` and ``held`` wrote nothing and are never exempt.
WROTE_A_SEAL = ("resealed", "sealed", "red", "owed")


def _reseal_each(proofs, results, refusals, written, *, ruling_id, tester, raiser, skip_settled,
                 timeout, index_only, trouble_root, rerun_proven) -> dict:
    for proof in proofs:
        try:
            before = hollow_tickets(proof)
            r = reseal(proof, ruling_id=ruling_id, tester=tester, raiser=raiser,
                       skip_settled=skip_settled, timeout=timeout,
                       index_only=index_only, trouble_root=trouble_root,
                       rerun_proven=rerun_proven, written=written)
            r["hollow_voided"] = voided_hollows(proof, before)
            results.append(r)
            if r.get("outcome") in WROTE_A_SEAL:
                written.add(str(Path(validations_path_for(str(proof))).resolve()))
        except ResealRefused as refusal:
            refusals.append({"proof": _rel(proof), "refusal": str(refusal),
                             "kind": getattr(refusal, "kind", "rung 4")})
    counts = {}
    for r in results:
        counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
    return {"results": results, "refusals": refusals, "counts": counts,
            "red": [r for r in results if r["outcome"] == "red"]}


def dirty_against_index(proof_rel: str, closure: list[str] | None, base: Path,
                        written=None) -> list[str]:
    """The files of a proof's closure (the component root when no seal records one) and the
    proof itself that carry an unstaged change or are untracked under ``base``, sorted.

    ONE PREDICATE, TWO CALLERS (ticket 42075a49c121): ``reseal(index_only=True)`` asks it
    before the run and ``stage_clean_seals`` after, so the hold and the stage cannot
    disagree about what the commit carries.

    ``written`` IS THE STAGE'S HALF OF THE HOLD'S EXEMPTION (tickets c51bda971407, 295af4e6589f):
    the seals this hook run wrote (absolute, resolved paths) are records the run is about to
    stage, never bytes the commit lacks, so they are dropped from what is dirty. c51b gave the
    exemption to the hold only; the stage still counted a seal's OWN fresh write, and a seal
    with no closure (``fingerprint_closure_absent``) is judged over its whole component root,
    which holds its own validation. So every closure-absent seal the hook rewrote was held and
    left unstaged: five leftover commits for the two cc seals, 2026-12-25..28. Any other dirty
    or untracked file, a seal dirty before the run included, still holds."""
    files = list(closure) if closure is not None else [
        os.path.relpath(component_root_for(str(base / proof_rel)), base)]
    files.append(proof_rel)
    dirty = subprocess.run(["git", "-C", str(base), "diff", "--name-only", "--", *files],
                           capture_output=True, text=True, **windowless_kwargs()).stdout.split()
    untracked = subprocess.run(["git", "-C", str(base), "ls-files", "--others",
                                "--exclude-standard", "--", *files],
                               capture_output=True, text=True, **windowless_kwargs()).stdout.split()
    # AND THE BYTES GIT CALLS UNCHANGED BUT NO CHECKOUT WRITES (ticket 8cc2a5752b6a): git diff
    # cleans before it compares, so a working copy left CRLF by a checkout taken before an eol
    # pin reads clean here, and its seal would fingerprint bytes no commit carries.
    from cairn.devices.tester.working_bytes import unnormalized
    stale = unnormalized(files, base)
    found = set(dirty + untracked + stale)
    if written:
        found = {f for f in found if str((base / f).resolve()) not in written}
    return sorted(found)


def _posix_rel(path, base) -> str:
    """``path`` relative to ``base`` spelled with ``/`` — the form git and the held/staged keys use."""
    return os.path.relpath(path, base).replace(os.sep, "/")


def _differs_from_index(rel: str, base: Path) -> bool:
    """True when the file at ``rel`` is untracked or carries a change the index lacks."""
    if subprocess.run(["git", "-C", str(base), "ls-files", "--error-unmatch", "--", rel],
                      capture_output=True, **windowless_kwargs()).returncode != 0:
        return (base / rel).exists()
    return bool(subprocess.run(["git", "-C", str(base), "diff", "--name-only", "--", rel],
                               capture_output=True, text=True, **windowless_kwargs()).stdout.strip())


def _stage(base: Path, rel: str) -> None:
    """Stage ``rel`` into the index this commit is built from AND the one it leaves behind.

    THE MEASURED DEFECT (2026-12-07, ticket 4cc5c7161598, case 4dab538ae85f): a path-limited
    commit (``git commit -- <paths>``) builds its tree from a temporary index, and git hands
    the hook that one as ``GIT_INDEX_FILE``. The seal and journal line this hook staged rode
    the commit, but afterwards git wrote the real index with only the named paths updated, so
    the house read ``MM .artifact-journal.jsonl``: HEAD and the working copy agreed and the
    index still held the old bytes. The next land stopped on a DIRTY house tree.

    So when the hook's index is neither the real index nor its lock, the same path is staged
    into ``index.lock`` as well, which is what git installs as the real index once the commit
    succeeds. A plain commit hands the hook the real index and ``-a`` its lock, so both
    stage once, as before; reproduced in a scratch repo for all three modes, 2026-12-08."""
    subprocess.run(["git", "-C", str(base), "add", "--", rel], check=True, **windowless_kwargs(given=()))
    hooked = os.environ.get("GIT_INDEX_FILE")
    if not hooked:
        return
    proc = subprocess.run(["git", "-C", str(base), "rev-parse", "--absolute-git-dir"],
                          capture_output=True, text=True, **windowless_kwargs())
    if proc.returncode != 0:
        return
    real = Path(proc.stdout.strip()) / "index"
    lock = real.with_name("index.lock")
    hooked_path = os.path.realpath(os.path.join(str(base), hooked))
    if hooked_path in (os.path.realpath(real), os.path.realpath(lock)) or not lock.is_file():
        return
    subprocess.run(["git", "-C", str(base), "add", "--", rel], check=True,
                   env={**os.environ, "GIT_INDEX_FILE": str(lock)}, **windowless_kwargs(given=()))


def stage_clean_seals(results, *, root: Path | None = None) -> dict:
    """Stage the seals the hook just wrote whose WHOLE closure is what the commit carries.

    THE MEASURED DEFECT (2026-09-30): the reseal proves the WORKING tree and writes its seals
    through ``persist_validation``, and nothing ever staged them — 104 validation files sat
    modified after a day of commits, each a seal over code that had long since landed. Akien:
    *"sounds like you should fix the pre-commit hook?"*

    WHY NOT STAGE EVERY SEAL. A seal is a claim about the bytes its proof loaded. If one of
    those files still differs from the index, the seal describes a tree this commit does not
    carry, and committing it would put a false green in the record (Law 8). So a seal is
    staged only when every file in its closure — and the proof itself — has no unstaged
    change and nothing untracked; the rest stay in the working tree, as they must, and seal
    again on the commit that carries their code.

    The artifact journal goes in with them: it is what lets ``cairn artifact check`` see that
    the staged validation bytes came through the door."""
    base = Path(root or REPO_ROOT)
    staged, held = [], []
    # THE SEALS THIS RUN WROTE (ticket 295af4e6589f): the exemption the hold before the run
    # already takes (c51bda971407), read here from the run's own results.
    written = {str(Path(validations_path_for(str(base / r["proof"]))).resolve()) for r in results
               if r.get("outcome") in WROTE_A_SEAL}
    for r in results:
        # A HOLD BEFORE THE RUN (ticket 42075a49c121) wrote nothing, so there is nothing to
        # stage — but it is listed, so the hook's HELD line names what the commit lacks.
        if r.get("outcome") == "held":
            held.append({"validation": _posix_rel(validations_path_for(str(base / r["proof"])), base),
                         "because": r["because"]})
            continue
        # A RED IS STAGED TOO: the door seals its red (Law 7), and a red over the committed tree
        # is as true a record as a green. settled-red and timeout write nothing, so nothing moves.
        # AN UNCHANGED SEAL CAN BE A KILLED RUN'S LEFTOVER (ticket 143e3974647b): a run killed
        # after writing a seal and before this stage leaves it unstaged, and the next run reads
        # it ``unchanged`` because its fingerprint still reproduces. That seal is adopted here,
        # under the same clean-closure test, so the next clearance is not refused for it. A
        # non-reproducing leftover never reads ``unchanged``; it re-runs and its new seal stages.
        outcome = r.get("outcome")
        if outcome not in ("resealed", "sealed", "red", "unchanged"):
            continue
        proof = base / r["proof"]
        if outcome == "unchanged" and not _differs_from_index(
                _posix_rel(validations_path_for(str(proof)), base), base):
            continue
        trail = read_validations(str(proof))
        if not trail:
            continue
        closure = closure_of(trail[-1])
        dirty = dirty_against_index(r["proof"], closure, base, written=written)
        validation = _posix_rel(validations_path_for(str(proof)), base)
        if dirty:
            held.append({"validation": validation, "because": dirty})
            continue
        _stage(base, validation)
        staged.append(validation)
    if staged:
        from cairn.tools.artifact.artifact import journal_path
        _stage(base, os.path.relpath(journal_path(base), base))
    return {"staged": staged, "held": held}


# ── the host seam: the pre-commit hook ────────────────────────────────────────────────

HOOK_SOURCE = Path(__file__).parent / "hooks" / "pre-commit"
_MARK = "cairn-reseal-door"


def hook_path(root: Path | None = None) -> Path:
    """Where git will look for the hook — resolved through ``--git-common-dir`` so it is the
    SHARED hooks directory from a worktree as well as from the main tree. A worktree has its
    own ``.git`` FILE and no hooks of its own; installing to ``<worktree>/.git/hooks`` would
    write a directory git never reads."""
    base = Path(root or REPO_ROOT)
    proc = subprocess.run(["git", "-C", str(base), "rev-parse", "--path-format=absolute",
                           "--git-common-dir"], capture_output=True, text=True, **windowless_kwargs())
    if proc.returncode != 0:
        raise RuntimeError(f"not a git repository at {base}: {proc.stderr.strip()}")
    return Path(proc.stdout.strip()) / "hooks" / "pre-commit"


def install_hook(root: Path | None = None) -> dict:
    """THE APPLY RECIPE — replayable, and re-runnable without a different result.

    A host-seam's implementation lives where git cannot see it, so the thing that is
    tracked is the recipe (CLAUDE.md: *a host-seam carries a replayable apply and a
    re-runnable verify*). The hook body is a tracked file under this component; installing
    copies it and marks it, and a second run is a no-op that says so.

    REFUSES TO CLOBBER A HOOK THAT IS NOT OURS. Someone else's pre-commit is someone else's
    work, and a tool that silently ate it would be the ownership violation this system is
    built to make impossible (Law 6)."""
    dest = hook_path(root)
    body = HOOK_SOURCE.read_text(encoding="utf-8")
    if dest.exists():
        existing = dest.read_text(encoding="utf-8", errors="replace")
        if _MARK not in existing:
            return {"installed": False, "path": str(dest), "why": (
                f"{dest} already exists and does not carry the {_MARK!r} marker — it is "
                f"somebody else's hook and this door will not overwrite it (Law 6). Merge "
                f"the body of {HOOK_SOURCE} into it by hand, or move it aside first.")}
        if existing == body:
            return {"installed": False, "path": str(dest), "why": "already installed, unchanged"}
    dest.parent.mkdir(parents=True, exist_ok=True)
    # LF on every box (ticket 383ac6351996): a shell runs this hook, and write_text would turn
    # each newline into CRLF on Windows, so one tracked source would install as two byte strings.
    dest.write_text(body, encoding="utf-8", newline="\n")
    os.chmod(dest, 0o755)
    return {"installed": True, "path": str(dest), "why": f"copied from {HOOK_SOURCE}"}


def verify_hook(root: Path | None = None) -> dict:
    """THE RE-RUNNABLE VERIFY. A host-seam's seal expires with nothing in git changing —
    the host drifts on its own — so the check has to be a live read of the host, never a
    record of having installed it once."""
    try:
        dest = hook_path(root)
    except RuntimeError as err:
        return {"green": False, "why": str(err)}
    if not dest.exists():
        return {"green": False, "path": str(dest), "why": f"no hook at {dest} — run "
                                                          f"`cairn test --reseal-install`"}
    body = dest.read_text(encoding="utf-8", errors="replace")
    if _MARK not in body:
        return {"green": False, "path": str(dest),
                "why": f"a pre-commit hook is installed at {dest} but it is not this one "
                       f"(no {_MARK!r} marker)"}
    if not os.access(dest, os.X_OK):
        return {"green": False, "path": str(dest), "why": f"{dest} is not executable — git "
                                                          f"will skip it silently"}
    if body != HOOK_SOURCE.read_text(encoding="utf-8"):
        return {"green": False, "path": str(dest),
                "why": f"{dest} has DRIFTED from {HOOK_SOURCE} — reinstall to reconcile"}
    return {"green": True, "path": str(dest), "why": "installed, executable, and identical "
                                                     "to the tracked source"}
