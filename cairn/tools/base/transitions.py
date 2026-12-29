"""base/transitions.py — the EMIT-CHOKEPOINT: the one door a workflow transition passes through.

A node's ``state`` is a versioned, mutable, greppable workflow string with the cursor in
brackets — ``code-seam@v2: THINKME -> TICKETME -> [BUILDME] -> PROVEME -> PROVED``
(MAP.md 'The node state-machine — states as summons'). Moving that cursor is not a free
string edit anyone may make: it is a TRANSITION, and a transition is physics, not policy
(Law 4). This module is the chokepoint that makes it so.

The emit-chokepoint factors into three rungs (resolved in the harbor_master /sorted,
2026-07-21; tickets/state-machine-physics.json + tickets/harbor-master.json):

  - RULES  — is this transition legal for this class@version? THIS MODULE. Base-class
             physics, inherited, inescapable. Validated against the versioned table the
             node-class DEFINITION carries (node_classes/<class>.json), and against the
             ``-ME`` grammar (a summons ends in -ME; a rest does not).
  - AUTHORITY — who may invoke it? The harbor_master's CLEARANCE gate (child b), which is
             RULED MANDATORY (2026-08-10) and DOES NOT YET WRAP THIS. It calls
             ``validate_transition`` for legality, then adds the owner-gated,
             delegable-per-operation authority (Law 6). Not here — and, as of the
             measurement below, not anywhere: MEASURED 2026-08-10, 186 emit-shaped records
             across the component histories and ZERO carrying ``cleared_by``; ``clear()``
             had no production caller. ``emit`` now refuses an uncleared crossing (ticket
             0cde908b8fbe, emit-refuses-an-uncleared-crossing, PROVED).
  - TRUTH  — record it. ``emit`` journals the crossing append-only through the projector
             door (charter-state-history-split), the same door a charter's state rides.
             Two-vantage: the boat's own history (here) + the harbor register (harbor_master).

The grammar carries the semantics, so most of the table is DERIVED, not stored:
  - ``-ME`` = a SUMMONS (a demand for the peer who acts next). ``THINKME TICKETME BUILDME
    PROVEME WATCHME REVIEWME`` …
  - no ``-ME`` = the node's own CONDITION/REST: ``PROVED`` (passed its gate, grazed by the
    background loop). NOT terminal — a back-edge re-opens it.
    ONE REST, NOT TWO, since 2026-07-30 (ticket watchme-emits-a-probe). There used to be a
    second: a standing-driver rest, "actively collecting". It is DISSOLVED, not renamed —
    a ticket does not BECOME a watcher, it CREATES one and rests. A proved intention's
    efficacy data can only accumulate AFTER it rests, so a ticket that turned into its own
    watcher would never rest and would never be the thing measured. The standing worker is
    a PROBE (``cairn/tools/base/probe.py``), a different species from a ticket: immutable,
    carrying no authority, and outliving the crossing that created it.
    That deletes a state rather than adding one. WORDING, ruled by Akien 2026-08-03: the
    state CAUSES THE CREATION of a probe (*emission* was the wrong word), and once the
    probe is created THE STATE IS COMPLETE. The dead tokens survive only in v1 strings, in
    history, and in the migration code below that has to match them literally in order to
    strip them — a record of truth is never edited to hide the shape it used to have
    (Law 7), and a sweep cannot remove a token it may not name.
What the grammar cannot derive, the class definition declares — and there are exactly TWO
such facts, orthogonal on purpose:
  - ``skippable_summons`` — which summons is an optional FORK at runtime (``TICKETME``: a
    leaf goes THINKME->BUILDME; a parent goes THINKME->TICKETME).
  - ``free_summons`` — which summons may appear ZERO OR MORE TIMES AT ANY POSITION in the
    authored string (``WATCHME``, from v2). Skippable is about the fork a node TAKES; free
    is about the shape the ticket AUTHORED. A free summons is lifted out of the string
    before the backbone is compared to the registered path, so "a drifted string is refused"
    stays true while it roams — and it must NAME ITS OBJECT (``WATCHME(what-it-watches)``),
    because a watch without an object is inert. Being free does NOT make it skippable:
    optional to CARRY, mandatory to SATISFY once carried.
Everything else falls out:

  - forward: advance to the next state, or skip forward over ONLY skippable summonses (the
    leaf fork). Skipping a NON-skippable summons (a gate like PROVEME) is refused.
  - back-edge: re-enter any EARLIER summons — a kick-back (severity = how far back;
    routing the very-wrong ones to the ask-Akien escalation is a filed edge below).
  - illegal: a target outside the class's vocabulary, a forward skip past a gate, a no-op
    self-loop, or a back-edge to a non-summons (you cannot un-rest by fiat).

Version-validated: the node's string names ``class@vN``; the transition is checked against
that class definition's registered ``workflow_versions[vN]``, and a string whose path does
not CONFORM to the registered path for the version it claims is refused as drifted. So a
workflow string cannot quietly diverge from the class it claims to be an instance of.

THE BUILD GATE (2026-07-27, build_inspector's filed edge (a) landing): a journaled FORWARD
crossing out of ``PROVEME`` — the crossing OF the gate summons — first runs the
build_inspector on the component at the crossing's own address (the directory holding
``history_path``), and is refused while any sieve reds. The gate lives HERE because this is
the one door THE JOURNAL passes through — every record of truth is written here — so wiring
anywhere else (the tester's discipline, a hook CC remembers to run) would be the
run-it-by-discipline gap the inspector exists to close. (This sentence used to read 'the
clearance gate wraps emit', which was false for a year and is still not what happens: the
clearance gate is a SEAT AT this door, below, not a wrapper around it. The build gate's
argument never depended on either — it depends on emit owning the journal.) Jurisdiction is the addressed crossing: no ``history_path`` means no journal,
so the record of truth does not move and there is nothing to gate. Kick-backs OUT of PROVEME
are never gated — retreating on a red is the correct move. An address the census cannot see
is REFUSED, not skipped: a gate that silently inspects nothing passes everything (Law 8), and
the refusal names the growth path (grow the census/sieves, the learning device's move).

THE CLEARANCE GATE (2026-08-10, ticket emit-refuses-an-uncleared-crossing, draining the live
trouble ``every-crossing-goes-around-the-clearance-gate``): a journaled FORWARD crossing into
a REST — ``not is_summons(target)``, i.e. the move that ENTERS proven-space — must carry the
witness ``clearance.clear (codemother/machines/clearance)`` stamps, and this door re-reads the Law 8 half of it
against the world (the named proof must be in proven-space right now, at the seal date the
record claims). The demanded set is derived from the grammar, never from a component list, so
a future class inherits the rule for free.

  WHAT IT IS NOT. It is not a wrapper — the harbor's gate calls emit, not the other way
  round — and it does not decide WHO MAY. That is Law 6 and it stays at harbor_master's
  door; this seat asks only whether the authority rung RAN, which is a Law 7 question about
  a record's completeness. A forged actor over a genuinely proven proof passes here and is
  recorded permanently for the owner to find.

  WHY IT IS SCOPED TO THE REST rather than to every crossing: that is exactly the crossing
  ``clear`` already knows how to judge (it reads ``standing`` on the proof), and a voyage
  seals that proof one step earlier at PROVEME — so the demand is affordable and
  ``_CLEARANCE_EXEMPT_ROSTER`` stays EMPTY. Its own build's PROVED crossing CLEARS rather
  than being waived, which is the difference between a gate and a wall with a guest list.

Dependency-light AT IMPORT: pure parsing + the projector's pure core. No device, no bus, no
DB. The build gate summons the build_inspector LAZILY, only at a journaled PROVEME exit, and
the clearance gate summons ``validation_store.standing`` the same way — all modules
(inference-free by their own proofs), so the boot-order law holds.

    python3 cairn/tools/base/proofs/test_transitions.py     # exit 0 = green
"""

from __future__ import annotations

import dataclasses
import hashlib
import copy
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from cairn.tools.base.gate_class import TransitionGate
from cairn.tools.charter import projector
from cairn.tools.gate import gate
from cairn.tools.system_word import canon
from cairn.tools.base import ticket_file as _tf
from cairn.tools.base.ticket_file import (
    find_ticket as _find_ticket,
    read_ticket as _read_ticket,
    ticket_shape as _ticket_shape,
    write_ticket as _write_ticket,
    _TICKET_SHAPES,
)
from cairn.tools.base.workflow_grammar import (
    _HEADER_RE, _STATE_RE, _PHASES, _WRITABLE_PHASES, _RELEASE_PHASES,
    MalformedWorkflow, IllegalTransition, TERMINAL_STATES, is_terminal, is_summons,
    Workflow, parse_workflow,
    _FINGERPRINT_EXCLUDE, _crossing_fingerprint, verify_crossing_fingerprint,
    is_disposition, _registered_workflow, _conform, canon_target, resolve_target,
    _REST_DISPOSITIONS, legal_targets,
)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_NODE_CLASSES = _REPO_ROOT.parent / "CairnCommons" / "node_classes"

class EntryGateRed(IllegalTransition):
    """The forward crossing into BUILDME is refused: the crossing names a cast ticket
    that no berthed chart chain claims — the build has no charted course. Carries
    ``findings`` complete on the first pass; run /chart for the request, never bypass.
    Sibling of ``BuildGateRed``, not a subclass: the two gates refuse different
    crossings (entry vs promotion) and a handler for one must not silently catch
    the other."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class BuildGateRed(IllegalTransition):
    """The forward crossing out of PROVEME is refused: the component at the crossing's own
    address reds the build_inspector (or cannot be inspected at all — same refusal, no side
    door). Carries ``findings`` complete on the first pass; fix or kick back, never bypass."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class ExitGateRed(IllegalTransition):
    """The forward crossing into PROVED is refused: the crossing names a cast ticket
    whose claiming chart is not yet ANSWERED — a criterion without a passing run
    verdict, or a hypothesis nobody dispositioned. Carries ``findings`` complete on
    the first pass; run the criteria and write the verdict artifact, never bypass.
    Sibling of ``EntryGateRed`` and ``BuildGateRed``, not a subclass: the three
    gates refuse different crossings (entry vs promotion vs close) and a handler
    for one must not silently catch another."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class WatchmeEmissionRed(IllegalTransition):
    """The forward crossing OUT of WATCHME is refused: the watch the node carried did not
    EMIT — no ticket to read the spec from, no spec for the object the boat stands at, or a
    spec whose promised probe is not berthed and armed. Carries ``findings`` complete on the
    first pass; berth and arm the probe, never bypass.

    Sibling of ``EntryGateRed`` / ``BuildGateRed`` / ``ExitGateRed`` — sharing the
    ``IllegalTransition`` parent, not each other, so a handler written for one gate cannot
    silently swallow a different gate's refusal. This is the FIFTH seat at the chokepoint,
    and the first that guards a FREE summons: the other four sit at fixed backbone crossings,
    which is why 'mandatory to satisfy ONCE CARRIED' needed a gate of its own rather than a
    clause bolted onto an existing one.

    Provenance: 2026-07-30, ticket watchme-emits-a-probe piece (c-i). Its falsifier (1): *a
    WATCHME crossing is accepted that emitted no armed probe* — the clause that makes 'not
    optional once present' physics rather than prose."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class ProofNamedRed(IllegalTransition):
    """The forward crossing INTO PROVEME is refused: the crossing names a cast ticket and
    NO PROOF stands behind its build — neither a crossing since the latest forward BUILDME
    nor this crossing's own ``proven_by`` names one. Carries ``findings`` complete on the
    first pass; name the proof on the crossing, never bypass.

    WHY HERE AND NOT AT PROVED (ticket 7203db7f151e, 2026-09-17): the clearance gate already
    refuses PROVED with ``[proof_named]`` when no crossing since BUILDME carries a proof — but
    PROVED is the LAST crossing, and the crossing that should have carried the proof is
    journaled append-only by then, so the only repair is a back-edge to TICKETME to drop the
    proof and a fresh voyage. PROVEME is the last crossing where the lack can still be
    supplied. The PROVED lacks stay as the backstop; this seat moves the *first* refusal to
    where the refusal is still cheap.

    Sibling of ``EntryGateRed`` / ``BuildGateRed`` / ``ExitGateRed`` / ``WatchmeEmissionRed``
    — sharing the ``IllegalTransition`` parent, not each other, so a handler written for one
    gate cannot silently swallow a different gate's refusal."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class WorkingTreeDirtyRed(IllegalTransition):
    """The forward crossing INTO PROVEME is refused: the repo holding the component, or its
    sibling CairnCommons, carries uncommitted changes. Carries the build_inspector's
    ``working_tree_clean`` findings, every dirty path keyed by repo, complete on the first pass.

    WHY AT THE ENTRY (ticket 11cd253f10bc, rulings 8t/8w/F11/8x): a proof that runs over a
    dirty tree measures code no commit holds, and the one measured orphan (3fef5a02da2d's lab
    lines) sat in CairnCommons outside every component subtree while two voyages crossed it.
    The build gate at the PROVEME exit is too late — the proving was already done over the
    dirt. /sail's clean start (92e0d158b1bc) sweeps at the voyage's first act; this seat holds
    the line at the crossing where proving begins.

    Sibling of ``ProofNamedRed`` and the other seats' reds — sharing the ``IllegalTransition``
    parent, not each other."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class OffMainRed(IllegalTransition):
    """A journaled crossing is refused: the repo holding the crossed component stands off main
    (another branch, or a detached HEAD). Carries the build_inspector's
    ``crossing_lands_on_main`` finding — the repo, the branch and main.

    WHY AT EVERY JOURNALED CROSSING (ticket 7ba0135fc1ac): a crossing's records commit on the
    branch that is checked out, and the land goes from another, so the record never reaches
    main — measured 2026-11-29 as 33 entries on akiendell side branches, forward crossings,
    back-edges and dispositions alike. The other seats let back-edges retreat ungated so a
    boat is never trapped where it must return to; this one traps nothing that checking out
    main does not release, so it judges every direction."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


# ---------------------------------------------------------------------------
# THE PROOF RECORD — every check that ran, expected beside actual, PASSES INCLUDED.
#
# Akien, 2026-08-13: "EVERYTHING ALWAYS PROVED AND LISTING WHAT IT PROVED. SAME PATTERN
# EVERYWHERE." The six seats at this chokepoint each used to return one PROSE sentence on
# success — "clean — a berthed chart chain claims ticket X" — which says that A gate ran
# and never WHICH CHECKS it ran. The entry gate is the clearest case: it composes THREE
# sieves and collapses them into one word, so a sieve that stopped firing and a crossing
# that genuinely satisfied all three wrote the identical line into a record of truth,
# forever (Law 7). The record ends that: a check that stops running makes the list SHORTER,
# not cleaner.
#
# DERIVED, NEVER PARALLEL. Each ``inspect_*`` below is the ONE implementation; the gate
# function is a view over it — the clean note is rendered FROM the record, and the refusal's
# ``findings`` are read back out of the record's mismatches. Two mouths for one question is
# how a gate and the sentence it prints come to disagree.
#
# ELIGIBILITY IS NESTED, NOT PASSED. A lane whose input the lane above it already refused is
# ABSENT from the record, never a green entry: one fault yields exactly one failing entry.
# That is why the inspectors below append conditionally and return early rather than
# evaluating every lane defensively.
#
# BOTH SIDES READ THE SAME SENTENCE WHEN A LANE PASSES. A lane whose ``expected`` and
# ``actual`` cannot be ``==`` on a healthy subject reds every healthy subject — measured n=4
# on 2026-08-13 (gate.py's module docstring carries the hazard). The offending value rides in
# ``values``. Sieve lanes therefore compare ``[]`` against the sieve's own finding sentences.


def _lane(identity: str, *, expected, actual, code: str, source: str | None = None,
          **values) -> dict:
    """One entry in this module's proof record, in the shape every gate in the corpus emits.

    ``location`` is this door for every lane — the emit-chokepoint is one address, and a
    reader who wants the subject reads ``values``. ``source`` names the function that
    OWNS the rule, so a lane can be traced to the code that decides it rather than to the
    renderer that printed it.
    """
    return gate.proved(identity=identity, expected=expected, actual=actual,
                       location="cairn/tools/base/transitions.py",
                       code=code, source=source or "transitions." + code.split("::")[-1],
                       **values)


# THE INSPECTOR IS ASKED, NEVER IMPORTED (ticket 17d570c10390, under 4c4addb09adb). The
# build_inspector moves inside codemother, and RULE 1 lets this module reach her only through
# her public interface: the bus, asked through the plain tool inspect_wire (ticket 0c2c3f53c2be).
# So every judge a crossing reads is one ``inspect`` ask. In a proof (the tester hands every
# subject CAIRN_TESTER_TEST_ID), or in a process whose inspect_wire already holds a launched
# world, the ask rides the scratch CodeMother inspect_wire launched on a scratch bus, so the world
# the proof launched her with is the one the crossing reads; a proof must never move on the live
# one's answer.
# Otherwise it reaches the live codemother. A refusal, an absent
# bus, or a judge that raised all raise InspectRefused naming it: a crossing never reads green
# for want of an answer (Law 7; gates are hard).
INSPECT_TIMEOUT = 300.0
PROOF_ENV = "CAIRN_TESTER_TEST_ID"


def ask_inspector(judge: str, *args, **kwargs):
    """``judge(*args, **kwargs)`` as codemother's ``inspect`` verb answers it, rebuilt. A judge
    that raised one of this module's own refusals (crossing_rules refuses a drifted workflow
    with MalformedWorkflow, which a caller catches by type) is raised again here as that type,
    with the judge's words; any other refusal stays InspectRefused."""
    from cairn.tools.inspect_wire import inspect_wire as iw
    try:
        return _ask_once(iw, judge, *args, **kwargs)
    except iw.InspectRefused as refused:
        cls = globals().get(refused.raised or "")
        if not (isinstance(cls, type) and issubclass(cls, (IllegalTransition, MalformedWorkflow))):
            raise
        words = refused.reason.removeprefix(f"{judge} raised {refused.raised}: ")
        raise (cls([words]) if cls is CastRefused else cls(words)) from refused


_ask_inspector = ask_inspector   # D2's name for it


def _ask_once(iw, judge: str, *args, **kwargs):
    if "bus" in iw._HELD or os.environ.get(PROOF_ENV):
        return iw.ask(judge, *args, **kwargs)
    try:
        from cairn.tools.bus_client.bus_client import reach
        bus = reach("codemother")
        reply = bus.request(
            sender="cc", to="codemother", channel="personal", verb="inspect",
            why=f"transitions asks the inspector: {judge}",
            body={"judge": judge, "args": iw.wire_encode(list(args)),
                  "kwargs": iw.wire_encode(kwargs)},
            timeout=INSPECT_TIMEOUT)
    except Exception as exc:   # noqa: BLE001 -- no bus, no codemother, no reply: one loud refusal
        raise iw.InspectRefused(judge, f"no answer from codemother over the bus: "
                                       f"{type(exc).__name__}: {exc}") from exc
    body = (reply or {}).get("body") or {}
    if (reply or {}).get("sender") != "codemother" or not body.get("accepted"):
        raise iw.InspectRefused(judge, body.get("reason") or f"no answer from codemother: {reply}",
                                body.get("raised"))
    return iw.wire_decode(body["data"])


def _judge(name: str):
    """The judge ``name`` as a callable that asks for it (same arguments, same return)."""
    def asked(*args, **kwargs):
        return _ask_inspector(name, *args, **kwargs)
    asked.__name__ = name
    return asked


def _inspected(code: str, name: str, checks: list[dict]) -> list[dict]:
    """The inspector's checks as this door's record entries: same identity, expected, actual
    and values; ``source`` names the inspector function that measured them (ticket
    66ee1ffc1ec7 — the inspector does every check, the gate compares)."""
    return [_lane(c["identity"], expected=c["expected"], actual=c["actual"], code=code,
                  source="build_inspector.inspector." + name, **(c.get("values") or {}))
            for c in checks]


def _mismatches(record: list[dict]) -> list[dict]:
    """The record's failing entries. THE VIEW every refusal below renders from."""
    return [e for e in record if not gate.passed(e)]


def _findings_of(record: list[dict]) -> list[dict]:
    """The old ``findings`` payload, read back OUT of the record rather than built beside it.

    A lane that refused while naming no finding still speaks here — a refusal with no
    sentence is exactly the silence the record exists to end, and flattening the lists
    alone would have dropped it.
    """
    out: list[dict] = []
    for entry in _mismatches(record):
        found = (entry.get("values") or {}).get("findings")
        out.extend(found or [{
            "about": "lane %s refused and named no finding" % entry["identity"],
            "expected": entry["expected"],
            "actual": entry["actual"],
            "compare": "exact",
            "method": entry["identity"],
            "component": entry["identity"],
        }])
    return out


def _proved_note(what: str, record: list[dict]) -> str:
    """The journal's clean line, RENDERED FROM THE RECORD — so it can no longer say 'clean'
    about checks that did not run. It names the count and every lane by name, which is the
    half the old sentence threw away."""
    return "clean — %s proved %d check(s): %s" % (
        what, len(record), ", ".join(e["identity"] for e in record))


def _sieve_lane(identity: str, findings: list[dict], *, code: str, **values) -> dict:
    """One composed sieve as one lane: expected NO finding, actual the sentences it wrote.

    Both sides read ``[]`` when the sieve is clean — the authoring hazard's rule — and a
    refusal carries the whole finding dicts in ``values['findings']`` so the refusal message
    and the record cannot describe different things.
    """
    return _lane(identity,
                 expected=[],
                 actual=[f.get("about", str(f)) for f in findings],
                 code=code, findings=findings, **values)


def inspect_emission(obj: str | None, ticket: object) -> list[dict]:
    """THE EMISSION GATE'S PROOF RECORD — three lanes, eligibility-nested, measured by
    ``build_inspector.inspector.crossing_emission`` (ticket 66ee1ffc1ec7)."""
    crossing_emission = _judge("crossing_emission")
    return _inspected("transitions.py::inspect_emission", "crossing_emission",
                      crossing_emission(obj, ticket))


def _emission_gate(obj: str | None, ticket: object) -> tuple[str, list[dict]]:
    """A node crossing FORWARD out of a WATCHME it carried must have EMITTED its probe.
    Returns ``(note, record)`` — the one-line gate note the journal carries beside the proof
    record it is RENDERED FROM; raises ``WatchmeEmissionRed`` before anything is written.

    EMISSION, NOT ACCUMULATION — the ticket's own phrase. The failure this refuses is a node
    that walks past its own watch having gathered nothing: the forced-and-ungated shape that v1
    measured and that this whole node dissolves. That summons sat in the backbone, forced, and
    carried NO GATE at all — so it was crossed by every voyage and satisfied by none.

    WHY A CROSSING WITH NO TICKET IS REFUSED RATHER THAN WAVED THROUGH. The spec lives on the
    ticket, so without one the gate cannot know whether a probe was emitted — and 'cannot
    know' must never render as 'clean' (Law 3). There is no exempt roster here on purpose: the
    other gates' roster exists for call sites that legitimately cross ticketless, and a
    ticketless node cannot have carried a WATCHME in the first place (the spec is what put it
    in the string).

    Back-edges INTO a WATCHME retreat ungated — that is the owner's act of re-arming a watch
    whose verdict came back failed, and gating a retreat would trap the boat at the one state
    it is supposed to be able to return to."""
    record = inspect_emission(obj, ticket)
    berth = (record[-1].get("values") or {}).get("berth")
    note = "%s — WATCHME(%s) emitted the probe berthed at %s (ticket %r)" % (
        EMISSION_GATE._default_note(record), obj, berth, ticket)

    def _red(_record, bad):
        return (
            f"WATCHME({obj}) crossing refused — {bad[0]['actual']}. Nothing was journaled. "
            f"{len(_record)} check(s) ran and are named on this first pass; berth and arm the "
            "probe, name the ticket on the crossing (ticket=<id>), or back-edge and drop the "
            "watch from the string through the owner's gate. A watch that cannot be checked "
            "is not a watch (Law 3).\n" + "\n".join(
                f"  [{e['identity']}] expected {e['expected']!r}, actual {e['actual']!r}"
                for e in bad))

    return EMISSION_GATE.run(record, note=note, red_fn=_red)


def migrate_to_v2(workflow_str: str, *, watch: str | None = None) -> str:
    """A v1 node's string, expressed in v2. Pure — returns the new string, writes nothing.

    Ticket ``watchme-emits-a-probe`` piece (b), 2026-07-30. v1's ``LEARNME`` sat in the
    backbone, mandatory and ungated; v2 dissolves it and offers ``WATCHME(<object>)`` as a
    free summons instead. Every node at sea today rides v1, so the vocabulary change needs a
    way across that does not rewrite anybody's past.

    MIGRATION RIDES THE NEXT CROSSING — it is not a sweep. There is no script that walks the
    repo rewriting state files: a node's version changes at the one moment it was going to
    write a record anyway (``emit_migrated`` below), so past entries stay byte-identical and
    nothing is edited in place (Law 7). A node resting on v1 and never crossing again simply
    stays v1, correctly: v1 is frozen, not broken, and a version is immutable.

    WHERE A BOAT STANDING AT LEARNME LANDS — the one real decision here, and it is PROVEME.
    Standing at LEARNME meant the node had passed the PROVEME summons and not yet been
    promoted; LEARNME itself was ungated, so standing there is not evidence that anything was
    learned. Under v2's vocabulary that position IS PROVEME: one forward crossing from PROVED,
    with the build gate still owed. Re-running that gate is a cost, not a defect — it is
    exactly the check that asks "may this be promoted", asked of a boat that never was.

    THE DROP IS NOT SILENT, which is the part Law 7 cares about: ``emit_migrated`` journals
    ``migrated_from`` carrying the old string verbatim, so the record of truth shows the
    version change at the crossing where it happened.

    ``watch`` CARRIES A WATCHME INSTEAD OF DROPPING — for a node that genuinely wants to keep
    learning. It is opt-in on purpose. Making it the default would retro-impose an armed-probe
    obligation on every boat mid-voyage and refuse its next crossing out of the watch: the
    same retro-red that the spec check (piece c-ii) already paid for once. "Every intention
    gets a keep-learning step by default" is a rule AT TICKETING, where an author is present
    to answer it — not a rule applied to the past."""
    wf = parse_workflow(workflow_str)
    if wf.version != "v1":
        raise IllegalTransition(
            f"migrate_to_v2 refused: {workflow_str!r} claims {wf.version}, not v1 — a version "
            "is immutable, so there is nothing to migrate and nothing to guess at")

    path, objects, cursor = [], [], wf.cursor
    for i, state in enumerate(wf.path):
        if state == "LEARNME":
            if watch:
                path.append("WATCHME")
                objects.append(watch)
                continue
            if i < wf.cursor:
                cursor -= 1            # a state dropped from behind the boat moves it up one
            elif i == wf.cursor:
                cursor = len(path) - 1  # AT LEARNME -> land on the state before it (PROVEME)
            continue
        path.append(state)
        objects.append(wf.objects[i] if i < len(wf.objects) else None)

    rendered = " -> ".join(
        ("[%s]" if j == cursor else "%s") % (f"{s}({o})" if o else s)
        for j, (s, o) in enumerate(zip(path, objects)))
    return f"{wf.node_class}@v2: {rendered}"


def emit_migrated(workflow_str: str, target: str, *, watch: str | None = None, **kw) -> str:
    """Cross, migrating v1 -> v2 in the same act. THE ONE DOOR for a migration crossing.

    Two things must happen together or the record lies: the string moves to v2, and the
    journal says it did. Leaving that to caller discipline would make "the migration is on the
    record" a policy someone remembers rather than physics (Law 4) — so it is one call, and
    ``migrated_from`` cannot be forgotten. An already-v2 string passes straight through, so
    this is safe to call on a node whose version you have not checked."""
    try:
        migrated = migrate_to_v2(workflow_str, watch=watch)
    except IllegalTransition:
        return emit(workflow_str, target, **kw)          # already v2 — nothing to record
    return emit(migrated, target, migrated_from=workflow_str, **kw)


def load_class_def(node_class: str, *, root: Path | str = _NODE_CLASSES) -> dict:
    """Load a node-class definition, or refuse an unknown class (Law 8: a workflow string is
    validated against a KNOWN versioned definition — an unknown class has no physics to run)."""
    p = Path(root) / f"{node_class}.json"
    if not p.exists():
        raise IllegalTransition(f"unknown node-class {node_class!r} — no definition at {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def inspect_rules(wf: Workflow, target: str, *, class_def: dict) -> list[dict]:
    """THE RULES RUNG'S PROOF RECORD — three lanes, eligibility-nested, ALWAYS RUN, measured
    by ``build_inspector.inspector.crossing_rules`` (ticket 66ee1ffc1ec7). Every journaled
    record carries at least these lanes: NO EMPTY ANYWHERE."""
    crossing_rules = _judge("crossing_rules")
    return _inspected("transitions.py::inspect_rules", "crossing_rules",
                      crossing_rules(wf, target, class_def))


def validate_transition(wf: Workflow, target: str, *, class_def: dict) -> list[dict]:
    """Refuse an illegal transition, loudly (Law 4/7). Silence would be a silent bad default.

    Returns the RULES rung's proof record so the crossing's journal can carry what the rules
    proved — every lane that ran, expected beside actual, passes included. The return value
    is additive: this raised on refusal and returned ``None`` before, and callers that ignore
    it are unchanged.
    """
    target = canon_target(wf, target, class_def)   # a stage token is a system word
    record = inspect_rules(wf, target, class_def=class_def)
    bad = _mismatches(record)
    if bad:
        e = bad[0]
        detail = ""
        if e["identity"] == "the_target_is_in_the_vocabulary":
            detail = " %s" % list(wf.path)
        elif e["identity"] == "the_crossing_is_a_legal_edge":
            detail = (" (legal from here: %s) — e.g. a forward skip past a gate summons is "
                      "refused" % sorted((e.get("values") or {})["legal_from_here"]))
        raise IllegalTransition(str(e["actual"]) + detail)
    return record


# THE EXEMPT ROSTER (ticket a-voyage-names-its-ticket, 2026-07-29): call-site
# component names allowed to cross forward into BUILDME/PROVED with NO ticket
# named at all. Structure ahead of any real entry — a future exemption is a
# roster ENTRY (explicit, journaled), never an ambient pass. EMPTY IN V0 BY
# MEASURE: `grep -rn 'BUILDME|PROVED' --include=*.py cairn/` (excluding
# proofs/ and this module's own gate branches), 2026-07-29 — zero in-repo
# call sites cross forward ticketless today; every real crossing already
# names its ticket. Consulted ONLY inside ``_require_named_ticket`` below,
# and only when the crossing names NO ticket at all — a NAMED-but-uncast
# ticket is never exempt (naming one is a claim to be judged, not waived by
# coincidence of address).
_EXEMPT_ROSTER: frozenset[str] = frozenset()


class TicketRequiredRed(IllegalTransition):
    """The forward crossing into BUILDME or PROVED is refused: no cast ticket is
    named on the crossing, and the crossing's component is not on the explicit
    exempt roster (``_EXEMPT_ROSTER``, EMPTY in v0) — or a ticket IS named but
    is not cast. Both failure classes raise this ONE exception (the fourth
    sibling of ``EntryGateRed``/``BuildGateRed``/``ExitGateRed`` — sharing the
    ``IllegalTransition`` parent, not each other, so a handler for one gate
    cannot silently catch another) with DISTINCT wording: unnamed routes to
    casting the work (/sorted); named-but-uncast names what is missing,
    never exempted by coincidence of address. Nothing is written before this
    raises (Law 8: a voyage that cannot show its ticket is the side door this
    closes).

    Provenance: 2026-07-29, ticket a-voyage-names-its-ticket — build_inspector
    charter edge (k)'s 'the stricter every-journaled-BUILDME-names-a-ticket
    rule waits for a dated need'; the need is the budget stage-split plan,
    delegating builds to agents most likely to omit the name innocently.
    """

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


def inspect_named_ticket(target: str, ticket: object, *, history_path: str) -> list[dict]:
    """THE TICKET PRECONDITION'S PROOF RECORD — two lanes, measured by
    ``build_inspector.inspector.crossing_named_ticket`` against this module's roster."""
    crossing_named_ticket = _judge("crossing_named_ticket")
    return _inspected("transitions.py::inspect_named_ticket", "crossing_named_ticket",
                      crossing_named_ticket(target, ticket, history_path=history_path,
                                            roster=_EXEMPT_ROSTER))


def _require_named_ticket(target: str, ticket: object, *,
                          history_path: str) -> tuple[str | None, list[dict]]:
    """The one precondition BOTH doors share (replacing the two former opt-in
    ``isinstance`` checks): a forward crossing into BUILDME or PROVED must
    name a CAST ticket, or refuse before anything is written.

    Returns ``(note, record)``. The note is an exemption line — journaled through the same
    ``entry_gate``/``exit_gate`` key the real gate below uses, so an exempt pass is
    gated-and-clean on the record, never silent — when the crossing's own
    component name is on the explicit ``_EXEMPT_ROSTER`` and NO ticket was
    named at all. The note is ``None`` when a named, cast ticket is present — the
    caller proceeds into the standing entry/exit gate exactly as before this
    stone — and the record rides along either way, so an exempt crossing journals
    WHAT WAS PROVED about it rather than only that it was let through. Raises
    ``TicketRequiredRed`` otherwise: no ticket and no roster
    match (routes to /sorted), or a named ticket that is not cast (never
    exempt — naming one is a claim to be judged, not a claim to be waived).
    """
    record = inspect_named_ticket(target, ticket, history_path=history_path)
    bad = _mismatches(record)
    if bad:
        # The component is read off lane 1, which always ran — lane 2 is about the ticket,
        # not the address, and asking it for the address would be reaching into the wrong lane.
        comp = (record[0].get("values") or {})["component"]
        if bad[0]["identity"] == "the_crossing_shows_its_ticket_or_its_exemption":
            raise TicketRequiredRed(
                f"{target} crossing refused: no ticket is named on the crossing — a forward "
                "crossing into BUILDME or PROVED must name a cast ticket (Law 8: nothing enters "
                "proven-space without showing its ticket; the side door for a delegated build "
                "that omits the name closes here). Nothing was journaled. Cast the work as a "
                f"ticket (/sorted), name it on the crossing (ticket=<id>), then cross again — or, "
                f"if this component's crossings are a legitimate exception, add {comp!r} to "
                "_EXEMPT_ROSTER explicitly, never silently.",
                _findings_of(record))
        raise TicketRequiredRed(
            f"{target} crossing refused: named ticket {ticket!r} is not cast — no file matching "
            f"{ticket!r} in {_tf._TICKETS}. A named-but-uncast ticket is an error to "
            "fix, never an exemption (naming one is a claim to be judged, not waived by "
            "coincidence of address). Cast it via /sorted, or correct the name, then cross "
            "again. Nothing was journaled.",
            _findings_of(record))
    if ticket is None:
        comp = (record[0].get("values") or {})["component"]
        return (f"exempt — {comp!r} is on the explicit ticketless roster (_EXEMPT_ROSTER); "
                + _proved_note("the ticket precondition", record), record)
    return None, record


# THE CLEARANCE-EXEMPT ROSTER (ticket emit-refuses-an-uncleared-crossing, 2026-08-10):
# call-site component names allowed to cross forward into a REST with NO clearance at
# all. A SECOND roster beside ``_EXEMPT_ROSTER``, deliberately, and the two are not one
# artifact wearing two hats. They answer different questions — that one asks "may this
# cross without NAMING A TICKET", this one asks "may this cross WITHOUT CLEARANCE" — and
# their empty states make opposite claims, which is what settles it: an empty
# ``_EXEMPT_ROSTER`` claims that NOTHING may skip naming a ticket, so lending it a second
# meaning would silently invert that claim into "nothing may skip clearance either",
# a rule nobody wrote and nobody could point at. Two rosters is the honest cost; one
# roster with two meanings is a laundered one.
#
# EMPTY IN V0, BY MEASURE AND NOT BY OPTIMISM. The rule below demands clearance only of
# the crossing INTO proven-space, which is the crossing that has a freshly sealed proof
# to name (a voyage seals at PROVEME, one step earlier). So the bootstrap needs no entry:
# THIS TICKET'S OWN PROVED CROSSING CLEARS RATHER THAN BEING WAIVED, which is the whole
# difference between a gate and a wall with a guest list. An entry here is a real
# exemption for a real reason stated beside it — never a component that is merely behind
# on its seals, which would be the ticket's falsifier clause (1): an exemption roster
# that grows to cover the fleet is the gate not landing, wearing a roster's clothes.
_CLEARANCE_EXEMPT_ROSTER: frozenset[str] = frozenset()


class ClearanceRequiredRed(IllegalTransition):
    """The forward crossing into a REST is refused: the crossing carries no evidence that
    the AUTHORITY rung ran, and the crossing's component is not on the explicit
    ``_CLEARANCE_EXEMPT_ROSTER`` (EMPTY in v0). Nothing is written before this raises.

    The SIXTH seat at the chokepoint, and the narrowest. Sibling of ``EntryGateRed`` /
    ``BuildGateRed`` / ``ExitGateRed`` / ``WatchmeEmissionRed`` / ``TicketRequiredRed`` —
    sharing the ``IllegalTransition`` parent, not each other.

    WHAT THIS GATE DOES NOT DO, and the distinction the whole build turns on: it does not
    decide WHO MAY. That is Law 6 and it belongs to ``harbor_master``, whose charter says
    so in its own words — 'AUTHORITY (Law 6) — WHO may invoke it? THIS FILE'. Teaching
    ``base`` to judge authority would break Law 6 in the very act of enforcing it. So this
    gate reads a RECORD, not a right: it asks whether the crossing carries the witness the
    clearance gate stamps, which is a Law 7 completeness check on a record of truth. The
    difference is not a technicality — it is why this refusal can live at base's door at
    all.

    WHY ONLY A REST (the demanded set, settled 2026-08-10). Clearance's second refusal is
    Law 8: ``proven_by`` must name a proof that is sealed and still describes the code as
    it stands. A crossing that summons no code has no such proof to name — a TICKETME or a
    BUILDME entry runs nothing, so any address it named would be about the COMPONENT
    ('this was once green') rather than about the MOVE ('this move is authorized'), and
    clearance would come to mean the weaker thing everywhere. The grammar already draws
    the line for us: a state ending in ``-ME`` is a summons, and a state that does not is
    the node's own rest — the one crossing that ENTERS proven-space. Demanding clearance
    exactly there puts the check where its own semantics live, and nowhere else. This is a
    rule about the CROSSING, derived from the grammar; it is not a list of components, and
    it must never become one.

    Provenance: 2026-08-10, ticket emit-refuses-an-uncleared-crossing, under Akien's ruling
    the same day ('Law 4: the chokepoint refuses a crossing carrying no cleared_by' —
    confirmed in his words, 'indeed and honestly, why else have them?'). It closes the
    trouble every-crossing-goes-around-the-clearance-gate, whose measured condition was
    that ZERO of 189 emit-shaped records carried ``cleared_by`` — not one crossing in the
    system's recorded life had passed the authority rung."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class DemoGateRed(IllegalTransition):
    """The forward crossing into PROVED is refused: the ticket carries ``"demo": true``
    and no DEMO validation (quorum seal with Akien's watched-and-approved signature) exists.

    The SEVENTH seat at the chokepoint. Sibling of ``ClearanceRequiredRed`` et al. —
    sharing the ``IllegalTransition`` parent, not each other.

    A DEMO gate is PER-NODE, not per-class — the ticket author binds it at /sorted by
    setting ``"demo": true`` on the tickets Akien wants to watch work. The gate fires only
    on tickets that carry it, so a ticket with no ``demo`` field crosses PROVED ungated by
    this seat (the other seats still fire). Akien watching and approving is the clearing
    act; CC recording it through the quorum door is the notarial act. The quorum door
    already refuses a self-seal (notary == reviewer), so the two-hands requirement is free.

    Provenance: 2026-07-26, ticket demo-gate — Akien's founding reason for Cairn restated
    as a structural gate: 'the prior system didn't have the proving structure there. and we
    didn't have me trying to be insistent on showing me each thing working.' The binding
    question (who picks which tickets carry DEMO) was resolved 2026-08-20: Akien, at
    /sorted. The clearing question: Akien watched and approved."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class FixmeGateRed(IllegalTransition):
    """The forward crossing out of FIXME is refused: the ticket's ``fixme`` list — what its
    design was found to lack — has an entry with no ``FIXME <n>`` decision answering it.

    FIXME is a REPAIR SUMMONS (ticket 72d2f79daf0a, Akien 2026-10-01: "it becomes open work
    in deisgn. it goes back to ticketing for improvement." / "FIXME. that's approved thru
    PROVED"). A refused crossing is a red, and a red's only legal motion is back to design;
    this seat is what keeps the ticket there until the design carries every answer, so the
    ticket's own state says it is broken rather than a trouble the ticket never sees."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


class CertificateRed(IllegalTransition):
    """The forward crossing into a gate is refused: the certificate the gate wrote for it
    could not be written or does not verify, so nothing was journaled. A record of truth may
    not claim a certificate it lacks (Law 7), so unlike the gate's probes this one gates
    (ticket 7c41e2b09d5a)."""

    def __init__(self, message: str, findings: list[dict] | None = None):
        super().__init__(message)
        self.findings = findings or []


# ---------------------------------------------------------------------------
# THE GATE REGISTRY — five named, instantiated gates at the block-general level.
#
# Each gate IS a TransitionGate: named, carrying its exception class, verdicting
# a proof record. The inspect functions below produce the records; the gates
# verdict them. build_inspector is the FIRST TENANT (ruling 2026-08-07).
EMISSION_GATE = TransitionGate("emission_gate", exception_class=WatchmeEmissionRed)
ENTRY_GATE = TransitionGate("entry_gate", exception_class=EntryGateRed)
EXIT_GATE = TransitionGate("exit_gate", exception_class=ExitGateRed)
BUILD_GATE = TransitionGate("build_gate", exception_class=BuildGateRed)
CLEARANCE_GATE = TransitionGate("clearance_gate", exception_class=ClearanceRequiredRed)
FIXME_GATE = TransitionGate("fixme_gate", exception_class=FixmeGateRed)


def inspect_fixme(ticket: object, history_path: str | None = None) -> list[dict]:
    """THE FIXME GATE'S PROOF RECORD — one lane, measured by
    ``build_inspector.inspector.crossing_fixme`` (answers counted from the latest kick-back)."""
    crossing_fixme = _judge("crossing_fixme")
    return _inspected("transitions.py::inspect_fixme", "crossing_fixme",
                      crossing_fixme(ticket, history_path))


def _fixme_gate(ticket: object, history_path: str | None = None) -> tuple[str, list[dict]]:
    """A ticket crossing forward out of FIXME must carry an answer for every entry it lacked.
    Returns ``(note, record)``; raises ``FixmeGateRed`` before anything is written."""
    return FIXME_GATE.run(inspect_fixme(ticket, history_path=history_path), note=None)


def _require_demo(ticket: str, journal_extra: dict) -> tuple[str | None, list[dict]]:
    """The seventh gate: a ticket flagged ``"demo": true`` crossing forward into PROVED
    must carry a DEMO validation — a quorum seal with Akien's watched-and-approved
    signature. Returns ``(note, record)`` or ``(None, record)`` when the ticket has no
    demo flag. Raises ``DemoGateRed`` before anything is written. Measured by
    ``build_inspector.inspector.crossing_demo`` (ticket 66ee1ffc1ec7).
    """
    crossing_demo = _judge("crossing_demo")
    record = _inspected("transitions.py::_require_demo", "crossing_demo", crossing_demo(ticket))
    if record[0]["identity"] != "demo_gate_flag_bound":
        return (None, record)
    found = record[1]["values"]
    if not found["green_demo_validations"]:
        raise DemoGateRed(
            f"PROVED crossing refused: ticket {ticket!r} carries demo: true, but no "
            "DEMO validation exists — Akien has not watched and approved. The gate "
            "demands a quorum seal (quorum.seal with Akien as signer, CC as notary) "
            "before this ticket enters proven-space. Nothing was journaled.",
            findings=_findings_of(record),
        )
    return (f"DEMO gate clean — Akien watched and approved (sealed {found['last_date']}, "
            f"method: {found['last_method']})", record)


def _require_clearance(target: str, journal_extra: dict, *,
                       history_path: str) -> tuple[str, list[dict]]:
    """The sixth gate: a forward journaled crossing into a REST must carry the witness the
    harbor's clearance gate stamps, or refuse before anything is written.

    Returns ``(note, record)``. The note is an exemption line — journaled through its own
    ``clearance_gate`` key, the same
    way the ticket roster's exempt pass is journaled, so an exempt crossing is
    gated-and-clean ON THE RECORD rather than silent — when the crossing's own component
    is on ``_CLEARANCE_EXEMPT_ROSTER``; otherwise it names the proof and seal the
    clearance leaned on. Either way the note is RENDERED FROM the record beside it, so it
    can no longer say the gate ran without saying which checks it ran. Raises
    ``ClearanceRequiredRed`` otherwise.

    IT VERIFIES AGAINST THE WORLD, NOT AGAINST THE FIELD IT WAS HANDED — which is the
    settled pattern of every sibling gate at this chokepoint, and the first version of
    this gate got it wrong. The entry gate reads the chart berths off disk; the exit gate
    reads the verdict artifact off disk; the emission gate resolves the probe off disk.
    A gate that trusted a caller-supplied field would be one keyword away from being
    walked around, which is the trouble this ticket closes, restated one layer out. So a
    complete witness is required (all four fields ``clear`` stamps), and the Law 8 half of
    it is RE-READ: the named proof must be in proven-space right now, and the seal date on
    the record must be the date that seal actually carries. A hand that types
    ``cleared_by=`` into a bare ``emit`` call cannot manufacture either.

    WHAT IT STILL DOES NOT CHECK, and the line is deliberate: whether ``cleared_by`` names
    someone who may. That is Law 6, it is harbor_master's, and base may not compute it.
    A forged actor over a genuinely proven proof would pass here — and it would still be a
    crossing onto proven code, with the forgery recorded permanently in a record of truth
    for the owner to find. Law 8 is base's to re-read at the truth door; Law 6 is not
    base's to decide anywhere.

    ``standing`` is summoned LAZILY, the same way the build gate summons the
    build_inspector, so this module stays dependency-light at import (no device, no bus,
    no DB) and the boot-order law holds.
    """
    record = inspect_clearance(target, journal_extra, history_path=history_path)
    base_note = CLEARANCE_GATE._default_note(record)
    v = record[0].get("values") or {}
    if not journal_extra.get("cleared_by"):
        note = (f"exempt — {v['component']!r} is on the explicit clearance roster "
                f"(_CLEARANCE_EXEMPT_ROSTER); " + base_note)
    else:
        via = " (delegated)" if journal_extra.get("delegated") else ""
        sealed = (record[-1].get("values") or {}).get("seal")
        note = (f"cleared by {journal_extra['cleared_by']!r}{via} onto "
                f"{journal_extra.get('proven_by')} (seal {sealed}, re-read at the door); "
                + base_note)
    return CLEARANCE_GATE.run(record, note=note,
                              red_fn=lambda r, bad: _clearance_refusal(target, r, bad[0]))


def inspect_clearance(target: str, journal_extra: dict, *, history_path: str) -> list[dict]:
    """THE CLEARANCE GATE'S PROOF RECORD — four lanes, eligibility-nested, measured by
    ``build_inspector.inspector.crossing_clearance`` against this module's roster: the
    witness is re-read against the world there, never trusted as a field."""
    crossing_clearance = _judge("crossing_clearance")
    return _inspected("transitions.py::inspect_clearance", "crossing_clearance",
                      crossing_clearance(target, journal_extra, history_path=history_path,
                                         roster=_CLEARANCE_EXEMPT_ROSTER))


def _clearance_refusal(target: str, record: list[dict], first: dict) -> str:
    """The refusal message, keyed off WHICH LANE closed the gate — one sentence per lane,
    rendered from the record rather than raised beside it."""
    v = first.get("values") or {}
    ident = first["identity"]
    if ident == "the_witness_is_whole":
        return (f"{target} crossing refused: the record claims cleared_by={v['cleared_by']!r} "
                f"but its witness is INCOMPLETE — missing {v['missing']}. A partial witness "
                "is not a clearance; the harbor's gate stamps all four fields together and a "
                "record carrying only some of them did not come through it. Nothing was "
                "journaled.")
    if ident == "the_named_proof_stands_in_proven_space":
        # ONE-OR-MANY IN THE REFUSAL TOO. When the witness names a seam, the caller needs to
        # know WHICH end is the one that does not stand — a message naming "the proof" would
        # send them to re-seal a file that is already fine (complete diagnostic, first pass).
        _named = v.get("named") or []
        _seam = (f" This crossing names {len(_named)} proofs and a seam is not proven "
                 "because one of its ends is; the other ends were not re-checked past this "
                 "one." if len(_named) > 1 else "")
        return (f"{target} crossing refused: the record claims clearance onto {v['proof']}, "
                f"but that proof is NOT in proven-space: {v['why']}{_seam} A witness naming a "
                "proof the world does not hold proven is not evidence that the authority rung "
                "ran — it is the shape of one. Nothing was journaled. Re-seal the proof, then "
                "clear the crossing through harbor_master's gate.")
    if ident == "the_witness_agrees_with_the_seal_it_names":
        return (f"{target} crossing refused: the record dates the seal on {v['proof']} at "
                f"{v['claimed']!r}, but the standing seal is dated {v['seal']!r}. A witness "
                "that disagrees with the seal it names did not come from the gate that reads "
                "it (Law 7 — a record of truth may not carry an error quietly). Nothing was "
                "journaled.")
    comp = v["component"]
    return (
        f"{target} crossing refused: this is a forward crossing into a REST — the move that "
        f"ENTERS proven-space — and it carries no evidence that the authority rung ran. "
        "Nothing was journaled. Cross through the harbor's gate instead of the bare door: "
        "cairn.devices.codemother.machines.clearance.clearance.clear(workflow_str, target, actor=..., boat_id=..., "
        "boat_owner=..., proven_by=<the proof your PROVEME step just sealed>, "
        "history_path=..., state_path=..., ticket=...). That call stamps cleared_by itself "
        "— you cannot supply it here, and a crossing that could would make the check "
        f"vacuous. If {comp!r}'s crossings are a legitimate structural exception, add it to "
        "_CLEARANCE_EXEMPT_ROSTER with the reason beside it, explicitly, never silently."
    )


def inspect_proof_named(ticket: str, journal_extra: dict) -> list[dict]:
    """THE PROOF-NAMED SEAT'S RECORD — one lane at the forward crossing into PROVEME,
    measured by ``build_inspector.inspector.crossing_proof_named`` (ticket 66ee1ffc1ec7)."""
    crossing_proof_named = _judge("crossing_proof_named")
    return _inspected("transitions.py::inspect_proof_named", "crossing_proof_named",
                      crossing_proof_named(ticket, journal_extra))


def _proof_named_gate(ticket: str, journal_extra: dict) -> tuple[str, list[dict]]:
    """The gate is a VIEW over ``inspect_proof_named``: clean note rendered from the record,
    refusal's findings read back out of its mismatches. Refuses BEFORE anything is written."""
    record = inspect_proof_named(ticket, journal_extra)
    bad = _mismatches(record)
    dead = record[0]["values"].get("dead") or []
    if bad and dead:
        raise ProofNamedRed(
            f"PROVEME crossing refused for ticket {ticket!r}: proven_by names a proof that "
            f"resolves to no file — "
            + "; ".join(f"{d['name']!r} ({d['from']})" for d in dead)
            + ". Name the proof by its repo-relative path (e.g. skills/sail/proofs/<file>.py) "
              "or its absolute path; a name on a crossing since the latest forward BUILDME "
              "stays in the union PROVED reads until a forward BUILDME cuts it.",
            findings=_findings_of(record))
    if bad:
        raise ProofNamedRed(
            f"PROVEME crossing refused for ticket {ticket!r}: no proof is named — this "
            f"crossing carries no proven_by and no crossing since the latest forward BUILDME "
            f"names one. Name the proof on the crossing (proven_by=<path>); at PROVED the "
            f"clearance gate would refuse this as [proof_named] with only a back-edge left.",
            findings=_findings_of(record))
    named = record[0]["values"]["named"] or record[0]["values"]["since_buildme"]
    return f"clean — proof named: {', '.join(named)}", record


def inspect_clean_tree(comp_dir: Path, ticket: str | None = None) -> tuple[list[dict], list[dict]]:
    """THE CLEAN-TREE SEAT'S RECORD — one lane, at the journaled forward crossing into PROVEME.

    Runs the build_inspector's ``working_tree_clean`` over the component at the crossing's own
    address: the repo holding it and that repo's sibling CairnCommons (c1cca2e3dc23). Returns
    the sieve's findings (empty when both trees are clean) and the lane; the dirty paths ride
    in ``values`` (ticket 11cd253f10bc). When NO repo holds the dir it returns no lane at all,
    and the gate records ``not_checked`` with that reason.
    """
    if not any((d / ".git").exists() for d in (comp_dir, *comp_dir.parents)):
        # NO repo holds the dir (a tempdir fixture): there is nothing to commit into, so the
        # seat writes no lane rather than a pass over input it never read (F16). A dir INSIDE
        # a repo that fails to read is not this case — the sieve's refusal propagates red.
        return [], []
    working_tree_clean = _judge("working_tree_clean")
    # The crossing ticket rides the row: its own gate dialog is not dirt (ticket 3ba20f30a585).
    findings = working_tree_clean({"component": comp_dir.name, "crossing_ticket": ticket}, comp_dir)
    dirty = (findings[0].get("values") or {}).get("dirty", {}) if findings else {}
    shown = (f"both trees are committed at the PROVEME entry of {comp_dir.name!r} "
             f"(no uncommitted changes in its repo or the sibling CairnCommons)")
    count = sum(len(v) for v in dirty.values())
    return findings, [_lane("working_tree_clean", expected=shown,
                            actual=shown if not findings else
                            f"{count} uncommitted path(s) across {len(dirty)} repo(s) at the "
                            f"PROVEME entry of {comp_dir.name!r}",
                            code="transitions.py::inspect_clean_tree",
                            component=comp_dir.name, dirty=dirty)]


def _on_main_gate(comp_dir: Path) -> list[dict]:
    """THE ON-MAIN SEAT (ticket 7ba0135fc1ac): asks the build_inspector's
    ``crossing_lands_on_main`` whether the repo holding ``comp_dir`` stands on main, and
    refuses with ``OffMainRed`` BEFORE anything is written when it does not. Returns the lane
    for the crossing's record; a dir in no repo, or a repo with no origin remote, is a scratch
    world with nothing to strand against, and writes no lane."""
    comp_dir = Path(comp_dir).resolve()
    repo = next((d for d in (comp_dir, *comp_dir.parents) if (d / ".git").exists()), None)
    if repo is None:
        return []
    import subprocess
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if subprocess.run(["git", "-C", str(repo), "remote", "get-url", "origin"], capture_output=True,
                      env=env, timeout=30, **windowless_kwargs()).returncode != 0:
        return []
    findings = _judge("crossing_lands_on_main")({"component": comp_dir.name}, comp_dir)
    if findings:
        v = findings[0].get("values") or {}
        main = v.get("main", "main")
        raise OffMainRed(
            f"crossing refused for {comp_dir.name!r}: {v.get('repo', repo)} stands on "
            f"{v.get('branch', '?')}, not {main}; check out {main} in that tree and cross again "
            f"— a crossing journaled off {main} strands its records on a branch "
            f"(ticket 7ba0135fc1ac).", findings=findings)
    shown = f"the repo holding {comp_dir.name!r} stands on main"
    return [_lane("crossing_lands_on_main", expected=shown, actual=shown,
                  code="transitions.py::_on_main_gate", component=comp_dir.name, repo=str(repo))]


def _clean_tree_gate(comp_dir: Path, ticket: str | None = None) -> tuple[str, list[dict]]:
    """The gate is a VIEW over ``inspect_clean_tree``: refuses BEFORE anything is written,
    naming every dirty path per repo, so one pass tells the builder all of it."""
    findings, record = inspect_clean_tree(comp_dir, ticket=ticket)
    if not record:
        return f"not_checked: no git repo holds {comp_dir}", []
    if findings:
        dirty = record[0]["values"]["dirty"]
        listed = "; ".join(f"{repo}: {', '.join(paths)}" for repo, paths in dirty.items())
        raise WorkingTreeDirtyRed(
            f"PROVEME crossing refused for {comp_dir.name!r}: uncommitted changes — {listed}. "
            f"A proof run over a dirty tree measures code no commit holds; commit it into its "
            f"ticket, or stash it (python3 -m skills.sail.sweep), then cross again.",
            findings=findings)
    return f"clean — both trees committed at the PROVEME entry of {comp_dir.name}", record


def outcomes_awaiting_claims(ticket: str, *, repo=None, tickets_dir=None) -> list[dict]:
    """The BUILDME lane ``every_outcome_has_its_claim`` (ticket 5c1e0a7d93b2): one finding naming
    every outcome of the ticket's plan with no claim (``plan.awaiting``), else []. A ticket that
    resolves to no plan is [] — the chokepoint's own refusal names that; an unreadable plan is a
    finding (Law 7). The same lane reads the key each outcome has in the ticket's sealed proofs
    (``proves_keys_unprinted``, ticket e32a70291ece): an outcome's claim and the tooth that
    proves it are one question, so the check rides here rather than as a lane of its own."""
    from cairn.tools.base import plan
    found = _tf.find_ticket(ticket, tickets_dir)
    if found is None:
        return []
    try:
        waiting = plan.awaiting(_tf.read_ticket(found))
    except (OSError, ValueError) as exc:
        return [{"about": "the ticket's plan is readable", "expected": True, "actual": False,
                 "compare": "exact", "method": "every_outcome_has_its_claim",
                 "component": ticket, "values": {"error": str(exc)}}]
    out = [] if not waiting else [
        {"about": "every outcome has its claim", "expected": [], "actual": waiting,
         "compare": "exact", "method": "every_outcome_has_its_claim", "component": ticket,
         "values": {"awaiting": waiting, "plan": found.name}}]
    return out + proves_keys_unprinted(ticket, repo=repo, tickets_dir=tickets_dir)


def proves_keys_unprinted(ticket: str, *, repo=None, tickets_dir=None) -> list[dict]:
    """One finding per ``PROVES`` key of ``ticket`` that names no tooth its proof prints
    (ticket e32a70291ece). The proofs read are those in the components the ticket writes
    (owner plus ``bounds.in``, as ``red_first_in_the_way`` reads them) that carry a seal.

    A key stands when the seal's last entry printed it (green or red) or the proof defines a
    function of that name (a tooth skipped on this box prints nothing). A seal that printed no
    tooth at all (a proof that died before its first) is read only for the measured slip: a bare
    key whose ``test_``-prefixed name the proof defines. An unsealed proof printed nothing and is
    not read. Measured 2026-12-16: 83eb0e01ec78 and bf5bc0caa322 crossed BUILDME keyed bare while
    their proofs printed ``test_<name>``, and the hollow reading then called three green teeth
    "not green at HEAD". Over the corpus that day, 1 key of 3,679 named neither a printed tooth
    nor a function (5f2e99bff577's, already PROVED)."""
    import ast as _ast
    import json as _json
    from cairn.tools.proof_coverage.proof_coverage import declared
    repo = Path(repo if repo is not None else _REPO_ROOT).resolve()
    found = _tf.find_ticket(ticket, tickets_dir)
    if found is None:
        return []
    try:
        doc = _tf.read_ticket(found)
    except (OSError, ValueError):
        return []
    bounds = doc.get("bounds")
    paths = list(bounds.get("in") or []) if isinstance(bounds, dict) else []
    owning = str(doc.get("owning_intention") or "")
    out: list[dict] = []
    for comp in _components_holding(([owning] if owning else []) + paths, repo):
        pdir = comp / "proofs"
        for proof in sorted(pdir.glob("*.py")) if pdir.is_dir() else []:
            try:
                src = proof.read_text(encoding="utf-8")
            except OSError:
                continue
            if ticket not in src:
                continue
            mine = declared(proof).get(ticket)
            if not mine:
                continue
            try:
                entries = _json.loads((comp / "validations" / (proof.stem + ".json")).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            last = entries[-1] if isinstance(entries, list) and entries else None
            ev = last.get("evidence") if isinstance(last, dict) else None
            if not isinstance(ev, dict):
                continue
            printed = [str(t) for t in list(ev.get("teeth_green") or []) + list(ev.get("teeth_red") or [])]
            try:
                defs = {n.name for n in _ast.walk(_ast.parse(src))
                        if isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))}
            except SyntaxError:
                defs = set()
            rel = proof.relative_to(repo).as_posix() if repo in proof.parents else str(proof)
            for clause, tooth in sorted(mine.items()):
                if tooth in printed or tooth in defs:
                    continue
                use = sorted({t for t in printed if t.endswith(tooth) or tooth.endswith(t)}
                             | ({"test_" + tooth} & defs))
                if not printed and not use:
                    continue
                out.append({"about": f"outcome {clause}'s PROVES key names a tooth {proof.name} prints",
                            "expected": use[0] if len(use) == 1 else "a tooth name the proof prints",
                            "actual": tooth, "compare": "exact", "method": "every_outcome_has_its_claim",
                            "component": ticket,
                            "values": {"proof": rel, "clause": clause, "declared": tooth, "use": use,
                                       "printed": printed}})
    return out


def inspect_entry(ticket: str) -> list[dict]:
    """THE ENTRY GATE'S PROOF RECORD — one lane per composed sieve, ALL LANES ALWAYS RUN.

    THIS IS THE GATE THE RECORD WAS MOST OWED. It composes three sieves and used to collapse
    them into one sentence, so a sieve that stopped firing and a crossing that genuinely
    satisfied all three wrote the identical line into a record of truth. Three lanes make the
    difference visible: the record gets SHORTER, not cleaner.

    Nothing is nested here, deliberately — the three sieves are independent, a caller missing
    all three must learn all three on the first pass (complete-diagnostic-on-first-pass), and
    fixing one must not merely earn the right to be refused for the next.
    """
    # Lazy on purpose, same boot-order law as the build gate below: the check's cost
    # lands only at the rare journaled BUILDME entry — an event, never a poll.
    _intent = _judge("buildme_rides_the_intent")
    _sorted = _judge("buildme_rides_the_sorted")
    _answered = _judge("buildme_has_no_open_questions")
    _outlined = _judge("buildme_rides_the_outline_check")

    code = "transitions.py::inspect_entry"
    return [
        # A chart lane, a_berthed_chart_chain_claims_the_ticket, stood first here 2026-07-29 to
        # 2026-12-15 (ticket buildme-rides-the-chart). Retired by ticket bf742e22957d: the
        # prebuild chart packets were CC performing for the graph trees, and "trains the trees"
        # was never measured. Akien 2026-12-14: "so we scrap the pieces of process we currently
        # have for those prebuild steps." Its sieve, build_inspector.buildme_rides_the_chart,
        # stays, and a ticket may still chart by hand (outline 9.3.2.2).
        _sieve_lane("the_ticket_names_its_intent_firing", _intent(ticket),
                    code=code, ticket=ticket),
        _sieve_lane("the_ticket_names_its_sorted_door_firing", _sorted(ticket),
                    code=code, ticket=ticket),
        # The fourth lane joined 2026-09-14 (ticket 9adc6fddf185): a decision the build
        # needs is an open question bound to the ticket, and an unanswered one holds the
        # crossing — "until you have all the answers you need" is this lane, not prose.
        _sieve_lane("the_ticket_has_every_answer_it_needs", _answered(ticket),
                    code=code, ticket=ticket),
        # Beside it (ticket 5c1e0a7d93b2): an outcome still awaiting its claim is a judgement
        # the build is owed — the migration leaves one, the cast door never admits one.
        # Since ticket e32a70291ece it also reads each outcome's PROVES key in the sealed proofs.
        _sieve_lane("every_outcome_has_its_claim", outcomes_awaiting_claims(ticket),
                    code=code, ticket=ticket),
        # A fifth lane, the_ticket_was_rehearsed, stood here 2026-09-15 to 2026-11-02 (tickets
        # cf80bdb57205, 5f2e99bff577). It is retired until a learner reads the records (ticket
        # a0b0231dde70, outline 17.6, Akien 2026-11-02): rehearsal is training data for graph
        # trees that judge "buildable as written" without an LLM call, nothing read its 1,721
        # records but this lane, and the passes cost more than building. Its sieve,
        # build_inspector.buildme_rides_the_rehearsal, stays for that learner.
        # The outline lane joined 2026-10-26 (ticket c66b25d122e6, outline 10.3.5.1): the
        # cheapest reader has read the ticket beside the component outline, so a conflict with
        # Akien's picture is a question before it is code.
        _sieve_lane("the_ticket_was_checked_against_the_outline", _outlined(ticket),
                    code=code, ticket=ticket),
    ]


def _entry_gate(ticket: str) -> tuple[str, list[dict]]:
    """A cast ticket crossing forward into BUILDME must name its /intent and /sorted
    firings, owe no answer, carry every outcome's claim and have been read against the
    outline. Until 2026-12-15 it also had to be claimed by a berthed chart chain; that
    lane is retired (ticket bf742e22957d). Returns ``(note, record)`` — the journal's line beside the proof record
    it is RENDERED FROM; raises
    ``EntryGateRed`` — findings complete on the first pass — before anything is
    written.

    Provenance: 2026-07-29, ticket buildme-rides-the-chart — the sail step-0 prose
    refusal ('no berths → run /chart first') retired into physics (Law 4), on
    Akien's word with the stake in numbers (Fable at 64% of usage). Wired at the
    emit-chokepoint because this is the one door; jurisdiction is the crossing's
    own named, cast ticket — an un-cast or unnamed ticket is not gated (v0; the
    stricter require-a-ticket edge is filed on the ticket).
    """
    # ALL checks run, and their findings are reported TOGETHER. Not four gates in
    # sequence: a caller missing a chart, an /intent berth, a /sorted berth AND an answer
    # must learn all four on the first pass, or fixing one only earns the right to be
    # refused for the next (the complete-diagnostic-on-first-pass method, and Law 7
    # at a diagnostic surface). The third addend joined 2026-08-03 (ticket
    # sorted-becomes-a-learning-block).
    record = inspect_entry(ticket)
    note = ("clean — the ticket %r names its /intent firing and its /sorted door firing, "
            "and no open question stands against it; %s"
            % (ticket, ENTRY_GATE._default_note(record)))

    def _red(_record, bad):
        findings = TransitionGate._extract_findings(bad)
        lines = [
            f"  [{f['method']}] {f['about']} (expected: {f['expected']!r}, actual: "
            f"{f['actual']!r}{', ' + json.dumps(f['values'], default=str) if f.get('values') else ''})"
            for f in findings
        ]
        return (
            f"BUILDME crossing refused for cast ticket {ticket!r} — {len(findings)} "
            f"finding(s) across {len(_record)} check(s), all named on this first pass. Skipping "
            "/intent or the "
            "/sorted door is a build error, the same physics that refuses skipping a stage "
            "inside the chain; an open question against the ticket is a decision the build "
            "still owes (answer it: cairn question answer <id> \"his words\"). Nothing was journaled. Fix what is named below, then cross "
            "again:\n" + "\n".join(lines))

    return ENTRY_GATE.run(record, note=note, red_fn=_red)


def inspect_exit(ticket: str, *, history_path: str | None = None) -> list[dict]:
    """THE EXIT GATE'S PROOF RECORD — one lane, the_stones_are_pushed, so the record says by
    name that the durability check RAN on this crossing (ticket c2460ae6c3d1). The chart lane
    that stood beside it is retired (ticket bf742e22957d, below).
    """
    # A chart lane, the_claiming_chart_is_answered, stood first here 2026-07-29 to 2026-12-15
    # (ticket proved-answers-the-chart). Retired by ticket bf742e22957d with the BUILDME chart
    # lane: Akien 2026-12-14, "so we scrap the pieces of process we currently have for those
    # prebuild steps." Its sieve, build_inspector.proved_answers_the_chart, stays.
    return [inspect_durability(ticket, history_path=history_path)[0]]


def inspect_durability(ticket: str, *, history_path: str | None = None) -> list[dict]:
    """THE DURABILITY LANE (ticket c2460ae6c3d1): ``the_stones_are_pushed``, measured by
    ``build_inspector.inspector.crossing_durability`` (ticket 66ee1ffc1ec7)."""
    crossing_durability = _judge("crossing_durability")
    return _inspected("transitions.py::inspect_durability", "crossing_durability",
                      crossing_durability(ticket, history_path=history_path))


def _ledger_durability_refusal(entry: dict) -> None:
    """One JSON line per durability refusal, beside the sail record in instance-space, so
    the WATCHME probe (cairn/tools/base/probes/the_durability_lane_refuses.py) can see the
    first real bite without reading git history. NEVER RAISES: the refusal is the record of
    truth and stands whether or not this convenience lands."""
    try:
        from cairn.tools.base import sail_record
        path = sail_record.instance_home() / "durability_refusals.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, default=str, ensure_ascii=False) + "\n")
    except Exception:
        return


def _exit_gate(ticket: str, *, history_path: str | None = None) -> tuple[str, list[dict]]:
    """A cast ticket crossing forward into PROVED must close over pushed stones (the
    durability lane). Until 2026-12-15 it also had to have ANSWERED the chart that
    claimed it, in a verdict artifact; that lane is retired (ticket bf742e22957d) and
    its sieve stays for a ticket charted by hand. Returns ``(note, record)``
    — the journal's line beside the proof record it is RENDERED FROM;
    raises ``ExitGateRed`` — findings complete on the first pass — before
    anything is written.

    Provenance: 2026-07-29, ticket proved-answers-the-chart — the exit half of the
    loop whose entry half is ``_entry_gate`` above ('agreed and go!', the 64% stake's
    other hand): a voyage is charted at BUILDME and measured at PROVED, both by
    physics. The gate shape-checks the artifact on disk only — it runs no
    instruments and reaches no tree or host, so a netns-sealed crossing gates
    identically to a live one.
    """
    record = inspect_exit(ticket, history_path=history_path)
    durability = next(e for e in record if e["identity"] == "the_stones_are_pushed")
    measured = [r for r in durability["values"]["repos"] if r.get("measured")]
    pushed = ", ".join(f"{r['repo']} ahead={r['ahead_of_upstream']} dirty={r['dirty_paths']}"
                       for r in measured) or "no repo measured"
    note = ("clean — ticket %r closes over pushed stones; stones pushed: %s; %s"
            % (ticket, pushed, EXIT_GATE._default_note(record)))

    def _red(_record, bad):
        findings = TransitionGate._extract_findings(bad)
        lines = [
            f"  [{f['method']}] {f['about']} (expected: {f['expected']!r}, actual: "
            f"{f['actual']!r}{', ' + json.dumps(f['values'], default=str) if f.get('values') else ''})"
            for f in findings
        ]
        heads = []
        if any(e["identity"] == "the_stones_are_pushed" for e in bad):
            _ledger_durability_refusal({"at": datetime.now().isoformat(timespec="seconds"),
                                        "ticket": ticket, "repos": durability["values"]["repos"]})
            heads.append(
                f"PROVED crossing refused: cast ticket {ticket!r} would close over stones that "
                f"exist only on this laptop — {durability['actual']}. A green nobody else can "
                "pull is a green nobody can lean on (Law 8). Push, then cross again:")
        return " AND ".join(heads) + "\n" + "\n".join(lines)

    return EXIT_GATE.run(record, note=note, red_fn=_red)


def _enqueue_verdict(ticket: str) -> str | None:
    """THE DEPOSIT ENQUEUE (ticket the-deposit-rides-the-read, 2026-07-29): an
    exit-gate-clean forward crossing into PROVED files its answering verdict berth
    on chart's append-only pending ledger, so the deposit into the hypothesize tree
    stops being a sail step someone remembers and becomes a CONSEQUENCE of the
    crossing. The tree side is paid at chart.live's next door entry (the read is
    the event — no clock, no daemon); an undeposited verdict is a measurable
    pending entry, never a silent lapse.

    A FILE WRITE ONLY. Coupling this door to the db/embed hosts is exactly what
    build_inspector edge (l) says would break netns sealing, so the crossing writes
    the cheap durable half and never reaches a host: a sealed crossing enqueues
    identically to a live one.

    Keys on the ARTIFACT, never on the gate's clean note: the exit gate is clean
    both when a chart was answered AND when no chart claims the ticket at all, so
    the unclaimed gated-and-clean crossing has no artifact and enqueues nothing
    (returns None). Refusals never reach here, and back-edges are never gated.

    A ledger write that fails propagates LOUDLY (nothing is journaled): a deposit
    obligation that could not be recorded must not be swallowed into a green
    crossing (Law 7).
    """
    # Lazy on purpose, same boot-order law as the gates: the cost lands only at a
    # journaled PROVED entry — an event, never a poll.
    from cairn.tools.chain.verdict_contract import enqueue_verdict as _enqueue

    return _enqueue(ticket)


def inspect_build(history_path: str, ticket: str | None = None) -> list[dict]:
    """THE BUILD GATE'S PROOF RECORD — the guard lane, then the INSPECTOR'S OWN RECORD.

    THIS ONE DOES NOT BUILD LANES, IT CARRIES THEM. build_inspector already emits a proof
    record — one entry per sieve per component, expected 1.0 beside the actual score — and
    re-deriving lanes here would be a second mouth for its question, which is exactly how a
    gate and the sentence it prints come to disagree. So this door adds the ONE check that is
    its own and that the inspector cannot make: that the census could see the address at all.

    The guard lane is the whole reason a ScanRefused is not just re-raised. 'The census
    cannot measure this component' and 'the census measured it and found nothing wrong' are
    the two states a gate must never confuse (Law 8), and before this the second half of that
    distinction lived only in an exception type. Now it is a lane, and when it fails the
    inspector's own lanes are ABSENT rather than green — because they did not run.
    """
    # Lazy on purpose: the rules layer stays import-light for every non-gated transition,
    # and the gate's cost (an AST census) lands only at the rare promotion event — an event,
    # never a poll.
    _inspect = _judge("inspect")
    from cairn.tools.inspect_wire.inspect_wire import InspectRefused

    code = "transitions.py::inspect_build"
    comp_dir = Path(history_path).resolve().parent
    seen = f"the census can measure component {comp_dir.name!r} at {comp_dir}"
    try:
        report = _inspect(root=comp_dir.parent, component=comp_dir.name, ticket=ticket)
    except InspectRefused as refused:
        if refused.raised != "ScanRefused":   # the census's own refusal, carried over the bus
            raise
        e = refused.reason
        return [_lane("the_census_can_measure_the_component",
                      expected=seen, actual=f"the census cannot measure it — {e}",
                      code=code, component=comp_dir.name, address=str(comp_dir),
                      findings=[{"sieve": "census",
                                 "finding": str(e),
                                 "why_it_matters": "a gate that silently inspects nothing "
                                                   "passes everything (Law 8)",
                                 "evidence": {"component": comp_dir.name,
                                              "address": str(comp_dir)}}])]
    return [_lane("the_census_can_measure_the_component", expected=seen, actual=seen,
                  code=code, component=comp_dir.name, address=str(comp_dir),
                  sieves_run=report["sieves_run"])] + list(report["proof_record"])


def _is_human_proved(class_def: dict) -> bool:
    """A class whose prove gate is a QUORUM SIGNATURE GATE is proved by readers, not by a
    tester run (node_classes/concept-piece.json). Read off the class definition, never off
    the class name — a second human-proved class inherits the seat without a roster edit."""
    return str(class_def.get("prove_gate", "")).lstrip().lower().startswith(
        "quorum signature gate")


def _quorum_gate(validation_path: object, class_def: dict) -> tuple[str, list[dict]]:
    """THE BUILD GATE'S SEAT FOR A HUMAN-PROVED NODE. Born 2026-09-05, the day four
    concept-pieces stood at PROVEME:waiting and the first one to try the crossing was
    refused because the census cannot measure prose ('no component directories under
    CairnCommons — wrong root?'). The refusal was honest — a gate that inspects nothing
    passes everything — but it was the WRONG INSTRUMENT: a concept-piece's build is its
    quorum VALIDATION (the class's prove_gate), and the record that proves it is the one
    ``quorum.seal`` appended, read off disk. So this seat asks the census's question in the
    class's own currency: is there a green quorum seal, is it a quorum seal, and where.

    The caller names the validation (``emit(..., validation=<path>)``) the same way it
    names its ticket; the gate reads the file and trusts nothing about it it did not read.
    A hand that types a path to a red seal, a code seal, or no file at all is refused with
    the lane naming which."""
    crossing_quorum = _judge("crossing_quorum")
    want = str(class_def.get("prove_gate", "")).split("—")[0].strip().lower()
    record = _inspected("transitions.py::inspect_quorum", "crossing_quorum",
                        crossing_quorum(validation_path, class_def))
    note = (f"clean — quorum seal read at {validation_path}: "
            f"{(record[0].get('values') or {}).get('caller')!r} signed, "
            f"{(record[0].get('values') or {}).get('notary')!r} recorded")

    def _red(_record, bad):
        return (
            f"PROVEME crossing refused: this node is human-proved ({want}) and the seal "
            f"the crossing names does not prove it — {_record[0]['actual']}. Nothing was "
            "journaled. Seal the piece through cairn.devices.tester.quorum.seal and name the "
            "validation on the crossing (emit(..., validation=<path>)).")

    return BUILD_GATE.run(record, note=note, red_fn=_red)


def written_components(ticket: str | None) -> list[Path]:
    """The components holding the ticket's ``bounds.in`` paths: for each path, the innermost
    directory between it and the repo root that holds an intention+why.json — the rule
    build_inspector's encapsulation_breaches uses for a breach's source, so ``bin/proofs/x.py``
    resolves to ``bin`` although the cairn/ census does not list it (ticket c1c3c0300d5c).
    No ticket, no plan, or a path held by no component contributes nothing; the entry gates
    already refuse a ticket whose plan cannot be read. ``_REPO_ROOT`` is read at call time so
    a proof's patch holds."""
    if not ticket:
        return []
    found = _tf.find_ticket(ticket)
    if found is None:
        return []
    try:
        bounds = _tf.read_ticket(found).get("bounds")
    except (OSError, ValueError):
        return []
    paths = bounds.get("in") if isinstance(bounds, dict) else None
    return _components_holding(paths if isinstance(paths, list) else [], Path(_REPO_ROOT).resolve())


def _components_holding(paths, repo: Path) -> list[Path]:
    """For each repo-relative path, the innermost directory between it and ``repo`` holding an
    intention+why.json, in first-seen order; a path held by no component contributes nothing."""
    out: list[Path] = []
    for p in paths:
        here = (repo / str(p)).resolve()
        if not (str(p).endswith("/") or here.is_dir()):
            here = here.parent
        while here != repo and repo in here.parents:
            if (here / "intention+why.json").is_file():
                if here not in out:
                    out.append(here)
                break
            here = here.parent
    return out


def ticket_proved(tid: str, *, tickets_dir=None) -> bool | None:
    """True when ``tid``'s cursor stands at PROVED, False when it stands anywhere else, None when
    its plan cannot be found or its workflow read (ticket 6e39b0ae47eb)."""
    found = _tf.find_ticket(tid, tickets_dir)
    if found is None:
        return None
    try:
        wf = parse_workflow(_tf.read_ticket(found).get("workflow_and_state") or "")
    except (OSError, ValueError):
        return None
    return wf.path[wf.cursor] == "PROVED"


def _ticket_dropped(tid: str, *, tickets_dir=None) -> bool:
    """True when ``tid``'s merged cursor (plan plus .state.json) stands at DROPPED (ticket
    ea4f2ecc350b). A drop settles that the work is not coming, so its red-first is no one's wait."""
    found = _tf.find_ticket(tid, tickets_dir)
    if found is None:
        return False
    try:
        wf = parse_workflow(_tf.read_ticket(found).get("workflow_and_state") or "")
    except (OSError, ValueError):
        return False
    return wf.path[wf.cursor] == "DROPPED"


def red_first_in_the_way(ticket: str, *, repo=None, tickets_dir=None) -> list[dict]:
    """Every red-first proof of ANOTHER ticket standing where ``ticket`` writes (ticket
    6e39b0ae47eb): ``[{component, proof, ticket}]``, one per (proof, ticket) pair.

    The components are the owner's directory and those holding ``bounds.in``. A proof stands in
    the way when its validation's last verdict is red, its ``PROVES`` names a ticket other than
    ``ticket``, and that ticket is neither PROVED nor DROPPED (ticket ea4f2ecc350b: measured
    2026-12-22, d97eae68962c and a9c0383eaee0 stood DROPPED yet named red inferenceproxy proofs, and
    would park any ticket writing there behind work no one will build; the seal itself stays red).
    A ticket whose plan cannot be found blocks nothing.
    A proof ``ticket`` itself writes (named in its ``bounds.in`` or an outcome's ``writes_to``) is
    never in its way (ticket ab70f1230215): its own build reseals that proof and its PROVED crossing
    reads it again, so it is no block knowable before BUILDME. Measured 2026-12-22: 607be82223f4
    parked behind f942a413f26d on proofs only 607b's deleted teeth redded, a one-way deadlock.
    Measured 2026-12-16: b346504188e2 built and sealed whole, then its PROVED crossing was refused
    on 1ca434d1d73e's red-first proof in a component it writes — a block knowable before BUILDME.
    """
    import json as _json
    from cairn.tools.proof_coverage.proof_coverage import declared
    repo = Path(repo if repo is not None else _REPO_ROOT).resolve()
    found = _tf.find_ticket(ticket, tickets_dir)
    if found is None:
        return []
    try:
        doc = _tf.read_ticket(found)
    except (OSError, ValueError):
        return []
    bounds = doc.get("bounds")
    paths = list(bounds.get("in") or []) if isinstance(bounds, dict) else []
    owning = str(doc.get("owning_intention") or "")
    comps = _components_holding(([owning] if owning else []) + paths, repo)
    writes = list(paths)
    for o in doc.get("outcomes") if isinstance(doc.get("outcomes"), list) else []:
        if isinstance(o, dict) and isinstance(o.get("writes_to"), list):
            writes += [w for w in o["writes_to"] if isinstance(w, str)]
    own = {(repo / w).resolve() for w in writes if w}
    out: list[dict] = []
    for comp in comps:
        vdir = comp / "validations"
        for v in sorted(vdir.glob("*.json")) if vdir.is_dir() else []:
            proof = comp / "proofs" / (v.stem + ".py")
            if not proof.is_file() or proof.resolve() in own:
                continue
            try:
                entries = _json.loads(v.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            last = entries[-1] if isinstance(entries, list) and entries else None
            if not isinstance(last, dict) or last.get("verdict") != "red":
                continue
            for other in sorted(declared(proof)):
                if other == ticket or ticket_proved(other, tickets_dir=tickets_dir) is not False:
                    continue
                if _ticket_dropped(other, tickets_dir=tickets_dir):
                    continue
                out.append({"component": str(comp), "proof": str(proof), "ticket": other})
    return out


def _build_gate(history_path: str, ticket: str | None = None) -> tuple[str, list[dict]]:
    """Run the build_inspector on the component at the crossing's own address; refuse on red.

    The component IS its address: ``history_path`` lives beside the code it voyages for
    (Law 5), so the directory holding it is the component and that directory's parent is the
    tree the census measures it within. Returns ``(note, record)`` — the journal's line
    beside the proof record it is RENDERED FROM, so the crossing's record of truth says the
    gate ran, which sieves it ran, and what each one saw; raises
    ``BuildGateRed`` — findings complete on the first pass — before anything is written.

    Provenance: 2026-07-27, build_inspector's filed edge (a) — 'today CC runs it; the lever
    lands when a PROVEME crossing is refused while the inspector reds.' Wired at the
    emit-chokepoint because emit owns the journal: this is the one door a record of truth
    passes through. (Not because the clearance gate wraps emit — it never has and does not
    now: since 2026-08-10 clearance is a SIBLING SEAT at this same door, scoped to the
    crossing into a rest — ticket emit-refuses-an-uncleared-crossing.)

    EVERY COMPONENT THE TICKET WRITES IS JUDGED, NOT ONLY ITS OWNER (ticket c1c3c0300d5c).
    Measured 2026-11-18: dda0e72b9c67, owned by cairn/tools/scratch, wrote a cross-device
    import into bin/proofs/; this gate inspected scratch alone, encapsulation_holds reds a
    breach only on the row holding it (bin) or the row it lands on (tester), and dda0 crossed
    PROVEME and PROVED green. The red waited for the next bin-owned crossing. So the
    components holding the ticket's ``bounds.in`` paths are inspected beside the owner, each
    finding naming its component; a ticket writing only its owner inspects exactly as before.
    """
    comp_dir = Path(history_path).resolve().parent
    record = inspect_build(history_path, ticket=ticket)
    sieves = (record[0].get("values") or {}).get("sieves_run", [])
    others = [c for c in written_components(ticket) if c != comp_dir]
    for other in others:
        record = record + inspect_build(str(other / "history.json"), ticket=ticket)
    if others:
        names = ", ".join([comp_dir.name] + [o.name for o in others])
        note = (f"clean — build_inspector ran {len(sieves)} sieves over {names} (the owner and "
                f"every component the ticket's bounds.in writes), and {len(record)} check(s) "
                "are proved on this crossing")
    else:
        note = (f"clean — build_inspector ran {len(sieves)} sieves over {comp_dir.name}, and "
                f"{len(record)} check(s) are proved on this crossing")

    def _red(_record, bad):
        if not gate.passed(_record[0]):
            return (
                f"PROVEME crossing refused: the census cannot measure component "
                f"{comp_dir.name!r} at {comp_dir} — {_record[0]['actual']} A gate that silently "
                "inspects nothing passes everything (Law 8), so an uninspectable address is "
                "refused, not waved through. Disposition: make the component census-visible "
                "(grow the census — the learning device's move: new blindness, new scan), or "
                "re-home its history beside measurable code.")
        findings = TransitionGate._extract_findings(bad)
        lines = [
            f"  [{f['method']}] {(str(f.get('component')) + ': ') if others else ''}{f['about']} "
            f"(expected: {f['expected']!r}, actual: "
            f"{f['actual']!r}{', ' + json.dumps(f['values'], default=str) if f.get('values') else ''})"
            for f in findings
        ]
        who = (f"component {comp_dir.name!r}" if not others else
               "components " + ", ".join(repr(n) for n in dict.fromkeys(
                   str(f.get("component")) for f in findings))
               + f" (inspected beside the owner {comp_dir.name!r}: the ticket writes them)")
        return (
            f"PROVEME crossing refused: {who} reds the build_inspector "
            f"({len(findings)} finding(s) across {len(_record)} check(s)) — nothing enters "
            "proven-space past a red gate (Law 8). Nothing was journaled. Fix the findings or "
            "kick back to BUILDME; every finding is complete here, no re-run needed:\n"
            + "\n".join(lines))

    return BUILD_GATE.run(record, note=note, red_fn=_red)


def _render_at(wf: Workflow, idx: int, phase: str | None) -> str:
    """Render with the cursor at ``idx`` carrying ``phase`` (None = bare). The one string
    assembler — ``render`` (a crossing) and ``pickup`` (a phase advance in place) both come
    through here, so the two doors cannot drift apart on what a cursor looks like."""
    states = []
    for k, s in enumerate(wf.path):
        obj = wf.objects[k] if k < len(wf.objects) else None
        tok = f"{s}({obj})" if obj else s
        if k == idx:
            states.append(f"[{tok}:{phase}]" if phase else f"[{tok}]")
        else:
            states.append(tok)
    return f"{wf.node_class}@{wf.version}: " + " -> ".join(states)


def render(wf: Workflow, target: str) -> str:
    """Render the workflow string with the cursor moved to ``target`` (the new instance state).
    Objects ride back out verbatim — the string is the record, so a round-trip that dropped
    ``WATCHME(x)`` down to ``WATCHME`` would erase the obligation while looking like a move.

    ARRIVAL STAMPS THE PHASE (ruled 2026-08-07): landing on a summons renders it
    ``[X:waiting]`` — the summons is out and nobody has picked it up, and the ticket shows
    that without anyone remembering to write it. Landing on a rest or terminal renders bare.
    The departed state loses any phase it carried: only the cursor has a pickup in flight.

    A DISPOSITION TARGET is appended after the backbone — the ticket's full path is preserved
    (readable) and the cursor at the terminal says 'done, by this exit'. No phase (a
    disposition summons nobody)."""
    target = canon_target(wf, target)
    idx = resolve_target(wf, target)
    if idx >= len(wf.path):
        states = []
        for k, s in enumerate(wf.path):
            obj = wf.objects[k] if k < len(wf.objects) else None
            tok = f"{s}({obj})" if obj else s
            states.append(tok)
        states.append(f"[{target}]")
        return f"{wf.node_class}@{wf.version}: " + " -> ".join(states)
    return _render_at(wf, idx, "waiting" if is_summons(wf.path[idx]) else None)


def emit(
    workflow_str: str,
    target: str,
    *,
    history_path: str | None = None,
    state_path: str | None = None,
    node_class_root: Path | str = _NODE_CLASSES,
    write_fixme: bool = True,
    **journal_extra,
) -> str:
    """The chokepoint: validate the transition (RULES), then journal the crossing (TRUTH),
    then return the new workflow string. Refuses the illegal before any record is written.

    If ``history_path``/``state_path`` are given, the crossing appends through the projector's
    single write-door — append-only, cursor bounded, no in-place edit (Law 7). A back-edge
    carries its ``severity`` (how far back); routing very-wrong kick-backs to the ask-Akien
    escalation is a filed edge, not this rung.

    AUTHORITY (WHO MAY) IS STILL NOT DECIDED HERE, and that line did not move on 2026-08-10.
    What landed then (ticket emit-refuses-an-uncleared-crossing) is the CLEARANCE GATE — the
    sixth seat below — which reads a RECORD rather than a right: a forward crossing into a
    REST must carry the witness ``clearance.clear (codemother/machines/clearance)`` stamps, and this door
    re-reads the Law 8 half of that witness against the world. Whether the named actor MAY
    is Law 6, it is harbor_master's, and base computes it nowhere. So the honest shape is
    two rungs at one door, not one rung doing two jobs.

    For a year this docstring said 'the harbor's clearance gate wrapping this call', present
    tense, while nothing wrapped anything: measured 2026-08-05, of 229 records across 21
    component histories, 146 were emit-shaped and ZERO carried ``cleared_by``. It still does
    not wrap this call — it is a seat AT it, and only for the crossing into a rest.

    A journaled back-edge into a repair summons that names a ticket also writes that ticket's
    ``fixme`` list from ``missing`` (ticket 44cc43080f93), after the journal. ``write_fixme``
    is never journaled; False is for a caller that writes its own list in the same act —
    clearance, whose entries carry the lack kinds.
    """
    wf = parse_workflow(workflow_str)
    class_def = load_class_def(wf.node_class, root=node_class_root)
    target = canon_target(wf, target, class_def)   # a stage token is a system word
    # A REPAIR SUMMONS IS ENTERED BY WRITING IT IN (ticket 72d2f79daf0a). FIXME is not on the
    # backbone, so a ticket that has never been sent back has no FIXME to retreat to: the
    # first back-edge rewrites the path with FIXME immediately before its anchor (the cursor
    # shifts by one) and is then an ordinary, ungated back-edge. Entering it must say what
    # the design lacks — the list is the work FIXME holds open.
    repair = _registered_workflow(class_def, wf.version).get("repair_summons", {})
    target = canon(target, list(repair)) or target
    if target in repair and target not in wf.path:
        a = wf.path.index(repair[target])
        if wf.cursor < a:
            raise IllegalTransition(f"{target} is entered from {repair[target]} or later")
        objs = tuple(wf.objects) + (None,) * (len(wf.path) - len(wf.objects))
        wf = dataclasses.replace(wf, path=wf.path[:a] + (target,) + wf.path[a:],
                                 objects=objs[:a] + (None,) + objs[a:], cursor=wf.cursor + 1)
    kick_back = target in repair and resolve_target(wf, target) < wf.cursor
    if kick_back:
        missing = journal_extra.get("missing")
        if not (isinstance(missing, list) and missing
                and all(isinstance(m, str) and m.strip() for m in missing)):
            raise IllegalTransition(
                f"entering {target} needs missing=[...] — the list of what the design lacks")
    # THE RULES RUNG ALWAYS RUNS, so every journaled crossing carries at least its three
    # lanes: NO EMPTY ANYWHERE (Akien, 2026-08-13). `proved` accumulates every lane every
    # seat below ran, and `checks_proved` is its length — so a gate that stops running makes
    # a crossing's record SHORTER, which is readable, rather than cleaner, which is not.
    proved: list[dict] = list(validate_transition(wf, target, class_def=class_def))
    new_str = render(wf, target)
    if history_path and state_path:
        # THE ON-MAIN SEAT (ticket 7ba0135fc1ac) runs FIRST and in every direction, dispositions
        # included: a record journaled off main strands on a branch whatever kind it is.
        proved += _on_main_gate(Path(history_path).resolve().parent)
        target_idx = resolve_target(wf, target)
        # DISPOSITION — terminal exit, no gates. A disposition is an ejection from the
        # workflow, not a completion: it bypasses every gate (build, entry, exit, clearance,
        # emission, demo) because the work is being abandoned/replaced/retired, not finished.
        # The record carries direction='disposition' so a reader distinguishes it from
        # forward/back without inspecting the target token.
        if is_disposition(target, class_def):
            record = {
                "from": wf.here,
                "to": target,
                "standing": target,
                "workflow": new_str,
                "direction": "disposition",
                "entry_gate": "not_applicable",
                "proved": proved,
                "checks_proved": len(proved),
                **journal_extra,
            }
            record["fingerprint"] = _crossing_fingerprint(record)
            projector.append_entry(history_path, state_path, record)
            return new_str
        # THE BUILD GATE: crossing the PROVEME summons forward runs the build_inspector on
        # the component at this crossing's address; a red refuses BEFORE anything is written
        # (a refused move leaves no partial record). Back-edges retreat ungated.
        gate_note = None
        if wf.here == "PROVEME" and target_idx > wf.cursor:
            if _is_human_proved(class_def):
                gate_note, _rec = _quorum_gate(journal_extra.get("validation"), class_def)
            else:
                gate_note, _rec = _build_gate(history_path, ticket=journal_extra.get("ticket"))
            proved += _rec
        # THE ENTRY GATE: crossing forward INTO the BUILDME summons requires a named,
        # CAST ticket — or the crossing's own component on the explicit exempt
        # roster — else it refuses BEFORE anything is written (ticket
        # a-voyage-names-its-ticket, 2026-07-29; retires charter edge (k)'s v0
        # opt-in jurisdiction). A named, cast ticket then requires a berthed chart
        # chain claiming it, same as before this stone. Back-edges into BUILDME
        # retreat ungated (never subject to either check).
        # THE CLEARANCE GATE (ticket emit-refuses-an-uncleared-crossing, 2026-08-10): a
        # forward crossing into a REST — a state the grammar says summons nobody, i.e. the
        # move that ENTERS proven-space — must carry the witness the harbor's clearance
        # gate stamps, or the crossing's component must be on the explicit clearance
        # roster. Refuses BEFORE anything is written. Keyed off ``is_summons`` rather than
        # off the token "PROVED" deliberately: the demanded set is a rule about the shape
        # of the crossing, derived from the same grammar the rest of this module derives
        # from, so a class whose rest is named something else inherits it for free and no
        # component list is ever consulted. Back-edges retreat ungated, like every sibling
        # gate here — trapping a boat at the state it must be able to return to would make
        # a kick-back impossible, which is the motion a red is supposed to produce.
        # This gate reads a RECORD, never a right: who-may is Law 6 and stays at
        # harbor_master's door (see ``ClearanceRequiredRed``).
        #
        # IT SITS LAST AMONG THE GATES — below the emission gate, above the deposit
        # enqueue — and the position is load-bearing twice over. Below, because the four
        # gates above it ask whether THE WORK IS DONE and this one asks whether the
        # finished work came through the harbor's door; in the voyage that order is the
        # real sequence of events (build it, prove it, emit the watch, then get the
        # crossing cleared), so a caller who is wrong about both hears about the work
        # first, which is the half they can act on. Above the enqueue, because the
        # enqueue is the one thing in this function that touches the world before the
        # record is written: every gate must refuse upstream of it or a refused crossing
        # would leave a deposit owed for a voyage that never closed.
        entry_note = None
        # THE FIXME GATE (ticket 72d2f79daf0a): a forward crossing out of a repair summons
        # reads the ticket off disk and refuses while any entry of its ``fixme`` list is
        # unanswered — BEFORE the BUILDME entry gate, so the design's own gap is named first.
        fixme_note = None
        if wf.here in repair and target_idx > wf.cursor:
            fixme_note, _rec = _fixme_gate(journal_extra.get("ticket"), history_path=history_path)
            proved += _rec
        if target == "BUILDME" and target_idx > wf.cursor:
            _ticket = journal_extra.get("ticket")
            _exempt, _rec = _require_named_ticket("BUILDME", _ticket, history_path=history_path)
            proved += _rec
            if _exempt is not None:
                entry_note = _exempt
            else:
                entry_note, _rec = _entry_gate(_ticket)
                proved += _rec
        elif wf.here == "BUILDME" and target_idx > wf.cursor:
            _ticket = journal_extra.get("ticket")
            if _ticket is not None:
                entry_note, _rec = _entry_gate(_ticket)
                proved += _rec
            else:
                entry_note = "not_checked"
        # THE PROOF-NAMED SEAT (ticket 7203db7f151e, 2026-09-17): a cast ticket's forward
        # crossing INTO PROVEME must name a proof — on this crossing or on one since its
        # latest forward BUILDME — else it refuses BEFORE anything is written. It sits BELOW
        # the entry gate's re-run at this same crossing: the entry gate asks whether the
        # build was CHARTED and this asks whether it is PROVEN, and in the voyage the chart
        # comes first, so a builder wrong about both hears the earlier obligation first.
        # Ticketless crossings are not builds (the entry gate's v0 jurisdiction) and record
        # ``not_checked`` with no lane; back-edges retreat ungated like every sibling seat.
        proof_note = None
        if target == "PROVEME" and target_idx > wf.cursor:
            _ticket = journal_extra.get("ticket")
            if _ticket is not None:
                proof_note, _rec = _proof_named_gate(_ticket, journal_extra)
                proved += _rec
            else:
                proof_note = "not_checked"
        # THE CLEAN-TREE SEAT (ticket 11cd253f10bc, rulings 8t/8w/F11/8x): a journaled forward
        # crossing INTO PROVEME refuses while the repo holding the component, or its sibling
        # CairnCommons, carries uncommitted changes — proving starts here, and a proof run over
        # dirt measures code no commit holds. Ticketless crossings are gated too: the dirt is
        # in the tree whoever crosses. Back-edges retreat ungated like every sibling seat.
        tree_note = None
        if target == "PROVEME" and target_idx > wf.cursor:
            tree_note, _rec = _clean_tree_gate(Path(history_path).resolve().parent,
                                               ticket=journal_extra.get("ticket"))
            proved += _rec
        # THE EXIT GATE: crossing forward INTO PROVED requires a named, CAST ticket
        # — or the crossing's own component on the explicit exempt roster — else it
        # refuses BEFORE anything is written (ticket a-voyage-names-its-ticket,
        # 2026-07-29; retires charter edge (k)'s v0 opt-in jurisdiction). A named,
        # cast ticket then requires the claiming chart ANSWERED (verdict artifact
        # complete and passing), same as before this stone. Back-edges retreat
        # ungated (never subject to either check).
        exit_note = None
        # THE EMISSION GATE (ticket watchme-emits-a-probe, 2026-07-30): crossing
        # FORWARD out of a WATCHME the node carried requires that the watch actually
        # EMITTED — its ticket carries a spec for this object, and the probe that spec
        # promised is berthed and armed. Refuses before anything is written. THE FIFTH
        # SEAT, and the first at a FREE summons: the other four sit at fixed backbone
        # crossings, so 'mandatory to satisfy ONCE CARRIED' needed its own seat rather
        # than a clause on someone else's. Back-edges INTO a WATCHME retreat ungated —
        # re-arming a failed watch is the owner's act (Law 6), and gating the retreat
        # would trap the boat at the one state it must be able to return to.
        emission_note = None
        if wf.here == "WATCHME" and target_idx > wf.cursor:
            emission_note, _rec = _emission_gate(wf.here_object, journal_extra.get("ticket"))
            proved += _rec
        # THE DEPOSIT ENQUEUE: an exit-gate-CLEAN crossing files its answering
        # verdict berth on chart's pending ledger before the record is written, so
        # the crossing's own journal names the deposit it owes (ticket
        # the-deposit-rides-the-read). Nothing is enqueued for an exempt crossing
        # (it names no ticket), for an unclaimed one (no artifact exists), or for
        # a refusal (the gate raises above this line).
        enqueued = None
        _exempt = None
        if target == "PROVED" and target_idx > wf.cursor:
            _ticket = journal_extra.get("ticket")
            _exempt, _rec = _require_named_ticket(target, _ticket, history_path=history_path)
            proved += _rec
            if _exempt is not None:
                exit_note = _exempt
            else:
                exit_note, _rec = _exit_gate(_ticket, history_path=history_path)
                proved += _rec
        clearance_note = None
        if not is_summons(target) and target_idx > wf.cursor:
            clearance_note, _rec = _require_clearance(target, journal_extra,
                                                      history_path=history_path)
            proved += _rec
        # THE DEMO GATE (ticket demo-gate, 2026-07-26; resolved 2026-08-20): a
        # forward crossing into PROVED on a ticket carrying ``"demo": true`` must
        # carry a DEMO validation — a quorum seal where Akien watched and approved.
        # The SEVENTH SEAT, and the first per-node gate: it fires only when the
        # ticket asks for it, which is Akien choosing at /sorted what he wants to
        # watch work. Sits after clearance (authority check) and before the deposit
        # enqueue (the last world-touching act before the record is written).
        demo_note = None
        if target == "PROVED" and target_idx > wf.cursor and _exempt is None:
            _ticket = journal_extra.get("ticket")
            if _ticket:
                demo_note, _rec = _require_demo(_ticket, journal_extra)
                proved += _rec
        if target == "PROVED" and target_idx > wf.cursor and _exempt is None:
            enqueued = _enqueue_verdict(journal_extra.get("ticket"))
        cert_rel = _certify_crossing(target, target_idx > wf.cursor, journal_extra.get("ticket"),
                                     history_path, proved)
        record = {
            "from": wf.here,
            "to": target,
            # WHERE THE BOAT NOW STANDS. Derived here, not asked of every caller: this
            # function is the one place that knows the crossing landed, and ``standing``
            # is the field a component's readers (harbor_master's register reads
            # ``project(history).cursor["standing"]``) turn into a berth. A caller may
            # override it with a richer line through ``journal_extra`` — the spread below
            # sits after this key deliberately — but it can no longer be forgotten.
            #
            # Found by the append door's shape gate, 2026-07-25, BEFORE this emitter had
            # ever written to a live history: every emit-shaped record on disk was zero.
            # That is the whole argument for the gate — the same fault as the trouble it
            # closes, caught while it was still cheap instead of permanent (Law 7).
            "standing": target,
            "workflow": new_str,
            "direction": "back" if target_idx < wf.cursor else "forward",
            **({"severity": wf.cursor - target_idx} if target_idx < wf.cursor else {}),
            # The record of truth says the gate ran: a PROVEME exit journals what the
            # build_inspector saw, so a promotion's evidence travels with the crossing.
            **({"build_gate": gate_note} if gate_note else {}),
            # ALWAYS PRESENT (ticket the-buildme-gates-guard-a-crossing-not-a-state):
            # "not_applicable" when no build-relevant crossing, else the gate's note.
            "entry_gate": entry_note if entry_note is not None else "not_applicable",
            # The record of truth says the FIXME gate ran: every entry the design lacked
            # was answered before the ticket left design for the build.
            **({"fixme_gate": fixme_note} if fixme_note else {}),
            # The record of truth says the proof-named seat ran: a forward PROVEME entry
            # journals which proof stands behind the build, or that no ticket asked.
            **({"proof_gate": proof_note} if proof_note else {}),
            # The record of truth says the clean-tree seat ran: a journaled PROVEME entry
            # records that both trees were committed when proving began.
            **({"tree_gate": tree_note} if tree_note else {}),
            # The record of truth says the exit gate ran: a gated PROVED entry
            # journals that the chart's claims were answered before the close.
            **({"exit_gate": exit_note} if exit_note else {}),
            # The record of truth says the clearance gate ran: a crossing into a rest
            # journals WHICH proof the authority rung leaned on and when it was sealed —
            # or, for an exempt crossing, that it was exempt and by which roster. An
            # exemption that passed silently would be strictly weaker than the ticket
            # roster standing beside it, and it is how this trouble stayed invisible for
            # the whole recorded life of the system.
            **({"clearance_gate": clearance_note} if clearance_note else {}),
            # The record of truth says the demo gate ran: a DEMO-flagged ticket's
            # PROVED crossing journals that Akien watched and approved, with the
            # seal date. A ticket with no demo flag journals nothing — the gate
            # did not fire, and a record that says it did would be fabricated.
            **({"demo_gate": demo_note} if demo_note else {}),
            # The record of truth says the emission gate ran: a gated WATCHME exit
            # journals WHICH probe answered for the watch, so a year later the record
            # names the berth rather than asserting that something was learned.
            **({"emission_gate": emission_note} if emission_note else {}),
            # The record of truth says the deposit was filed: a gated PROVED entry
            # that answered a chart names the berth now standing on chart's pending
            # ledger, so the obligation and the crossing share an address (Law 5).
            **({"deposit_enqueued": enqueued} if enqueued else {}),
            # EVERYTHING ALWAYS PROVED AND LISTING WHAT IT PROVED (Akien, 2026-08-13).
            # Every lane every seat ran on this crossing, expected beside actual, PASSES
            # INCLUDED — the half the ``*_gate`` notes above throw away, and the half that
            # lets a reader backtrack a crossing a year later without re-running anything.
            # Never empty: the rules rung always contributes. ``checks_proved`` is derived
            # from the list rather than counted beside it, so the two cannot disagree.
            "proved": proved,
            "checks_proved": len(proved),
            # THE CERTIFICATE THE CROSSING STANDS ON (ticket 7c41e2b09d5a): the gate entered
            # certified the list above before this record existed, and the record names it.
            **({"certificate": cert_rel} if cert_rel else {}),
            **journal_extra,
        }
        record["fingerprint"] = _crossing_fingerprint(record)
        projector.append_entry(history_path, state_path, record)
        # The certification is heard here, after the journal (ticket 32f500e517d7): the gate
        # entered fires its probes as personal bus envelopes. This answers both whys of
        # 48519f4789b1 D14, which removed the old harbor_master post: the post goes through
        # the one bus process (RemoteBus), never a private ring nothing flushes; and it comes
        # after the record of truth, inside a catch-all, for class-space crossings only, so a
        # dead socket cannot touch a verdict and no proof's temp crossing reaches the bus.
        try:
            from cairn.tools.base import gate_probes
            gate_probes.fire_crossing(record, history_path, journal_extra.get("ticket"))
        except Exception as exc:  # noqa: BLE001 — the post never gates (D5)
            print(f"emit: certification notice for {journal_extra.get('ticket')} failed: "
                  f"{type(exc).__name__}: {exc}", file=sys.stderr)
        if kick_back and write_fixme and journal_extra.get("ticket"):
            _write_fixme(str(journal_extra["ticket"]), journal_extra["missing"], target)
    _stamp_sail(journal_extra.get("ticket"), new_str)
    return new_str


def _write_fixme(ticket: str, missing: list[str], target: str) -> None:
    """A HAND KICK-BACK WRITES THE LIST THE FIXME GATE READS (ticket 44cc43080f93).

    Until this, only clearance wrote a ticket's ``fixme``; a hand ``emit(..., "FIXME",
    missing=[...])`` journaled the list and left the ticket without one, so the crossing back
    out refused for a reason nobody had written (measured 2026-10-29 on 7a31059daa23). The
    list REPLACES the old one, numbered from 1, because the gate reads entries 1..N against
    answers dated after the latest kick-back. Never raises: the journal entry above is the
    record of truth (Law 7), so an unresolvable ticket or a failed write is said on stderr.
    """
    found = _tf.find_ticket(ticket)
    if found is None:
        print(f"emit: {ticket} entered {target} but did not resolve to one ticket file, so its "
              "fixme list was not written", file=sys.stderr)
        return
    try:
        doc = _tf.read_ticket(found)
        doc["fixme"] = [{"n": i, "kind": "hand_kickback", "missing": m}
                        for i, m in enumerate(missing, 1)]
        # Through codemother's commons machine (ticket a624b1c9c844, outline 9.4.15); imported
        # here, so the module's import closure stays off the bus.
        from cairn.devices.codemother.tools.commons_client.client import write_all
        write_all(_tf.rewrite_writes(found, doc, verb="cast"),
                  f"{ticket}: hand kick-back into {target} — {len(missing)} missing")
    except Exception as exc:  # noqa: BLE001 — see the docstring
        print(f"emit: {ticket} entered {target} but its fixme write failed: "
              f"{type(exc).__name__}: {exc}", file=sys.stderr)


def _certify_crossing(target: str, forward: bool, ticket: object, history_path: str | None,
                      proved: list[dict]) -> str | None:
    """The gate the crossing enters certifies what its seats measured (ticket 7c41e2b09d5a).

    Fires for a forward crossing that names a ticket, enters a gate (gate_probes.gate_for) and
    is journaled under the door's cairn root; returns the certificate's commons-relative path,
    or None when it does not fire. A certificate that cannot be written or does not verify
    refuses the crossing (CertificateRed) before anything is journaled."""
    if not (forward and ticket and history_path):
        return None
    from cairn.tools.artifact import artifact as door
    from cairn.tools.base import gate_probes
    from cairn.tools.base.gate_class import TransitionGate, verify_certificate
    gate_name = gate_probes.gate_for(target)
    if gate_name is None:
        return None
    try:
        Path(history_path).resolve().relative_to(Path(door.roots()["cairn"]).resolve())
    except ValueError:
        return None
    path = TransitionGate(gate_name, exception_class=CertificateRed).certify(
        proved, ticket=str(ticket), target=target)
    faults = verify_certificate(path)
    if faults:
        raise CertificateRed("certificate %s does not verify: %s" % (path, "; ".join(faults)), [])
    return Path(path).resolve().relative_to(Path(door.roots()["CairnCommons"]).resolve()).as_posix()


def _stamp_sail(ticket: object, new_str: str) -> None:
    """THE CALLER BY CONSTRUCTION for the derived ``in-process`` phase (2026-09-08).

    A ticket-carrying crossing IS the evidence that a hand is on that ticket, so the sail
    record is refreshed here rather than at a door someone must remember to call. That
    choice was made against a measurement, not a preference: ``pickup()`` — the door built
    for exactly this in August 2026 — has thirteen journaled records, all from a four-day
    window, and NO caller anywhere in the live system. Hanging the record on a second
    discipline would have reproduced that shape exactly. Every voyage already rides emit.

    A crossing INTO a terminal clears the record: the voyage is over, and the phase must not
    survive it.

    NEVER RAISES AND NEVER GATES. Deriving a phase is a convenience; a crossing is a record
    of truth (Law 7). If instance-space is unreachable the crossing still stands."""
    if not isinstance(ticket, str) or not ticket.strip():
        return
    try:
        from cairn.tools.base import sail_record
        if is_terminal(parse_workflow(new_str).here):
            sail_record.clear_sail()
        else:
            sail_record.write_sail(ticket.strip())
    except Exception:
        return


def pickup(
    workflow_str: str,
    *,
    actor: str,
    history_path: str | None = None,
    state_path: str | None = None,
    **journal_extra,
) -> str:
    """The pickup door — ``emit``'s sibling for the act that is NOT a crossing (ruled
    2026-08-07, the-ticket-is-the-source-period). A summons goes out ``[X:waiting]``; the
    peer who takes it up comes through HERE, and the act is journaled (who, when — the
    append door stamps ``at``).

    THE ORIGINAL CLAUSE, KEPT BECAUSE IT WAS LOAD-BEARING AND IS NOW SUPERSEDED:
    *"The ticket is the source, period: nobody derives 'is anyone on this?' from a side
    channel."* Superseded 2026-09-08 by ruling
    ``2026-09-08-a-fleet-of-one-reshapes-the-pickup-phase`` — narrowed, not overturned, and
    Akien's word on it was "exactly so". The clause was written for a fleet of MANY, where
    "is anyone on this?" is a question about somebody else and a side channel would mean one
    actor holding private knowledge of another. The fleet is one. With one hand the live
    session IS the same hand, so reading the session is not a side channel about a peer —
    it is the hand reading itself. What replaces it is stronger than what it asked for:
    ``in-process`` is now DERIVED (``cairn.tools.base.sail_record``) rather than stored,
    because a stored one is a claim on a git-tracked file that outlives the process it
    describes. The rest of the ruling stands untouched — the ticket is still the source for
    every phase a hand writes.

    SO THIS DOOR NO LONGER STAMPS THE STRING. It journals the act and returns the workflow
    unchanged; the phase a reader sees comes from the live record. A pickup that leaves no
    record did not happen (Law 3), and now the record is the whole act.

    Refusals, before anything is written: a rest or terminal (nothing summoned, nothing to
    pick up) and a doubled pickup on a string that already reads in-process (a derived
    render handed back in). A bare summons cursor — the legacy corpus, arrived before phases
    existed — IS picked up.

    ``actor`` is a recorded claim, not an authenticated identity — authenticating it is the
    clearance gate's rung (a named open edge in the definition), not this door's.

    A forward crossing straight from ``:waiting`` stays legal at ``emit`` — today one hand
    summons, picks up, and crosses (single-actor collapse); making pickup a crossing
    precondition is a named future dial, not this door."""
    wf = parse_workflow(workflow_str)
    if not is_summons(wf.here):
        raise IllegalTransition(
            f"pickup refused: {wf.here!r} is a rest or terminal — it summons nobody, so "
            "there is no pickup. Nothing was journaled.")
    if wf.phase == "in-process":
        raise IllegalTransition(
            f"pickup refused: {wf.here!r} is already in-process — a doubled pickup would "
            "overwrite the hand already on the ticket. Nothing was journaled.")
    # NOT _render_at(..., "in-process") any more — see the supersession above. The string
    # is returned as it stands, so a pickup can never write a claim that outlives its hand.
    new_str = workflow_str
    if history_path and state_path:
        record = {
            "act": "pickup",
            "actor": actor,
            # Not a crossing — the boat stands where it stood; ``standing`` is required by
            # the append door's shape gate and stays the same state.
            "standing": wf.here,
            "workflow": new_str,
            **journal_extra,
        }
        projector.append_entry(history_path, state_path, record)
    return new_str


# ── THE RELEASE CONTRACT (2026-09-08) ────────────────────────────────────────────────────
# Ruling 2026-09-08-a-fleet-of-one-reshapes-the-pickup-phase. A phase that says WHY a ticket
# is not moving is only worth the slot if the why is CHECKABLE, and Akien set the bar at the
# cast: "nothing passes a gate with prose. an inspector will not allow it. not only has to
# have a field, but valid data to the limits of detection of deterministic code." So each of
# queued/hold/blocked names a referent this module RESOLVES against the world, and the lacks
# are named APART — "invalid" tells a caller nothing about which of three things is wrong,
# and a refusal a caller cannot act on is a refusal that gets plastered over (Law 7).

_QUESTIONS = _REPO_ROOT.parent / "CairnCommons" / "questions"


def _trouble_folders() -> tuple[Path, Path]:
    """The trouble store's top and its cleared/, as the trouble device names them (ticket
    4ddc9df3369e). Asked at call time: this module loads before any device does."""
    from cairn.devices.trouble.tools.store.store import store_root
    root = store_root()
    return (root, root / "cleared")


def _find_in(folder: Path, name: str) -> Path | None:
    """Resolve a bare id or slug inside a commons folder, matching _find_ticket's shapes."""
    if not folder.is_dir():
        return None
    for pattern in (f"{name}.json", f"{name}.md", f"*-{name}.json", f"{name}-*.json",
                    f"*-{name}.md", f"{name}-*.md"):
        hits = [p for p in folder.glob(pattern) if p.is_file()]
        if len(hits) == 1:
            return hits[0]
    return None


def _find_path(ref: str) -> Path | None:
    """A release may name a plain address. Absolute or ~ is taken as given; a relative one is
    tried against the code root and then the commons — the same two roots ``_ref_exists`` in
    the chain grammar tries, so a release and a chart ref resolve the same way."""
    cand = Path(os.path.expanduser(ref))
    if cand.is_absolute():
        return cand if cand.exists() else None
    for base in (_REPO_ROOT, _REPO_ROOT.parent / "CairnCommons"):
        if (base / ref).exists():
            return base / ref
    return None


def resolve_release(ref: str, *, as_ticket: bool = False) -> tuple[str | None, str | None]:
    """Resolve a release referent to ``(kind, address)``, or ``(None, None)`` if the world
    does not hold it. ``as_ticket`` narrows to the ticket corpus — what ``queued`` needs,
    because self-clearing is only computable against something with a workflow cursor."""
    if not isinstance(ref, str) or not ref.strip():
        return (None, None)
    ref = ref.strip()
    hit = _find_ticket(ref)
    if hit is not None:
        return ("ticket", str(hit))
    if as_ticket:
        return (None, None)
    for kind, folder in (("question", _QUESTIONS),
                         *(("trouble", f) for f in _trouble_folders())):
        hit = _find_in(folder, ref)
        if hit is not None:
            return (kind, str(hit))
    hit = _find_path(ref)
    if hit is not None:
        return ("path", str(hit))
    return (None, None)


def _ticket_standing(path: str) -> str | None:
    """The state a ticket's own cursor stands at, or None if it cannot be read. Unreadable is
    NOT terminal: a ticket we cannot parse must never silently red a queue that may be sound
    (Law 7 — a lack is reported as a lack, never collapsed into a verdict)."""
    try:
        doc = _read_ticket(path)          # the cursor is a state key (284798998ab0)
        return parse_workflow(doc["workflow_and_state"]).here
    except Exception:
        return None


def release_lack(phase: str | None, release: object) -> str | None:
    """The deterministic predicate behind the release contract: ``None`` when the pair is
    sound, else THE NAME OF THE ONE LACK. Three lacks, kept apart on purpose:

    1. **absent** — the phase claims a reason and names nothing.
    2. **unresolvable** — it names something the world does not hold.
    3. **stale queued** — it names a ticket that already reached a terminal, so the
       dependency it waits on is DONE. This is what makes ``queued`` self-clearing: the
       label cannot outlive its reason without the grammar saying so.

    ``waiting`` needs no release (it is the default), ``in-process`` has none to give (it is
    derived), and a bare cursor is the legacy corpus and is sound by construction."""
    if phase not in _RELEASE_PHASES:
        return None
    if not isinstance(release, str) or not release.strip():
        return (f"phase {phase!r} carries no release — a phase that says why a ticket is not "
                f"moving must NAME what would move it (queued: the ticket it waits on; "
                f"blocked: the question or trouble; hold: the condition that ends it), as a "
                f"field deterministic code can resolve, never as prose")
    ref = release.strip()
    if phase == "queued":
        kind, addr = resolve_release(ref, as_ticket=True)
        if kind is None:
            return (f"phase 'queued' names release {ref!r}, which does not resolve to a "
                    f"ticket in {_tf._TICKETS} — queued means another TICKET must finish first, "
                    f"and self-clearing is only computable against something that has a "
                    f"workflow cursor to reach a terminal")
        standing = _ticket_standing(addr)
        if standing is not None and is_terminal(standing):
            return (f"phase 'queued' is STALE: the ticket it names ({ref}) already reached "
                    f"{standing!r}, so the dependency it waits on is done. Clear the queue — "
                    f"the label cannot outlive its reason")
        return None
    kind, addr = resolve_release(ref)
    if kind is None:
        return (f"phase {phase!r} names release {ref!r}, which the world does not hold — it "
                f"resolves as no ticket, question, trouble or path. A plausible sentence "
                f"pointing at nothing checkable is the hollow pass this contract exists to "
                f"refuse (done is verified in the world, never in the record)")
    return None


# ---------------------------------------------------------------------------
# THE TICKET WRITE DOOR (ticket 9e7867aa1056, 2026-09-08)
#
# WHY THIS EXISTS AT ALL. ``set_phase`` below journals the act it performs through
# ``projector.append_entry`` into a COMPONENT's history/state pair — but a ticket is not a
# component, and no component owns a ticket's phase. Measured 2026-09-08: nothing in the
# live system wrote a ticket file at all (grep for ``write_text``/``open(...,'w')``/
# ``json.dump`` against the tickets root across ``cairn/``, ``skills/`` and ``bin/`` — zero
# hits), so every crossing, cursor and phase across 259 tickets was a hand-edit. That is why
# ticket ``6bc43453ca64``'s ``:queued`` landed in ``cairn/tools/base/history.json``: not a
# wrong address among several, the only address that existed. Law 5 wants the act and the
# record of the act at ONE address, and for a ticket that address is the ticket.
#
def set_phase(
    workflow_str: str,
    phase: str,
    *,
    release: str | None = None,
    actor: str,
    ticket: str | None = None,
    history_path: str | None = None,
    state_path: str | None = None,
    **journal_extra,
) -> str:
    """The WRITE door for the pickup phase — the one place a phase is stamped onto a cursor
    by hand. Refuses, before anything is written:

    - a rest or terminal (it summons nobody, so it has no pickup to phase);
    - a word outside the vocabulary;
    - ``in-process``, which is DERIVED and never written (see sail_record.py) — refused here
      rather than at parse, because a legacy string and a derived render must both stay
      readable;
    - a release the contract above names a lack in;
    - a ``ticket=`` the world does not hold, or holds in a shape that cannot be written back
      without reformatting it.

    The act is journaled like ``pickup``: a phase written with no record did not happen.

    WHERE THE RECORD LANDS, AND WHY THERE ARE TWO ADDRESSES. ``history_path``/``state_path``
    journal the act at a COMPONENT's address through the projector, unchanged since this door
    was written. ``ticket=`` journals it at the TICKET's own address — appending to a
    ``phase_writes`` list and writing the rendered cursor back into ``workflow_and_state`` in
    the same act, so the cursor and the record of the cursor's change cannot disagree. Passing
    both is legal and is not a conflict: a component-level phase write on a ticket-bearing
    seam is legitimately two facts at two addresses, and the record BODY is identical at each,
    so a reader moving between them meets one vocabulary rather than two.

    THIS IS NOT A CROSSING and it must not become one. A crossing moves the boat and journals
    append-only through the projector door (base charter falsifier clause 6); a phase write
    leaves the boat where it stood — which is why the record body below carries
    ``"standing": wf.here`` rather than a from/to pair.

    THE FAILURE DISPOSITION IS THE OPPOSITE OF ``_stamp_sail``'s, DELIBERATELY. That sibling,
    one screen up in this same module, swallows every I/O failure and returns ``None``,
    because the derived ``in-process`` phase is a convenience that must never cost a crossing
    (Law 7: the crossing is the record of truth). Here the record IS the act — there is no
    crossing it could be subordinate to — so an unresolvable or unwritable ticket RAISES, and
    raises before anything is rendered or written. Two writers in one module with opposite
    dispositions is a genuine trap for the next reader, so it is named here rather than left
    to be inferred."""
    wf = parse_workflow(workflow_str)
    if not is_summons(wf.here):
        raise IllegalTransition(
            f"set_phase refused: {wf.here!r} is a rest or terminal — it summons nobody, so "
            "there is no pickup to phase. Nothing was journaled.")
    if phase not in _PHASES:
        raise IllegalTransition(
            f"set_phase refused: {phase!r} is not a pickup phase — the vocabulary is "
            f"{_PHASES}. Nothing was journaled.")
    if phase not in _WRITABLE_PHASES:
        raise IllegalTransition(
            f"set_phase refused: {phase!r} is DERIVED, never written (ruling 2026-09-08). It "
            "is runtime state, true only while a process runs, and this string is git-tracked "
            "and shared — a committed ':in-process' claims a hand that is gone once the "
            "session ends. Read it from the sail record instead "
            "(cairn.tools.base.sail_record.derived_phase). Nothing was journaled.")
    lack = release_lack(phase, release)
    if lack is not None:
        raise IllegalTransition(f"set_phase refused: {lack}. Nothing was journaled.")

    # EVERY REFUSAL GETS ITS CHANCE BEFORE ANYTHING IS RENDERED OR WRITTEN. The ticket is
    # resolved, read and shape-checked HERE, above the render, so that the promise every
    # refusal message in this door already makes — "Nothing was journaled." — is true of the
    # ticket file too and not only of the journal. A door that half-writes and then raises
    # would pass any proof that merely catches the exception.
    ticket_file: Path | None = None
    ticket_doc: dict | None = None
    ticket_shape: tuple[bool, bool] | None = None
    if ticket is not None:
        ticket_file = _find_ticket(ticket)
        if ticket_file is None:
            raise IllegalTransition(
                f"set_phase refused: ticket {ticket!r} resolves to no file under {_tf._TICKETS} — "
                "not as a bare id, not as a slug, not as a hex-slug filename, or it matches "
                "more than one and the resolver will not guess. Nothing was journaled.")
        raw = ticket_file.read_bytes()
        plan_doc = json.loads(raw.decode("utf-8"))
        if not isinstance(plan_doc, dict):
            raise IllegalTransition(
                f"set_phase refused: {ticket_file} does not hold a JSON object, so it has no "
                "fields to record a phase write in. Nothing was journaled.")
        ticket_shape = _ticket_shape(raw, plan_doc)
        # THE WHOLE TICKET, plan and state (ticket 284798998ab0): write_ticket splits it back,
        # so the cursor and release land in the state file and the plan's bytes stand.
        ticket_doc = _read_ticket(ticket_file)

    new_str = _render_at(wf, wf.cursor, phase)

    # ONE BODY, WRITTEN AT WHICHEVER ADDRESSES WERE ASKED FOR. Built once so the two records
    # cannot drift into saying the same thing two ways.
    record = {
        "act": "set_phase",
        "actor": actor,
        "phase": phase,
        "release": release,
        # Not a crossing — the boat stands where it stood.
        "standing": wf.here,
        "workflow": new_str,
        # ONE CLOCK, TWO ADDRESSES. The projector setdefaults `at` when it is absent, so
        # letting it stamp would give the ticket's record and the component's record two
        # timestamps for one act — and a phase write in a git-tracked file with no time on
        # it is barely a record at all. Stamping here means both addresses carry the same
        # value, and the projector's setdefault becomes a no-op rather than a second clock.
        "at": datetime.now().isoformat(timespec="seconds"),
        **journal_extra,
    }

    if ticket_file is not None:
        assert ticket_doc is not None and ticket_shape is not None
        # THE LOG FIRST, THEN THE PLAN (ticket 76da3a283277, D4). The act record is trail,
        # so it lands in the ticket's log (``<id>-<slug>.log.jsonl``, kind phase_write) and the
        # plan never grows a ``phase_writes`` list again. Log before plan: a crash between the
        # two leaves a record ahead of the cursor, which the probe reads as a disagreement
        # (loud) — never a cursor with no record behind it.
        # ONE ASK, NOT TWO WRITES (ticket 73b68bf50b28): the log line and the cursor go to
        # codemother's commons machine together, which lands them in that order and commits
        # them on main; a scratch ticket outside the house is written locally, asking nothing.
        from cairn.tools.base.ticket_log import log_write  # at call time: ticket_log imports us
        writes = [log_write(ticket_file, [("phase_write", {"record": dict(record)})], actor=actor)]
        # THE SAME ACT, not a second one: the cursor the record describes and the cursor the
        # ticket carries are written together, so a reader can never find a phase_write line
        # whose ``workflow`` disagrees with the ``workflow_and_state`` beside it.
        ticket_doc["workflow_and_state"] = new_str
        # THE PAIR THE WATCHER READS. `the_vocabulary_is_written_not_just_legal` judges a
        # ticket by ``release_lack(cursor.phase, doc.get("release"))`` — the phase off the
        # cursor, the release off the ticket's TOP LEVEL. So a door that wrote the cursor and
        # left the top level alone would hand that probe a phase with no release, and be
        # scored a lack by the one instrument watching this vocabulary get used. Writing the
        # cursor and not the release is not a smaller act; it is a wrong one.
        #
        # And the CLEAR is that same obligation seen from the other side: ``waiting`` and
        # ``in-process`` have no release to give, so a release left standing from a previous
        # phase would outlive its reason — the exact defect ``queued``'s self-clearing exists
        # to make impossible. It is popped in the act that drops the phase, never later.
        # Named in drop=, not only popped: write_state lays the state over the standing file
        # (ticket 049249b867ec), so a key merely absent from ticket_doc would stand.
        if release is None:
            ticket_doc.pop("release", None)
        else:
            ticket_doc["release"] = release
        writes += _tf._ticket_writes(Path(ticket_file), ticket_doc, *ticket_shape,
                                     drop=() if release is not None else ("release",))
        from cairn.devices.codemother.tools.commons_client import client as commons_client
        commons_client.write_all(
            writes, f"phase {wf.here} -> {phase}" + (f" ({release})" if release else ""))

    if history_path and state_path:
        projector.append_entry(history_path, state_path, dict(record))
    return new_str


# ---------------------------------------------------------------------------------------
# THE CASTING DOOR (ticket 23089d52d805, 2026-09-18) — the one way a ticket ENTERS the
# store. ``set_phase`` above is the phase door and refuses a ticket the world does not
# hold, which is load-bearing (a typo'd id must not silently mint a ticket) — so creation
# is a SECOND door beside it, not an extension of it (D1: it lives here, beside its
# sibling; whether the two split out of this module is a later question).
#
# What it judges, and refuses with EVERY lack named in one pass (D2-D4): the required
# field set below (measured >=73/77 of the 308 tickets cast since 2026-09-01 carry each of
# them — the template CairnCommons/tickets/_charter+why.json left unchecked is the set this
# door retires), an id of twelve lowercase hex that nothing in the store already holds, a
# workflow string ``parse_workflow`` accepts, a sorted berth on disk whose answers match
# the doc's class and workflow, and an intent berth on disk — or a ``none, because <X>``
# whose X the build inspector's ``reason_has_referent`` can check. On refusal nothing is
# written and nothing is journaled.
#
# What it writes (D5): the doc through ``artifact.write(verb="cast")`` — so the journal
# line the artifact door leaves (``sha_before == "absent"``, the caller's cgroup class, and
# this function's own frame in the stack) IS the who/when record of the cast. There is no
# second ledger to drift from it; the sweep (cairn/tools/base/cast.py) and the WATCHME
# probe (probes/the_casting_door_has_callers.py) read exactly that line back.
# ---------------------------------------------------------------------------------------

from cairn.tools.base.plan_shape import (  # noqa: E402,F401 — the cast door's shape check (ticket efcb2efe7dd3)
    _CAST_ID, _CAST_REQUIRED, _ISO_DATE, _blank, _outcome_lacks, _paths_ok, _resolves, _shape_lacks,
)


class CastRefused(IllegalTransition):
    """A cast the door would not admit. ``lacks`` carries every lack found — one pass, so
    fixing one cannot merely earn the right to be refused for the next. Nothing was
    written and nothing was journaled."""

    def __init__(self, lacks: list[str]):
        self.lacks = list(lacks)
        super().__init__(
            "cast_ticket refused (%d lack%s): %s. Nothing was written."
            % (len(self.lacks), "" if len(self.lacks) == 1 else "s", "; ".join(self.lacks)))


def _slug(title: str) -> str:
    """Lower-case the title, collapse every run outside [a-z0-9] to one '-', trim, cap 80."""
    s = re.sub(r"[^a-z0-9]+", "-", str(title).lower()).strip("-")
    return s[:80].rstrip("-")


def _berth_writes(doc: dict) -> list[tuple[Path, str, str]]:
    """The write of each berth the ticket cites into the commons at ``berths/<skill>/<name>``, where
    every box's gates can read it (ticket d692ef650534). A berth fires into its box's
    instance-space, so a ticket cast on a far box named berths the home box could not read.
    Measured 2026-11-12: '[buildme_rides_the_sorted] sorted berth readable (expected: True,
    actual: False)'. A ``none, because`` entry is not a path and is not copied. The copy rides
    the artifact door, which journals it only if the jurisdiction ever declares ``berths/``.
    Returned as ``(path, 'cast', text)`` for the cast's one write_all (ticket 53bc5a4f001b): a
    berth is JSON the skill door wrote, so its bytes decode as UTF-8."""
    from cairn.tools.artifact import artifact as door
    commons = door.roots().get("CairnCommons")
    if commons is None:
        return []
    carried = []
    for key in ("sorted_berth", "intent_berth"):
        raw = doc.get(key)
        if not isinstance(raw, str):
            continue
        src = Path(raw)
        if not src.is_file():
            continue
        dst = Path(commons) / "berths" / src.parent.name / src.name
        carried.append((dst, "cast", src.read_bytes().decode("utf-8")))
    return carried


def _bug_new_proof_lacks(doc: dict) -> list[str]:
    """A bug whose bounds.in names a proof that has never been sealed can never clear its
    BUILDME (ticket cf4482b200a1). Clearance rule 2 admits a bug only onto a proof whose seal is
    a measured red (outline 19.14.8 y), and a new proof's seal reaches main only at the land,
    which comes after BUILDME. Measured 2026-11-16: 38dc3a0f93b1 was refused at q165 and q166
    and had to be re-cast. So refuse it here and name the class that admits it. A proof with
    any seal, red or green, passes: rule y's red test stays at BUILDME. The path resolves
    against the cairn root, as the fixes shape check and clearance's CAIRN_ROOT do."""
    from cairn.tools.system_word import fold
    if fold(str(doc.get("node_class") or "")) != "bug":
        return []
    bounds = doc.get("bounds")
    named = bounds.get("in") if isinstance(bounds, dict) else None
    if not isinstance(named, list):
        return []
    from cairn.tools.base.validation import latest_seal  # at call time, as the store is lazy
    root = Path(__file__).resolve().parents[3]
    lacks = []
    for p in named:
        if not isinstance(p, str) or not p.strip():
            continue
        q = Path(p)
        if "proofs" not in q.parts or q.suffix != ".py":
            continue
        if latest_seal(str(q if q.is_absolute() else root / q)) is None:
            lacks.append(
                f"bounds.in names the proof {p!r}, which has never been sealed: a bug's BUILDME "
                "clears only onto a proof already sealed (clearance rule 2, outline 19.14.8 y "
                "needs a measured red), so a bug that brings a new proof can never cross. Cast it "
                "as code-seam@v2 (rule x admits a red-first proof whose PROVES names the ticket)")
    return lacks


def _berth_lacks(doc: dict) -> list[str]:
    """The berth checks (D4 d): the sorted berth must exist and be THIS cast's; the intent
    berth must exist unless it carries a judgeable exemption. Paths resolve as given."""
    lacks: list[str] = []
    sb = doc.get("sorted_berth")
    if not _blank(sb):
        p = Path(str(sb))
        if not p.is_file():
            lacks.append(f"sorted_berth {sb!r} is not an existing file")
        else:
            try:
                berth = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                berth = None
                lacks.append(f"sorted_berth {sb!r} is not JSON ({e})")
            if isinstance(berth, dict):
                if berth.get("skill") != "sorted":
                    lacks.append(f"sorted_berth {sb!r} is not a sorted firing "
                                 f"(skill={berth.get('skill')!r})")
                ans = berth.get("answers") if isinstance(berth.get("answers"), dict) else {}
                if ans.get("workflow") != doc.get("workflow_and_state"):
                    lacks.append("sorted_berth's answers.workflow differs from the doc's "
                                 "workflow_and_state")
                if ans.get("node_class") != doc.get("node_class"):
                    lacks.append("sorted_berth's answers.node_class differs from the doc's "
                                 "node_class")
                # A berth carries the title it was fired under; bound by slug, as the filename is,
                # so another ticket's berth is refused (c24c5310a727). A titleless berth is
                # judged by workflow and node_class alone.
                bt = berth.get("title") or ans.get("title")
                if not _blank(bt) and _slug(str(bt)) != _slug(str(doc.get("title") or "")):
                    lacks.append(f"sorted_berth was fired for {bt!r}, not for the doc's title "
                                 f"{doc.get('title')!r}")
            elif berth is not None:
                lacks.append(f"sorted_berth {sb!r} does not hold a JSON object")
    ib = doc.get("intent_berth")
    if not _blank(ib):
        text = str(ib)
        if text.startswith("none, because "):
            # Lazy on purpose, same boot-order law as the entry gate: the inspector is
            # imported only at a cast, never at this module's load.
            reason_has_referent = _judge("reason_has_referent")
            if not reason_has_referent(text[len("none, because "):]):
                lacks.append(f"intent_berth exemption {text!r} names no resolvable referent")
        elif not Path(text).is_file():
            lacks.append(f"intent_berth {text!r} is not an existing file and is not a "
                         "'none, because <X>' exemption")
    return lacks


TICKET_MODELS = ("haiku", "sonnet", "opus", "fable")
DEFAULT_TICKET_MODEL = "opus"


def ticket_model(doc: dict) -> str:
    """The model a ticket's work runs on, folded to the table's spelling — ``'opus'`` when the
    ticket names none (or names one outside the table). Never raises (ticket 2cee2c5e8478)."""
    try:
        folded = canon(doc.get("model"), TICKET_MODELS) if not _blank(doc.get("model")) else None
    except Exception:  # noqa: BLE001 — a reader of the model never refuses
        folded = None
    return folded or DEFAULT_TICKET_MODEL


def cast_lacks(doc: dict, tickets_dir: Path | None = None) -> list[str]:
    """The cast door's judgment as a read (ticket ce3ec9d984fd): every lack ``cast_ticket`` would
    raise for ``doc``, judged over a deep copy, writing nothing. ``[]`` means the door admits it.

    These are cast_ticket's own checks, moved here unchanged, so a proof that stubs the door can
    ask the door itself instead of copying part of it (measured n=3: a stub admitted what the
    real door refused, and the red surfaced only at the suite reseal)."""
    if not isinstance(doc, dict):
        return ["the cast is not a JSON object"]
    doc = copy.deepcopy(doc)
    tickets_dir = _tf._TICKETS if tickets_dir is None else Path(tickets_dir)
    lacks: list[str] = []

    # (a) the required set — absent, None or a blank string is a lack (extras: see (e))
    # an outcomes plan carries its claims in the outcomes (ticket 5c1e0a7d93b2), so its
    # falsifier is not owed — and one beside them is refused in _shape_lacks
    for key in _CAST_REQUIRED:
        if key == "falsifier":  # the plan is outcomes (d415ab2bcf29); a falsifier beside them is refused
            continue
        if _blank(doc.get(key)):
            lacks.append(f"required field {key!r} is absent or blank")

    # (b) the id — twelve lowercase hex, and nothing in the store holds it yet
    tid = doc.get("id")
    target: Path | None = None
    if not _blank(tid):
        tid = str(tid)
        if not _CAST_ID.match(tid):
            lacks.append(f"id {tid!r} is not twelve lowercase hex")
        else:
            held = [p.name for p in _tf.plans_of(tid, tickets_dir)]
            if held:
                lacks.append(f"id {tid!r} is already held by {held}")
            target = tickets_dir / f"{tid}-{_slug(doc.get('title') or '')}.json"
            if target.is_file() and target.name not in held:
                lacks.append(f"target {target.name} already exists")

    # (c) the workflow — the chokepoint's own parser, so this door cannot hold a second
    # opinion about what a malformed string is
    wf = doc.get("workflow_and_state")
    if not _blank(wf):
        try:
            parse_workflow(str(wf))
        except MalformedWorkflow as e:
            lacks.append(f"workflow_and_state does not parse: {e}")

    # (d) the berths
    lacks.extend(_berth_lacks(doc))

    # (d2) the model the ticket's work runs on (ticket 2cee2c5e8478): absent is opus; a named
    # one folds into the table's spelling, and anything outside the table is a lack
    model = doc.get("model")
    if not _blank(model):
        folded = canon(model, TICKET_MODELS)
        if folded is None:
            lacks.append(f"model {model!r} is not one of {list(TICKET_MODELS)}")
        else:
            doc["model"] = folded

    # (d3) THE PLAN IS OUTCOMES (ticket d415ab2bcf29, outline 9.3.5.1.2.1): the change ends at
    # the cast door. A decisions field is refused whatever its lines hold, and so is a plan with
    # no outcomes; _shape_lacks (e2) reads the outcomes themselves.
    if "decisions" in doc:
        lacks.append("decisions: the plan is outcomes (outline 9.3.5.1.2.1); cast the plan as outcomes")
    if not doc.get("outcomes"):
        lacks.append("outcomes: absent; a plan is outcomes (outline 9.3.5.1.2.1)")

    # (e) the plan holds the plan (ticket 76da3a283277), the state its state, the log the rest
    # (ticket 284798998ab0): every top-level key must be one the store charter declares in
    # ``plan_fields``, ``state_fields`` or ``log_fields`` — read there, never a second copy here.
    from cairn.tools.base.ticket_log import plan_fields, state_fields  # at call time: ticket_log imports us
    from cairn.tools.base.ticket_log import log_fields
    charter = tickets_dir / "_charter+why.json"
    to_log = set(log_fields(charter)) - set(plan_fields(charter)) - set(state_fields(charter))
    declared = set(plan_fields(charter)) | set(state_fields(charter)) | to_log
    lacks.extend(f"{key} is not a plan, state or log field"
                 for key in doc if key not in declared)
    # (e2) the plan is JSON, not prose (ticket e4f02a1ceef5): the shapes the charter declares
    lacks.extend(_shape_lacks(doc, charter))
    # (e3) a bug brings no new proof (ticket cf4482b200a1)
    lacks.extend(_bug_new_proof_lacks(doc))

    return lacks


def _cast_target(doc: dict, tickets_dir: Path) -> Path:
    """The path cast_ticket writes an admitted ``doc`` to."""
    return tickets_dir / f"{doc['id']}-{_slug(doc.get('title') or '')}.json"


def recording_cast(docs: list):
    """A stand-in for ``cast_ticket`` with its signature (ticket ce3ec9d984fd): it refuses exactly
    what cast_ticket refuses, by asking cast_lacks, and records the rest into ``docs``, returning
    the path cast_ticket would write. It writes nothing."""
    def cast(doc: dict, *, actor: str, tickets_dir: Path | None = None) -> Path:
        lacks = cast_lacks(doc, tickets_dir)
        if lacks:
            raise CastRefused(lacks)
        docs.append(doc)
        return _cast_target(doc, _tf._TICKETS if tickets_dir is None else Path(tickets_dir))
    return cast


def cast_ticket(doc: dict, *, actor: str, tickets_dir: Path | None = None) -> Path:
    """Cast ``doc`` into the store as ``<tickets_dir>/<id>-<slug>.json``, or refuse it
    with every lack named. Returns the path written.

    ``tickets_dir`` defaults to the live store (``_tf._TICKETS``); a proof hands it a scratch
    one — the artifact door then journals under whichever root ``set_diagnostic_roots``
    says that directory belongs to.

    Touches no key of ``doc`` but ``cast`` and ``model``: ``cast`` it stamps with today's ISO
    date only when absent (a caster that already dated the cast keeps its date), and ``model``
    it stamps ``'opus'`` when absent, or folds to the table's spelling (ticket 2cee2c5e8478).

    THE PLAN IS OUTCOMES (ticket d415ab2bcf29, outline 9.3.5.1.2.1): a doc carrying decisions,
    or one whose outcomes is absent or empty, is refused by name, so a ticket is born in the new
    shape and no builder runs the mechanical migration by hand. The door seeds nothing: the
    /sorted builder_check rides the sorted berth, and it no longer becomes a D1 here (the seed
    of ticket 0dbc830e58d2, which minted 83 of the 130 decisions plans measured 2026-11-30)."""
    lacks = cast_lacks(doc, tickets_dir)
    if lacks:
        raise CastRefused(lacks)
    tickets_dir = _tf._TICKETS if tickets_dir is None else Path(tickets_dir)
    target = _cast_target(doc, tickets_dir)
    # the model folds on the doc itself, as it did inline (ticket 2cee2c5e8478); cast_lacks judged
    # a copy, so the fold is redone here, where the write is
    if not _blank(doc.get("model")):
        doc["model"] = canon(doc["model"], TICKET_MODELS)
    from cairn.tools.base.ticket_log import plan_fields, state_fields  # at call time: ticket_log imports us
    from cairn.tools.base.ticket_log import log_fields
    charter = tickets_dir / "_charter+why.json"
    to_log = set(log_fields(charter)) - set(plan_fields(charter)) - set(state_fields(charter))

    if _blank(doc.get("cast")):
        doc["cast"] = datetime.now().date().isoformat()
    if _blank(doc.get("model")):
        doc["model"] = DEFAULT_TICKET_MODEL
    why = f"cast_ticket: {doc['id']} {doc['title']} by {actor}"
    trail = {k: doc.pop(k) for k in list(doc) if k in to_log}
    from cairn.tools.base.ticket_file import state_path
    sk = set(state_fields(charter))
    state = {k: v for k, v in doc.items() if k in sk}
    plan = {k: v for k, v in doc.items() if k not in sk}
    # ONE ACT, ONE REQUEST (ticket 53bc5a4f001b, outline 9.4.15.1): every file the cast writes is
    # computed here and lands in one write_all, so under the house commons it is one ask of
    # codemother's commons machine and one commit on main, or none of it; under a scratch
    # tickets_dir the client writes the same files locally through the artifact door. The order
    # stands as it was: the berths (a ticket in the store has its berths beside it), the plan,
    # the state beside it, then the trail.
    writes = _berth_writes({**trail, **plan, **state})
    writes.append((target, "cast", json.dumps(plan, indent=2, ensure_ascii=False) + "\n"))
    if state:
        sp = state_path(target)
        merged = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
        merged.update(state)   # write_state's shape: the standing state with the cast's laid over
        writes.append((sp, "cast", json.dumps(merged, indent=2, ensure_ascii=False) + "\n"))
    if trail:
        from cairn.tools.base.ticket_log import _line, _now, log_path
        at = _now()
        lines = [_line(target, "field", {"field": k, "value": v}, actor, at) for k, v in trail.items()]
        log = log_path(target)
        old = log.read_text(encoding="utf-8") if log.exists() else ""
        writes.append((log, "append", old + "".join(
            json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in lines)))
    from cairn.devices.codemother.tools.commons_client import client as commons_client
    commons_client.write_all(writes, why)
    assert state_path(target).is_file() or not state
    return target
