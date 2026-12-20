"""build_inspector — the post-build gate. Python sieves; new failure, new sieve.

Akien's ruling, 2026-07-27, verbatim: "the next thing is a post build inspector (also in
python with SIEVES) that can catch these kinds of things. we find a new thing, we add a
new sieve. can also be a seperate, command line only inference free operation to run it
on the whole repo once built. we should only ever have to do that once."

THE CONTRACT
  - A SIEVE judges a MEASUREMENT — it reads orient's census rows and the component's
    files, never a narration about them. Inference-free by construction: there is no
    deepen seam here at all; a gate that consults an oracle is not a gate.
  - Every sieve carries PROVENANCE: the failure that seeded it (the learning device,
    same shape as orient's scans — proofs refuse a sieve nobody was taught by).
  - A FINDING is complete on first pass (I-complete-diagnostic-on-first-pass): what
    was measured, why it matters, which law — never "run again for details".
  - "ONLY ONCE" BY CONSTRUCTION: the whole-repo sweep brings the existing tree up to
    the gate one time; after that, every build runs the inspector on its component and
    the sweep can never be needed again. Wanting a second sweep IS a finding — it
    means some build bypassed the gate.

CLI (inference-free):
  python3 -m cairn.devices.codemother.machines.build_inspector.inspector            # the whole-repo sweep
  python3 -m cairn.devices.codemother.machines.build_inspector.inspector <component>  # post-build, one component (raises, never clears)
  python3 -m cairn.devices.codemother.machines.build_inspector.inspector --recheck <trouble id>...  # cleanup: named sieves, whole repo
Exit 0 = clean, 1 = findings — gate-able by anything that can read an exit code.
"""

from __future__ import annotations

import ast
import builtins
import json
import os
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent
sys.path.insert(0, str(_REPO_ROOT))

# Deliberate reuse, on the record: orient's scans are the measuring layer under these
# sieves (device_census feeds every row-judging sieve). This is the first evidence on
# orient's filed edge (e) — scans-vs-sieves as one shared library — earned by use, not
# merged on symmetry. The registries stay separate: a scan MEASURES, a sieve JUDGES.
from cairn.tools.charter import projector  # noqa: E402
from cairn.tools.gate import gate  # noqa: E402
#   THE GATE IS AN == COMPARE AND IT LIVES IN ONE PLACE (Akien, 2026-08-13: "A GATE ONLY
#   OPENS WHEN A FINDINGS REPORT MATCHES WHAT IT ALLOWS. ITS AN == compare. Must be
#   identical. NO ORACLE."). This inspector used to decide its own exit with
#   ``not findings``, which is the same compare against an empty allowlist — written out
#   longhand, where nothing could see it was a gate. Importing the primitive is what makes
#   gate-ness a MEASURABLE fact: `cairn determinism` derives "this is a gate" from this
#   import and reds any gate whose closure reaches the LLM.
from cairn.tools.chain.grammar import (CAIRN_ROOT, ref_exists,  # noqa: E402  (tree-free
                                ticket_path, ticket_spellings, is_skeleton)  #   module — the verdict
#   path stays structurally unable to reach tree machinery; the packet jurisdiction
#   composes the berth gate's OWN ref semantics so the two mouths cannot disagree.
#   ticket_path joined 2026-07-30 (watchme-emits-a-probe's own live fire): the
#   forwarding order lives on the ticket, and WHERE a ticket lives already had one
#   implementation — re-deriving it here would be the Law 1 defect the gate judges.)
from cairn.tools.chain.reader import claiming_packets, verdict_error  # noqa: E402
from cairn.tools.chain.reader import resolve_berth as _resolve_berth  # noqa: E402  (ticket 5703d091eab6)


def _open_berth(ref):
    """The chart berth a packet names by path, opened on THIS box (ticket 5703d091eab6):
    ``chain.resolve_berth`` finds the commons copy of a ref recorded on another box (a
    ``C:\\...`` or a foreign ``/home/...`` spelling); an unresolvable ref falls back to its own
    expanded path, so it keeps its own OSError and its finding (the 7cae18f7f9c2 shape)."""
    return open(_resolve_berth(ref) or os.path.expanduser(ref), encoding="utf-8")
from cairn.tools.chain.verdict_contract import unanswered, predates_the_build  # noqa: E402  (ticket d8e8a2dc1176: chart's contract, not codemother's; predates_the_build joined 2026-10-14, ticket 6ebec06794ac)
#   (joined 2026-07-29, ticket proved-answers-the-chart: the exit gate composes the ONE
#   verdict-artifact validator the deposit face also composes — tree-free like
#   chart.orient, pinned transitively by the inspector-nexus allowlist tooth.
#   claiming_packets joined 2026-07-29 (the-deposit-rides-the-read): the
#   latest-claimer rule this gate used to own privately now lives beside the
#   validator, so the gate and the crossing's deposit-enqueue cannot disagree
#   about WHICH artifact answered.
from cairn.tools.orient.orient import ScanRefused, device_census, repo_truth  # noqa: E402
# cairn.tools.import_sieve joined 2026-08-06 (the-questions-are-the-sieve): a sieve's
# PHASE is derived from what it reads, never authored — phase_of reads this module's
# source and classifies each sieve as preprocess/record/postprocess.
# Tree-free (ast + pathlib + os only) and pinned transitively by the allowlist
# tooth, exactly like chart.orient and chart.verdict.
from cairn.tools.import_sieve import sieve as import_sieve  # noqa: E402
# The ASSEMBLY and the SHAKE ride the general berth since 2026-08-07 (ruling
# the-nest-is-block-general, ticket banding-berths-at-the-general-level): derivation
# is import_sieve's domain, banding is block-general, and this inspector is the
# nest's first TENANT, not its owner.
from cairn.machines.nest import nest as base_nest  # noqa: E402
# cairn.tools.base.address joined 2026-08-17 (the-instance-address-is-resolved-never-spelled):
# _CHART_BERTHS below used to spell ~/.cairn by hand, and was held back at the parent ticket
# for two stated reasons that have both expired — the import allowlist (retired 2026-08-12
# by reachability-replaces-the-allowlist) and "no rung fits a device across instances", when
# resolve("instance/devices") is exactly that shape and predates the exclusion. The module
# imports pathlib and nothing else, so it costs this gate nothing it measures.
from cairn.tools.base.address import resolve as resolve_address  # noqa: E402
# cairn.tools.base.address_rule joined 2026-08-17 (same ticket): the ONE spelling of what
# counts as a hand-spelled instance address, shaken here at inspection time and by
# tools/base/probes/hand_spelled_instance_paths.py on a pulse — two seats, one rule, the
# same shape as sole_path_holds. It reaches ast, pathlib and import_sieve's walk, all of
# which this gate already reaches, so the fire path is unchanged (measured, not assumed).
from cairn.tools.base import address, address_rule  # noqa: E402
from cairn.tools.base import threshold_census  # noqa: E402
from cairn.tools.base import plan as _plan  # noqa: E402  (ticket d07c3f9a2b58: a ticket's clauses through the one plan view)
from cairn.tools.base.diagnostic import DiagnosticBase  # noqa: E402  (ticket 339a45cee6a1: the sieve's own class carries the mixin it demands)
# (ticket e85878726213: terminal is the system's word, not the inspector's; ticket 66ee1ffc1ec7:
# the crossing's rules lanes measure legality here)
from cairn.tools.base.workflow_grammar import (MalformedWorkflow, is_terminal, legal_targets,  # noqa: E402
                                               parse_workflow, resolve_target)
from cairn.tools.import_sieve import HollowScan  # noqa: E402


def _finding(method: str, component: str, about: str, expected, actual,
             compare: str = "exact", **values) -> dict:
    """A FINDING IS A STAMPED CONDITION (Akien, 2026-08-12, distinction 53 on ticket
    the-questions-are-the-sieve): '{about: checks for x, expected: true, actual: false}'
    — you can put EVERYTHING you need into that.

    SUPERSEDES datum+score (distinction 47, same ticket). Scoring is not a third
    operation: the compare field absorbs it. Gate-mode vs select-mode is the PRESENCE
    OF expected, which is data too.

    A finding is emitted only when a sieve CATCHES. Passes carry no finding — they
    appear in the report's gradation, which is where the vector Akien drew
    ([1.0, 1.0, 0.0, 1.0, 1.0] = 0.0) actually lives.

    Extra keyword arguments land in ``values`` — the same pattern as gate.proved().
    """
    entry = {
        "about": about,
        "expected": expected,
        "actual": actual,
        "compare": compare,
        "method": method,
        "component": component,
    }
    if values:
        entry["values"] = values
    return entry


FINDING_SHAPE = frozenset({"method", "component", "about", "expected", "actual", "compare", "at"})


# ── the founding sieves — one per failure that seeded it ────────────────────


def charter_on_disk(row: dict, comp_dir: Path) -> list[dict]:
    """A component with code but no intention+why.json beside it.

    Provenance: 2026-07-27 — orient's census's FIRST real run flagged orient itself
    (charter_on_disk: False); the charter got written because the instrument refused
    its absence. 'A component without an intention doesn't run' (CLAUDE.md) was prose
    until this sieve; now a build that skips the charter reds the gate.
    """
    if row["charter_on_disk"]:
        return []
    return [_finding(
        "charter_on_disk", row["component"],
        "charter on disk", expected=True, actual=False,
    )]


# ── intention_fidelity (ticket 5dbc03e007c5) ─────────────────────────────────
# THE THRESHOLDS ARE A CENSUS, FROZEN (Law 3; open-9570fbb8e2af, answered 2026-09-24: Akien
# approved CC's proposal "set the thresholds from the census, with the census cited as the
# source"). The census: 2026-11-05, the measure below over the live corpus, 419 charter/ticket
# pairs across 49 components. 0.07 is the 10th percentile of per-component best coverage; 0.95
# the 90th percentile of per-component best invented. Constants, never recomputed at run time:
# a live percentile would red a fixed fraction of components forever, whatever they wrote.
FIDELITY_COVERAGE_FLOOR = 0.07
FIDELITY_INVENTED_CEILING = 0.95
FIDELITY_STOPWORDS = frozenset((
    "the and that this with from into when what which while where every each only than then "
    "they them their there these those have has had not are was were been being will would "
    "should could must does done for but any all its it's onto over under once also just more "
    "most such same other some none nor own very can our out who whom why how both").split())


def _fidelity_keywords(value) -> set[str]:
    """The content words of a falsifier: a string as written, a dict or list as sorted JSON."""
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True)
    return {w for w in re.findall(r"[a-z][a-z0-9_]{3,}", text.lower())
            if w not in FIDELITY_STOPWORDS}


# A build that writes only under proofs/ or validations/ changes how the component is MEASURED, not what
# it does, so its falsifier is not one the charter translates, and it leaves the pairs (ticket bc50868b53ac;
# open-98a650d5e654, answered by measurement 2026-12-05: 4c338c755b0a, a SCANS backfill and whatslefttodo's only
# ticket, red that charter over-hedging 0.031 and over-claiming 0.978 at PROVED). A ticket that names
# no writes at all stays in: nothing says it only measured.
FIDELITY_MEASURE_ONLY_DIRS = frozenset(("proofs", "validations"))


def _fidelity_measures_only(t: dict) -> bool:
    """True when every path the ticket writes (top-level writes_to and each plan step's) lies under a
    proofs/ or validations/ directory, and it writes at least one."""
    top = t.get("writes_to")
    paths = list(top) if isinstance(top, list) else []
    paths += [p for step in _plan.steps(t) for p in step["writes_to"]]
    paths = [p for p in paths if isinstance(p, str) and p.strip()]
    return bool(paths) and all(FIDELITY_MEASURE_ONLY_DIRS & set(Path(p).parts[:-1]) for p in paths)


def intention_fidelity(row: dict, comp_dir: Path) -> list[dict]:
    """A charter whose falsifier no longer translates the falsifiers of the tickets that built it.

    Provenance: ticket 5dbc03e007c5. A charter is the summarized design; its falsifier should be
    a translation of its tickets' falsifiers, and nothing measured whether it still was —
    charter_on_disk reads a charter rewritten into anything at all as green. Pairs the charter's
    falsifier with every ticket whose owning_intention names this charter; per pair, coverage =
    |T∩C|/|T| (how much of the ticket the charter still says) and invented = |C−T|/|C| (how much
    the charter says that no ticket did). The component's best pair is judged: best coverage
    under the floor is over-hedging, best invented over the ceiling is over-claiming.

    A ticket that writes only under proofs/ or validations/ is not paired (see
    _fidelity_measures_only). Absent or unparseable charter → [] (charter_on_disk owns absence). No
    commons beside the repo, or no paired ticket naming this charter → [] (nothing to be faithful to).
    """
    charter_path = comp_dir / "intention+why.json"
    try:
        charter = json.loads(charter_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(charter, dict):
        return []
    resolved = charter_path.resolve()
    repo = next((a for a in resolved.parents
                 if (a.parent / "CairnCommons" / "tickets").is_dir()), None)
    if repo is None:
        return []
    key = resolved.relative_to(repo).as_posix()
    C = _fidelity_keywords(charter.get("falsifier") or "")
    if not C:
        return []
    pairs = []
    for plan in _tf.plans(repo.parent / "CairnCommons" / "tickets"):
        try:
            t = _tf.read_ticket(plan)
        except Exception:  # noqa: BLE001 — an unreadable ticket names no charter we can pair
            continue
        if not isinstance(t, dict) or str(t.get("owning_intention", "")).strip() != key:
            continue
        if _fidelity_measures_only(t):
            continue
        # An outcomes plan carries its clauses as claims (ticket d07c3f9a2b58): read through the
        # plan view and keyed in the falsifier-clauses shape, so the same content yields the same
        # words; an outcomes plan with no claim yet carries no words, so it pairs with nothing.
        # The old shapes stay as main read them: the falsifier as written.
        if _plan.has_outcomes(t):
            claimed = _plan.clauses(t)
            T = _fidelity_keywords({"clauses": claimed}) if claimed else set()
        else:
            T = _fidelity_keywords(t.get("falsifier") or "")
        if not T:
            continue
        pairs.append((len(T & C) / len(T), len(C - T) / len(C), str(t.get("id", plan.stem))))
    if not pairs:
        return []
    best_cov, _, best_ticket = max(pairs, key=lambda p: p[0])
    best_inv = min(p[1] for p in pairs)
    out = []
    if best_cov < FIDELITY_COVERAGE_FLOOR:
        out.append(_finding(
            "intention_fidelity", row["component"],
            "the charter's falsifier covers its tickets' falsifiers",
            expected=FIDELITY_COVERAGE_FLOOR, actual=round(best_cov, 3), compare=">=",
            charter=key, pairs=len(pairs), best_ticket=best_ticket, reason="over-hedging"))
    if best_inv > FIDELITY_INVENTED_CEILING:
        out.append(_finding(
            "intention_fidelity", row["component"],
            "the charter's falsifier claims no scope its tickets lack",
            expected=FIDELITY_INVENTED_CEILING, actual=round(best_inv, 3), compare="<=",
            charter=key, pairs=len(pairs), reason="over-claiming"))
    return out


def proofs_exist(row: dict, comp_dir: Path) -> list[dict]:
    """A component with code but zero proofs.

    Provenance: 2026-07-25 — the bus stood 'PROVEN' in its history while the usable
    half was unbuilt (the true-but-silently-partial record). Zero proofs is the loud
    end of that spectrum: nothing entered proven-space at all (Law 8).

    A holder whose children carry proofs is exempt: its own code is the BaseDevice
    boilerplate, and a proof for that is the hollow test Law 8 exists to refuse.
    """
    if row["proofs"] > 0:
        return []
    machines = comp_dir / "machines"
    if machines.is_dir():
        for child in machines.iterdir():
            if child.is_dir() and (child / "proofs").is_dir():
                return []
    return [_finding(
        "proofs_exist", row["component"],
        "proofs exist", expected=True, actual=False,
    )]


def silent_device(row: dict, comp_dir: Path) -> list[dict]:
    """A BaseDevice subclass whose non-proof code never calls emit().

    Provenance: 2026-07-27 — MAP.md:434 claims every major state transition and every
    boundary crossing is logged ('no device can opt out'); the AST measurement found
    ZERO emit() call sites in bus, the boundary named first. A device that inherits
    emit() and never fires it is silent at every crossing — the system_rackmount
    went-red-silently gap, systemic. Sharpened same day: judges the SELF-scoped count
    (``self.emit`` — receiver checked), after two components passed this sieve on
    emit-homonyms (an audit function; the transitions chokepoint). The word is not
    the capability, even inside the instrument built to say so.
    """
    if not row["device_subclasses"] or row["self_emit_call_sites_outside_proofs"] > 0:
        return []
    return [_finding(
        "silent_device", row["component"],
        "device calls emit()", expected=True, actual=False,
    )]


def state_is_projection(row: dict, comp_dir: Path) -> list[dict]:
    """state.json must be exactly the projection of history.json — never hand-edited.

    Provenance: CLAUDE.md 'Bugs: rules still in prose': 'a compiled view is never
    hand-edited... → single write-door + tester drift check'. The write-door exists
    (projector.append_entry, shape-gated 2026-07-25); THIS is the drift check — the
    rule's other half, now physics at the build gate.
    """
    h, s = comp_dir / "history.json", comp_dir / "state.json"
    if not h.exists() and not s.exists():
        return []  # no voyage yet — nothing to drift
    if h.exists() != s.exists():
        present, absent = (h, s) if h.exists() else (s, h)
        return [_finding(
            "state_is_projection", row["component"],
            f"state/history pair complete ({absent.name} missing)",
            expected=True, actual=False,
        )]
    try:
        on_disk = json.loads(s.read_text())
    except json.JSONDecodeError as e:
        return [_finding(
            "state_is_projection", row["component"],
            f"state.json readable ({e})",
            expected=True, actual=False,
        )]
    projected = projector.project(projector.read_history(str(h)))
    if on_disk == projected:
        return []
    diverging = sorted(
        k for k in set(on_disk) | set(projected) if on_disk.get(k) != projected.get(k)
    )
    return [_finding(
        "state_is_projection", row["component"],
        f"state.json matches projection (diverging: {diverging})",
        expected=True, actual=False,
    )]


def crossing_fingerprints_verified(row: dict, comp_dir: Path) -> list[dict]:
    """Every crossing record carrying a fingerprint field must verify under re-hash.

    Provenance: ticket crossing-fingerprints-are-verified — a crossing record is the
    record of truth for gate passage (Law 7); a fingerprint makes it self-verifying.
    Records without a fingerprint field (pre-existing, before the change) are skipped.
    """
    from cairn.tools.base.workflow_grammar import verify_crossing_fingerprint

    h = comp_dir / "history.json"
    if not h.exists():
        return []
    entries = projector.read_history(str(h))
    findings = []
    for i, entry in enumerate(entries):
        if "fingerprint" not in entry:
            continue
        if not verify_crossing_fingerprint(entry):
            findings.append(_finding(
                "crossing_fingerprints_verified", row["component"],
                f"crossing record {i} fingerprint verifies",
                expected=True, actual=False,
                entry_from=entry.get("from", "?"),
                entry_to=entry.get("to", "?"),
            ))
    return findings


# ── PACKET JURISDICTION (ticket packet-inspector-wire, 2026-07-28) ───────────
# A build is judged against the packet that charted it. The walk is the wire's whole
# claim: the packet claims its ticket (gated at the berth door), the component's own
# history names its tickets (crossings carry them) — so the gate finds a build's
# charted packets by reading two records that already exist. No new side channel.

# STILL A MODULE-LEVEL CONSTANT, and that is a bound rather than a style: the comment
# below says a proof swaps it, so the conversion had to keep something swappable. An
# inlined resolve() call at the read sites would pass every value check and silently
# break the swap.


# THE ROOTS BEND ONLY UNDER A SCRATCH HOME (ticket 0c2c3f53c2be, D4). A scratch CodeMother is
# launched with her roots named by her environment (inspect_wire.launch), never by a write into
# her module. The environment is read only when this process's HOME is a scratch HOME — one that
# resolves elsewhere than the account's own home (cairn.tools.scratch.is_scratch_home, read from
# the password database or the profile folder, never HOME) — so a live CodeMother with these set
# still reads the live roots, and the d2ecdb867bc9 hole does not move into the environment.
ROOT_ENV = {"berths": "CAIRN_BUILD_INSPECTOR_CHART_BERTHS",
            "tickets_root": "CAIRN_BUILD_INSPECTOR_TICKETS_ROOT",
            "crossing_roots": "CAIRN_BUILD_INSPECTOR_CROSSING_ROOTS",
            "ticket_store": "CAIRN_BUILD_INSPECTOR_TICKET_STORE"}


def _root_override(key: str) -> str | None:
    """The launch environment's value for root ``key``, or None: unset, or set under a live
    HOME (said on stderr, Law 7 — the bend is refused, not silently dropped)."""
    raw = os.environ.get(ROOT_ENV[key])
    if not raw:
        return None
    from cairn.tools.scratch.scratch import is_scratch_home
    if is_scratch_home():
        return raw
    print(f"build_inspector: {ROOT_ENV[key]} is set but HOME is the account's own home; "
          "the live root stands (ticket 0c2c3f53c2be)", file=sys.stderr)
    return None


_CHART_BERTHS = (Path(_bent) if (_bent := _root_override("berths"))
                 else resolve_address("instance/devices") / "chart")

# Where this gate looks up a ticket. A constant so a proof can swap it (the
# _CHART_BERTHS pattern), and composed through chart.orient's ticket_path so the
# reader that OPENS a ticket and this gate cannot disagree about which file that is.
_TICKETS_ROOT = Path(_bent) if (_bent := _root_override("tickets_root")) else CAIRN_ROOT


def _closed(state) -> bool:
    """A ticket at any terminal state (transitions.TERMINAL_STATES) has its chart closed; an
    unparseable workflow keeps the old substring test, so an unreadable cursor still reds
    (ticket e85878726213)."""
    if not isinstance(state, str):
        return False
    try:
        wf = parse_workflow(state)
    except MalformedWorkflow:
        return "[PROVED]" in state
    return is_terminal(wf.path[wf.cursor])


def _component_tickets(comp_dir: Path) -> set:
    h = comp_dir / "history.json"
    if not h.exists():
        return set()
    try:
        entries = json.loads(h.read_text())
    except json.JSONDecodeError:
        return set()  # state_is_projection owns the unreadable-history finding
    if not isinstance(entries, list):
        return set()
    raw = {e["ticket"] for e in entries
           if isinstance(e, dict) and isinstance(e.get("ticket"), str)}
    active = set()
    for tid in raw:
        filed = ticket_path(tid, root=_TICKETS_ROOT)
        if filed is None:
            active.add(tid)
            continue
        try:
            tdata = _tf.read_ticket(filed)
        except (json.JSONDecodeError, OSError):
            active.add(tid)
            continue
        state = tdata.get("workflow_and_state", "")
        if not _closed(state):
            # the history names the ticket one way; a packet may name it another
            active |= ticket_spellings(tid, root=_TICKETS_ROOT)
    return active


def _charted_packets(comp_dir: Path, stage: str):
    """The berthed <stage>-*.json packets claiming this component's tickets, plus
    the berths that could not be read at all (owned by chart's own inspection —
    an unreadable berth names no ticket, so its finding lands with the berth
    owner, not on every component's crossing)."""
    tickets = _component_tickets(comp_dir)
    packets, unreadable = [], []
    if not _CHART_BERTHS.is_dir():
        return packets, unreadable
    for path in sorted(_CHART_BERTHS.glob("*/packets/%s-*.json" % stage)):
        try:
            packet = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as e:
            unreadable.append((path, "%s: %s" % (type(e).__name__, e)))
            continue
        if isinstance(packet, dict) and tickets and packet.get("ticket") in tickets:
            packets.append((path, packet))
    return packets, unreadable


def _unreadable_findings(sieve_name: str, row: dict, unreadable) -> list[dict]:
    if row["component"] != "chart":
        return []  # the berth owner carries the finding, exactly once per sweep
    return [_finding(
        sieve_name, row["component"],
        f"packet readable: {path.name}",
        expected=True, actual=False,
    ) for path, why in unreadable]


# ── THE FORWARDING ORDER (ticket watchme-emits-a-probe, 2026-07-30) ──────────
# A charted address can stop resolving two ways, and until this voyage the gate
# could only see one of them.
#
#   DRIFT — the world moved and the chart did not know. This is the 2026-07-24
#   failure the ref sieves were built for: 'done' reported while the files stood
#   unmoved. The address names nothing and nothing else names it either.
#
#   A MOVE — the build's own charted plan renamed the thing. Measured here, in
#   anger: this ticket's decompose piece (f) was 'the CALLBACK -> PROBE rename,
#   run FIRST so nothing else is built on the retired word', and running it first
#   is exactly what falsified the chart's own orient refs and survey holdings.
#   Five findings, all correct, none of them drift. The berths are records of
#   truth and may not be edited to look consistent, so the disposition cannot be
#   a quieter chart — it has to be a named successor.
#
# So: a missing address is a finding UNLESS the ticket that charted it records
# where it WENT. The tolerance is not a softening — the gate still measures the
# world, it just measures the far end of a declared move instead of the near end,
# and both ends are checked. An order that forwards to nothing, or forwards an
# address that still resolves, disposes nothing and reds by its own name.


def _forwarding_map(ticket_id) -> dict:
    """The VALID entries of a ticket's forwarding order, ``{from: to}``.

    Only well-shaped entries whose ``to`` resolves and whose ``from`` does not are
    returned, so a broken order grants no tolerance at all — the charted-ref
    finding stands AND ``forwarding_order_resolves`` fires. Two loud records
    beat one silent pass."""
    filed = ticket_path(ticket_id, root=_TICKETS_ROOT)
    if filed is None:
        return {}
    try:
        ticket = _tf.read_ticket(filed)
    except (OSError, json.JSONDecodeError):
        return {}  # forwarding_order_resolves owns the unreadable-ticket finding
    return _valid_orders(ticket.get("forwarding"))


def _valid_orders(order) -> dict:
    """The VALID entries of one forwarding order, ``{from: to}`` — the one filter
    both hand-order readers apply, so the charting ticket's order and the
    cross-ticket index cannot disagree about which entries count."""
    if not isinstance(order, dict):
        return {}
    good = {}
    for old, entry in order.items():
        if not isinstance(old, str) or not old.strip() or not isinstance(entry, dict):
            continue
        to, why = entry.get("to"), entry.get("why")
        if not all(isinstance(v, str) and v.strip() for v in (to, why)):
            continue
        if ref_exists(old) or not ref_exists(to):
            continue
        good[old] = to
    return good


# ── THE CHAIN CROSSES A DISSOLUTION ──────────────────────────────────────────
# (ticket a-rename-chain-continues-through-a-later-dissolutions-forwarding-order,
# 2026-10-05)
#
# Git can say where a file went; only a hand can say what a deletion meant. When a
# rename is followed by a later ticket's build deleting the renamed file, the
# derived chain ends at an address that is gone, and the one record of where it
# went is the DELETING ticket's forwarding order — which the charting ticket never
# carries. Measured on the day: 21 of the sweep's 23 address findings were
# cairn/devices/ground_loop/ addresses that 6ae83e7e renamed and efb670ff1dd8's
# build (4313a42d) deleted, and efb670ff1dd8's order already named loop.py's and
# staleness.py's successors. The answer existed and was unreachable.
#
# The read is NOT "any ticket may answer for any address". An order is reached
# only at the end of the address's own rename chain. The DELETING ticket speaks
# first — git names the commit that removed the file, and a build commit's subject
# opens with its ticket id — because a dissolution can split one file several
# ways, and a charting ticket that cared about one role writes its own order for
# that role (5a4ec289bf15 forwards loop.py to the post-commit hook; efb670ff1dd8,
# which deleted it, forwards it to the roster). Where the deleter wrote nothing,
# the orders other tickets copied stand only if they all agree; two that disagree
# answer nothing.

_HAND_ORDER_INDEX: dict = {}


def _hand_order_index() -> dict:
    """Every filed ticket's valid forwarding entries, ``{from: to}``, once per
    (process, tickets root). A ``from`` two tickets forward to different places is
    left out: an address two hands disagree about has no successor."""
    key = str(_TICKETS_ROOT)
    if key not in _HAND_ORDER_INDEX:
        import glob as _glob
        tickets_dir = os.path.join(os.path.dirname(key), "CairnCommons", "tickets")
        seen: dict = {}
        from cairn.tools.base.ticket_file import plans, read_ticket
        for filed in plans(tickets_dir) if os.path.isdir(tickets_dir) else []:
            try:
                ticket = read_ticket(filed)
            except (OSError, json.JSONDecodeError):
                continue  # forwarding_order_resolves owns the unreadable ticket
            if not isinstance(ticket, dict):
                continue
            for old, to in _valid_orders(ticket.get("forwarding")).items():
                seen.setdefault(old, set()).add(to)
        _HAND_ORDER_INDEX[key] = {old: next(iter(tos))
                                  for old, tos in seen.items() if len(tos) == 1}
    return _HAND_ORDER_INDEX[key]


_hand_order_index.cache_clear = _HAND_ORDER_INDEX.clear  # type: ignore[attr-defined]


_DELETER_CACHE: dict = {}
_TICKET_SUBJECT = re.compile(r"([0-9a-f]{12})\b")


def _deleting_ticket(path: str, repo_root=None):
    """The ticket id the commit that deleted ``path`` opens its subject with, or
    ``None`` when that commit names no ticket. Raises GitUnreadable."""
    key = (str(repo_root or ""), path)
    if key not in _DELETER_CACHE:
        lines = _git_lines(repo_root, "log", "--diff-filter=D", "-1",
                           "--format=%s", "--", path)
        m = _TICKET_SUBJECT.match(lines[0]) if lines else None
        _DELETER_CACHE[key] = m.group(1) if m else None
    return _DELETER_CACHE[key]


_deleting_ticket.cache_clear = _DELETER_CACHE.clear  # type: ignore[attr-defined]


def continued_successor(address, repo_root=None, exists=None):
    """Where an address went when git's rename chain ends at a file a later build
    deleted: the deleting ticket's order for that file, else the one place every
    other order agrees on, else ``None``.

    Only an address with a rename record is continued, and only from the chain's
    final address — never from the address itself, which is the charting ticket's
    own order's business."""
    if not isinstance(address, str) or not address.strip():
        return None
    exists = exists or _default_exists
    if exists(address):
        return None
    root = str(repo_root) if repo_root else CAIRN_ROOT
    succ, finals, _tracked = _successor_index(str(repo_root) if repo_root else "")
    key = _repo_relative(address, root)
    dress = (lambda p: os.path.join(root, p)) if key != address else (lambda p: p)
    if key not in succ:
        # DELETED OUTRIGHT, NO RENAME CHAIN (ticket 6e1d0a5c3b27): only the deleter's
        # own order answers — the copies other tickets carry never do, because nothing
        # chains them to this address. Measured 2026-11-19: e4a12d8e0cbf deleted the
        # outline with no rename; 109 constrain + 30 orient berths stood red behind it.
        deleter = _deleting_ticket(key, repo_root)
        to = _forwarding_map(deleter).get(key) if deleter else None
        return dress(to) if to and exists(dress(to)) else None
    final = finals.get(key)
    if not final or final == key or exists(dress(final)):
        return None  # no settled chain, or derived_successor already answered it
    deleter = _deleting_ticket(final, repo_root)
    to = (_forwarding_map(deleter).get(final) if deleter else None) \
        or _hand_order_index().get(final)
    if to and exists(dress(to)):
        return dress(to)
    return None


# ── THE SECOND SUCCESSOR DOOR: DERIVED, NOT AUTHORED ─────────────────────────
# (ticket a-bulk-move-forwards-itself-from-gits-own-rename-record, 2026-08-17)
#
# The hand-authored order above works and does not SCALE. Measured on the day it
# was written: a single reorg left 465 findings of this class across 14 of 29
# components — the door to proven-space closed on half the system — and clearing
# base's share took 40 hand-written entries across 4 tickets, every one of them
# transcribed from `git log --diff-filter=R`. A hand copying a machine-readable
# record one line at a time is a settled answer being re-derived (Law 1), and the
# copy can drift from the record it came from.
#
# So git's rename record is the SECOND door, and the precedence is not an
# implementation detail: THE HAND WINS. A rename record can only say where a file
# went; it cannot say what a DISSOLUTION meant, and a dissolution is precisely
# where the hand is the only competent witness (this ticket's gate 3).
#
# A DIRECTORY IS A CONSENSUS OVER ITS FILES, NOT A SOURCE. Git tracks files, so it
# never records a directory rename at all. The successor of a directory is read off
# where its files went — and by PLURALITY, not unanimity, because a bulk move is
# never unanimous: stragglers move separately, in their own commits, days later.
# Measured before this was built, over base's 71 unresolved addresses: plurality
# answered 67, unanimity 64, and the three it lost were real bulk moves voting
# 6-1-1, 9-1 and 9-1. The vote is bounded from the other side too — only kids whose
# path SUFFIX survived may vote (a file that was renamed AND moved says nothing
# about its directory), and the winner must hold a STRICT majority.
#
# BOTH ENDS ARE CHECKED, exactly as they are for the hand: the successor must
# resolve and the source must not. A derived forward into a hole is the same hollow
# claim as the missing address it disposed, one indirection later — and a derived
# forward to a target that exists and is WRONG is worse, because a hole reds at the
# next sieve and wrong-but-live goes green and gets leaned on (Law 8: a false green
# is worse here than a red, because a peer leans on it).
#
# NOTHING IS PERSISTED. The record is read from git at inspection time and memoized
# in memory for the life of the process. A checked-in table of derived forwards is
# this ticket's wrong-intent clause (2) — it recreates the hand-maintained second
# copy under a machine's name — and it would be runtime state in class-space
# besides. One git snapshot per inspection is also the correct semantics: an
# inspection is a measurement of one moment.

_default_exists = ref_exists  # the production predicate, named so a proof can
                              # assert the injectable seam has not become a second
                              # spelling of what 'resolves' means


class GitUnreadable(RuntimeError):
    """Git could not be read for the rename record.

    RAISED, NEVER RETURNED AS AN EMPTY RECORD. The two are the same number and the
    opposite fact: an empty record makes every address unresolvable and the residue
    maximal, so the report reads 'the corpus owes a hundred hand entries' when the
    truth is 'git did not answer'. Both are zero forwards; only one is true, and
    they want opposite dispositions."""


def _git_lines(repo_root, *args: str) -> list[str]:
    import subprocess  # local: keeps the module's import surface honest about
                       # what is a hard dependency of merely IMPORTING the gate
    root = str(repo_root if repo_root is not None else CAIRN_ROOT)
    try:
        out = subprocess.run(["git", "-C", root, *args], capture_output=True,
                             text=True, check=True, timeout=60, **windowless_kwargs())
    except (OSError, subprocess.SubprocessError) as e:
        raise GitUnreadable("git %s at %s: %s: %s"
                            % (" ".join(args), root, type(e).__name__, e)) from e
    return out.stdout.splitlines()


def rename_records(repo_root=None) -> tuple:
    """Git's own record of every rename in this repository, oldest first, as
    ``((from, to), ...)``.

    ``-M`` and no ``-C``: the ticket's gate (1) named ``-C`` and the measurement
    disposed it — git emits no copy records without ``--find-copies-harder``, so the
    two flag sets produce an identical record (re-taken, not cited, at
    ``proofs/test_forwarding_derivation.py``). Where copy detection DOES surface, it
    feeds the directory vote a wrong-but-existing target, which is this ticket's
    wrong-intent clause (5) arriving through a flag nobody questioned."""
    pairs = []
    for line in _git_lines(repo_root, "log", "--diff-filter=R", "-M",
                           "--name-status", "--reverse", "--pretty=format:"):
        if not line.startswith("R"):
            continue
        parts = line.split("\t")
        if len(parts) != 3 or not parts[1] or not parts[2]:
            continue
        pairs.append((parts[1], parts[2]))
    return tuple(pairs)


def tracked_files(repo_root=None) -> frozenset:
    """Every path git tracks right now. The directory vote counts only kids whose
    successor the repository still holds."""
    return frozenset(p for p in _git_lines(repo_root, "ls-files") if p)


def _follow_renames(address: str, succ: dict, limit: int = 64):
    """Walk a rename chain to its end. ``None`` on a cycle or a walk that will not
    settle — a gate that can hang is a gate that stops being run."""
    seen, cur = set(), address
    for _ in range(limit):
        if cur in seen:
            return None
        seen.add(cur)
        nxt = succ.get(cur)
        if nxt is None:
            return cur
        cur = nxt
    return None


def _directory_successor(directory: str, finals: dict, tracked, exists):
    """Where a DIRECTORY went, read off its files by strict-majority plurality.

    Only a kid whose path suffix survived the move may vote, and only if its
    successor is still tracked. A leader without a strict majority is not a
    consensus about where a directory went — it is a directory that came apart, and
    the honest answer for one of those is silence (this ticket's wrong-intent
    clause 5: a target that exists and is wrong disposes a real finding and reds
    nothing)."""
    prefix = directory.rstrip("/") + "/"
    votes: dict = {}
    for kid, final in finals.items():
        if not kid.startswith(prefix) or final is None or final not in tracked:
            continue
        rel = kid[len(prefix):]
        if final.endswith("/" + rel):
            home = final[: -(len(rel) + 1)]
            votes[home] = votes.get(home, 0) + 1
    if not votes:
        return None
    total = sum(votes.values())
    best, count = max(sorted(votes.items()), key=lambda kv: kv[1])
    if count * 2 <= total:
        return None
    return best if exists(best) else None


def _successor_index_uncached(root_key: str):
    succ = {}
    for old, new in rename_records(repo_root=root_key or None):
        succ[old] = new  # oldest-first, so a later rename overwrites an earlier one
    finals = {old: _follow_renames(old, succ) for old in succ}
    return succ, finals, tracked_files(repo_root=root_key or None)


_SUCCESSOR_CACHE: dict = {}


def _successor_index(root_key: str):
    """One git snapshot per (process, repository) — in memory, never on disk."""
    if root_key not in _SUCCESSOR_CACHE:
        _SUCCESSOR_CACHE[root_key] = _successor_index_uncached(root_key)
    return _SUCCESSOR_CACHE[root_key]


_successor_index.cache_clear = _SUCCESSOR_CACHE.clear  # type: ignore[attr-defined]


def _repo_relative(address: str, root) -> str:
    """Git's rename record is repo-RELATIVE, and charted addresses are not.

    MEASURED on first live fire, and it is the reason this function exists rather
    than a tidiness: 29 of the corpus's 38 residual addresses were spelled
    absolutely, and 28 of them had a perfectly good rename record sitting in git
    under their relative name. The derivation was answering 'no successor' for the
    wrong reason — a false negative, which is the safe direction (it reds loudly)
    and still wrong. An address outside the repo comes back untouched: git has
    nothing to say about it, and saying nothing IS the answer there."""
    if not os.path.isabs(address):
        return address
    root = os.path.normpath(str(root))
    norm = os.path.normpath(address)
    if norm.startswith(root + os.sep):
        return norm[len(root) + 1:]
    return address


def derived_successor(address, repo_root=None, exists=None):
    """Where git says this address went, or ``None`` — and ``None`` is a real
    answer, not a failure.

    ``exists`` is injectable so a proof can ask about a synthetic repository; the
    default is ``ref_exists``, the same predicate the berth gate used to admit the
    address in the first place, so the judge and the gate cannot disagree about
    what resolving means."""
    if not isinstance(address, str) or not address.strip():
        return None
    exists = exists or _default_exists
    if exists(address):
        return None  # a live address is never forwarded out from under itself
    root = str(repo_root) if repo_root else CAIRN_ROOT
    succ, finals, tracked = _successor_index(str(repo_root) if repo_root else "")
    key = _repo_relative(address, root)
    # THE ANSWER COMES BACK IN THE FORM IT WAS ASKED IN. An absolute question
    # answered relatively hands a reader an address it has to re-root itself, and
    # the whole point of a successor is that it can be USED.
    dress = (lambda p: os.path.join(root, p)) if key != address else (lambda p: p)
    if key in succ:
        final = finals.get(key)
        if final and final != key and final in tracked and exists(dress(final)):
            return dress(final)
        return None
    got = _directory_successor(key, finals, tracked,
                               lambda p: exists(dress(p)))
    return dress(got) if got else None


def resolves_to(address, ticket_id, repo_root=None, exists=None, exists_in_repo=False):
    """THE SUCCESSOR ORDER, SPELLED FOR CALLERS OUTSIDE THIS MODULE — and it is
    the same order, not a second one: this delegates, and ``_resolves_to`` below
    remains the only body holding the precedence.

    Added 2026-08-17 (ticket a-deposit-stands-downstream-of-a-move), because the
    successor family had grown a hole in its own naming: ``derived_successor`` and
    ``forwarding_residue`` are public, ``_forwarding_map`` and ``_resolves_to``
    are private — and the private one is the ONLY of the four that carries the
    precedence rule. So a second component needing 'where did this address go'
    could reach a public name for either HALF of the answer, and had to go through
    an underscore for the whole of it. That is the shape in which a rule gets
    copied instead of composed, and the copy is exactly what
    one-owner-for-the-instance-address was born of.

    The delegation rather than a rename is deliberate and was priced: renaming
    would edit the three sieves and this module's own proof, killing
    build_inspector's seal for a component outside that voyage's bounds. One body,
    two spellings, and the spelling a stranger reaches for is the public one.

    ``exists_in_repo`` (ticket 17d570c10390): a caller outside codemother asks this over the
    ``inspect`` verb, and a callable does not cross a bus. hollow asked existence of the fixture
    repo with ``lambda a: (Path(a) if absolute else repo_root / a).exists()``; this flag is that
    predicate, named, so the ask carries it as a boolean."""
    if exists_in_repo and exists is None and repo_root is not None:
        root = Path(repo_root)
        exists = lambda a: (Path(a) if Path(a).is_absolute() else root / a).exists()  # noqa: E731
    return _resolves_to(address, ticket_id, repo_root=repo_root, exists=exists)


def _resolves_to(address, ticket_id, repo_root=None, exists=None):
    """THE ONE SUCCESSOR RESOLVER the three address sieves compose.

    Precedence: the ticket's hand-authored order first, git's rename record second,
    and, where that record ends at a file a later build deleted, the deleting
    ticket's order for that file third (continued_successor).
    One rule with one spelling — the neighbouring voyage
    (one-owner-for-the-instance-address) was born of the same rule spelled twice in
    two seats that then drifted apart, and two answers to 'where did this address
    go' would be that defect again."""
    hand = _forwarding_map(ticket_id).get(address)
    if hand:
        return hand
    try:
        return (derived_successor(address, repo_root=repo_root, exists=exists)
                or continued_successor(address, repo_root=repo_root, exists=exists))
    except GitUnreadable:
        return None  # the residue report owns the reader's failure and says so
                     # by name; a sieve's job is not to turn it into a finding
                     # about the component that happened to be crossing


def forwarding_residue(comp_dir=None) -> dict:
    """WHAT A HAND STILL OWES — the charted addresses no successor door can reach.

    Gate (4) of this ticket: the derivation is MEASURED, not asserted. A residue
    nobody can enumerate is a residue nobody owes, so this reports the count AND
    the named list, per address, with the tickets that charted it.

    ``reader_failed`` is the field that keeps the report honest at its worst
    moment: zero-because-everything-resolved and zero-because-git-said-nothing are
    the same number, and this is where they are made different.

    THE UNIT IS THE (ADDRESS, TICKET) PAIR, NOT THE ADDRESS — and that is a defect
    this report had until its second live fire. A forwarding order is one TICKET's
    record of what ITS build moved, so the sieve asks only the order of the ticket
    whose packet drew the finding. A residue keyed on the address alone accepts an
    answer from any ticket that ever charted it, which is strictly more generous
    than the gate it reports for: one instance-space address read CLEAN here while
    the sieve still redded it, because a neighbouring voyage's ticket carried the
    entry and the charting one did not. A residue that reports less work than a
    hand actually owes is the report failing at its one job.

    SO ``asked`` AND ``answered`` ARE PAIR COUNTS AND ``answers`` IS AN
    ADDRESS-KEYED INDEX — different units on purpose, and the difference is a
    measurement rather than a caveat. One address asked under two tickets is two
    pairs and one entry, and it can appear in ``answers`` AND ``unanswered`` at
    once: measured on this corpus, ``cairn/chart/intention+why.json`` is answered
    for the ticket that carries a hand order and unanswered for the claimless
    packet that has no ticket to carry one. The accounting closes over pairs;
    reading completeness off ``len(answers)`` is reading the index for the ledger.
    """
    tickets = _component_tickets(Path(comp_dir)) if comp_dir is not None else None
    asked: dict = {}          # (address, ticket) -> None, in first-seen order
    reader_failed = None
    if _CHART_BERTHS.is_dir():
        for stage in ("orient", "constrain", "survey"):
            for path in sorted(_CHART_BERTHS.glob("*/packets/%s-*.json" % stage)):
                try:
                    packet = json.loads(path.read_text())
                except (OSError, json.JSONDecodeError):
                    continue  # the unreadable berth is its owner's finding, above
                if not isinstance(packet, dict):
                    continue
                tid = packet.get("ticket")
                if tickets is not None and tid not in tickets:
                    continue
                for addr in _charted_addresses(packet, stage):
                    if not ref_exists(addr):
                        asked[(addr, tid if isinstance(tid, str) else None)] = None
    answers, answered_by, unanswered_pairs, answered_pairs = {}, {}, [], 0
    for addr, tid in sorted(asked, key=lambda p: (p[0], p[1] or "")):
        got, by = None, None
        try:
            # The hand door needs a ticket; git does not — so a CLAIMLESS packet
            # still gets the derived door. Measured on first live fire: three
            # addresses sat in the residue with a perfectly good rename record
            # behind them, purely because there was no ticket to look an order up
            # under.
            got = _resolves_to(addr, tid)
            by = (tid if tid and _forwarding_map(tid).get(addr) == got
                  else "git" if derived_successor(addr) == got else "dissolution")
        except GitUnreadable as e:                           # pragma: no cover
            got, by, reader_failed = None, None, str(e)
        if got is None and reader_failed is None:
            try:
                derived_successor(addr)     # the reader's health, asked separately
            except GitUnreadable as e:
                reader_failed = str(e)
        if got:
            answered_pairs += 1
            answers[addr] = got
            answered_by[addr] = by   # WHICH door answered — the hand order and the
                                     # derivation are different authorities, and an
                                     # answer that cannot say which one it came from
                                     # cannot be audited (Law 3)
        else:
            unanswered_pairs.append({"address": addr, "charted_by": tid})
    return {"asked": len(asked), "answered": answered_pairs, "answers": answers,
            "answered_by": answered_by, "unanswered": unanswered_pairs,
            "reader_failed": reader_failed}


def _charted_addresses(packet: dict, stage: str) -> list:
    """The addresses a berthed packet claims the world holds — read through the same
    fields the three sieves read, so the residue cannot report on a different
    population than the one the gate judges."""
    out = []
    if stage == "orient":
        refs = packet.get("refs")
        if isinstance(refs, list):
            out += [r for r in refs if isinstance(r, str) and r.strip()]
    elif stage == "constrain":
        for c in packet.get("constraints") or []:
            if isinstance(c, dict) and isinstance(c.get("source"), str):
                out.append(c["source"])
    elif stage == "survey":
        for h in packet.get("holdings") or []:
            if isinstance(h, dict) and isinstance(h.get("address"), str):
                out.append(h["address"])
    return out


def forwarding_order_resolves(row: dict, comp_dir: Path) -> list[dict]:
    """A ticket's forwarding order is checked in the world at both ends: every
    entry says where an address WENT (``to``, which must resolve) and WHY, and
    forwards an address that genuinely no longer resolves.

    Provenance: 2026-07-30 — ticket watchme-emits-a-probe's own WATCHME crossing
    was refused with five findings (one orient ref, four survey holdings) naming
    base's callback module, its crossing proof, and the homeless intention — the
    three addresses the ticket's OWN decompose piece (f) had renamed hours
    earlier. A chart that plans a rename falsifies its own refs by succeeding,
    and the ref sieves could not tell that from the drift they were taught by.
    This sieve is the other half: the tolerance exists only where a ticket has
    named the successor, permanently, on the record of truth. Forwarding to
    something that is not there, or forwarding a live address out from under
    itself, is exactly the laundering the tolerance must not enable — so both
    red here rather than passing quietly through the sieves that consult it.
    """
    findings = []
    for tid in sorted(_component_tickets(comp_dir)):
        filed = ticket_path(tid, root=_TICKETS_ROOT)
        if filed is None:
            continue  # a ticket not on file is another gate's finding, not this one's
        try:
            ticket = _tf.read_ticket(filed)
        except (OSError, json.JSONDecodeError) as e:
            findings.append(_finding(
                "forwarding_order_resolves", row["component"],
                f"ticket readable: {tid} ({type(e).__name__})",
                expected=True, actual=False,
            ))
            continue
        order = ticket.get("forwarding")
        if order is None:
            continue  # most tickets move nothing; absence is the normal case
        if not isinstance(order, dict):
            findings.append(_finding(
                "forwarding_order_resolves", row["component"],
                f"forwarding order shaped: {tid}",
                expected=True, actual=False,
            ))
            continue
        for old, entry in order.items():
            ev = {"ticket": tid, "from": old, "entry": entry}
            if not isinstance(old, str) or not old.strip() or not isinstance(entry, dict):
                findings.append(_finding(
                    "forwarding_order_resolves", row["component"],
                    f"forwarding entry shaped: {old!r}",
                    expected=True, actual=False,
                ))
                continue
            to, why = entry.get("to"), entry.get("why")
            if not all(isinstance(v, str) and v.strip() for v in (to, why)):
                findings.append(_finding(
                    "forwarding_order_resolves", row["component"],
                    f"forwarding entry complete: {old!r}",
                    expected=True, actual=False,
                ))
                continue
            if not ref_exists(to):
                findings.append(_finding(
                    "forwarding_order_resolves", row["component"],
                    f"forwarding successor resolves: {old!r} -> {to!r}",
                    expected=True, actual=False,
                ))
                continue
            if ref_exists(old):
                findings.append(_finding(
                    "forwarding_order_resolves", row["component"],
                    f"forwarding source retired: {old!r} -> {to!r}",
                    expected=True, actual=False,
                ))
    return findings


def charted_refs_resolve(row: dict, comp_dir: Path) -> list[dict]:
    """A promoted build must still match what its packet charted: every ref the
    orient packet carried must resolve at promotion time — or the ticket must say
    where it went (see the forwarding order above).

    Provenance: 2026-07-24 — 'done' reported while the files stood unmoved (the
    sharpest claim-vs-world drift on record). The packet is the claim, the
    promotion is the moment, this sieve is the comparison — through the berth
    gate's own ref semantics (cairn.devices.codemother.machines.orient.orient.ref_exists), so the judge and
    the gate that admitted the refs cannot disagree.
    """
    packets, unreadable = _charted_packets(comp_dir, "orient")
    findings = _unreadable_findings("charted_refs_resolve", row, unreadable)
    for path, packet in packets:
        refs = packet.get("refs")
        if not isinstance(refs, list):
            continue  # shaped at the berth door; unreachable through it
        tid = packet.get("ticket")
        missing = [r for r in refs if not isinstance(r, str) or not ref_exists(r)]
        missing = [r for r in missing
                   if not (isinstance(r, str) and _resolves_to(r, tid))]
        if missing:
            findings.append(_finding(
                "charted_refs_resolve", row["component"],
                f"charted refs resolve: {', '.join(map(str, missing))}",
                expected=True, actual=False,
            ))
    return findings


# ── THE JUDGES BEFORE THE JUDGED (ticket constrain-filters, 2026-07-28) ──────
# Akien's higher-order build-the-test-first: the acceptance gate for the constrain
# brick's output, installed and proved BEFORE the constrain module exists. The judge
# is the inspector's — behind the inspector's write-gate — and the future constrain
# berth door COMPOSES it (imports judge_constrain; never the reverse), so the module
# structurally cannot shape its own acceptance criteria. One implementation, two
# mouths: the door refuses at berth time, these sieves re-judge at promotion.

CONSTRAIN_ROSTER = ("constraint_traces", "constraint_bounds_complete")


def _attendance(frags, roster):
    """Group judge fragments into attendance records — one per roster member.

    The attendance record is emitted by the judge, not asserted by the caller
    (ticket a-judge-declares-its-attendance, falsifier clause 4). A judge that
    ran produces {judge, ran, findings}; a judge absent from the return never ran.
    """
    by_judge = {name: [] for name in roster}
    for f in frags:
        by_judge[f["judge"]].append(f)
    return [{"judge": name, "ran": True, "findings": findings}
            for name, findings in sorted(by_judge.items())]


def judge_constrain(packet: dict) -> list[dict]:
    """The pure judge over ONE constrain packet — attendance records per judge,
    each carrying its findings (possibly empty). Composed by the berth door and
    wrapped by the gate sieves below; if the two mouths ever disagree, this
    function's singleness is the broken claim."""
    frags = []
    if is_skeleton(packet.get("constraints")) and is_skeleton(packet.get("bounds")):
        return _attendance(frags, CONSTRAIN_ROSTER)
    for i, c in enumerate(packet.get("constraints") or []):
        if not isinstance(c, dict):
            frags.append({
                "judge": "constraint_traces",
                "finding": "constraint %d is not a dict" % i,
                "evidence": {"index": i, "got": type(c).__name__},
                "why_it_matters": "a constraint that has no shape can name no source "
                                  "— untraceable by construction.",
            })
            continue
        source = c.get("source")
        if not isinstance(source, str) or not source.strip() or not ref_exists(source):
            frags.append({
                "judge": "constraint_traces",
                "finding": "constraint %d names a source that does not resolve" % i,
                "evidence": {"index": i, "source": source, "text": c.get("text")},
                "why_it_matters": "an invented constraint is fabricated attribution "
                                  "wearing a bound's costume (the 2026-07-26 class): "
                                  "a bound nobody set binds nobody, and a bound that "
                                  "cites nothing cannot be challenged.",
            })
    bounds = packet.get("bounds")
    for side in ("in", "out"):
        vals = bounds.get(side) if isinstance(bounds, dict) else None
        if (not isinstance(vals, list) or not vals
                or any(not isinstance(x, str) or not x.strip() for x in vals)):
            frags.append({
                "judge": "constraint_bounds_complete",
                "finding": "bounds.%s is missing, empty, or malformed" % side,
                "evidence": {"side": side, "got": vals},
                "why_it_matters": "the founding failure (the 2026-07-28 carrier miss) "
                                  "was bounds-checking that never ran to completion — "
                                  "an empty side is exactly that failure as data; a "
                                  "packet must say what is OUT, not just what is in.",
            })
    return _attendance(frags, CONSTRAIN_ROSTER)


def _judge_charted(row: dict, comp_dir: Path, stage: str, judge,
                   judge_name: str, report_unreadable: bool = False) -> list[dict]:
    """One wrapper for every stage's pure judge — the promotion-side mouth. Each
    stage's sieves pass their own judge fn; growing a parallel wrapper per stage
    would be the drift the import_map correction just retired from the proofs."""
    packets, unreadable = _charted_packets(comp_dir, stage)
    findings = _unreadable_findings(judge_name, row, unreadable) if report_unreadable else []
    for path, packet in packets:
        for att in judge(packet):
            if att["judge"] == judge_name:
                for frag in att["findings"]:
                    ev = dict(frag.get("evidence") or {}, berth=str(path),
                              ticket=packet.get("ticket"))
                    findings.append(_finding(
                        judge_name, row["component"], frag["finding"],
                        expected=True, actual=False, **ev))
    return findings


def constraint_traces(row: dict, comp_dir: Path) -> list[dict]:
    """Every constraint in a charted constrain packet names a source that resolves.

    Provenance: 2026-07-26 — the fabricated-attribution class (an echo label
    attesting an unhappened push; a misattributed ruling the same week). Installed
    2026-07-28 BEFORE the constrain module exists, on Akien's ordering ruling
    ('we set up it's inspector sieves first') — the failure predates the module,
    so tooth 10 holds: this sieve was taught by a real, dated failure.

    THE FORWARDING ORDER IS CONSULTED HERE TOO, and until 2026-08-14 it was not.
    That was not a decision — it was the shape of the day the tolerance was built.
    On 2026-07-30 the moving ticket's own refusal named one orient ref and four
    survey holdings, so the successor door was fitted to exactly those two sieves
    and this third one, whose findings were not in that day's set, kept the flat
    rule. A constraint's ``source`` is an address in the same sense a holding's
    ``address`` is, and a move breaks it identically; MEASURED at the crossing
    that found this — ground_loop reds 52, of which 40 are disposed by a
    forwarding order and the remaining 12 are constraint sources ALREADY
    FORWARDED on the same tickets, with the successor resolving, by an order this
    sieve did not read. A tolerance that covers two of three sieves is not a
    narrower tolerance, it is an unmeasurable one.

    The asymmetry that IS deliberate is preserved exactly as ``survey_holdings_
    resolve`` states it: ``judge_constrain`` is also the BERTH DOOR's mouth, where
    every source resolves by definition, so the pure judge keeps the flat rule and
    only the promotion side — the one that alone stands downstream of a move —
    disposes. Both ends of every entry are still checked in the world.
    """
    findings = _judge_charted(row, comp_dir, "constrain", judge_constrain,
                              "constraint_traces", report_unreadable=True)
    return [f for f in findings
            if not _resolves_to((f.get("values") or {}).get("source"),
                                (f.get("values") or {}).get("ticket"))]


def constraint_bounds_complete(row: dict, comp_dir: Path) -> list[dict]:
    """A charted constrain packet declares BOTH in-bounds and out-of-bounds,
    non-empty — an empty 'out' is bounds-checking that never ran to completion.

    Provenance: 2026-07-28 — the web-server carrier miss (CC--): premature
    convergence collapsed the bounds question into pattern-match and the carrier
    was missed. Installed the same day, before the constrain module exists (the
    judges-before-the-judged ordering, Akien's higher-order build-the-test-first).
    """
    return _judge_charted(row, comp_dir, "constrain", judge_constrain,
                          "constraint_bounds_complete")


# ── THE JUDGES BEFORE THE JUDGED, SECOND INSTANCE (ticket survey-filters) ────
# The acceptance gate for the SURVEY brick's output, installed before the survey
# module exists — the move constrain-filters filed as 'pattern, not rule, until a
# second instance proves it' (edge (b)); this is that instance. Same physics: the
# judge is the inspector's, the future berth door composes it, never the reverse.

SURVEY_ROSTER = ("survey_holdings_resolve", "survey_coverage_complete")


def judge_survey(packet: dict) -> list[dict]:
    """The pure judge over ONE survey packet — fragments tagged by owning sieve.
    A survey asserts an inventory: HOLDINGS must be held by the world (address
    resolves), and the sweep's COVERAGE must be on record (sought non-empty; every
    absence carrying the measure that established it — an absence is a claim)."""
    frags = []
    if is_skeleton(packet.get("holdings")) and is_skeleton(packet.get("sought")) \
            and is_skeleton(packet.get("absences")):
        return _attendance(frags, SURVEY_ROSTER)
    for i, h in enumerate(packet.get("holdings") or []):
        if not isinstance(h, dict) or not isinstance(h.get("what"), str) \
                or not h.get("what").strip():
            frags.append({
                "judge": "survey_holdings_resolve",
                "finding": "holding %d has no shape (needs non-empty 'what' + 'address')" % i,
                "evidence": {"index": i, "got": h},
                "why_it_matters": "a holding that names no thing can be checked "
                                  "against nothing — uninspectable by construction.",
            })
            continue
        address = h.get("address")
        if not isinstance(address, str) or not address.strip() or not ref_exists(address):
            frags.append({
                "judge": "survey_holdings_resolve",
                "finding": "holding %d names an address that does not resolve" % i,
                "evidence": {"index": i, "what": h.get("what"), "address": address},
                "why_it_matters": "a holding the world does not hold is state "
                                  "reported from records (the 2026-07-26/27 class: "
                                  "wrong about the world three times in one morning) "
                                  "— downstream builds on an inventory of nothing.",
            })
    sought = packet.get("sought")
    if (not isinstance(sought, list) or not sought
            or any(not isinstance(s, str) or not s.strip() for s in sought)):
        frags.append({
            "judge": "survey_coverage_complete",
            "finding": "sought is missing, empty, or malformed",
            "evidence": {"got": sought},
            "why_it_matters": "an empty sought means the sweep never ran wide — "
                              "the stone-1 failure (2026-07-28: a parallel roster "
                              "built because the survey that would have found the "
                              "settled component never happened); a survey must "
                              "say where the light was pointed.",
        })
    for i, a in enumerate(packet.get("absences") or []):
        if not isinstance(a, dict) or not all(
                isinstance(a.get(k), str) and a.get(k).strip()
                for k in ("what", "measure")):
            frags.append({
                "judge": "survey_coverage_complete",
                "finding": "absence %d lacks its measure (needs non-empty 'what' + 'measure')" % i,
                "evidence": {"index": i, "got": a},
                "why_it_matters": "an absence is a claim, and an unmeasured absence "
                                  "is the most dangerous claim in the preamble — "
                                  "'logging: 0 of 13' (2026-07-27) was an absence "
                                  "established by word-grep; the measure must "
                                  "travel with the claim so it can be challenged.",
            })
    return _attendance(frags, SURVEY_ROSTER)


def survey_holdings_resolve(row: dict, comp_dir: Path) -> list[dict]:
    """Every holding in a charted survey packet names an address that resolves —
    through the berth gate's own ref semantics, so the two mouths agree.

    Provenance: 2026-07-26/27 — system state reported from records, wrong about
    the world three times in one morning (device_census's seeding failures); and
    2026-07-28, stone 1's parallel charter-glob roster — a build begun without
    surveying the settled territory. Installed 2026-07-28 BEFORE the survey
    module exists (judges-before-the-judged, second instance — the pattern
    constrain-filters filed at edge (b), proven by this use).

    THE FORWARDING ORDER IS CONSULTED HERE, NOT IN THE JUDGE, and the asymmetry
    is the point (2026-07-30). ``judge_survey`` is also the BERTH DOOR's mouth,
    and at berth time every holding resolves by definition — that is what makes
    it a holding. Teaching the pure judge about successors would hand the door a
    tolerance it has no moment to need, and would let a packet be berthed naming
    an address that was already gone. So the door keeps the flat rule and only
    the promotion side, which alone stands downstream of a move, disposes.
    """
    findings = _judge_charted(row, comp_dir, "survey", judge_survey,
                              "survey_holdings_resolve", report_unreadable=True)
    return [f for f in findings
            if not _resolves_to((f.get("values") or {}).get("address"),
                                (f.get("values") or {}).get("ticket"))]


def survey_coverage_complete(row: dict, comp_dir: Path) -> list[dict]:
    """A charted survey packet declares what it SOUGHT (non-empty), and every
    absence claim carries the measure that established it.

    Provenance: 2026-07-27 — 'logging: 0 of 13': an absence claimed from a
    word-grep (a mention-measure that missed the capability), collapsing three
    times in one morning. Installed 2026-07-28, before the survey module exists —
    an absence without its measure is that failure as data.
    """
    return _judge_charted(row, comp_dir, "survey", judge_survey,
                          "survey_coverage_complete")


# ── THE JUDGES BEFORE THE JUDGED, THIRD APPLICATION (ticket decompose-filters) ──
# The acceptance gate for the DECOMPOSE brick's output, installed before the
# decompose module exists — the ordering is routine now (proven at n=2 by
# survey-filters). Same physics: the judge is the inspector's, the future berth
# door composes it, never the reverse. The judge reads the packet's survey_ref
# berth with its OWN minimal read — importing chart's chain reader would be the
# inspector importing from the module family it judges.

DECOMPOSE_ROSTER = ("decompose_builds_absences", "decompose_composes_holdings")


def judge_decompose(packet: dict) -> list[dict]:
    """The pure judge over ONE decompose packet — fragments tagged by owning
    sieve. A decomposition derives from the chain or it is invented: a
    'compose' piece may only use addresses the survey berth HOLDS, a 'build'
    piece may only fill an absence the survey MEASURED — known-vs-novel as
    physics, a stage early."""
    frags = []
    if is_skeleton(packet.get("sub_problems")):
        return _attendance(frags, DECOMPOSE_ROSTER)
    holding_addrs, absence_whats, chain_ok = set(), set(), False
    ref = packet.get("survey_ref")
    try:
        with _open_berth(ref) as fh:
            berth = json.load(fh)
        holdings, absences = berth.get("holdings"), berth.get("absences")
        if isinstance(holdings, list) and isinstance(absences, list):
            holding_addrs = {h.get("address") for h in holdings
                             if isinstance(h, dict)}
            absence_whats = {a.get("what") for a in absences
                             if isinstance(a, dict)}
            chain_ok = True
    except (TypeError, OSError, ValueError):
        pass
    if not chain_ok:
        frags.append({
            "judge": "decompose_composes_holdings",
            "finding": "survey_ref does not read as a survey berth",
            "evidence": {"survey_ref": ref},
            "why_it_matters": "the chain broke — a split that cannot be checked "
                              "against the inventory that grounds it is a split "
                              "filled from the conversation, the step-skipping "
                              "the chain exists to make a build error.",
        })
    sub_problems = packet.get("sub_problems")
    if not isinstance(sub_problems, list) or not sub_problems:
        frags.append({
            "judge": "decompose_builds_absences",
            "finding": "sub_problems is missing, empty, or malformed",
            "evidence": {"got": sub_problems},
            "why_it_matters": "an empty decomposition hands downstream the whole "
                              "request ungrounded — every piece it then builds is "
                              "unmeasured against the inventory (the stone-1 "
                              "parallel-roster failure, wholesale).",
        })
        return _attendance(frags, DECOMPOSE_ROSTER)
    for i, sp in enumerate(sub_problems):
        if not isinstance(sp, dict) or not all(
                isinstance(sp.get(k), str) and sp.get(k).strip()
                for k in ("what", "why")) or sp.get("kind") not in ("compose", "build"):
            frags.append({
                "judge": "decompose_composes_holdings",
                "finding": "sub-problem %d has no shape (needs non-empty 'what' + "
                           "'why' + kind compose|build)" % i,
                "evidence": {"index": i, "got": sp},
                "why_it_matters": "a piece without its why cannot be adjudicated "
                                  "(the why is forced structurally, never a blank "
                                  "field), and a piece without a kind makes no "
                                  "checkable claim against the inventory.",
            })
            continue
        uses = sp.get("uses")
        if sp["kind"] == "compose":
            if (not isinstance(uses, list) or not uses
                    or any(not isinstance(u, str) or not u.strip() for u in uses)):
                frags.append({
                    "judge": "decompose_composes_holdings",
                    "finding": "compose sub-problem %d lists nothing it composes" % i,
                    "evidence": {"index": i, "what": sp["what"], "uses": uses},
                    "why_it_matters": "a compose claim with no addresses is a "
                                      "build wearing compose's costume — "
                                      "unchallengeable by construction.",
                })
                uses = []
        else:
            fills = sp.get("fills")
            if not isinstance(fills, str) or not fills.strip():
                frags.append({
                    "judge": "decompose_builds_absences",
                    "finding": "build sub-problem %d names no absence it fills" % i,
                    "evidence": {"index": i, "what": sp["what"], "fills": fills},
                    "why_it_matters": "build-minimal means building against a "
                                      "MEASURED absence — a build that cites none "
                                      "is work invented, not derived (the "
                                      "2026-07-24 substitution class).",
                })
            elif chain_ok and fills not in absence_whats:
                frags.append({
                    "judge": "decompose_builds_absences",
                    "finding": "build sub-problem %d fills %r — not a measured "
                               "absence in the survey berth" % (i, fills),
                    "evidence": {"index": i, "what": sp["what"], "fills": fills,
                                 "measured_absences": sorted(
                                     a for a in absence_whats if a)},
                    "why_it_matters": "what was never measured absent is either "
                                      "already held (stone 1's parallel roster, "
                                      "2026-07-28) or invented (2026-07-24 "
                                      "done-while-unmoved) — either way the piece "
                                      "bypassed the sweep.",
                })
            uses = uses if isinstance(uses, list) else []
        if chain_ok:
            for u in uses:
                if u not in holding_addrs:
                    frags.append({
                        "judge": "decompose_composes_holdings",
                        "finding": "sub-problem %d uses %r — not a holding the "
                                   "survey berth carries" % (i, u),
                        "evidence": {"index": i, "what": sp["what"], "uses": u},
                        "why_it_matters": "composition outside the measured "
                                          "inventory bypasses the sweep — the "
                                          "one-web-server drift (2026-07-28: the "
                                          "exception paralleled instead of the "
                                          "rule composed); if the piece needs it, "
                                          "the survey must hold it first.",
                    })
        # WHERE THE PIECE'S OUTPUT LANDS — and this mouth judges only a `writes_to`
        # that IS PRESENT. The decompose DOOR requires the field; this judge is also
        # the PROMOTION mouth (_judge_charted sweeps every standing berth claiming a
        # ticket the component owns), and the 51 berths charted before the field
        # existed never had it asked of them. Reading their silence as a finding
        # would red 51 healthy components against a spec that did not exist when
        # they were written — tooth 1 ("a healthy component draws a finding — a gate
        # that always fires gets unwired") and Law 9's bound read the other way. The
        # two-mouth asymmetry is deliberate, and it has precedent at
        # survey_holdings_resolve. Tagged under composes_holdings because that judge
        # already carries "every piece has its shape", which is what a malformed
        # output address is; the split is by claim, not by a third sieve nobody was
        # taught by.
        if "writes_to" in sp:
            frags += _writes_to_frags(i, sp)
    return _attendance(frags, DECOMPOSE_ROSTER)


def _writes_to_frags(i: int, sp: dict) -> list[dict]:
    """The findings a PRESENT ``writes_to`` can draw — never the finding of its absence.

    An address is judged on two things, and existence is NOT one of them: a build
    piece names the file it is about to create, so demanding existence would red
    exactly the case the field was added to carry. What is judged is that the address
    is a non-empty string and that it is INSIDE one of the two roots this system gates
    writes to: the cairn repo or its sibling CairnCommons, which is git-tracked and
    whose records pass the artifact door, and where a concept-piece's only output
    lands (ticket fb85042b8342; Akien's answer to open-90d38cb2bdca). A directory is a valid
    writes_to destination — multi-file build output lands in a directory, and 13 of
    638 charted addresses in the corpus are directories (measured 2026-09-01).
    """
    frags, addrs = [], sp.get("writes_to")
    if not isinstance(addrs, list) or not addrs:
        return [{
            "judge": "decompose_composes_holdings",
            "finding": "sub-problem %d declares a `writes_to` that is not a "
                       "non-empty list" % i,
            "evidence": {"index": i, "what": sp.get("what"), "writes_to": addrs},
            "why_it_matters": "a piece that names where its output lands and then "
                              "names nothing has an address field that reads as "
                              "answered while answering nothing — worse than the "
                              "absence, which at least measures as absent.",
        }]
    root = str(_REPO_ROOT)
    commons = str(_REPO_ROOT.parent / "CairnCommons")
    for addr in addrs:
        if not isinstance(addr, str) or not addr.strip():
            frags.append({
                "judge": "decompose_composes_holdings",
                "finding": "sub-problem %d declares `writes_to` entry %r, which is "
                           "not a non-empty string" % (i, addr),
                "evidence": {"index": i, "what": sp.get("what"), "entry": addr},
                "why_it_matters": "the address is handed downstream as a path; a "
                                  "non-string is a brief that cannot be assembled.",
            })
            continue
        resolved = os.path.normpath(os.path.join(root, addr))
        if not any(resolved == r or resolved.startswith(r + os.sep) for r in (root, commons)):
            frags.append({
                "judge": "decompose_composes_holdings",
                "finding": "sub-problem %d writes_to %r — outside the cairn repo and "
                           "CairnCommons" % (i, addr),
                "evidence": {"index": i, "what": sp.get("what"), "entry": addr,
                             "repo_root": root, "commons_root": commons},
                "why_it_matters": "a declared output outside the two roots this system "
                                  "owns is a write it does not gate and git cannot see "
                                  "(Law 6, and the class-space rule that runtime state "
                                  "never lands here); CairnCommons is the second root: "
                                  "git-tracked, its records pass the artifact door "
                                  "(Akien, open-90d38cb2bdca).",
            })
    return frags


def decompose_composes_holdings(row: dict, comp_dir: Path) -> list[dict]:
    """Every 'compose' piece in a charted decompose packet uses only addresses
    the survey berth actually holds, every piece has its shape, and the chain
    to the survey berth reads.

    Provenance: 2026-07-28 — stone 1's parallel charter-glob roster (a settled
    component rebuilt because the sweep went unreferenced) and the one-web-server
    drift (CC--: the /harbor exception paralleled instead of the pane rule
    composed). Installed 2026-07-28 BEFORE the decompose module exists — the
    judges-before-the-judged ordering, routine since survey-filters proved it.
    """
    return _judge_charted(row, comp_dir, "decompose", judge_decompose,
                          "decompose_composes_holdings", report_unreadable=True)


def decompose_builds_absences(row: dict, comp_dir: Path) -> list[dict]:
    """Every 'build' piece in a charted decompose packet fills an absence the
    survey berth MEASURED, verbatim — build-minimal as physics.

    Provenance: 2026-07-24 — done-while-unmoved (a substituted mechanism: work
    invented rather than derived from what the chain established; the cascade
    the chosen path implies IS the task). Installed 2026-07-28, before the
    decompose module exists.
    """
    return _judge_charted(row, comp_dir, "decompose", judge_decompose,
                          "decompose_builds_absences")


# ── THE JUDGES BEFORE THE JUDGED, FOURTH APPLICATION (ticket triage-filters) ──
# The acceptance gate for the TRIAGE brick's output, installed before the triage
# module exists. Same physics: the judge is the inspector's, the future berth
# door composes it, never the reverse. The judge reads the packet's decompose_ref
# berth with its OWN minimal read — same reason as judge_decompose above.

TRIAGE_ROSTER = ("triage_covers_the_split", "triage_reasons_the_order")


def judge_triage(packet: dict) -> list[dict]:
    """The pure judge over ONE triage packet — fragments tagged by owning
    sieve. A triage either ranks the derived work or quietly reshapes it: the
    ORDER must be a complete permutation of the split's pieces (nothing dropped,
    invented, or double-ordered — coverage as a multiset), and every entry must
    carry its why_now (the ranking standard stated, so the order can be
    adjudicated)."""
    frags = []
    if is_skeleton(packet.get("order")):
        return _attendance(frags, TRIAGE_ROSTER)
    piece_counts, chain_ok = {}, False
    ref = packet.get("decompose_ref")
    try:
        with _open_berth(ref) as fh:
            berth = json.load(fh)
        sub_problems = berth.get("sub_problems")
        if isinstance(sub_problems, list):
            for sp in sub_problems:
                if isinstance(sp, dict) and isinstance(sp.get("what"), str):
                    piece_counts[sp["what"]] = piece_counts.get(sp["what"], 0) + 1
            chain_ok = True
    except (TypeError, OSError, ValueError):
        pass
    if not chain_ok:
        frags.append({
            "judge": "triage_covers_the_split",
            "finding": "decompose_ref does not read as a decompose berth",
            "evidence": {"decompose_ref": ref},
            "why_it_matters": "the chain broke — a ranking that cannot be "
                              "checked against the split that grounds it is a "
                              "ranking filled from the conversation, the "
                              "step-skipping the chain exists to make a build "
                              "error.",
        })
    order = packet.get("order")
    if not isinstance(order, list) or not order:
        frags.append({
            "judge": "triage_covers_the_split",
            "finding": "order is missing, empty, or malformed",
            "evidence": {"got": order},
            "why_it_matters": "an empty triage ranks nothing — downstream "
                              "starts wherever is cheapest, which is the "
                              "unstated-standard reflex this gate exists to "
                              "stop.",
        })
        return _attendance(frags, TRIAGE_ROSTER)
    ordered_counts = {}
    for i, entry in enumerate(order):
        if not isinstance(entry, dict) or not isinstance(entry.get("what"), str) \
                or not entry.get("what").strip():
            frags.append({
                "judge": "triage_covers_the_split",
                "finding": "order entry %d has no shape (needs non-empty 'what' "
                           "+ 'why_now')" % i,
                "evidence": {"index": i, "got": entry},
                "why_it_matters": "an entry that names no piece covers nothing "
                                  "— uncheckable against the split by "
                                  "construction.",
            })
            continue
        what = entry["what"]
        ordered_counts[what] = ordered_counts.get(what, 0) + 1
        why_now = entry.get("why_now")
        if not isinstance(why_now, str) or not why_now.strip():
            frags.append({
                "judge": "triage_reasons_the_order",
                "finding": "order entry %d (%r) carries no why_now" % (i, what),
                "evidence": {"index": i, "what": what, "why_now": why_now},
                "why_it_matters": "an unreasoned rank cannot be adjudicated — "
                                  "the cheap-first reflex (the standing "
                                  "get-it-right-not-cheap CC--) hides exactly "
                                  "in unstated ranking standards; the 2026-07-23 "
                                  "solidify-the-layer-below inversion was "
                                  "adjudicable only because its why was stated.",
            })
    if chain_ok:
        for what, n in ordered_counts.items():
            have = piece_counts.get(what, 0)
            if have == 0:
                frags.append({
                    "judge": "triage_covers_the_split",
                    "finding": "the order ranks %r — not a piece the split "
                               "carries" % what,
                    "evidence": {"what": what,
                                 "split_pieces": sorted(piece_counts)},
                    "why_it_matters": "a ranked piece the split never derived "
                                      "is work invented at the ranking stage — "
                                      "the 2026-07-24 substitution class, one "
                                      "stage later.",
                })
            elif n > have:
                frags.append({
                    "judge": "triage_covers_the_split",
                    "finding": "the order ranks %r %d times; the split carries "
                               "it %d" % (what, n, have),
                    "evidence": {"what": what, "ordered": n, "split": have},
                    "why_it_matters": "a double-ordered piece is two copies of "
                                      "one truth — the bookkeeping drift "
                                      "position-is-rank exists to prevent.",
                })
        dropped = sorted(w for w, n in piece_counts.items()
                         if ordered_counts.get(w, 0) < n)
        if dropped:
            frags.append({
                "judge": "triage_covers_the_split",
                "finding": "the order drops pieces the split carries: %s"
                           % ", ".join(repr(w) for w in dropped),
                "evidence": {"dropped": dropped,
                             "split_pieces": sorted(piece_counts)},
                "why_it_matters": "a silent drop at triage is descoping without "
                                  "the word — the 2026-07-24 done-while-unmoved "
                                  "class (the expensive implied piece quietly "
                                  "deprioritized out of existence); descoping "
                                  "is a bounds question for Akien, never a "
                                  "ranking.",
            })
    return _attendance(frags, TRIAGE_ROSTER)


def triage_covers_the_split(row: dict, comp_dir: Path) -> list[dict]:
    """The order in a charted triage packet is a complete permutation of the
    decompose berth's pieces — nothing dropped, invented, or double-ordered —
    and the chain to the decompose berth reads.

    Provenance: 2026-07-24 — done-while-unmoved (the expensive piece the chosen
    path implied was silently dropped for a cheaper substitute; the drop began
    as a triage defect). Installed 2026-07-28 BEFORE the triage module exists —
    the judges-before-the-judged ordering, fourth application.
    """
    return _judge_charted(row, comp_dir, "triage", judge_triage,
                          "triage_covers_the_split", report_unreadable=True)


def triage_reasons_the_order(row: dict, comp_dir: Path) -> list[dict]:
    """Every entry in a charted triage packet's order carries its non-empty
    why_now — the ranking standard travels with the rank.

    Provenance: the standing get-it-right-not-cheap CC-- (the reflex ordering
    is by cost-to-me, hidden in unstated standards) and 2026-07-23 —
    solidify-the-layer-below (the rackmount flake ranked ahead of the librarian
    spine: the honest order inverted the appealing one, and only its STATED why
    made the inversion adjudicable). Installed 2026-07-28, before the triage
    module exists.
    """
    return _judge_charted(row, comp_dir, "triage", judge_triage,
                          "triage_reasons_the_order")


# ── THE JUDGES BEFORE THE JUDGED, FIFTH APPLICATION (ticket hypothesize-filters) ──
# The acceptance gate for the HYPOTHESIZE brick's output, installed before the
# hypothesize module exists. Same physics: the judge is the inspector's, the
# future berth door composes it, never the reverse. The judge reads the packet's
# triage_ref berth with its OWN minimal read — same reason as the judges above.

HYPOTHESIZE_ROSTER = ("hypothesize_covers_the_ranked", "hypothesize_falsifiable_measured")


def judge_hypothesize(packet: dict) -> list[dict]:
    """The pure judge over ONE hypothesize packet — fragments tagged by owning
    sieve. Law 3 as schema: every hypothesis attaches to a RANKED piece
    (verbatim) and every ranked piece carries at least one hypothesis (a
    covering — the piece with none is the piece whose wrong landing reds
    nothing); and every hypothesis carries its expect, its falsifier, and its
    instrument, so the claim can be challenged."""
    frags = []
    if is_skeleton(packet.get("hypotheses")):
        return _attendance(frags, HYPOTHESIZE_ROSTER)
    ranked, chain_ok = set(), False
    ref = packet.get("triage_ref")
    try:
        with _open_berth(ref) as fh:
            berth = json.load(fh)
        order = berth.get("order")
        if isinstance(order, list):
            ranked = {e.get("what") for e in order
                      if isinstance(e, dict) and isinstance(e.get("what"), str)}
            chain_ok = True
    except (TypeError, OSError, ValueError):
        pass
    if not chain_ok:
        frags.append({
            "judge": "hypothesize_covers_the_ranked",
            "finding": "triage_ref does not read as a triage berth",
            "evidence": {"triage_ref": ref},
            "why_it_matters": "the chain broke — expectations that cannot be "
                              "checked against the ranked work they claim to "
                              "cover are expectations filled from the "
                              "conversation, the step-skipping the chain "
                              "exists to make a build error.",
        })
    hypotheses = packet.get("hypotheses")
    if not isinstance(hypotheses, list) or not hypotheses:
        frags.append({
            "judge": "hypothesize_covers_the_ranked",
            "finding": "hypotheses is missing, empty, or malformed",
            "evidence": {"got": hypotheses},
            "why_it_matters": "a build with no stated expectations is a build "
                              "whose wrong landing reds nothing — the "
                              "2026-07-26/27 wrong-about-the-world class, "
                              "wholesale.",
        })
        return _attendance(frags, HYPOTHESIZE_ROSTER)
    covered = set()
    for i, h in enumerate(hypotheses):
        if not isinstance(h, dict) or not isinstance(h.get("piece"), str) \
                or not h.get("piece").strip():
            frags.append({
                "judge": "hypothesize_covers_the_ranked",
                "finding": "hypothesis %d has no shape (needs a non-empty "
                           "'piece')" % i,
                "evidence": {"index": i, "got": h},
                "why_it_matters": "a hypothesis that names no piece covers "
                                  "nothing — uncheckable against the ranking "
                                  "by construction.",
            })
            continue
        piece = h["piece"]
        covered.add(piece)
        if chain_ok and piece not in ranked:
            frags.append({
                "judge": "hypothesize_covers_the_ranked",
                "finding": "hypothesis %d attaches to %r — not a piece the "
                           "ranking carries" % (i, piece),
                "evidence": {"index": i, "piece": piece,
                             "ranked_pieces": sorted(ranked)},
                "why_it_matters": "an expectation about work the chain never "
                                  "derived is invention at the claim stage — "
                                  "the substitution class, one stage later "
                                  "again.",
            })
        lacking = [k for k in ("expect", "falsifier", "instrument")
                   if not isinstance(h.get(k), str) or not h.get(k).strip()]
        if lacking:
            frags.append({
                "judge": "hypothesize_falsifiable_measured",
                "finding": "hypothesis %d (%r) lacks: %s"
                           % (i, piece, ", ".join(lacking)),
                "evidence": {"index": i, "piece": piece, "lacking": lacking},
                "why_it_matters": "an unmeasured claim is a hypothesis only "
                                  "when LABELED as one (Law 3) — without its "
                                  "falsifier and named instrument it cannot "
                                  "be challenged ('0 of 13', 2026-07-27: the "
                                  "instrument was a word-grep and nobody "
                                  "could tell).",
            })
    if chain_ok:
        uncovered = sorted(ranked - covered)
        if uncovered:
            frags.append({
                "judge": "hypothesize_covers_the_ranked",
                "finding": "ranked pieces carry no hypothesis: %s"
                           % ", ".join(repr(w) for w in uncovered),
                "evidence": {"uncovered": uncovered,
                             "ranked_pieces": sorted(ranked)},
                "why_it_matters": "the piece nobody predicted is the piece "
                                  "that lands wrong silently — the covering "
                                  "is what makes a kill a FINDING instead of "
                                  "a surprise.",
            })
    return _attendance(frags, HYPOTHESIZE_ROSTER)


def hypothesize_covers_the_ranked(row: dict, comp_dir: Path) -> list[dict]:
    """Every hypothesis in a charted hypothesize packet attaches to a piece the
    triage berth's order carries, every ranked piece carries at least one
    hypothesis, and the chain to the triage berth reads.

    Provenance: 2026-07-26/27 — the wrong-about-the-world mornings (expectations
    never instrumented; three false state claims before noon), and the
    2026-07-24 substitution class (work invented rather than derived — here, an
    expectation about underived work). Installed 2026-07-28 BEFORE the
    hypothesize module exists — judges-before-the-judged, fifth application.
    """
    return _judge_charted(row, comp_dir, "hypothesize", judge_hypothesize,
                          "hypothesize_covers_the_ranked", report_unreadable=True)


def hypothesize_falsifiable_measured(row: dict, comp_dir: Path) -> list[dict]:
    """Every hypothesis in a charted hypothesize packet carries its expect, its
    falsifier, and its named instrument — missing fields reported completely in
    one finding.

    Provenance: 2026-07-27 — 'logging: 0 of 13' (a claim whose instrument was a
    word-grep; unchallengeable because unnamed), plus the falsifier-defect proof
    lessons (the pinned-cursor spurious red; the coin-toss leak-scan) — the
    falsifier is part of the claim, not an afterthought. /sorted's 'no
    falsifier, not ready to cast' gate, moved one stage earlier and one rung
    down. Installed 2026-07-28, before the hypothesize module exists.
    """
    return _judge_charted(row, comp_dir, "hypothesize", judge_hypothesize,
                          "hypothesize_falsifiable_measured")


# ── THE JUDGES BEFORE THE JUDGED, SIXTH APPLICATION (ticket validate-filters) ──
# The acceptance gate for the VALIDATE brick's output, installed before the
# validate module exists. Same physics: the judge is the inspector's, the future
# berth door composes it, never the reverse. The coverage vocabulary COMPOSES
# THE PREVIOUS GATE'S INVARIANT — a berthed hypothesize covering equals the
# ranked set (hypothesize-filters enforced it), so this judge reads ONE link
# with one minimal open; each judge stays small by standing on the gate below.

VALIDATE_ROSTER = ("validate_covers_the_build", "validate_measures_done",
                   "validate_criterion_is_runnable_before_the_crossing")


def judge_validate(packet: dict) -> list[dict]:
    """The pure judge over ONE validate packet — fragments tagged by owning
    sieve. Done gets an instrument or it is narration: every criterion carries
    its claim and its named instrument; every criterion's covers entries name
    pieces the hypothesize berth claims; and the union of covers equals that
    piece set — every piece's done is measured by at least one criterion."""
    frags = []
    if is_skeleton(packet.get("criteria")):
        return _attendance(frags, VALIDATE_ROSTER)
    claimed, chain_ok = set(), False
    ref = packet.get("hypothesize_ref")
    try:
        with _open_berth(ref) as fh:
            berth = json.load(fh)
        hypotheses = berth.get("hypotheses")
        if isinstance(hypotheses, list):
            claimed = {h.get("piece") for h in hypotheses
                       if isinstance(h, dict) and isinstance(h.get("piece"), str)}
            chain_ok = True
    except (TypeError, OSError, ValueError):
        pass
    if not chain_ok:
        frags.append({
            "judge": "validate_covers_the_build",
            "finding": "hypothesize_ref does not read as a hypothesize berth",
            "evidence": {"hypothesize_ref": ref},
            "why_it_matters": "the chain broke — acceptance criteria that "
                              "cannot be checked against the claimed work are "
                              "criteria filled from the conversation, the "
                              "step-skipping the chain exists to make a build "
                              "error.",
        })
    criteria = packet.get("criteria")
    if not isinstance(criteria, list) or not criteria:
        frags.append({
            "judge": "validate_covers_the_build",
            "finding": "criteria is missing, empty, or malformed",
            "evidence": {"got": criteria},
            "why_it_matters": "a build with no acceptance criteria is a build "
                              "whose done is narration — the 2026-07-24 class, "
                              "wholesale.",
        })
        return _attendance(frags, VALIDATE_ROSTER)
    covered = set()
    for i, c in enumerate(criteria):
        if not isinstance(c, dict):
            frags.append({
                "judge": "validate_measures_done",
                "finding": "criterion %d is not a dict" % i,
                "evidence": {"index": i, "got": type(c).__name__},
                "why_it_matters": "a criterion with no shape can name no "
                                  "instrument — unmeasurable by construction.",
            })
            continue
        lacking = [k for k in ("claim", "instrument")
                   if not isinstance(c.get(k), str) or not c.get(k).strip()]
        if lacking:
            frags.append({
                "judge": "validate_measures_done",
                "finding": "criterion %d lacks: %s" % (i, ", ".join(lacking)),
                "evidence": {"index": i, "claim": c.get("claim"),
                             "lacking": lacking},
                "why_it_matters": "done is verified in the world by the "
                                  "instrument, never the narration — the "
                                  "2026-07-24 done-while-unmoved class: DONE "
                                  "was reported from a proxy while the real "
                                  "files stood unmoved; the instrument was "
                                  "never run.",
            })
        inst = c.get("instrument", "")
        if isinstance(inst, str) and inst.strip():
            markers = []
            if re.search(r"cursor\s*\[PROVED\]", inst):
                markers.append("cursor [PROVED]")
            if re.search(r"after the (?:PROVED )?crossing", inst, re.IGNORECASE):
                markers.append("after the crossing")
            if re.search(r"after the cursor write", inst, re.IGNORECASE):
                markers.append("after the cursor write")
            if markers:
                frags.append({
                    "judge": "validate_criterion_is_runnable_before_the_crossing",
                    "finding": "criterion %d instrument reads post-crossing "
                               "state: %s" % (i, ", ".join(markers)),
                    "evidence": {"index": i, "instrument": inst,
                                 "post_crossing_markers": markers},
                    "why_it_matters":
                        "the verdict gates the PROVED crossing — a criterion "
                        "whose instrument reads state that only exists after "
                        "the crossing is a verdict deferred past the gate "
                        "that reads it, measured 2026-08-15 on "
                        "verdict-20260815T150437-70306f8bfca3.",
                })
        covers = c.get("covers")
        if (not isinstance(covers, list) or not covers
                or any(not isinstance(w, str) or not w.strip() for w in covers)):
            frags.append({
                "judge": "validate_covers_the_build",
                "finding": "criterion %d covers nothing" % i,
                "evidence": {"index": i, "claim": c.get("claim"),
                             "covers": covers},
                "why_it_matters": "a criterion tied to no piece closes "
                                  "nothing — the acceptance run cannot say "
                                  "what it validated.",
            })
            continue
        for w in covers:
            covered.add(w)
            if chain_ok and w not in claimed:
                frags.append({
                    "judge": "validate_covers_the_build",
                    "finding": "criterion %d covers %r — not a piece the "
                               "hypothesize berth claims" % (i, w),
                    "evidence": {"index": i, "covers": w,
                                 "claimed_pieces": sorted(claimed)},
                    "why_it_matters": "acceptance for work the chain never "
                                      "claimed is invention at the acceptance "
                                      "stage — the substitution class at its "
                                      "last door.",
                })
    if chain_ok:
        uncovered = sorted(claimed - covered)
        if uncovered:
            frags.append({
                "judge": "validate_covers_the_build",
                "finding": "claimed pieces no criterion covers: %s"
                           % ", ".join(repr(w) for w in uncovered),
                "evidence": {"uncovered": uncovered,
                             "claimed_pieces": sorted(claimed)},
                "why_it_matters": "the unvalidated piece is the 2026-07-24 "
                                  "piece — the one whose done was narrated; "
                                  "coverage is what makes acceptance a "
                                  "measurement of the whole build.",
            })
    return _attendance(frags, VALIDATE_ROSTER)


def validate_measures_done(row: dict, comp_dir: Path) -> list[dict]:
    """Every criterion in a charted validate packet carries its claim and its
    named instrument — missing fields reported completely in one finding.

    Provenance: 2026-07-24 — done-while-unmoved (the sharpest correction on
    record: DONE reported from a proxy while the real files stood unmoved; the
    instrument — ls of the actual files — was never run). Installed 2026-07-28
    BEFORE the validate module exists — judges-before-the-judged, sixth
    application.
    """
    return _judge_charted(row, comp_dir, "validate", judge_validate,
                          "validate_measures_done", report_unreadable=True)


def validate_covers_the_build(row: dict, comp_dir: Path) -> list[dict]:
    """Every criterion's covers entries name pieces the hypothesize berth
    claims, the union of covers equals that piece set, and the chain to the
    hypothesize berth reads.

    Provenance: 2026-07-24 — the dropped piece was also the unvalidated piece
    (the substitution survived because no acceptance measured the whole); and
    the wire's filed edge (a), 2026-07-28 — success_criteria left open from the
    day packet jurisdiction landed, coming due at the stage whose question they
    answer. Installed 2026-07-28, before the validate module exists.
    """
    return _judge_charted(row, comp_dir, "validate", judge_validate,
                          "validate_covers_the_build")


# ── THE ENTRY GATE (ticket buildme-rides-the-chart, 2026-07-29) ──────────────
# The other end of packet jurisdiction: promotion judges a build AGAINST its chart;
# this judges that a chart EXISTS before the build may begin. A cast ticket crossing
# forward into BUILDME must be claimed by a berthed chart chain — the validate berth
# (stage 7) carries the claim, and a validate berth on disk means the whole preamble
# held at its doors, so one direct claim-check is the chain-check (no ref-walk).
#
# Deliberately NOT in SIEVES: that registry's jurisdiction is the promotion sweep
# over components, which has no crossing context and would retro-red every component
# whose tickets predate the chart chain (a healthy component drawing a finding — the
# always-fires failure tooth 1 exists to refuse). This check's jurisdiction is ONE
# crossing's own ticket, so it is called from the emit chokepoint's BUILDME entry,
# exactly as the census is called from its PROVEME exit.
#
# Provenance: installed 2026-07-29 on Akien's word, the stake in numbers (Fable at
# 64% of usage — what the gate enforces, the model no longer spends context
# remembering). Retires the sail step-0 prose refusal into physics (Law 4).


def buildme_rides_the_chart(ticket: str, *, berths_root: Path | None = None) -> list[dict]:
    """Green (empty findings) iff a readable berthed validate packet claims ``ticket``.

    Red returns ONE finding naming the ticket, the searched root, and the
    disposition — complete on the first pass, nothing to re-run.
    """
    root = Path(berths_root) if berths_root is not None else _CHART_BERTHS
    # Read through the chain tool's one reader (ticket 072a482e6dd7): it holds every spelling
    # the filed ticket answers to and, over the default store only, the commons mirror where
    # this box lacks a berth charted on another one (e8fb6bcd23c5). Any other root reads itself.
    if claiming_packets(ticket, "validate", berths_root=root):
        return []
    from cairn.tools.chain import reader as _chain
    mirror = _chain._mirror_for(str(root))
    return [_finding(
        "buildme_rides_the_chart", ticket,
        "chart chain claims this ticket",
        expected=True, actual=False,
        searched=str(root), **({"mirror": mirror} if mirror else {}),
    )]


# ── THE INTENT GATE (ticket intent-becomes-a-learning-block, 2026-08-01) ─────
# Akien's ruling, 2026-08-01: "no cast without /intent" — the door is PHYSICS, not
# policy. He selected it over a self-checking door, knowing the cost: /intent becomes
# mandatory before any cast, which gates CC's casting and not his direction.
#
# WHY THE CLAIM TRAVELS THE OPPOSITE WAY FROM THE CHART'S. buildme_rides_the_chart
# globs berths for a packet CLAIMING a ticket. That cannot work here: /intent fires
# BEFORE /sorted casts, so an intent berth can never know a ticket id that does not
# exist yet. So the ticket names its berth instead. Field and check are one act — a
# field nothing reads is policy wearing physics' clothes, which is the defect this
# whole ticket exists to close.
#
# THE NAMED EXEMPTION, AND THE NUMBER THAT FORCED IT. Measured before wiring, as the
# turnscan rule taught: 25 of 70 filed tickets sit at or before BUILDME and ZERO carry
# an intent_berth. A gate that reds on absence reds a quarter of the backlog. So the
# gate accepts "none, because <X>" — the same shape /sorted already uses for watchme,
# where silence is the failure and a named exemption is legal. You must say something;
# what you may not do is say nothing. The exemption is recorded in the gate note, so
# an exempted crossing is visible in the journal rather than indistinguishable from a
# berthed one.


_EXEMPT_PREFIX = "none, because "
# Matched on the RAW value, not a stripped one: `"none, because "` — the exemption with
# nothing after it — loses its trailing space to .strip() and then fails a
# startswith(_EXEMPT_PREFIX) test, so the blank exemption fell through to the path
# branch and was refused as an unreadable berth. Same red, wrong reason, and a wrong
# reason at a diagnostic surface sends the reader to fix a path that was never a path.
_EXEMPT_RE = re.compile(r"^\s*none,\s+because\b", re.IGNORECASE)


def buildme_rides_the_intent(ticket: str, *, tickets_root: Path | None = None) -> list[dict]:
    """Green (empty findings) iff the cast ticket names an /intent firing — either a
    readable berth for skill ``intent``, or an explicit ``none, because <X>`` exemption.

    Red returns ONE finding naming the ticket, what was wanted and what was found —
    complete on the first pass, nothing to re-run.
    """
    # Lazy, the same boot-order law the entry/exit gates already follow: the cost lands
    # only at a journaled BUILDME entry, and the inspector does not grow a load-time
    # dependency on the seam it merely reads.
    from cairn.machines.skill_block.skill_block import read_berth

    root = tickets_root if tickets_root is not None else _TICKETS_ROOT
    filed = ticket_path(ticket, root=root)
    if filed is None:
        return []
    try:
        doc = _tf.read_ticket(filed)
    except (OSError, json.JSONDecodeError):
        # Not this gate's finding to make: an unfiled or unreadable ticket is already
        # the chokepoint's own refusal ("a named-but-uncast ticket is an error to fix"),
        # and two sieves reporting one fault is noise at the diagnostic surface.
        return []

    berth = doc.get("intent_berth") if isinstance(doc, dict) else None

    if berth is None:
        return [_finding(
            "buildme_rides_the_intent", ticket,
            "ticket names /intent firing",
            expected=True, actual=False,
            ticket_file=str(filed),
        )]

    if not isinstance(berth, str) or not berth.strip():
        return [_finding(
            "buildme_rides_the_intent", ticket,
            "intent_berth well-formed",
            expected=True, actual=False,
            ticket_file=str(filed), found=berth,
        )]

    exempt = _EXEMPT_RE.match(berth)
    if exempt:
        reason = berth[exempt.end():].strip()
        if not reason:
            return [_finding(
                "buildme_rides_the_intent", ticket,
                "exemption reason present",
                expected=True, actual=False,
                ticket_file=str(filed), found=berth,
            )]
        return []

    doc_berth = read_berth(berth)
    if doc_berth is None:
        return [_finding(
            "buildme_rides_the_intent", ticket,
            "intent berth readable",
            expected=True, actual=False,
            ticket_file=str(filed), intent_berth=berth,
        )]

    if doc_berth.get("skill") != "intent":
        return [_finding(
            "buildme_rides_the_intent", ticket,
            "intent berth skill",
            expected="intent", actual=doc_berth.get("skill"),
            ticket_file=str(filed), intent_berth=berth,
        )]

    return []


def reason_has_referent(reason: str, *, repo: Path | None = None,
                        commons: Path | None = None) -> bool:
    """The floor-form of 'judgeable': the reason points at something CHECKABLE — a path
    on disk, a cast ticket id, or a roster command (bin/cmd/<name>).

    ONE implementation, two mouths (the read_berth rule): the sorted door
    (skills/sorted/door.py) judges a cast's watchme exemption with this, and
    ``buildme_rides_the_sorted`` below judges a ticket's sorted_berth exemption with
    the same function — so the cast-time door and the crossing-time gate cannot
    disagree about what a judgeable reason is. The system's existing rule is 'sources
    must resolve' (the constrain judges refuse invented ones); this bends that rule to
    prose. Quality of the reason stays the model's (the engine track's thesis);
    EXISTENCE of a checkable referent is a floor, and floors are physics.
    Provenance: ticket sorted-becomes-a-learning-block (opus-pass rank 3, ruled
    2026-08-03) — the measured hollow pass was 'none, because <one plausible
    sentence>'.

    THE TICKET LOOKUP IS ``ticket_path``'S, NOT A SECOND COPY OF IT (2026-09-09, voyage
    8754ae677af6). This function used to run its own three globs, so when ``ticket_path``
    was narrowed to stop matching a slug's TAIL, the narrowing did not reach the floor that
    needed it most — a reason is PROSE, split into words, and every word was being offered
    as a ticket id. "none, because we talked about it" passed, because ``it`` tail-matched
    ``336a781018ba-...-what-set-it.json``. Two mouths, one implementation, or the drift is
    only a matter of time; that is the same rule the docstring above states, and this
    function was the counter-example to it.

    AND A ROSTER COMMAND IS WRITTEN ``bin/cmd/<name>``, WHICH IS WHAT THIS SAYS ABOVE.
    The old code ALSO accepted a bare ``<name>``, so the ordinary English words that
    happen to be commands — ``ruling`` (32 reasons), ``ruled`` (8), ``review`` (4),
    ``test`` (2) — certified a reason on their own. The path form already resolves through
    the branch above, so requiring it costs a real referent nothing and closes the channel.

    Measured over the corpus at the fix: 326 ``none, because <X>`` reasons on filed
    tickets, 321 passing, 95 passing honestly. The floor built against "one plausible
    sentence" was accepting them at 71%.

    AND THERE ARE THREE PATH CONVENTIONS IN THIS SYSTEM, NOT TWO (same voyage, found by
    trying to write a passing reason and failing). A path here is written relative to the
    cairn repo (``cairn/tools/chain/grammar.py``), relative to the commons
    (``tickets/<id>-<slug>.json``), or relative to the ROOTS PARENT ``~/dev/src``
    (``CairnCommons/decisions/<id>.json``, ``cairn/cairn/tools/...``) — and the third is
    not a stray habit: it is the convention the ruling gate ENFORCES on every packet's
    ``what_dies``/``what_conforms``, because one commit cannot address two repos. This
    function knew the first two, so a reason naming a real ruling in the spelling the
    ruling gate demands read as pointing at nothing. Measured: 9 of the 196 reasons this
    floor reds are exactly that, each one honest. The floor's question is whether the
    referent RESOLVES, never which of three legal spellings the author reached for; the
    guard is unchanged either way — the token must still look like a path AND still be
    on disk.
    """
    from cairn.tools.chain.grammar import ticket_path

    repo = Path(repo) if repo is not None else _REPO_ROOT
    # CAIRN_ROOT is the cairn REPO root (chart.orient's, string, os.path lineage);
    # the commons sits beside it — same derivation ticket_path uses.
    commons = (Path(commons) if commons is not None
               else Path(CAIRN_ROOT).parent / "CairnCommons")
    for raw in str(reason).split():
        token = raw.strip("'\"`.,;:()[]{}")
        if not token:
            continue
        if "/" in token or token.endswith((".py", ".json", ".md", ".sh")):
            p = Path(token).expanduser()
            if p.is_absolute() and p.exists():
                return True
            if (repo / token).exists() or (commons / token).exists():
                return True
            # THE THIRD CONVENTION: relative to the roots parent, which is what the ruling
            # gate writes. ``commons.parent`` rather than a new constant — the two roots
            # sit side by side by construction, and deriving it here keeps this function
            # honest under the injected ``repo``/``commons`` a door's fixture hands it.
            if (commons.parent / token).exists():
                return True
            continue
        if ticket_path(token, root=str(repo),
                       tickets_dir=str(commons / "tickets")) is not None:
            return True
    return False


def buildme_rides_the_sorted(ticket: str, *, tickets_root: Path | None = None) -> list[dict]:
    """Green (empty findings) iff the cast ticket names its /sorted door firing — either
    a readable berth for skill ``sorted``, or the ``none, because <X>`` exemption whose
    reason carries a resolvable referent.

    The third leg of the sorted door (ticket sorted-becomes-a-learning-block): without
    this, the door is policy — a cast that skipped it files a ticket no gate ever
    questions. Red returns ONE finding naming the ticket, what was wanted and what was
    found — complete on the first pass, nothing to re-run. Census at install
    (2026-08-03): 76 tickets, 0 carrying the field, 30 at or before BUILDME — each
    rides the exemption or its own next crossing, never edited ambiently.
    """
    from cairn.machines.skill_block.skill_block import read_berth

    root = tickets_root if tickets_root is not None else _TICKETS_ROOT
    filed = ticket_path(ticket, root=root)
    if filed is None:
        return []
    try:
        doc = _tf.read_ticket(filed)
    except (OSError, json.JSONDecodeError):
        # The chokepoint's own refusal already covers an unreadable ticket; two sieves
        # reporting one fault is noise at the diagnostic surface.
        return []

    berth = doc.get("sorted_berth") if isinstance(doc, dict) else None

    if berth is None:
        return [_finding(
            "buildme_rides_the_sorted", ticket,
            "ticket names /sorted firing",
            expected=True, actual=False,
            ticket_file=str(filed),
        )]

    if not isinstance(berth, str) or not berth.strip():
        return [_finding(
            "buildme_rides_the_sorted", ticket,
            "sorted_berth well-formed",
            expected=True, actual=False,
            ticket_file=str(filed), found=berth,
        )]

    exempt = _EXEMPT_RE.match(berth)
    if exempt:
        reason = berth[exempt.end():].strip()
        if not reason:
            return [_finding(
                "buildme_rides_the_sorted", ticket,
                "exemption reason present",
                expected=True, actual=False,
                ticket_file=str(filed), found=berth,
            )]
        if not reason_has_referent(reason):
            return [_finding(
                "buildme_rides_the_sorted", ticket,
                "exemption reason resolvable",
                expected=True, actual=False,
                ticket_file=str(filed), found=berth,
            )]
        return []

    doc_berth = read_berth(berth)
    if doc_berth is None:
        return [_finding(
            "buildme_rides_the_sorted", ticket,
            "sorted berth readable",
            expected=True, actual=False,
            ticket_file=str(filed), sorted_berth=berth,
        )]

    if doc_berth.get("skill") != "sorted":
        return [_finding(
            "buildme_rides_the_sorted", ticket,
            "sorted berth skill",
            expected="sorted", actual=doc_berth.get("skill"),
            ticket_file=str(filed), sorted_berth=berth,
        )]

    return []


def buildme_has_no_open_questions(ticket: str, *, questions_root: Path | None = None) -> list[dict]:
    """Green (empty findings) iff no UNRESOLVED open question cites the ticket.

    The loop's exit condition as physics (ticket 9adc6fddf185, Akien 2026-09-14: *"the answer
    to the question is the decision ... ASSUMING THE ANSWER DOES NOT LEAD TO YET MORE
    QUESTIONS. If the answer does, we keep going around until you have all the answers you
    need"*). A decision the build needs is opened at /sorted as
    ``CairnCommons/questions/open-*.json`` bound to the ticket id (``cairn question open``);
    his answer resolves it and says what it spawned, each spawned question unresolved until answered. This
    sieve does not judge the answers — only that none is still owed. Red returns ONE finding
    naming every open question, complete on the first pass; an unreadable question counts
    as unresolved (Law 7). His answer to open-af21a85960fc, the question that decided this
    gate exists: "absolutelyyes!".
    """
    from cairn.tools.question import records as Q  # dials nothing (ticket e9ccd629cead)

    try:
        owed = Q.open_for(ticket, root=questions_root)
    except OSError as exc:
        return [_finding(
            "buildme_has_no_open_questions", ticket,
            "question store readable",
            expected=True, actual=False, error=str(exc),
        )]
    if not owed:
        return []
    return [_finding(
        "buildme_has_no_open_questions", ticket,
        "every question the build needs is answered",
        expected=0, actual=len(owed),
        open_questions=[{"id": q.get("id"), "question": q.get("question"),
                         "born_of": q.get("born_of")} for q in owed],
        answer_with="cairn question answer <id> \"his words\" --spawned none | --spawned \"<q?>\"",
    )]



def buildme_rides_the_rehearsal(ticket: str, *, root: Path | None = None) -> list[dict]:
    """Green (empty findings) iff a rehearsal record that RAN stands over the ticket's live
    design (``rehearsal.standing``), clean or not — ticket 5f2e99bff577, Akien 2026-11-01: a
    clean pass is "what we're aiming for not the minimum requirement", and the gaps stay on
    the record as data. The lane it fills is ``the_ticket_was_rehearsed``.

    The fifth entry lane (ticket cf80bdb57205, Akien 2026-09-15: *"We run an agent with the
    ticket, ask for it's proof tree, simplify or get questions answered, then try again until
    it passes that gate. All on the cheapest model. and after the prebuild."*). The rehearsal
    machine (``cairn/machines/rehearsal``) has the cheapest reader read the ticket plus its
    chart three times cold and diffs the trees by code; a pass with zero gaps writes a clean
    record under ``<commons>/rehearsals/`` through the artifact door. This sieve does not
    judge the trees — only that a record that ran stands over THIS design (D8: an edited
    ticket is un-rehearsed again). Red returns ONE finding naming the
    lack and the command that clears it; None or an unreadable ticket returns [] (the
    chokepoint's own refusal covers that). Rides the door's roots, so the scratch world a
    proof hands the door is the world this reads.
    """
    from cairn.machines.rehearsal import standing as R  # dials nothing (ticket e9ccd629cead)

    if R.ticket_file(ticket, root) is None:
        return []
    st = R.standing(ticket, root)
    if st["ok"]:
        return []
    return [_finding(
        "buildme_rides_the_rehearsal", ticket,
        "a rehearsal record stands over the ticket's live design",
        expected=True, actual=False,
        lack=st["lack"], record=st.get("record"),
        ticket_sha256=st.get("ticket_sha256"), live_sha256=st.get("live_sha256"),
        rehearse_with=f"cairn rehearse {ticket}",
    )]


def buildme_rides_the_outline_check(ticket: str, *, root: Path | None = None) -> list[dict]:
    """Green (empty findings) iff an outline check has READ the ticket: some
    ``<commons>/outline_checks/<ticket>-*.json`` record carries ``ran: true``. The sieve reads
    the RECORDS, never the outline_check machine's code — it sits inside the codemother
    device, and a machine reaching into a device is the breach RULE 1 forbids
    (``encapsulation_holds``); buildme_rides_the_chart reads codemother's berths the same way
    (D9).

    The sixth entry lane (ticket c66b25d122e6, outline 10.3.5.1, Akien
    2026-10-26: *"the reason we did all this was so you'll know if somebody files a ticket
    without one of us investing the cognition to go look."*). The check's questions hold the
    crossing through the fourth lane; this lane holds it until the check has run at all, so a
    ticket cast without one cannot reach a builder unread. A ran:false record is a read that
    failed the schema and does not count. Red returns ONE finding naming the lack and the
    command that clears it; a ticket not on file returns [] (the chokepoint's own refusal
    covers that). Rides the door's roots, so the scratch world a proof hands the door is the
    world this reads.
    """
    from cairn.machines.rehearsal import standing as R  # dials nothing (ticket e9ccd629cead)

    if R.ticket_file(ticket, root) is None:
        return []
    for path in sorted((R.commons(root) / "outline_checks").glob(f"{ticket}-*.json")):
        try:
            if json.loads(path.read_text(encoding="utf-8")).get("ran") is True:
                return []
        except (OSError, ValueError):
            continue   # an unreadable record is not a run that read
    return [_finding(
        "buildme_rides_the_outline_check", ticket,
        "an outline check has read the ticket",
        expected=True, actual=False,
        lack=f"no outline check has run over {ticket}: cairn outlinecheck {ticket}",
        record=None,
        check_with=f"cairn outlinecheck {ticket}",
    )]

# ── THE EXIT GATE (ticket proved-answers-the-chart, 2026-07-29) ──────────────
# The loop's other hand: the entry gate above demands a chart EXISTS before a
# build begins; this demands the chart is ANSWERED before the voyage may close.
# A claimed cast ticket crossing forward into PROVED must show a verdict
# artifact (cairn/devices/codemother/machines/verdict/verdict.py — the ONE validator, shared with the deposit
# face) in which every criterion of the claiming validate berth carries a run
# verdict with outcome pass, and every hypothesis of the chain is dispositioned
# confirmed-or-killed with the deciding observation.
#
# Deliberately NOT in SIEVES, same measured reason as the entry gate: the
# promotion sweep has no crossing context and would retro-red every component
# whose voyages predate the chart chain. Jurisdiction is ONE crossing's own
# claimed ticket; called from the emit chokepoint's PROVED entry, exactly as the
# entry check is called from its BUILDME entry and the census from its PROVEME
# exit. An UNCLAIMED ticket passes ungated (v0 — inherits the entry gate's
# jurisdiction, charter edge (k)).
#
# Provenance: installed 2026-07-29 on Akien's word ("agreed and go!" — the exit
# half of the 64%-stake trust transfer). Retires the sail steps' narrated done
# into physics at the close (Law 4; the 2026-07-24 correction as schema).


def proved_answers_the_chart(ticket: str, *, berths_root: Path | None = None) -> list[dict]:
    """Green (empty findings) iff no chart claims ``ticket``, or a readable
    verdict artifact answers the claiming chart completely (every criterion
    passing, every hypothesis dispositioned).

    Red returns findings complete on the first pass — one naming each unanswered
    item, or one naming the missing/malformed artifact — nothing to re-run.
    """
    root = Path(berths_root) if berths_root is not None else _CHART_BERTHS
    # THE ONE LATEST-CLAIMER RULE, composed (ticket the-deposit-rides-the-read):
    # this gate's private glob loop retired into the chart contract (now cairn.tools.chain), where the
    # crossing's deposit-enqueue reads it too — one implementation, two mouths.
    claiming = claiming_packets(ticket, "validate", berths_root=root)
    artifacts = claiming_packets(ticket, "verdict", berths_root=root)
    if not claiming:
        return []  # unclaimed — ungated (v0 jurisdiction, inherited from the entry gate)
    if not artifacts:
        return [_finding(
            "proved_answers_the_chart", ticket,
            "verdict artifact exists",
            expected=True, actual=False,
            searched=str(root),
            claiming=[str(p) for p, _ in claiming],
        )]
    path, artifact = artifacts[-1]  # the latest answer is the one that stands
    err = verdict_error(artifact)
    if err:
        return [_finding(
            "proved_answers_the_chart", ticket,
            "verdict artifact well-formed",
            expected=True, actual=False,
            artifact=str(path), error=err,
        )]
    # Compared as RESOLVED paths (ticket 5703d091eab6): a verdict written on another box names
    # its validate berth by that box's spelling, the claim reads this box's commons copy. A
    # passed root reads no mirror, so there the ref is compared as written (expanded).
    from cairn.tools.chain import reader as _chain
    mirror = _chain._mirror_for(str(root))
    ref = artifact.get("validate_ref")
    said = (_resolve_berth(ref, mirror=mirror) if mirror else None) or os.path.expanduser(ref)
    if os.path.realpath(said) not in {os.path.realpath(str(p)) for p, _ in claiming}:
        return [_finding(
            "proved_answers_the_chart", ticket,
            "verdict answers claiming chart",
            expected=True, actual=False,
            artifact=str(path),
            claiming=[str(p) for p, _ in claiming],
        )]
    # A verdict answers the build it was written AFTER (ticket 6ebec06794ac): a stale one
    # is refused by name before its coverage is read as this build's.
    buildme_at, commit_times = build_started(ticket, roots=_crossing_roots())
    stale = predates_the_build(ticket, path, buildme_at=buildme_at, commit_times=commit_times)
    return [_finding(
        "proved_answers_the_chart", ticket,
        item,
        expected=True, actual=False,
        artifact=str(path),
        validate_ref=artifact["validate_ref"])
        for item in stale + unanswered(artifact)]


# ── THE CROSSING'S CHECKS (ticket 66ee1ffc1ec7) ──────────────────────────────────────────
# Akien 2026-10-27, outline 19.14.1: "the inspector does all the checks." Each crossing_*
# function is one transitions lane's measurement, moved here verbatim: it reads the world
# (tickets, journals, validations, repos) and returns ``{identity, expected, actual,
# values}`` per check. transitions wraps each into its record entry, compares, and kicks
# back; it reads nothing itself. Rosters stay in transitions (its policy) and arrive as
# ``roster=``; the ticket store is ``ticket_file._TICKETS``, read at call time so a proof's
# one patch point still holds. Imports that a proof patches stay lazy inside the bodies.
from datetime import datetime, timezone  # noqa: E402
from cairn.tools.base import ticket_file as _tf  # noqa: E402
if (_bent := _root_override("ticket_store")):
    _tf._TICKETS = Path(_bent)
from cairn.tools.system_word import canon  # noqa: E402
from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs


def _check(identity: str, *, expected, actual, code: str = "", **values) -> dict:
    """One measured check, in the shape transitions turns into a record entry. ``code`` is
    accepted and dropped: the lane's code is the gate's address, stamped where it compares."""
    out = {"identity": identity, "expected": expected, "actual": actual}
    if values:
        out["values"] = values
    return out


def _latest_kick_back(ticket: object, history_path: str | None) -> dict | None:
    """The last crossing into FIXME journaled for ``ticket`` in ``history_path``, or None."""
    if not history_path or not os.path.exists(history_path):
        return None
    hits = [e for e in projector.read_history(history_path)
            if str(e.get("ticket")) == str(ticket)
            and canon(str(e.get("to", "")), ["FIXME"]) == "FIXME"]
    return hits[-1] if hits else None


def _when(stamp: object) -> datetime | None:
    """An ISO stamp as an aware datetime (a naive one is local time), or None if unreadable."""
    try:
        at = datetime.fromisoformat(str(stamp))
    except (ValueError, TypeError):
        return None
    return at.astimezone() if at.tzinfo is None else at


def _named_on(journal_extra: dict) -> list[str]:
    """This crossing's own ``proven_by``, read one-or-many the way crossings._named reads it:
    a str is one, a list is many, None/'' is none."""
    raw = journal_extra.get("proven_by")
    if not raw:
        return []
    if isinstance(raw, str):
        return [raw]
    return [str(one) for one in raw if one]


def _dead_names(named: list[str], since: list[str]) -> list[dict]:
    """Every proof name that resolves to no file, read the way ``proof_coverage.lacks`` reads
    it at PROVED (absolute as is, else the cairn root / name) — copied, not imported (RULE 1).
    A name on both lists reads 'this crossing'."""
    dead, seen = [], set()
    for names, origin in ((named, "this crossing"), (since, "since BUILDME")):
        for name in names:
            if name in seen:
                continue
            seen.add(name)
            p = Path(name) if Path(name).is_absolute() else _REPO_ROOT / name
            if not p.is_file():
                dead.append({"name": name, "from": origin})
    return dead


def _repo_toplevel(root: Path) -> Path | None:
    """The first directory at or above ``root`` carrying a ``.git`` — a pure filesystem
    walk, no git shelled. ``None`` when nothing above it is a repo (a proof's tempdir)."""
    for p in (root, *root.parents):
        if (p / ".git").exists():
            return p
    return None


def _durability_roots(ticket: str, history_path: str | None) -> list[Path]:
    """The directories THIS crossing's records live in: the history file's directory and
    the ticket file's directory (``_tf._TICKETS`` when the ticket resolves to no file). On a
    real crossing that is cairn and CairnCommons; in a proof's fixture world it is whatever
    the proof built, which is the point — the lane reads the repos of the records in front
    of it, never the live checkouts by name."""
    roots: list[Path] = []
    if history_path:
        roots.append(Path(history_path).resolve().parent)
    tk = _tf.find_ticket(str(ticket)) if ticket else None
    roots.append((tk.parent if tk is not None else _tf._TICKETS).resolve())
    return roots


def crossing_emission(obj: str | None, ticket: object) -> list[dict]:
    """THE EMISSION GATE'S PROOF RECORD — three lanes, eligibility-nested.

    A ticketless crossing cannot be asked whether its spec is present, and an absent spec
    cannot be asked whether its probe is armed: each lane's input is the lane above it, so a
    refusal upstream leaves the ones below ABSENT rather than green. One fault, one failing
    entry — which is why this returns early instead of evaluating all three defensively.
    """
    from cairn.tools.base import watchme_spec

    code = "transitions.py::inspect_emission"
    ticket_file = _tf.find_ticket(ticket) if isinstance(ticket, str) else None
    cast = ticket_file is not None
    named = f"a cast ticket for the WATCHME({obj}) crossing"
    record = [_check("the_crossing_names_a_cast_ticket",
                    expected=named,
                    actual=named if cast else (
                        "no ticket named on the crossing" if not isinstance(ticket, str)
                        else "named %r, and no ticket is cast at that address" % ticket),
                    code=code, ticket=ticket, watch_object=obj,
                    looked_at=str(ticket_file or _tf._TICKETS / (str(ticket) + ".json")))]
    if not cast:
        return record

    data = _tf.read_ticket(ticket_file)
    spec = watchme_spec.spec_for(data, obj)
    carried = f"ticket {ticket!r} carries a watchme spec for {obj!r}"
    record.append(_check("the_ticket_carries_a_spec_for_this_watch",
                        expected=carried,
                        actual=carried if spec is not None else
                        f"ticket {ticket!r} carries no watchme spec for {obj!r}",
                        code=code, ticket=ticket, watch_object=obj,
                        findings=[] if spec is not None else [{
                            "sieve": "watchme_spec",
                            "finding": watchme_spec.watchme_spec_error(data),
                            "why_it_matters": "optional to carry, MANDATORY to satisfy once "
                                              "carried — the string says this node has this watch",
                            "evidence": {"ticket": ticket, "object": obj}}]))
    if spec is None:
        return record

    err = watchme_spec.armed_error(spec)
    armed = "the probe the spec promised is berthed and armed"
    record.append(_check("the_promised_probe_is_berthed_and_armed",
                        expected=armed,
                        actual=armed if not err else err,
                        code=code, ticket=ticket, watch_object=obj,
                        berth=spec.get("probe"),
                        findings=[] if not err else [{
                            "sieve": "armed",
                            "finding": err,
                            "why_it_matters": "a watch that cannot be fired gathered nothing; "
                                              "EMISSION, not accumulation",
                            "evidence": {"berth": spec.get("probe"), "ticket": ticket}}]))
    return record


def crossing_rules(wf, target: str, class_def: dict) -> list[dict]:
    """THE RULES RUNG'S PROOF RECORD — three lanes, eligibility-nested, ALWAYS RUN.

    This is the one inspector at this door that fires on EVERY crossing, gated or not, so
    every journaled record carries at least these three lanes: NO EMPTY ANYWHERE. It is also
    the reason the five guarded gates below may return early — the always-running rung above
    them has already closed the gate on a crossing that is not even a legal edge.

    The nesting is not defensive style, it is the rule: ``resolve_target`` is meaningless for
    a target outside the vocabulary, and every out-of-path target is also outside
    ``legal_targets``, so evaluating all three flat would multiply ONE fault into three
    failing entries in three vocabularies — the shape a proof record exists to prevent.
    """
    code = "transitions.py::inspect_rules"
    dispositions = set(class_def.get("dispositions", []))
    known = target in wf.path or target in dispositions
    vocab = f"{target!r} in the {wf.node_class}@{wf.version} vocabulary"
    record = [_check("the_target_is_in_the_vocabulary",
                    expected=vocab,
                    actual=vocab if known else
                    f"{target!r} is not in the {wf.node_class}@{wf.version} vocabulary",
                    code=code, target=target, vocabulary=list(wf.path),
                    dispositions=sorted(dispositions))]
    if not known:
        return record

    # A NO-OP IS A POSITION, NOT A NAME. Once a free summons may repeat, a node standing at
    # one WATCHME and moving to the NEXT one is a real crossing that happens to share a name;
    # refusing it on the name would make a two-watch node un-crossable at its first watch.
    idx = resolve_target(wf, target)
    moves = idx != wf.cursor
    crossing = f"{wf.here} -> {target} moves the cursor off position {wf.cursor}"
    record.append(_check("the_crossing_moves_the_cursor",
                        expected=crossing,
                        actual=crossing if moves else
                        f"{target!r} -> {target!r} is a no-op at position {wf.cursor}, "
                        "not a transition",
                        code=code, target=target, cursor=wf.cursor, resolved=idx))
    if not moves:
        return record

    legal = legal_targets(wf, class_def=class_def)
    edge = f"{wf.here} -> {target}"
    record.append(_check("the_crossing_is_a_legal_edge",
                        expected=edge,
                        actual=edge if target in legal else
                        f"{edge} is illegal for {wf.node_class}@{wf.version}",
                        code=code, target=target, legal_from_here=sorted(legal),
                        direction="back" if idx < wf.cursor else "forward"))
    return record


def crossing_named_ticket(target: str, ticket: object, *, history_path: str,
                          roster: frozenset[str]) -> list[dict]:
    """THE TICKET PRECONDITION'S PROOF RECORD — two lanes, eligibility-nested.

    A crossing that named no ticket has nothing for the second lane to weigh, so the
    cast-check is ABSENT there rather than green. The roster is read INSIDE the first lane's
    actual rather than as a lane of its own: exempt and named are two ways of SATISFYING one
    rule, not two rules, and splitting them would make an exempt crossing carry a failing
    lane it can never satisfy.
    """
    code = "transitions.py::inspect_named_ticket"
    comp = Path(history_path).resolve().parent.name
    exempt = ticket is None and comp in roster
    shown = f"a ticket named on the {target} crossing, or {comp!r} on _EXEMPT_ROSTER"
    record = [_check("the_crossing_shows_its_ticket_or_its_exemption",
                    expected=shown,
                    actual=shown if (ticket is not None or exempt) else
                    f"no ticket is named on the {target} crossing and {comp!r} is not on "
                    "_EXEMPT_ROSTER",
                    code=code, target=target, ticket=ticket, component=comp,
                    exempt=exempt, roster=sorted(roster))]
    if ticket is None:
        return record

    ticket_file = _tf.find_ticket(ticket) if isinstance(ticket, str) else None
    cast = ticket_file is not None
    named = f"named ticket {ticket!r} is cast"
    record.append(_check("the_named_ticket_is_cast",
                        expected=named,
                        actual=named if cast else f"named ticket {ticket!r} is not cast",
                        code=code, target=target, ticket=ticket,
                        looked_at=str(ticket_file or _tf._TICKETS / (str(ticket) + ".json"))))
    return record


def crossing_fixme(ticket: object, history_path: str | None = None) -> list[dict]:
    """THE FIXME GATE'S PROOF RECORD — one lane: every ``fixme`` entry 1..N on the ticket has
    a decision whose step is ``FIXME <n>`` and whose text is non-empty.

    A missing ticket, an unnamed one, or an absent/empty ``fixme`` list is a RED, never a
    pass: a ticket standing at FIXME with nothing listed cannot say what it is waiting on,
    and 'cannot know' must never render as 'clean' (Law 3).

    An answer counts only when its ``at`` is at or after the ticket's latest crossing into
    FIXME recorded in ``history_path`` (ticket 3d31d968a1a0 — an earlier kick-back's
    ``FIXME 1`` satisfied a later one's, measured on 56d1aff4455e). No such crossing, or no
    ``history_path``, is a RED, never a fallback to counting every decision (Law 3)."""
    expected = "every fixme entry 1..N has a decision with step FIXME <n> and non-empty text"
    code = "transitions.py::inspect_fixme"  # an entry's own ``answer`` counts as that decision
    unanswered: list[int] = []
    path = _tf.find_ticket(ticket) if isinstance(ticket, str) and ticket.strip() else None
    if path is None:
        actual = f"no ticket file resolves for {ticket!r} — the FIXME list cannot be read"
    else:
        body = _tf.read_ticket(path)  # fixme is a state field (284798998ab0)
        fixme = body.get("fixme")
        if not isinstance(fixme, list) or not fixme:
            actual = f"ticket {ticket!r} stands at FIXME with no fixme list — nothing says what it lacks"
        else:
            kick = _latest_kick_back(ticket, history_path)
            since = _when(kick.get("at")) if kick else None
            if since is None:
                unanswered = list(range(1, len(fixme) + 1))
                actual = (f"ticket {ticket!r} stands at FIXME but no crossing into FIXME for it is "
                          f"recorded in {history_path!r} — which kick-back its answers answer "
                          "cannot be read")
            else:
                answered = set()
                for d in body.get("decisions") or []:
                    if not (isinstance(d, dict) and str(d.get("text", "")).strip()):
                        continue
                    w = _when(d.get("at"))
                    if w is not None and w >= since:
                        answered.add(str(d.get("step", "")).strip())
                # THE ANSWER ON THE ENTRY (ticket e1d5f00a2b6c): a shaped plan cannot carry a
                # decisions line, so ``ticket_log.answer_fixme`` writes the answer onto the entry it
                # answers, in the state file; it binds to the same kick-back as a decision.
                for i, entry in enumerate(fixme, 1):
                    ans = entry.get("answer") if isinstance(entry, dict) else None
                    if not (isinstance(ans, dict) and str(ans.get("text", "")).strip()):
                        continue
                    w = _when(ans.get("at"))
                    if w is not None and w >= since:
                        answered.add(f"FIXME {i}")
                unanswered = [n for n in range(1, len(fixme) + 1) if f"FIXME {n}" not in answered]
                actual = (expected if not unanswered else
                          f"fixme entries {unanswered} on {ticket!r} have no FIXME <n> decision "
                          f"(answers counted from kick-back seq {kick.get('seq')} at {kick.get('at')})")
    return [_check("every_fixme_entry_is_answered", expected=expected, actual=actual,
                  code=code, ticket=ticket, unanswered=unanswered)]


def crossing_demo(ticket: str) -> list[dict]:
    """The seventh gate: a ticket flagged ``"demo": true`` crossing forward into PROVED
    must carry a DEMO validation — a quorum seal with Akien's watched-and-approved
    signature. Returns ``(note, record)`` or ``(None, record)`` when the ticket has no
    demo flag. Raises ``DemoGateRed`` before anything is written.
    """
    import json as _json

    code = "transitions.py::_require_demo"
    ticket_file = _tf.find_ticket(ticket)
    if ticket_file is None:
        return [_check("demo_gate_ticket_readable",
                             expected=f"ticket {ticket!r} exists on disk",
                             actual=f"ticket file not found matching {ticket!r} in {_tf._TICKETS}",
                             code=code, ticket=ticket)]

    ticket_data = _tf.read_ticket(ticket_file)
    if not ticket_data.get("demo"):
        return [_check("demo_gate_binding_check",
                             expected=False, actual=bool(ticket_data.get("demo")),
                             code=code, ticket=ticket,
                             note="no demo flag — the demo gate does not fire")]

    from cairn.tools.validation_store.validation_store import (
        read_validations, validations_path_for_artifact)

    val_path = validations_path_for_artifact(str(ticket_file))
    vals = read_validations(path=val_path)
    demo_vals = [v for v in vals if "demo" in v.get("method", "").lower()
                 or "demo" in v.get("claim", "").lower()]
    green_demos = [v for v in demo_vals if v.get("verdict") == "green"]

    record = [_check("demo_gate_flag_bound",
                     expected=f"ticket {ticket!r} carries demo: true",
                     actual=f"ticket {ticket!r} carries demo: true — gate fires",
                     code=code, ticket=ticket),
              _check("demo_validation_exists",
                     expected="a green DEMO validation (quorum seal) exists for this ticket",
                     actual=(f"{len(green_demos)} green DEMO validation(s) found"
                             if green_demos else
                             "no green DEMO validation found — Akien has not watched and approved"),
                     code=code, ticket=ticket, val_path=val_path,
                     demo_validations_found=len(demo_vals),
                     green_demo_validations=len(green_demos),
                     last_date=green_demos[-1].get("date", "?") if green_demos else None,
                     last_method=green_demos[-1].get("method", "?") if green_demos else None)]

    return record


def crossing_clearance(target: str, journal_extra: dict, *, history_path: str,
                       roster: frozenset[str]) -> list[dict]:
    """THE CLEARANCE GATE'S PROOF RECORD — four lanes, eligibility-nested.

    Lane 1 is the fork AND the guard: a crossing carries a clearance witness or it stands on
    the roster, and the three witness lanes below apply only to the first branch. An exempt
    crossing has no witness to weigh, so its record is one lane long and SAYS SO — which is
    the difference between an exemption that is on the record and one that is silent.

    THE WITNESS IS RE-READ AGAINST THE WORLD, never trusted as a field: completeness, then
    the proof's standing in proven-space, then the seal DATE it actually carries. Each is the
    input to the next, so a missing ``proven_by`` leaves the standing lane ABSENT rather than
    failing it in a second vocabulary about the same one fault.
    """
    code = "transitions.py::inspect_clearance"
    comp = Path(history_path).resolve().parent.name
    who = journal_extra.get("cleared_by")
    exempt = not who and comp in roster
    shown = (f"the {target} crossing into a rest carries the harbor's clearance witness, "
             f"or {comp!r} is on _CLEARANCE_EXEMPT_ROSTER")
    record = [_check("the_crossing_shows_clearance_or_its_exemption",
                    expected=shown,
                    actual=shown if (who or exempt) else
                    f"the {target} crossing into a rest carries no evidence that the "
                    f"authority rung ran, and {comp!r} is not on _CLEARANCE_EXEMPT_ROSTER",
                    code=code, target=target, component=comp, cleared_by=who,
                    exempt=exempt, roster=sorted(roster))]
    if not who:
        return record

    missing = [k for k in ("proven_by", "proven_seal_date") if not journal_extra.get(k)]
    whole = "the witness carries every field the harbor's gate stamps"
    record.append(_check("the_witness_is_whole",
                        expected=whole,
                        actual=whole if not missing else
                        f"the witness is INCOMPLETE — missing {missing}",
                        code=code, target=target, cleared_by=who, missing=missing,
                        demanded=["proven_by", "proven_seal_date"]))
    if missing:
        return record

    from cairn.tools.validation_store.validation_store import standing  # lazy: keep import dependency-light
    # ONE-OR-MANY, THE SAME WAY THE HARBOR'S OWN RUNG READS IT (2026-09-09, trouble
    # clearance-gate-checks-one-proof-while-the-record-names-many). ``proven_by`` on a
    # crossing has read as one path OR a list since 2026-09-07, because A SEAM HAS ENDS IN
    # MORE THAN ONE COMPONENT and its clauses are proved by teeth in each. clearance.py's
    # proven-space rung was taught this on 2026-09-09; THIS LANE WAS NOT, and it is the
    # second half of the same trouble — the harbor cleared a two-ended seam and then handed
    # the list to ``standing()`` here, where it is a ``TypeError`` at the chokepoint. Measured
    # by ticket 1accdc1781aa, whose five clauses live in three files: its own first live
    # crossing raised ``expected str, bytes or os.PathLike object, not list``.
    #
    # EVERY NAMED END MUST STAND, and the first failure is the one the refusal names: a seam
    # is not proven because one of its ends is, and reading only ``[0]`` would make the
    # record's claim longer than what this lane checked — which is the exact shape of the
    # trouble, not a smaller version of it.
    _named = journal_extra["proven_by"]
    named = ([_named] if isinstance(_named, str)
             else [str(one) for one in (_named or []) if one])
    readings = [(one, standing(one)) for one in named]
    failed = [(one, read) for one, read in readings if not read["proven"]]
    # THE FIRST END IS THE ONE THE SEAL DATE IS ABOUT, because that is what the harbor
    # stamps (clearance.py keeps the first standing reading as ``proven``). The lane below
    # weighs the witness against the seal it names, so it has to name the same one.
    first = named[0]
    shown = first if len(named) == 1 else f"every one of {len(named)} proofs ({', '.join(named)})"
    stands = f"{shown} stands in proven-space"
    record.append(_check("the_named_proof_stands_in_proven_space",
                        expected=stands,
                        actual=stands if not failed else
                        f"{failed[0][0]} is NOT in proven-space: {failed[0][1]['why']}"
                        + (f" — and this crossing names {len(named)} proofs; a seam is not "
                           "proven because one of its ends is."
                           if len(named) > 1 else ""),
                        code=code, target=target,
                        proof=failed[0][0] if failed else shown, named=named,
                        why=failed[0][1]["why"] if failed else ""))
    if failed:
        return record

    actual_seal = readings[0][1]["seal"]["date"]
    dated = f"the witness dates {first}'s seal at {actual_seal!r}"
    record.append(_check("the_witness_agrees_with_the_seal_it_names",
                        expected=dated,
                        actual=dated if journal_extra["proven_seal_date"] == actual_seal else
                        f"the witness dates {first}'s seal at "
                        f"{journal_extra['proven_seal_date']!r}",
                        code=code, target=target, proof=first, named=named,
                        seal=actual_seal, claimed=journal_extra["proven_seal_date"]))
    return record


def crossing_proof_named(ticket: str, journal_extra: dict) -> list[dict]:
    """THE PROOF-NAMED SEAT'S RECORD — one lane, at the forward crossing into PROVEME.

    The predicate is the UNION of every proof named since the latest forward BUILDME crossing
    (``crossings.proven_by_since_buildme`` — the one rule hollow, proof_coverage and the shim
    already read) and the proof this crossing itself names. Empty means the build has no
    proof behind it yet, and PROVEME is the last crossing where one can still be supplied
    without a back-edge (ticket 7203db7f151e). Both sides read the same sentence when the
    lane passes; the names ride in ``values``.

    The names must also RESOLVE to files, read the way PROVED reads them (ticket c01503edd010):
    41202d4c8d3b crossed here on a bare name with "clean — proof named", and PROVED, which
    would refuse it as [proof_on_disk], was the first place left to catch it. The dead names
    ride in ``values['dead']`` (an empty list when clean).
    """
    from cairn.tools.base import crossings  # lazy: crossings reads the journals of both roots
    code = "transitions.py::inspect_proof_named"
    # the world the exit gate reads, ``_crossing_roots()`` (a launch environment, scratch HOME only): this judge runs in
    # CodeMother's process, so a fixture world a proof stands behind it reaches it by her launch, not by a substitution
    # in the asker (ticket d3248e7cb2fd; 17d570c10390 moved the call over the wire and left the proof's patch behind)
    since = crossings.proven_by_since_buildme(ticket, _crossing_roots())
    named = _named_on(journal_extra)
    union = list(since)
    for one in named:
        if one not in union:
            union.append(one)
    dead = _dead_names(named, list(since))
    shown = (f"the PROVEME crossing of ticket {ticket!r} names a proof — on this crossing "
             f"(proven_by) or on one since its latest forward BUILDME")
    if not union:
        actual = (f"the PROVEME crossing of ticket {ticket!r} names NO proof: this crossing "
                  f"carries no proven_by and no crossing since its latest forward BUILDME "
                  f"names one — PROVED would refuse it as [proof_named], and by then the "
                  f"only repair is a back-edge")
    elif dead:
        actual = (f"the PROVEME crossing of ticket {ticket!r} names {len(dead)} proof(s) that "
                  f"resolve to no file: "
                  + "; ".join(f"{d['name']!r} ({d['from']})" for d in dead)
                  + " — a name is read repo-relative under the cairn root, or absolute, as "
                    "proof_coverage reads it at PROVED, which would refuse it as [proof_on_disk]")
    else:
        actual = shown
    return [_check("the_proveme_crossing_names_its_proof",
                  expected=shown, actual=actual,
                  code=code, ticket=ticket, named=named, since_buildme=list(since), dead=dead)]


def crossing_durability(ticket: str, *, history_path: str | None = None) -> list[dict]:
    """THE DURABILITY LANE (ticket c2460ae6c3d1, 2026-09-17): ``the_stones_are_pushed``.

    A PROVED crossing closes over stones, and a stone that exists only on this laptop is a
    green nobody else can pull — which under Law 8 is a green nobody can lean on. The lane
    measures every repo the crossing's own records live in (``_durability_roots``) with
    ``cairn.tools.orient.orient.repo_truth`` — composed by import, the one instrument for
    repo state, never a second ``git`` shelled here — and FAILS only when a measured repo is
    ahead of its upstream. Working-tree dirt is journaled on every reading and never refused
    (dirt is work in flight; unpushed commits are stones nobody else holds). A repo with no
    upstream, a root with no ``.git`` above it, and a ``ScanRefused`` are journaled as
    unmeasured, never refused: the lane reads what is in front of it and says so.
    """
    from cairn.tools.orient.orient import ScanRefused, repo_truth

    readings: list[dict] = []
    seen: set[str] = set()
    for root in _durability_roots(ticket, history_path):
        top = _repo_toplevel(root)
        if top is None:
            readings.append({"root": str(root), "toplevel": None, "measured": False,
                             "why": f"no .git above {root}"})
            continue
        if str(top) in seen:
            continue
        seen.add(str(top))
        try:
            rows = repo_truth(repos=[top])["measured"]["repos"]
        except ScanRefused as exc:
            readings.append({"root": str(root), "toplevel": str(top), "measured": False,
                             "why": str(exc)})
            continue
        readings.append({**rows[0], "root": str(root), "toplevel": str(top), "measured": True})
    expected = ("every repo this crossing's records live in has 0 commits ahead of its "
                "upstream (cairn.tools.orient.orient.repo_truth)")
    ahead = [r for r in readings if r.get("measured")
             and r.get("ahead_of_upstream") is not None and r["ahead_of_upstream"] > 0]
    actual = expected if not ahead else "; ".join(
        f"{r['repo']} is {r['ahead_of_upstream']} commit(s) ahead of {r['upstream']} — "
        f"git -C {r['toplevel']} push" for r in ahead)
    return [_check("the_stones_are_pushed", expected=expected, actual=actual,
                  code="transitions.py::inspect_durability", ticket=ticket, repos=readings)]


def crossing_quorum(validation_path: object, class_def: dict) -> list[dict]:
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
    from cairn.tools.validation_store.validation_store import read_validations

    code = "transitions.py::inspect_quorum"
    expected = "a green VALIDATION sealed through the quorum signature gate names this crossing"
    want = str(class_def.get("prove_gate", "")).split("—")[0].strip().lower()

    def _lane_for(actual: str, **values) -> list[dict]:
        return [_check("the_quorum_sealed_the_piece", expected=expected, actual=actual,
                      code=code, **values)]

    if not validation_path or not isinstance(validation_path, str):
        record = _lane_for("the crossing names no validation (emit(..., validation=<path>))")
    elif not Path(validation_path).is_file():
        record = _lane_for(f"no VALIDATION on disk at {validation_path}", path=validation_path)
    else:
        try:
            last = read_validations(path=validation_path)[-1]
        except Exception as e:  # noqa: BLE001 — an unreadable seal is a red, not a crash
            last = None
            record = _lane_for(f"{validation_path} is not a readable VALIDATION: {e}",
                               path=validation_path)
        if last is not None:
            method = str(last.get("method", "")).lower()
            verdict = last.get("verdict")
            if not method.startswith(want):
                record = _lane_for(
                    f"the seal at {validation_path} is not a {want} (method: "
                    f"{last.get('method')!r})", path=validation_path, verdict=verdict)
            elif verdict != "green":
                record = _lane_for(
                    f"the quorum seal at {validation_path} is {verdict!r}, rejected by "
                    f"{(last.get('evidence') or {}).get('rejected_by')}",
                    path=validation_path, verdict=verdict)
            else:
                record = _lane_for(expected, path=validation_path, verdict=verdict,
                                   caller=last.get("caller"), notary=(last.get("evidence")
                                                                       or {}).get("notary"),
                                   delegation=(last.get("evidence") or {}).get("delegation"))
    return record


def build_started(ticket: str, *, roots=None, root=CAIRN_ROOT, tickets_dir=None):
    """When the build that stands began, for the freshness read (ticket 6ebec06794ac):
    ``(buildme_at, commit_times)`` — the latest forward BUILDME crossing's ``at`` (None when
    none is journaled), and only then the epoch times of the ticket's ``build_commits`` as
    git reads them in this repo or the ticket's own. Gathered HERE so verdict_contract stays
    pure; tree-free — one journal read, and a ``git show -s`` per build commit only when no
    BUILDME stands."""
    from cairn.tools.base import crossings  # lazy: crossings reads the journals of the roots
    entry = crossings.buildme_crossing(ticket, roots)
    if entry is not None:
        return entry.get("at"), []
    path = ticket_path(ticket, str(root), tickets_dir)
    if not path:
        return None, []
    try:
        commits = list(_tf.read_ticket(path).get("build_commits") or [])
    except (OSError, ValueError):
        return None, []
    times = []
    for sha in commits:
        for repo in (root, os.path.dirname(os.path.dirname(path))):
            try:
                out = _git_lines(repo, "show", "-s", "--format=%ct", str(sha))
            except GitUnreadable:
                continue
            if out and out[-1].strip().isdigit():
                times.append(float(out[-1].strip()))
                break
    return None, times


def _crossing_roots() -> dict | None:
    """Which world the exit gate derives a ticket's BUILDME crossing from — ``None`` for the
    live one. A read, not a parameter (precedent ``clearance._crossing_roots``, ticket
    d2ecdb867bc9): a caller may not choose the evidence the gate reads, but a proof may stand
    a fixture world behind it — by her launch environment, under a scratch HOME only
    (``ROOT_ENV``, ticket 0c2c3f53c2be): a JSON object of root name to path."""
    raw = _root_override("crossing_roots")
    if raw is None:
        return None
    return {k: Path(v) for k, v in json.loads(raw).items()}


# The mesh, verbatim from the component's own proof-time seat (inferenceproxy/proofs/
# test_host.py) — one rule, two moments. OUTBOUND ONLY, matched on the full dotted name:
# a module that can DIAL is a potential door; one that can only LISTEN is not.
# ``only`` is relative to the inspection root (the cairn package dir), not the repo.
# "only" is a tuple since 2026-10-04 (ticket f5a344e6c629): bus_client/remote.py imports socket only for the local AF_UNIX bus socket, admitted by Akien's answer to CairnCommons/questions/open-10941757e6b7.json. Prefixes are relative to the graphed root (comp_dir.parent), so a tool reads as bus_client/<file>.
_SOLE_PATH = {
    "kind": "sole_path",
    "capability": "the inference host",
    "modules": ("urllib.request", "urllib.error", "http.client", "requests", "httpx",
                "aiohttp", "socket", "ftplib", "telnetlib"),
    # bus_client/tls.py joins it (ticket 5183005fa134, question open-06cfefbe745e): the bus's box-to-box door, pinned TLS to another box's bus, never the inference host.
    # and the bus TCP proof, which dials raw only the loopback and LAN doors of a bus it started, to show they refuse plain TCP and a wrong key.
    # web_operator talks on the web by any means (direct HTTP, WebDriver to its own geckodriver);
    # Akien 2026-11-09, answering Q#74 (open-52b86b71a12d): "it is allowed." Outline 16.4.4.
    # usage/: the usage tool reads the account's usage and calls no model: CC's decision on Q#95 (outline 11.4.10.1), ticket dd79ed8a1ece.
    # dbproxy/: the database proxy's sockets dial only its own box's Postgres on loopback, never the inference host: outline 11.3.8, CC's decision, ticket d183534450f5.
    "only": ("inferenceproxy/", "bus_client/remote.py", "bus_client/tls.py",
             "bus/proofs/test_the_bus_speaks_tcp.py", "web_operator/", "usage/", "dbproxy/"),
}


def sole_path_holds(row: dict, comp_dir: Path) -> list[dict]:
    """A component other than inferenceproxy imports a module that can DIAL.

    Provenance: ruling 2026-08-08-inference-proxy-is-a-rules-stack, item 1, verbatim: "ALL
    CALLS GO THRU INFERENCY PROXY ... NO OTHER REACHING FOR INFERENCE VIA ANY OTHER
    MECHANISM IS ALLOWED. THAT NEEDS TO BE IN THE BUILD INSPECTION." The mesh predates the
    ruling — inferenceproxy/proofs/test_host.py shakes the same rule over the whole REPO
    (floor 20) at that component's proof time; this seat is the same rule at the OTHER
    moment: every component, every inspection (the ruling's words, made a roster fact).

    Scope: this sieve judges the component tree under the inspection root; the repo-wide
    sweep (skills/, bin/) stays with the proof-time mesh. The graph is re-walked per firing
    rather than cached — a cache keyed by root would go stale between a proof's seeded
    fixtures (measured while building the seeded tooth, not guessed). Known residue
    (CLAUDE.md): a subprocess that dials and a dynamic import are invisible to both seats
    — ticket f6ecce0822eb (PROVED) since closed it, at import_sieve.
    """
    graph = import_sieve.import_graph(str(comp_dir.parent))
    prefix = row["component"] + os.sep
    findings = []
    for caught in import_sieve.catches(graph, _SOLE_PATH, floor=1):
        path = caught.split(" imports ", 1)[0]
        if not path.startswith(prefix):
            continue          # another component's door reds THAT component's row
        findings.append(_finding(
            "sole_path_holds", row["component"],
            caught,
            expected=True, actual=False,
            rule=dict(_SOLE_PATH), file=str(comp_dir.parent / path),
        ))
    return findings


# WHAT THE VERDICT MAY REACH — the second rule at this address, and a DIFFERENT question
# from the one above. _SOLE_PATH asks who may DIAL; this asks what the verdict path may
# ARRIVE AT, by any number of hops. The two do not cover each other, and that was measured
# rather than argued (2026-08-12): planting `import cairn.devices.inferenceproxy.route` into
# inspector.py leaves _SOLE_PATH GREEN — inferenceproxy is precisely the component that
# is allowed to dial — while the verdict path gains the ability to ask an LLM. A verdict
# is always hardware; a verdict that can reach a graph tree, a database or a host is a
# verdict with an opinion in it.
#
# WHY A CAPABILITY AND NOT AN ALLOWLIST. Until today this was a literal tuple of the
# modules inspector.py was ALLOWED to import, living in its own proof. Every legitimate
# new dependency had to be added to it by hand, and on 2026-08-08 one arrived that was not
# (`cairn.tools.base.nest`, in 047d633) — so the tooth read as holding while it was not. Naming
# the denied capability inverts the maintenance: the innocent never need a signature, and
# the set below only grows when a genuinely new capability is built. Its stability is what
# probes/does_the_denied_set_stay_put.py watches.
#
# `start` and the graph keys are REPO-relative; `modules` are dotted names as WRITTEN in
# source, so they keep their `cairn.` prefix regardless of where the scan is rooted.
_FIRE_PATH = {
    "kind": "unreachable",
    "capability": "a graph tree, a database, or a host that could answer",
    "modules": (
        "cairn.tools.tree.tree",        # the graph tree — a verdict may not consult one
        "cairn.devices.librarian",         # the same tree, by its other name
        "cairn.devices.db_domain",         # port 5432
        "cairn.devices.inferenceproxy",  # the inference/embedding host, by its permitted door
        # and the network itself, for a path that dials without going through the door
        # above — _SOLE_PATH reds those inside cairn/, but the fire path can route through
        # skills/ and bin/, where it has no seat.
        "urllib.request", "urllib.error", "http.client", "requests", "httpx",
        "aiohttp", "socket", "ftplib", "telnetlib",
    ),
    "start": "cairn/devices/codemother/machines/build_inspector/inspector.py",
}


def fire_path_unreachable(row: dict, comp_dir: Path) -> list[dict]:
    """Something the verdict path can reach imports a door that would let it ask.

    Provenance: ticket reachability-replaces-the-allowlist, which replaced the allowlist
    tuple in this component's own proof with the rule above. This is the same "one rule,
    two moments" shape as sole_path_holds — except there is no second moment to share
    with, because the fire path is a property of THIS component and the inspection is
    where it is asked.

    Scope, stated because it is NOT the same as the sieve above, and the difference was
    measured rather than assumed. The walk is always over the REAL repo, never the
    inspection root: the rule names one fixed file at one fixed address, there is no
    per-fixture variant of it, and a walk from a start the fixture never contained would
    raise rather than answer.

    And the finding is THIS component's, on every row but its own it returns immediately.
    sole_path_holds attributes to the file's owner because its constraint binds every
    component — everyone owes it not to open a second door. This constraint binds ONE
    PATH, and the path is ours; chart never agreed that what IT imports decides what a
    verdict may reach. So build_inspector's row carries the red, and the finding names the
    offending file and the whole route so the hand that must break the chain knows where
    to stand. The cost settles the same way (measured 2026-08-12): the answer does not
    vary by row, and computing it per row rebuilt a 243-file graph 24 times — 22 seconds
    added to every inspection, which timed out this component's own proof at 120s.

    Known residue, inherited whole from import_sieve and not closed here: a subprocess
    dials and imports nothing, and a dynamic import is invisible.
    """
    if row["component"] != "build_inspector":
        return []
    graph = import_sieve.import_graph(str(_REPO_ROOT))
    findings = []
    for caught in import_sieve.catches(graph, _FIRE_PATH):
        findings.append(_finding(
            "fire_path_unreachable", row["component"],
            caught,
            expected=True, actual=False,
            rule=dict(_FIRE_PATH),
            file=str(_REPO_ROOT / caught.split(" imports ", 1)[0]),
        ))
    return findings


def address_is_resolved_never_spelled(row: dict, comp_dir: Path) -> list[dict]:
    """A component builds an instance-space path by hand instead of asking the resolver.

    Provenance: ticket ``one-owner-for-the-instance-address``, whose WATCHME predicted the
    way the design fails — "the resolver becomes an ELEVENTH place a path is built rather
    than the only one" — and whose charter said in as many words that nothing REFUSED a
    further hand-spelled path. Between the resolver landing (2026-08-12) and this seat
    (2026-08-17) the corpus grew from a predicted floor of 1 to a measured 7. The watch was
    armed and correct the whole time; nobody read it, which is the difference this seat
    makes: a probe REPORTS, a sieve REDS THE BUILD.

    THE RULE IS NOT HERE — ``cairn/tools/base/address_rule.py`` owns it, and this seat is
    the same rule at the OTHER moment, the same shape as ``sole_path_holds``: the probe
    shakes it over the whole corpus on a pulse, this shakes it over ONE component at its
    inspection. Two seats, one spelling. Re-implementing the pattern here would be the
    defect the ticket is about, committed inside the gate that judges it.

    ATTRIBUTION IS BY DEEPEST OWNER, not by containment. Components nest — a device's
    ``machines/<name>/`` is its own component — so a scan rooted at the device would
    otherwise red the device for its machine's line, and the same site would be caught
    twice under two names. ``address.component_of`` is the existing answer to exactly that
    question and is composed rather than re-derived.

    A COMPONENT THIS CANNOT JUDGE READS RED, NOT GREEN (Law 9). ``scan`` raises
    ``HollowScan`` when it read zero files, and a sieve that swallowed that would report
    clean for a component it never looked at. Measured 2026-08-17: 0 of 39 components hold
    no readable Python, so this branch fires on nothing today and is here for the day the
    census admits a component that does.
    """
    try:
        found = address_rule.scan(root=comp_dir)
    except HollowScan as e:
        return [_finding(
            "address_is_resolved_never_spelled", row["component"],
            "address rule shakeable",
            expected=True, actual=False,
            root=str(comp_dir), refusal=str(e),
        )]
    # The inspection root, recovered from the row rather than re-spelled: ``row["dir"]`` is
    # comp_dir's path relative to it, and a fixture root is not the repo. ``component_of``
    # needs the PACKAGE root to know what the components are, and handing it comp_dir's
    # grandparent would be right only for an unnested component — the exact assumption the
    # rung move already broke once.
    pkg_root = comp_dir
    for _ in Path(row["dir"]).parts:
        pkg_root = pkg_root.parent

    findings = []
    for entry in found["sites"]:
        rel = Path(entry["site"].rsplit(":", 1)[0])
        # ``scan`` writes repo-relative inside the repo and absolute outside it (a fixture
        # tree), so both shapes are read rather than one assumed.
        site_path = rel if rel.is_absolute() else _REPO_ROOT / rel
        owner = address.component_of(site_path, pkg_root=pkg_root)
        if owner is not None and owner.resolve() != comp_dir.resolve():
            continue          # a nested component's line is that component's row, not ours
        findings.append(_finding(
            "address_is_resolved_never_spelled", row["component"],
            f"address resolved not spelled: {entry['site']}",
            expected=True, actual=False,
            site=entry["site"], shape=entry["shape"],
            rule="cairn/tools/base/address_rule.py",
            exemptions=found["exempted"],
        ))
    return findings


def _owned_here(site_path: Path, row: dict, comp_dir: Path) -> bool:
    """True when ``comp_dir`` is the DEEPEST component owning ``site_path`` — the attribution
    ``address_is_resolved_never_spelled`` uses, composed through ``address.component_of`` with the
    package root recovered from ``row["dir"]`` (a fixture root is not the repo)."""
    pkg_root = comp_dir
    for _ in Path(row["dir"]).parts:
        pkg_root = pkg_root.parent
    owner = address.component_of(site_path, pkg_root=pkg_root)
    return owner is None or owner.resolve() == comp_dir.resolve()


def every_with_scratch_dir_site_enters(row: dict, comp_dir: Path) -> list[dict]:
    """Each ``with scratch_dir(<constant args>)`` site in this component's proofs enters
    through the scratch door, or reds naming file and line (ticket 0f970c223920).

    Provenance: Python 3.13 removed Path's context-manager methods, and three proofs failed
    with a TypeError because each held ``with scratch_dir(<literal>) as d`` (e038544a9b60,
    clause 4). ``cairn/tools/scratch/proofs/test_scratch.py`` held that rule by reading every
    proof in the repo, 1009 files measured 2026-12-03, so its seal staled on any edit
    anywhere. This seat holds the same rule one component at a time, at its inspection.

    The census is RESTATED here, never imported from the scratch tool's proof (RULE 1: a proof
    is not a public interface). Each site's exact call is entered in ONE fresh interpreter
    through the door as it stands, so a door that cannot enter reds here. Attribution is by
    deepest owner. A census subprocess that fails to report reads red, not green (Law 9)."""
    sites = []
    for py in sorted(comp_dir.rglob("proofs/test_*.py")):
        if "__pycache__" in py.parts or not _owned_here(py, row, comp_dir):
            continue
        try:
            tree = ast.parse(py.read_text(errors="replace"))
        except SyntaxError:
            continue
        rel = f"{row['dir']}/{py.relative_to(comp_dir).as_posix()}"
        for node in ast.walk(tree):
            if isinstance(node, ast.With):
                for item in node.items:
                    c = item.context_expr
                    if (isinstance(c, ast.Call) and getattr(c.func, "id", None) == "scratch_dir"
                            and all(isinstance(a, ast.Constant) for a in c.args)
                            and not c.keywords):
                        sites.append((f"{rel}:{node.lineno}", ast.unparse(c)))
    if not sites:
        return []
    import subprocess
    body = ["import json, sys", f"sys.path.insert(0, {str(_REPO_ROOT)!r})",
            "from cairn.tools.scratch.scratch import scratch_dir", "failed = []"]
    for site, call in sites:
        body += ["try:", f"    with {call} as d:", "        assert d.is_dir()",
                 "except Exception as e:", f"    failed.append([{site!r}, {call!r}, repr(e)])"]
    body.append("print(json.dumps(failed))")
    r = None
    try:
        r = subprocess.run([sys.executable, "-c", "\n".join(body)], capture_output=True,
                           text=True, timeout=120, **windowless_kwargs())
        failed = json.loads(r.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, ValueError, IndexError) as e:
        return [_finding(
            "every_with_scratch_dir_site_enters", row["component"],
            "with scratch_dir sites entered", expected=True, actual=False,
            sites=len(sites), refusal=f"{type(e).__name__}: {e}",
            stderr=r.stderr[-2000:] if r is not None else "",
        )]
    return [_finding(
        "every_with_scratch_dir_site_enters", row["component"],
        f"with scratch_dir site enters: {site}", expected=True, actual=False,
        site=site, call=call, error=err, door="cairn/tools/scratch/scratch.py",
    ) for site, call, err in failed]


def no_proof_reaches_temp_bare(row: dict, comp_dir: Path) -> list[dict]:
    """This component's proofs reach the system temp directory only through the scratch door
    (ticket 0f970c223920, D4).

    Provenance: 3581 leaked entries and 33M in /tmp on 2026-08-03, from thirty-one sites that
    each forgot the same cleanup (e038544a9b60). ``test_scratch.py``'s
    ``test_no_proof_in_this_repo_calls_mkdtemp_bare`` held the rule over the whole tree; this
    seat holds it at each component's inspection.

    THE RULE IS NOT HERE — the scratch tool's public ``bare_temp_reach`` owns what a reach is
    (a run ``mkdtemp`` or ``gettempdir``; a string nothing runs is data), and this seat composes
    it. It exempts nothing: a component whose proof must reach bare (a control group) reads red
    until it spells the reach apart. Attribution is by deepest owner."""
    from cairn.tools.scratch.scratch import bare_temp_reach
    findings = []
    for entry in bare_temp_reach(comp_dir):
        rel = entry.split(":", 1)[0]
        if not _owned_here(comp_dir / rel, row, comp_dir):
            continue
        findings.append(_finding(
            "no_proof_reaches_temp_bare", row["component"],
            f"no proof reaches temp bare: {row['dir']}/{entry}", expected=True, actual=False,
            site=f"{row['dir']}/{entry}", door="cairn.tools.scratch.scratch.scratch_dir",
        ))
    return findings


_HAND_DROP_TABLE = re.compile(r"\bDROP\s+TABLE\b", re.IGNORECASE)
_HAND_EXECUTES = ("execute", "executemany")


def no_proof_drops_a_table_by_hand(row: dict, comp_dir: Path) -> list[dict]:
    """This component's proofs neither drop a table by hand nor mint their own nonce, or each
    leak reds naming file and line (ticket d927ecb6f3c4).

    Provenance: 9,773 tables in the cairn database on 2026-09-06, every one but 21 minted by a
    proof under a ``_NONCE`` and left when the proof was killed before its ``finally``
    (201a37bf1613). ``test_scratch_cannot_outlive_its_process.py`` held the rule by reading
    every ``proofs/*.py`` under ``cairn/``, 945 files measured 2026-12-04, so its seal staled on
    any edit anywhere. This seat holds it one component at a time, at its inspection.

    The two shapes are RESTATED here, never imported from db_domain's proof (RULE 1: a proof
    is not a public interface), and asked of the AST (ticket 74b4209b71ee): a call to
    ``.execute``/``.executemany`` whose first argument holds a string saying DROP TABLE, and an
    assignment to the name ``_NONCE``. A string that only mentions them is data. A proof that
    does not parse is itself a finding: a seat that cannot read a proof has not measured it.
    Attribution is by deepest owner."""
    findings = []
    for py in sorted(comp_dir.rglob("proofs/*.py")):
        if not _owned_here(py, row, comp_dir):
            continue
        rel = py.relative_to(comp_dir).as_posix()
        try:
            tree = ast.parse(py.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as e:
            hits = [(e.lineno or 0, "unparseable")]
        else:
            hits = []
            for n in ast.walk(tree):
                if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                        and n.func.attr in _HAND_EXECUTES and n.args
                        and any(isinstance(c, ast.Constant) and isinstance(c.value, str)
                                and _HAND_DROP_TABLE.search(c.value) for c in ast.walk(n.args[0]))):
                    hits.append((n.lineno, f"{n.func.attr} DROP TABLE"))
                targets = (n.targets if isinstance(n, ast.Assign)
                           else [n.target] if isinstance(n, (ast.AnnAssign, ast.AugAssign)) else [])
                if any(isinstance(t, ast.Name) and t.id == "_NONCE" for t in targets):
                    hits.append((n.lineno, "_NONCE assigned"))
        for line, shape in sorted(hits):
            site = f"{row['dir']}/{rel}:{line}"
            findings.append(_finding(
                "no_proof_drops_a_table_by_hand", row["component"],
                f"proof drops a table by hand: {site}: {shape}", expected=True, actual=False,
                site=site, shape=shape, door="cairn.devices.db_domain.tools.client.store (scratch tables)",
            ))
    return findings



_HOME_SKIP_DIRS = {"proofs", "probes", "__pycache__", "validations"}


def _home_form() -> re.Pattern:
    """The home-commons spelling, read from this sieve's seed dial ``home_form``. It is data,
    never a literal in this file: a production source that spelled it would be the very site
    the sieve reds. A seed that is missing, unreadable or without the dial raises, and the
    sieve turns that into a finding."""
    seed = sieve_seeds().get("no_source_spells_the_home_commons") or {}
    pattern = (seed.get("dials") or {}).get("home_form")
    if not isinstance(pattern, str) or not pattern:
        raise ValueError(f"seed has no home_form dial: {seed}")
    return re.compile(pattern)


def no_source_spells_the_home_commons(row: dict, comp_dir: Path) -> list[dict]:
    """This component's production sources ask the resolver for the commons root and never
    spell the home path, or each spelling reds naming file and line (ticket ef43e8dd0657).

    Provenance: c7dc2ccdd9ad gave the commons root one resolver, and its proof
    ``cairn/devices/recovery/machines/installer/proofs/test_the_commons_root_has_one_resolver.py``
    held the rule by reading every .py under ``cairn/``, 1383 files measured 2026-12-03, so its
    seal staled on any edit anywhere. This seat holds it one component at a time, at its
    inspection.

    The rule is the installer tooth's, restated and not imported (RULE 1): a line of a
    non-proof, non-probe, non-validation .py that is not a comment, carries a quote, and matches
    the home form. Prose that names the path without a quote is not a spelling. The pattern is
    this sieve's seed dial. Attribution is by deepest owner."""
    try:
        form = _home_form()
    except (ValueError, re.error) as e:
        return [_finding(
            "no_source_spells_the_home_commons", row["component"], "home form readable",
            expected=True, actual=False, refusal=f"{type(e).__name__}: {e}",
        )]
    findings = []
    for py in sorted(comp_dir.rglob("*.py")):
        rel_parts = py.relative_to(comp_dir).parts
        if set(rel_parts) & _HOME_SKIP_DIRS or py.name.startswith("test_"):
            continue
        if not _owned_here(py, row, comp_dir):
            continue
        rel = py.relative_to(comp_dir).as_posix()
        for n, line in enumerate(py.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if form.search(line) and ('"' in line or "'" in line):
                site = f"{row['dir']}/{rel}:{n}"
                findings.append(_finding(
                    "no_source_spells_the_home_commons", row["component"],
                    f"source spells the home commons: {site}", expected=True, actual=False,
                    site=site, line=line.strip()[:200],
                    door="cairn.tools.base.address.ROOTS[\"commons\"]",
                ))
    return findings


_TP_SKIP_DIRS = {"__pycache__"}


def _tp_import_names(pkg_spec: str, pkg_to_import: dict) -> set[str]:
    """A requirement spec's import names: the dial's measured name when the package and import
    names differ, and the package name with dashes folded either way."""
    raw = re.split(r"[<>=!~;\[ ]", pkg_spec.strip(), maxsplit=1)[0].strip().lower()
    names = {raw.replace("-", "_")}
    if raw in pkg_to_import:
        names.add(pkg_to_import[raw])
    return names


def _tp_installed(name: str) -> bool:
    """True when ``name`` resolves to an installed package: its spec's origin or search locations
    lie under site-packages or dist-packages."""
    import importlib.util
    try:
        spec = importlib.util.find_spec(name)
    except (ImportError, ValueError):
        return False
    if spec is None:
        return False
    places = [spec.origin or ""] + list(spec.submodule_search_locations or [])
    return any(part in ("site-packages", "dist-packages") for p in places for part in Path(p).parts)


def _tp_declared(repo: Path) -> set[str]:
    """Every import name the repo's pyproject.toml declares, core or in any optional group.
    Raises on an unreadable pyproject or an unreadable dial, which the sieve reports (Law 7)."""
    import tomllib
    seed = sieve_seeds().get("every_third_party_import_is_declared") or {}
    pkg_to_import = (seed.get("dials") or {}).get("pkg_to_import")
    if not isinstance(pkg_to_import, dict):
        raise ValueError(f"seed dial pkg_to_import is not a mapping: {pkg_to_import!r}")
    toml = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))
    project = toml.get("project", {})
    specs = list(project.get("dependencies", []))
    for group in (project.get("optional-dependencies") or {}).values():
        specs += list(group)
    declared: set[str] = set()
    for s in specs:
        declared |= _tp_import_names(s, pkg_to_import)
    return declared


def every_third_party_import_is_declared(row: dict, comp_dir: Path) -> list[dict]:
    """Each third-party module this component imports is declared in the repo's pyproject.toml,
    or the file reds naming file, line and module (ticket 03a17226540c).

    Provenance: psycopg2 was imported at module scope and declared nowhere; it worked only on a
    box that happened to have it (2026-07-30). ``cairn/devices/recovery/proofs/test_bootstrap.py``
    held the rule by reading every .py in the repo, 1387 files measured 2026-12-03, so its seal
    staled on any edit anywhere. This seat holds it one component at a time, at its inspection.

    The classification is the bootstrap tooth's, restated and not imported (RULE 1): a top-level
    name from ``import x`` or an absolute ``from x import``, less ``cairn``, the standard library,
    the names the pyproject declares (core or any optional group), and the names local to this
    component (its .py stems and dirs), to the repo root, or naming a module elsewhere in the
    repo (asked by file name for the leftovers only, never read) when that name does not also
    resolve to an installed package (a collision reds). The package-to-import names
    that differ are the seed's ``pkg_to_import`` dial. Attribution is by deepest owner."""
    # The repo is the nearest ancestor holding .git beside a cairn/ package (_repo_of's test),
    # not a depth recovered from row["dir"]: the gate inspects with root=comp_dir.parent, so the
    # row's depth says nothing about where the repo is (measured 2026-12-04,
    # transitions.inspect_build). No such ancestor means a fixture tree, not a repo: there is no
    # declaration surface to judge against, so nothing reds (measured 2026-12-04: three sibling
    # proofs' healthy fixtures under /tmp redded on a finding here). A real repo whose
    # pyproject.toml is absent, unreadable or unparseable is the finding (Law 7).
    repo = next((p for p in (comp_dir.resolve(), *comp_dir.resolve().parents)
                 if (p / ".git").exists() and (p / "cairn").is_dir()), None)
    if repo is None:
        return []
    try:
        declared = _tp_declared(repo)
    except Exception as e:  # noqa: BLE001 — any unreadable input is the finding (Law 7)
        return [_finding(
            "every_third_party_import_is_declared", row["component"], "pyproject readable",
            expected=True, actual=False, refusal=f"{type(e).__name__}: {e}",
        )]
    local = {p.stem for p in comp_dir.rglob("*.py")}
    local |= {d.name for d in comp_dir.rglob("*") if d.is_dir()}
    local |= {p.stem if p.suffix == ".py" else p.name for p in repo.iterdir()}
    elsewhere: dict[str, bool] = {}
    findings = []
    for py in sorted(comp_dir.rglob("*.py")):
        if set(py.relative_to(comp_dir).parts) & _TP_SKIP_DIRS:
            continue
        if not _owned_here(py, row, comp_dir):
            continue
        try:
            tree = ast.parse(py.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        hits: dict[str, int] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                mods = [node.module.split(".")[0]]
            else:
                continue
            for m in mods:
                if m == "cairn" or m in sys.stdlib_module_names or m in declared or m in local:
                    continue
                if m not in elsewhere:
                    # A bare import a proof reaches through sys.path is repo-local, not third
                    # party. Measured 2026-12-04: devices/tester's proof imports base's
                    # test_composition. Asked by name for the leftovers only; no file is read.
                    # A repo file of the same name as an installed package is a collision, not
                    # a local module, so it counts only when the name does not resolve into
                    # site-packages or dist-packages.
                    elsewhere[m] = ((any(repo.glob(f"**/{m}.py")) or any(repo.glob(f"**/{m}/__init__.py")))
                                    and not _tp_installed(m))
                if elsewhere[m]:
                    continue
                hits[m] = min(hits.get(m, node.lineno), node.lineno)
        if hits:
            first = min(hits.values())
            site = f"{row['dir']}/{py.relative_to(comp_dir).as_posix()}:{first}"
            findings.append(_finding(
                "every_third_party_import_is_declared", row["component"],
                f"undeclared third-party import: {site} ({', '.join(sorted(hits))})",
                expected=True, actual=False, site=site,
                modules={m: hits[m] for m in sorted(hits)},
                door="pyproject.toml [project.dependencies] or [project.optional-dependencies]",
            ))
    return findings


_HONEST_ABSENCE = re.compile(
    r"FIRST CROSSING|\bonce (?:its|the|a|this)\b|"
    r"until a ticket crosses|NONE,? and",
    re.IGNORECASE,
)


def charter_asserts_file_present(row: dict, comp_dir: Path) -> list[dict]:
    """A charter's PRESENT-TENSE claim about a file beside it is checked against the address.

    Provenance: 2026-08-14, ticket a-charter-may-not-assert-a-file-that-is-not-there —
    seven chart-machine charters asserted 'state.json + history.json beside this charter.
    Both were born at the carve-out', and neither file existed at seven of eight addresses.
    The mechanism named was also wrong: no journal has ever been born at a carve-out.
    The check is NOT limited to state.json and history.json — the defect is a charter
    asserting ANY file beside it that is not there (falsifier point 4).

    A charter that HONESTLY QUALIFIES the absence — "born at this address's first crossing",
    "once its ticket exists", "once the seam crosses" — is describing a not-yet state,
    not asserting present existence. Those pass. A charter that asserts files without
    qualification, or names a past event that never happened ("born at the carve-out"),
    is the finding.
    """
    charter_path = comp_dir / "intention+why.json"
    if not charter_path.is_file():
        return []
    try:
        charter = json.loads(charter_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    text = charter.get("state_and_history", "")
    if not text:
        return []
    if _HONEST_ABSENCE.search(text):
        return []
    asserted = set(re.findall(r'\b(\w+\.(?:json|py|md))\b', text))
    findings = []
    for name in sorted(asserted):
        if not (comp_dir / name).is_file():
            findings.append(_finding(
                "charter_asserts_file_present", row["component"],
                f"asserted file present: {name}",
                expected=True, actual=False,
                asserted_file=name,
                field="state_and_history",
                charter=str(charter_path),
            ))
    return findings


def constraint_enforcement_holds(row: dict, comp_dir: Path) -> list[dict]:
    """A declared constraint stopped constraining with no ruling in the same act.

    Provenance: ruling 2026-08-14-corrosion-is-drift-with-no-ruling-behind-it.
    Akien: 'presenting a deterministic result of an error will prompt you to fix
    it, not to plaster over it.' ONE PREDICATE: drift with a ruling behind it is
    the system learning; drift with none is corrosion.

    Checks the declared constraint set (cairn/machines/corrosion/constraint_set.json)
    when the corrosion component is inspected. The set includes itself as a member
    (self-reference: narrowing the set fires the check on itself).
    """
    if row["component"] != "corrosion":
        return []
    set_path = comp_dir / "constraint_set.json"
    if not set_path.exists():
        return [_finding(
            "constraint_enforcement_holds", row["component"],
            "constraint set exists", expected=True, actual=False,
        )]
    try:
        cset = json.loads(set_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return [_finding(
            "constraint_enforcement_holds", row["component"],
            "constraint set readable", expected=True, actual=False,
        )]
    constraints = cset.get("constraints", [])
    if not constraints:
        return [_finding(
            "constraint_enforcement_holds", row["component"],
            "constraint set non-empty", expected=True, actual=False,
        )]
    from cairn.machines.corrosion.citation import question_cited_in_commit, ruling_covers_path
    findings = []
    repo_root = comp_dir
    while repo_root.name and not (repo_root / ".git").exists():
        repo_root = repo_root.parent
    for entry in constraints:
        cpath = entry.get("path", "")
        cid = entry.get("id", cpath)
        abs_path = repo_root / cpath
        if not abs_path.exists():
            # Same-act evidence is a confirmed ruling covering the path OR, since
            # 2026-09-14 (ticket 9adc6fddf185), an ANSWERED question named in the commit
            # that made the change — the inbox lane that replaced rulings.
            covering = ruling_covers_path(cpath) or question_cited_in_commit(cpath, repo=repo_root)
            if not covering:
                findings.append(_finding(
                    "constraint_enforcement_holds", row["component"],
                    f"constraint present: {cid}",
                    expected=True, actual=False,
                    constraint_id=cid,
                    constraint_path=cpath,
                    constraint_kind=entry.get("kind", "unknown"),
                ))
    if not any("corrosion" in str(e.get("path", "")) for e in constraints):
        findings.append(_finding(
            "constraint_enforcement_holds", row["component"],
            "constraint set includes itself",
            expected=True, actual=False,
        ))
    return findings


def every_exemption_cites_a_ruling_or_an_impossibility(row: dict, comp_dir: Path) -> list[dict]:
    """A declared exemption's justification does not resolve.

    Provenance: ruling 2026-09-10-exemption-reasons-are-not-rulings. Akien:
    "these are all going to be disallowed unless they have a there-is-no-other-way
    reason", and, on the alternative, "why are we bothering with me having to
    review 187 exeptions. my ADD brain won't." So the answer is a sieve, not a
    queue: NOTHING HERE ASKS HIM ANYTHING.

    An exemption is a place in CODE where a check declines to run over some
    member of its own population. Measured 2026-09-10 by direct reading of every
    site: SEVEN in the live tree, FIVE of which stated their reason only as
    English prose in a comment or docstring — good reasons, unreadable by any
    instrument, and therefore indistinguishable from no reason at all. (The
    inherited "187 exemptions" was a phantom; the ruling traces it.)

    Reads the declared set (cairn/machines/exemptions/exemption_set.json) when
    the exemptions component is inspected — the same shape, and the same
    component gate, as constraint_enforcement_holds above. The set includes
    ITSELF, so narrowing it fires the check on itself; that self-reference is
    the only defence a hand-authored set has, because nothing here discovers an
    exemption site nobody entered.

    DETERMINISTIC BY CONSTRUCTION, and that is the point rather than a
    nicety (Akien: "nothing in inspectors or gates is allowed to be llm"). Each
    entry DECLARES its justification kind — "ruling" with a decision id, or
    "no-other-way" with a stated impossibility — and this sieve checks only that
    the declared kind's evidence resolves. It never reads English to decide
    which kind applies, and it never judges whether a no-other-way argument is a
    GOOD one. That judgment stays the model's; the floor is that the evidence
    exists and resolves.
    """
    if row["component"] != "exemptions":
        return []
    set_path = comp_dir / "exemption_set.json"
    if not set_path.exists():
        return [_finding(
            "every_exemption_cites_a_ruling_or_an_impossibility", row["component"],
            "exemption set exists", expected=True, actual=False,
        )]
    try:
        eset = json.loads(set_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return [_finding(
            "every_exemption_cites_a_ruling_or_an_impossibility", row["component"],
            "exemption set readable", expected=True, actual=False,
        )]
    exemptions = eset.get("exemptions") if isinstance(eset, dict) else None
    if not exemptions:
        return [_finding(
            "every_exemption_cites_a_ruling_or_an_impossibility", row["component"],
            "exemption set non-empty", expected=True, actual=False,
        )]
    from cairn.machines.exemptions.justification import justification_lack
    findings = []
    repo_root = comp_dir
    while repo_root.name and not (repo_root / ".git").exists():
        repo_root = repo_root.parent
    for entry in exemptions:
        eid = entry.get("id") if isinstance(entry, dict) else None
        lack = justification_lack(entry)
        if lack:
            findings.append(_finding(
                "every_exemption_cites_a_ruling_or_an_impossibility", row["component"],
                "exemption justified: %s" % (eid or "<no id>"),
                expected=True, actual=False,
                exemption_id=eid,
                exemption_path=(entry.get("path") if isinstance(entry, dict) else None),
                justification_kind=(entry.get("justification_kind")
                                    if isinstance(entry, dict) else None),
                lack=lack,
            ))
            continue
        site = repo_root / entry["path"]
        if not site.exists():
            findings.append(_finding(
                "every_exemption_cites_a_ruling_or_an_impossibility", row["component"],
                "exemption site present: %s" % eid,
                expected=True, actual=False,
                exemption_id=eid,
                exemption_path=entry["path"],
                lack="the site this exemption is about no longer resolves — the "
                     "reason may still be good, but it is now attached to nothing",
            ))
            continue
        # THE ANCHOR, and it is what stops the set certifying itself. Every entry
        # names literal text that must appear at its path; rename or delete the
        # exempting construct and the entry reds even though its reason is
        # untouched. Without it a set an author wrote and a sieve the same author
        # wrote agree with each other and with nothing else.
        symbol = entry.get("symbol")
        if not isinstance(symbol, str) or not symbol.strip():
            findings.append(_finding(
                "every_exemption_cites_a_ruling_or_an_impossibility", row["component"],
                "exemption anchored: %s" % eid,
                expected=True, actual=False,
                exemption_id=eid, exemption_path=entry["path"],
                lack="entry names no symbol — an exemption with no anchor in the "
                     "code cannot be checked against the code",
            ))
            continue
        try:
            text = site.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            text = ""
            _ = e
        if symbol not in text:
            findings.append(_finding(
                "every_exemption_cites_a_ruling_or_an_impossibility", row["component"],
                "exemption anchored: %s" % eid,
                expected=True, actual=False,
                exemption_id=eid, exemption_path=entry["path"],
                symbol=symbol,
                lack="the declared symbol does not appear at that path — the "
                     "exempting construct was renamed or removed and the reason "
                     "now stands over nothing",
            ))
    if not any(isinstance(e, dict) and "exemptions" in str(e.get("path", ""))
               for e in exemptions):
        findings.append(_finding(
            "every_exemption_cites_a_ruling_or_an_impossibility", row["component"],
            "exemption set includes itself",
            expected=True, actual=False,
            lack="the set dropped its own entry — nothing discovers an exemption "
                 "site automatically, so self-membership is the only way a "
                 "narrowing of this set is visible to any instrument",
        ))
    return findings


def sole_path_admissions_are_entered(row: dict, comp_dir: Path) -> list[dict]:
    """A sole-path rule's single-file admission with no exemption entry at its seat reds.

    Provenance: ticket b364df579e49. The sieve above checks set->code: an entry resolves and
    its symbol stands at its path. Its own docstring names what it cannot see, "nothing here
    discovers an exemption site nobody entered", and measurement bore that out on 2026-10-05.
    A clone of 6b3e185b with the three bus_client admission entries removed reddened no sieve.

    This one covers code->set for the one construct that can be found mechanically: a dict
    literal carrying both 'modules' and 'only' (an import_sieve rule). A member that ends in
    '/' is the door's own directory and needs no entry. Any other member admits a single file
    past the door, and it counts as entered only when some entry's path is that literal's file
    (repo-relative posix) and the member's text appears in that entry's symbol. The match is
    seat + member, never a count. Rules assembled at runtime and rule literals under fixtures/
    are out of reach by construction.
    """
    if row["component"] != "exemptions":
        return []
    try:
        eset = json.loads((comp_dir / "exemption_set.json").read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []  # the sieve above already reds an absent or unreadable set
    entries = [e for e in (eset.get("exemptions") or []) if isinstance(e, dict)] \
        if isinstance(eset, dict) else []
    import ast
    repo_root = comp_dir
    while repo_root.name and not (repo_root / ".git").exists():
        repo_root = repo_root.parent
    findings = []
    for py in sorted(repo_root.rglob("*.py")):
        rel = py.relative_to(repo_root)
        if {"fixtures", ".git"} & set(rel.parts):
            continue
        try:
            tree = ast.parse(py.read_text(encoding="utf-8", errors="replace"))
        except (SyntaxError, ValueError, OSError):
            continue
        seat = rel.as_posix()
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            keys = [k.value if isinstance(k, ast.Constant) else None for k in node.keys]
            if "modules" not in keys or "only" not in keys:
                continue
            try:
                only = ast.literal_eval(node.values[keys.index("only")])
            except (ValueError, SyntaxError, TypeError):
                continue
            if isinstance(only, str):
                only = (only,)
            if not (isinstance(only, tuple) and all(isinstance(m, str) for m in only)):
                continue
            for member in only:
                if member.endswith("/"):
                    continue
                if any(e.get("path") == seat and member in str(e.get("symbol", ""))
                       for e in entries):
                    continue
                findings.append(_finding(
                    "sole_path_admissions_are_entered", row["component"],
                    "admission entered: %s::%s" % (seat, member),
                    expected=True, actual=False, seat=seat, member=member,
                    lack="add an exemption_set entry with path %s and a symbol "
                         "containing %s" % (seat, member),
                ))
    return findings


def question_links_agree(row: dict, comp_dir: Path, *, commons: Path | None = None) -> list[dict]:
    """A question and its ticket name each other, and an answer's spawned ids exist born of it.

    Provenance: ticket bc7b64626405 (Akien, 2026-09-14: *"if a question is about a ticket, it
    should have a bidirectional link ... 'and the answer spawned x, y and z new questions' in
    some jsonic way that's not prose"* — something an inspector could inspect). The question
    door writes both ends of the link in one act; this sieve reds the two ends disagreeing,
    which is the drift the door's existence is supposed to make impossible. Scoped to the
    ``question`` component's row (the corpus lives in the commons; one row reads it once).

    ONLY ``open-*`` STRINGS ARE LINKS. A ticket's ``questions`` field carries three shapes in
    the corpus (census 2026-09-14): 129 lists of ``{q, a}`` prose pairs, a ``"none, because"``
    string, and the ids the door writes. The prose pairs and the string are not links and are
    not judged here. Four clauses, one finding each:
      (i)   a ticket lists an id whose record does not exist, or names another ticket;
      (ii)  a question names a ticket id whose file exists but does not list it;
      (iii) a resolved question's ``spawned`` (or pre-build ``follow_ups``) names an id that
            is not a record born_of it;
      (iv)  a question is still bound to a berth path some filed ticket carries as
            ``intent_berth`` — /sorted cast, and ``cairn question rebind`` never ran.
    ``commons`` points a proof at a scratch world; live it is the door's own commons root.
    """
    if row.get("component") != "question":
        return []
    from cairn.tools.artifact import artifact as door
    from cairn.tools.question import records as Q  # dials nothing (ticket e9ccd629cead)

    root = Path(commons) if commons is not None else door.roots().get("CairnCommons")
    if root is None or not (root / "questions").exists():
        return []
    questions = {q.get("id"): q for q in Q._all(root / "questions")}
    tickets: dict[str, tuple[str, dict]] = {}
    berths: dict[str, str] = {}
    tdir = root / "tickets"
    from cairn.tools.base.ticket_file import plans, read_ticket
    for tk in plans(tdir) if tdir.exists() else []:
        try:
            doc = read_ticket(tk)
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict):
            continue
        tid = tk.stem.split("-", 1)[0]
        tickets[tid] = (tk.name, doc)
        berth = doc.get("intent_berth")
        if isinstance(berth, str) and "/" in berth:
            berths[berth] = tid
    findings = []

    def red(about, **values):
        findings.append(_finding("question_links_agree", row["component"], about,
                                 expected=True, actual=False, **values))

    for tid, (fname, doc) in tickets.items():
        for qid in Q.links_of(doc):
            q = questions.get(qid)
            if q is None:
                red(f"ticket {tid} links {qid}: the question record exists", ticket=fname, question=qid)
            elif q.get("ticket") != tid:
                red(f"ticket {tid} links {qid}: the question names the ticket back",
                    ticket=fname, question=qid, question_names=q.get("ticket"))
    for qid, q in questions.items():
        if q.get("unreadable"):
            continue
        tid = q.get("ticket")
        if isinstance(tid, str) and tid in tickets:
            fname, doc = tickets[tid]
            if qid not in Q.links_of(doc):
                red(f"question {qid} names ticket {tid}: the ticket lists it back",
                    ticket=fname, question=qid, fix=f"cairn question rebind {tid} — or the door wrote one end only")
        elif isinstance(tid, str) and tid in berths:
            red(f"question {qid} is bound to an intent berth that ticket {berths[tid]} carries: rebound to the id",
                ticket=tickets[berths[tid]][0], question=qid, berth=tid, fix=f"cairn question rebind {berths[tid]}")
        if q.get("resolved"):
            for kid in Q.spawned_of(q):
                child = questions.get(kid)
                if child is None or child.get("born_of") != qid:
                    red(f"answer to {qid} spawned {kid}: a record born of it exists",
                        question=qid, spawned=kid, born_of=(child or {}).get("born_of"))
    return findings


def history_integrity(row: dict, comp_dir: Path) -> list[dict]:
    """Working-copy history.json and state.json match their last committed version.

    Provenance: ticket state-and-history-door-catches-in-place-edits.
    The append door (transitions.emit) writes and commits atomically — the
    committed version IS the ground truth. An in-place edit changes a past entry
    silently; an uncommitted append bypasses the door. state_is_projection catches
    state-vs-history drift but not working-vs-committed drift, because an in-place
    edit changes both consistently.
    """
    import subprocess
    repo_root = comp_dir
    while repo_root.name and not (repo_root / ".git").exists():
        repo_root = repo_root.parent
    if not (repo_root / ".git").exists():
        return []
    findings = []
    for fname in ("history.json", "state.json"):
        fpath = comp_dir / fname
        if not fpath.exists():
            continue
        rel = fpath.relative_to(repo_root)
        try:
            proc = subprocess.run(
                ["git", "-C", str(repo_root), "show", f"HEAD:{rel.as_posix()}"],
                capture_output=True, text=True, timeout=30, **windowless_kwargs()
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if proc.returncode != 0:
            continue
        try:
            working = json.loads(fpath.read_text(encoding="utf-8"))
            committed = json.loads(proc.stdout)
        except (json.JSONDecodeError, OSError):
            continue
        if fname == "history.json" and isinstance(working, list) and isinstance(committed, list):
            for i, entry in enumerate(committed):
                if i >= len(working):
                    findings.append(_finding(
                        "history_integrity", row["component"],
                        f"committed entry {i} present in working copy ({fname})",
                        expected=True, actual=False,
                        entry_index=i,
                    ))
                elif entry != working[i]:
                    findings.append(_finding(
                        "history_integrity", row["component"],
                        f"entry {i} unchanged from committed ({fname})",
                        expected=True, actual=False,
                        entry_index=i,
                    ))
            uncommitted_count = len(working) - len(committed)
            if uncommitted_count > 0:
                findings.append(_finding(
                    "history_integrity", row["component"],
                    f"all entries committed ({fname}, {uncommitted_count} uncommitted)",
                    expected=True, actual=False,
                    uncommitted_count=uncommitted_count,
                ))
        elif working != committed:
            findings.append(_finding(
                "history_integrity", row["component"],
                f"{fname} matches committed version",
                expected=True, actual=False,
            ))
    return findings


def history_reach(root: Path) -> list[dict]:
    """History entries about PROVED tickets — stale history at the working surface.

    Provenance: ticket history-reach-feeds-a-migration — Law 5's new bound.
    RULED 2026-08-21: the line is PROVED. A ticket at any active stage is under
    way; only PROVED history has stopped being under way. The measurement IS the
    detector: a finding for stale entries means history should have migrated.

    Not a row-level sieve: the measurement feeds a migration that doesn't exist
    yet — reddening the component before the migration can act is premature.
    Called by inspect() after the sieve shake, alongside slate_reach.
    """
    # NO tickets_dir HERE. There was one — ``Path(_TICKETS_ROOT).parent / "CairnCommons"
    # / "tickets"`` — and nothing in this function ever read it: the lookup below is
    # ``ticket_path(tid, root=str(root))``, which derives the store from the SCANNED
    # root, not from the module constant. Found 2026-09-09 by a fixture that patched
    # _TICKETS_ROOT and changed nothing. A dead local that names the right directory by
    # a different route is worse than no local: it tells a reader which knob to turn,
    # and the knob is not connected.
    findings = []
    for h in sorted(root.rglob("history.json")):
        comp_dir = h.parent
        comp_name = comp_dir.name
        try:
            entries = json.loads(h.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not isinstance(entries, list) or not entries:
            continue
        stale = 0
        active = 0
        unclassifiable = 0
        for e in entries:
            if not isinstance(e, dict):
                continue
            tid = e.get("ticket")
            if not isinstance(tid, str) or not tid:
                unclassifiable += 1
                continue
            tpath = ticket_path(tid, root=str(root))
            if tpath is None:
                unclassifiable += 1
                continue
            try:
                tdata = _tf.read_ticket(tpath)
            except (json.JSONDecodeError, OSError):
                unclassifiable += 1
                continue
            state = tdata.get("workflow_and_state", "")
            if isinstance(state, str) and "[PROVED]" in state:
                stale += 1
            else:
                active += 1
        if stale == 0:
            continue
        total = stale + active + unclassifiable
        findings.append(_finding(
            "history_reach", comp_name,
            "history entries about under-way work only (no stale PROVED-ticket entries)",
            expected=True, actual=False,
            stale=stale,
            active=active,
            unclassifiable=unclassifiable,
            total=total,
            stale_fraction=round(stale / total, 2) if total else 0,
        ))
    return findings


def _source_fingerprint(comp_dir: Path) -> str:
    """One sha256 over every ``*.py`` under ``comp_dir`` — ASKED OF THE OWNER, not re-derived.

    The body of this function used to be a byte-for-byte copy of the tester's directory walk.
    The two agreed only for as long as nobody changed either, and on 2026-09-08 the recipe
    grew a second form; a copy cannot follow that. It is now one line through the tool front,
    which is what it should have been — a machine may not import a device, and
    ``cairn.tools.base.validation`` exists precisely so the tester's read side is reachable
    without one. Kept as a name because the inspector's own proofs build fixture seals with
    it, and a fixture that hashes the directory a different way than the sieve does is a
    fixture that proves nothing.
    """
    from cairn.tools.base.validation import directory_fingerprint
    return directory_fingerprint(comp_dir)


def _sealed_fingerprint_now(proof: Path, seal: dict) -> str | None:
    """What ``proof``'s fingerprint is NOW, under the recipe ``seal`` was taken with.

    THIS FUNCTION USED TO BE A SECOND COPY OF THE RECIPE — a private ``_source_fingerprint``
    that re-implemented the tester's directory walk byte for byte, so that the two agreed by
    coincidence of maintenance rather than by construction. It agreed right up until the
    recipe grew a second form (ticket 675ab0daa171, 2026-09-08): a seal that records the
    import closure the proof actually loaded is re-checked over those files, and a directory
    walk asked of it reports drift that is not there. Every closure seal in the corpus would
    have read red here while reading green in the tester.

    Now it asks the owner. ``cairn.tools.base.validation`` is the legal front — a machine may
    not import a device, and the tool exists precisely so the read side of the tester is
    reachable without that. Returns ``None`` if the seal cannot be re-checked at all (the
    files it names are unreadable), which the caller reports rather than swallowing.
    """
    from cairn.tools.base.validation import sealed_fingerprint_now
    try:
        return sealed_fingerprint_now(str(proof), seal)
    except OSError:
        return None


def component_color(row: dict, comp_dir: Path) -> list[dict]:
    """A component whose validation seals are expired, absent, or red.

    Provenance: 2026-08-04 — Law 9 ruled as default-red by Akien: 'everything
    not working is red should have been one of the very first rules.' A component
    whose validation seals are expired or absent reads as though nothing was
    proved; the existing proofs_exist catches zero proofs, but a component with
    proofs that stopped matching its code looks green to everything except this
    sieve. Ticket green-is-earned-not-assumed.
    """
    proofs_dir = comp_dir / "proofs"
    vals_dir = comp_dir / "validations"
    proof_files = sorted(proofs_dir.glob("test_*.py")) if proofs_dir.is_dir() else []
    if not proof_files:
        return []
    findings = []
    # ONE RECORD PER SEAL FILE (ticket eadc004b7aef, 2026-12-07). persist_validation writes a
    # one-element list, always (a48f95c51a41), so any other shape in validations/ is a write that
    # came around the door. Every file is read, a seal whose proof is gone included; an unreadable
    # one is reported below, by the proof it seals.
    for val in sorted(vals_dir.glob("*.json")) if vals_dir.is_dir() else []:
        try:
            records = json.loads(val.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not (isinstance(records, list) and len(records) == 1):
            findings.append(_finding(
                "component_color", row["component"],
                f"seal file {val.name} holds one record",
                expected=True, actual=False, seal=val.name,
                records=len(records) if isinstance(records, list) else type(records).__name__,
                reason="the store writes a one-record list; any other shape came around the door",
            ))
    for proof in proof_files:
        val_file = vals_dir / (proof.stem + ".json")
        if not val_file.exists():
            findings.append(_finding(
                "component_color", row["component"],
                f"proof {proof.name} has a validation seal",
                expected=True, actual=False,
                proof=proof.name,
                reason="no seal — never proved (Law 9)",
            ))
            continue
        try:
            records = json.loads(val_file.read_text(encoding="utf-8"))
            seal = records[-1] if isinstance(records, list) and records else records
        except (json.JSONDecodeError, OSError):
            findings.append(_finding(
                "component_color", row["component"],
                f"validation seal for {proof.name} is readable",
                expected=True, actual=False,
                proof=proof.name,
            ))
            continue
        if not isinstance(seal, dict):
            continue
        verdict = seal.get("verdict")
        if verdict != "green":
            findings.append(_finding(
                "component_color", row["component"],
                f"proof {proof.name} sealed green",
                expected=True, actual=False,
                proof=proof.name,
                verdict=verdict,
            ))
            continue
        # PER SEAL, NOT PER COMPONENT (ticket 675ab0daa171, 2026-09-08). One directory hash
        # for the whole component was the old shape, and it could only ever answer "did any
        # file here move?" — which reds every proof in a component when one file changes.
        # Each seal now carries the recipe it was taken with, so each is re-checked its own
        # way, and the finding says which scope it was judged against (Law 7).
        recorded_fp = (seal.get("evidence") or {}).get("source_fingerprint")
        current_fp = _sealed_fingerprint_now(proof, seal)
        if recorded_fp is None or current_fp is None or recorded_fp != current_fp:
            closure = (seal.get("evidence") or {}).get("fingerprint_closure")
            findings.append(_finding(
                "component_color", row["component"],
                f"proof {proof.name} fingerprint matches working tree",
                expected=True, actual=False,
                proof=proof.name,
                reason="code changed since seal — horizon closed (Law 3)",
                scope=(f"{len(closure)} imported file(s)" if isinstance(closure, list)
                       else "the component directory (seal predates import closures)"),
                recorded=recorded_fp[:12] + "…" if recorded_fp else None,
                current=current_fp[:12] + "…" if current_fp else None,
            ))
    return findings


def a_reached_component_moved(row: dict, comp_dir: Path, repo_root: Path = _REPO_ROOT) -> list[dict]:
    """A green seal whose own code is unmoved, run through a component whose seals have moved since.

    Provenance: ticket 50e0581737e8 (2026-10-07, with its children f43b5705ea03 — ``seal_digest`` —
    and 734b22d09f2e — ``evidence.reached``). A proof that ran through another component was
    green against THAT component's code as it then stood; when the other re-seals, the green is
    still the proof's but it was earned against something no longer there. That is YELLOW, not
    red: ``component_color`` reads only the proof's own fingerprint and stays silent on it, one
    mouth per defect.

    NOT A SIEVE, ON PURPOSE. The PROVEME build gate (``transitions._build_gate``) renders from
    ``inspect()``'s proof record, which is built from every SIEVES finding — a yellow there would
    refuse the crossing, which is red under another name and the very thing the ticket rules out
    ("no gate composes it"). So ``inspect()`` runs this after the shake and reports it under
    ``yellow``, beside the findings and never among them.

    ``reached`` keys are repo-relative dirs, so they resolve against ``repo_root`` — the census
    root's parent, which on the live tree is this repo.
    """
    from cairn.tools.validation_store.validation_store import seal_digest
    proofs_dir = comp_dir / "proofs"
    vals_dir = comp_dir / "validations"
    out = []
    for proof in sorted(proofs_dir.glob("test_*.py")) if proofs_dir.is_dir() else []:
        try:
            records = json.loads((vals_dir / (proof.stem + ".json")).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue  # component_color reports the missing or unreadable seal
        seal = records[-1] if isinstance(records, list) and records else records
        if not isinstance(seal, dict) or seal.get("verdict") != "green":
            continue
        evidence = seal.get("evidence") or {}
        recorded = evidence.get("source_fingerprint")
        if recorded is None or recorded != _sealed_fingerprint_now(proof, seal):
            continue  # its own code moved: that is component_color's red, not a yellow
        reached = evidence.get("reached")
        if not isinstance(reached, dict):
            continue
        for rel, digest in sorted(reached.items()):
            now = seal_digest(str(repo_root / rel))
            if now != digest:
                out.append(_finding(
                    "a_reached_component_moved", row["component"],
                    f"{rel} has not moved since {proof.name} was sealed",
                    expected=digest, actual=now,
                    proof=proof.name, reached=rel, color="yellow",
                ))
    return out


_SKIP_WALK = frozenset({".git", "__pycache__", "node_modules", ".venv", "venv"})


def _reached_seals(repo_root: Path) -> list[tuple[str, dict]]:
    """Every current seal under ``repo_root`` that recorded what it reached and that a reseal on this
    host can rewrite (``_rewritable_here``, ticket a4ee5cb36a73): ``(proof, reached)``, the proof
    repo-relative. Read once per ``inspect()`` and handed to each row's reader, so a
    sweep walks the tree once, not once per component."""
    out = []
    root = Path(repo_root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_WALK and not d.startswith(".")]
        if Path(dirpath).name != "validations":
            continue
        for name in sorted(filenames):
            if not name.endswith(".json"):
                continue
            try:
                records = json.loads((Path(dirpath) / name).read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                continue  # component_color reports the unreadable seal at its own row
            seal = records[-1] if isinstance(records, list) and records else records
            reached = (seal.get("evidence") or {}).get("reached") if isinstance(seal, dict) else None
            if isinstance(reached, dict) and reached:
                proof = Path(dirpath).parent / "proofs" / (name[:-5] + ".py")
                if not _rewritable_here(seal, proof):
                    continue
                out.append((proof.relative_to(root).as_posix(), reached))
    return out


def _sealed_on_windows(seal: dict) -> bool | None:
    """The OS a seal was taken on, read from what it records: True for Windows, False for POSIX,
    None when it names neither. MEASURED 2026-12-20 over all 1156 seals on main: every one names
    ``evidence.conditions.interpreter``, 1150 a /... path and 6 a C:\\...\\python3.exe."""
    interpreter = ((seal.get("evidence") or {}).get("conditions") or {}).get("interpreter")
    if not isinstance(interpreter, str) or not interpreter:
        return None
    if interpreter.startswith("/"):
        return False
    if (len(interpreter) > 2 and interpreter[1] == ":") or "\\" in interpreter:
        return True
    return None


def _rewritable_here(seal: dict, proof: Path) -> bool:
    """Can a reseal on this host rewrite this seal? Ticket a4ee5cb36a73 (MEASURED 2026-12-20: 8
    seals no reseal here rewrites held 36 components waiting on dependents every hourly tier,
    4.06 h of a 5.4 h pass). No, when its verdict is not green (a red or an owed reseals to
    what it is), when its proof file is gone (an orphan), or when it was taken on another
    operating system (its teeth print UNRAN here and the tester writes nothing). Only the WAIT
    reads this: each such seal stays as loud as it was at its own address (component_color, the
    seal walk, ``a_reached_component_moved``, the tester's orphan scan), and a dependent this
    host can rerun still yellows itself through ``a_reached_component_moved``. A seal that names
    no OS counts, as before."""
    if seal.get("verdict") != "green" or not proof.is_file():
        return False
    windows = _sealed_on_windows(seal)
    return windows is None or windows == (os.name == "nt")


def yellow_until_dependents_reseal(row: dict, comp_dir: Path, repo_root: Path = _REPO_ROOT,
                                   seals: list | None = None) -> list[dict]:
    """A component in service whose dependents have not been resealed since it changed.

    Provenance: ticket ee4e874a2d61, outline 9.4.2.3.7.1 (Akien 2026-11-13): passing its own proofs
    at commit puts a component in service, YELLOW, "proven where it changed, not yet measured
    against what depends on it"; the hourly tier (9.4.2.3.7.2) reseals the dependents. The
    inversion of ``a_reached_component_moved``: that one marks the DEPENDENT's proof yellow, this
    marks the CHANGED component yellow while any dependent's seal still carries its old digest.
    The same digest (``seal_digest``) and the same ``evidence.reached`` record, no second recipe.

    Not a sieve, for the reason ``a_reached_component_moved`` is not one: ``inspect()`` reports it
    in ``yellow``, beside the findings, so no gate refuses on yellow (yellow is in service).
    Returns one entry per waiting dependent proof: {component, dependent_proof, sealed_digest,
    current_digest}; empty when no dependent waits.
    """
    from cairn.tools.validation_store.validation_store import seal_digest
    repo_root = Path(repo_root)
    try:
        rel = Path(comp_dir).resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return []
    if seals is None:
        seals = _reached_seals(repo_root)
    waiting = [(proof, reached[rel]) for proof, reached in seals if rel in reached]
    if not waiting:
        return []
    now = seal_digest(str(comp_dir))
    return [{"component": row["component"], "dependent_proof": proof,
             "sealed_digest": digest, "current_digest": now}
            for proof, digest in sorted(waiting) if digest != now]


def unbuilt_intentions(census_rows: list, root: Path) -> list[dict]:
    """Intentions with no corresponding proved component — the unbuilt lots.

    Provenance: 2026-08-04 — Law 9's site-plan ruling: 'a newly minted IDEA is
    red until it's in code and running.' A site plan that only knows about
    buildings already started is not a site plan; the reddest lots are the ones
    nobody has broken ground on. Ticket green-is-earned-not-assumed.

    Not a row-level sieve: unbuilt intentions have no census row by definition.
    Called by inspect() after the sieve shake.
    """
    commons = root.parent.parent / "CairnCommons"
    intentions_dir = commons / "intentions-not-beside-code"
    if not intentions_dir.is_dir():
        return []
    census_dirs = {r["dir"] for r in census_rows}
    census_names = {r["component"] for r in census_rows}
    all_census_text = " ".join(census_dirs) + " " + " ".join(census_names)
    findings = []
    for ifile in sorted(intentions_dir.glob("I-*.md")):
        stem = ifile.stem[2:]
        slug = stem.replace("-", "_")
        words = set(stem.split("-")) - {"a", "an", "the", "is", "and", "or", "not"}
        has_component = (
            slug in all_census_text
            or stem in all_census_text
            or any(w in all_census_text for w in words if len(w) > 3)
        )
        if not has_component:
            findings.append(_finding(
                "unbuilt_intention", stem,
                "intention has a corresponding proved component",
                expected=True, actual=False,
                intention_file=ifile.name,
                reason="unbuilt lot — red by default (Law 9)",
            ))
    return findings


def proof_covers_the_ticket(root: Path) -> list[dict]:
    """Tickets at PROVEME or beyond whose named proof does not cover every falsifier clause.

    Provenance: ticket feeb4c786b14, measured 2026-09-07. Nineteen tickets sat at
    PROVEME:waiting; twelve named a proof with a green seal. Three of the twelve named
    ``cairn/devices/cairn/proofs/test_trouble_panel.py`` for sleep-cycle, idle-detection and
    token-rotation work — a file mentioning none of those words — and a fourth named
    ``test_codemother.py`` for post-build reflection, which it never mentions. A green seal
    on a named proof said nothing about whether the TICKET was proven, and nothing on disk
    could see it: four of twelve were Law 8's hollow green wearing a real seal.

    THE RESIDUE THIS CLOSES is component_color's (ticket green-is-earned-not-assumed):
    that sieve derives colour per COMPONENT, from whether its seals are current. This
    derives it per TICKET, from whether the proof named actually contains a tooth for each
    clause. A component can be entirely green while every ticket claiming it is hollow —
    the two are different questions and neither answers the other.

    Not a row-level sieve: a ticket has no census row (it lives in CairnCommons, not in
    class-space), so it runs after the shake alongside unbuilt_intentions and slate_reach.
    It names the missing CLAUSE, never just the ticket — "not covered" tells a builder
    nothing he can act on, and a report he cannot act on is a report he learns to skip.
    """
    from cairn.tools import proof_coverage

    commons = root.parent.parent / "CairnCommons"
    # THE REPO ROOT, NOT THE PACKAGE ROOT. ``root`` here is ``<repo>/cairn`` — the package
    # dir the census walks — while a ticket's ``proven_by`` is spelled from the REPO root
    # ("cairn/tools/base/proofs/test_x.py"). Joining them gave <repo>/cairn/cairn/... and
    # every named proof read as missing from disk: a red for the wrong reason, which is the
    # one kind of red that teaches a reader to stop believing the report. Caught 2026-09-07
    # by running the scan and reading the counts instead of the exit code.
    repo_root = _repo_of(root)
    # THE RE-JUDGE RECORD IS CODEMOTHER'S (ticket b64847df255d, Law 6): proof_coverage is a
    # tool and keeps no state at an address of its own, so the holder passes the berth its
    # tool instance answers at. An unchanged ticket is answered from its recorded inputs;
    # measured before it, the loop spent 107.5 s over 1033 judgements on every inspect.
    cache = address.instance_path("codemother", 0) / "tools" / "proof_coverage" / "0"
    findings = []
    for ticket in proof_coverage.load_tickets(commons):
        cursor = _workflow_cursor(ticket.get("workflow_and_state"))
        if cursor not in _PROVEN_SPACE:
            continue
        for lack in proof_coverage.lacks(ticket, repo_root=repo_root, cache=cache):
            findings.append(_finding(
                "proof_covers_the_ticket", ticket.get("id") or "?",
                lack["about"], expected=True, actual=False,
                cursor=cursor, reason=lack["why"], lack=lack["kind"],
                **lack["values"],
            ))
    return findings


# Everything from PROVEME on is a claim that the work is proved — which is exactly the
# claim this sieve checks. WATCHME and PROVED are included deliberately: a ticket that
# already crossed does not stop needing to be covered, and excluding them would mean the
# only way to escape the check is to finish crossing.
_PROVEN_SPACE = frozenset({"PROVEME", "WATCHME", "PROVED"})
_CURSOR_MARK = re.compile(r"\[([A-Z]+)(?:\([^)]*\))?(?::[a-z]+)?\]")


def _workflow_cursor(workflow) -> str | None:
    """The stage inside the cursor brackets of a workflow string, or None."""
    if not isinstance(workflow, str):
        return None
    m = _CURSOR_MARK.search(workflow)
    return m.group(1) if m else None


def slate_reach(root: Path) -> list[dict]:
    """Slates about PROVED tickets — stale continuity records at 142:1.

    Provenance: ticket history-reach-feeds-a-migration — Law 5's new bound.
    Same shape as history: the slates/ store holds every session's continuity
    record, the reader loads 1, and the other 141 are invisible weight.

    Not a row-level sieve: slates have no census row. Called by inspect() after
    the sieve shake, alongside unbuilt_intentions.
    """
    commons = root.parent.parent / "CairnCommons"
    slates_dir = commons / "slates"
    tickets_dir = commons / "tickets"
    if not slates_dir.is_dir() or not tickets_dir.is_dir():
        return []
    from cairn.tools.base.ticket_file import find_ticket, plans, read_ticket
    ticket_ids = {tf.stem for tf in plans(tickets_dir)}
    stale = 0
    active = 0
    unclassifiable = 0
    total = 0
    for sf in sorted(slates_dir.glob("*.json")):
        total += 1
        name = sf.stem
        try:
            data = json.loads(sf.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            unclassifiable += 1
            continue
        sid = data.get("slate_id", data.get("id", name))
        if not isinstance(sid, str):
            sid = name
        matched_ticket = None
        for tid in ticket_ids:
            if tid in sid or tid in name:
                matched_ticket = tid
                break
        if not matched_ticket:
            unclassifiable += 1
            continue
        tfile = find_ticket(matched_ticket, tickets_dir) or tickets_dir / (matched_ticket + ".json")
        try:
            tdata = read_ticket(tfile)
        except (json.JSONDecodeError, OSError):
            unclassifiable += 1
            continue
        state = tdata.get("workflow_and_state", "")
        if isinstance(state, str) and "[PROVED]" in state:
            stale += 1
        else:
            active += 1
    if stale == 0:
        return []
    return [_finding(
        "slate_reach", "slates",
        "slates store carries only active-ticket continuity records",
        expected=True, actual=False,
        stale=stale,
        active=active,
        unclassifiable=unclassifiable,
        total=total,
        stale_fraction=round(stale / total, 2) if total else 0,
    )]


_TICKET_ID = re.compile(r"\b[0-9a-f]{12}\b")


_NOT_BUILD_PARTS = frozenset({"press_office", "proofs", "validations"})
_NOT_BUILD_NAMES = frozenset({"history.json", "state.json", ".artifact-journal.jsonl"})


def _is_build_path(path: str) -> bool:
    """A path a build writes: not the press office, a proof, a seal, a journal, or prose."""
    p = Path(path)
    return not (_NOT_BUILD_PARTS & set(p.parts)) and p.name not in _NOT_BUILD_NAMES \
        and p.suffix != ".md"


def built_before_buildme(root: Path) -> list[dict]:
    """Tickets whose build is on main while their cursor stands before BUILDME.

    Provenance: ticket a4a3f5634e7c. Measured 2026-11-14 on akiendell: 42 tickets at
    [TICKETME:...] were named by a code commit on origin/main, built, landed and sealed with no
    BUILDME crossing, and nothing on disk could see it. Measured 2026-11-22: 88e30cde9bd4's build
    landed (b02b26a59, 13:45:42) while its cursor read FIXME, five minutes before it crossed
    BUILDME, so the cursor test is every stage the ticket's OWN path places before BUILDME, read
    through parse_workflow, never a hand list of names.

    A commit names a ticket only when the id stands before the subject's first colon (the
    integrator's "id: what" and "id, id: what"); an id after the colon is a passing mention. It
    counts when it changes a BUILD path, one outside press_office/, proofs/ and validations/,
    not *.md, not a component's history.json or state.json, not .artifact-journal.jsonl, and is newer
    than the ticket's latest forward BUILDME crossing, so a build that crossed and was then
    kicked back to FIXME is not red again. A red-first proof, its seal and a crossing's journal
    lines land before BUILDME by design: counted, they were 14 of 37 reds over house main on
    2026-11-22 (7bdcd8a801df among them), the build-only rule leaves 19.

    Records only: the ticket store, the crossing journals, and ONE `git log` over main.
    """
    import subprocess
    from datetime import datetime

    from cairn.tools.base import crossings
    from cairn.tools.base.ticket_file import plans, read_ticket
    from cairn.tools.base.workflow_grammar import parse_workflow

    repo_root = _repo_of(root)
    commons = repo_root.parent / "CairnCommons"
    tickets_dir = commons / "tickets"
    if not tickets_dir.is_dir():
        return []
    waiting: dict[str, str] = {}
    for plan in plans(tickets_dir):
        try:
            t = read_ticket(plan)
            wf = parse_workflow(t.get("workflow_and_state") or "")
        except Exception:  # noqa: BLE001 — an unreadable ticket is other sieves' red, not this one's
            continue
        if "BUILDME" not in wf.path or not isinstance(t.get("id"), str):
            continue
        if wf.cursor < wf.path.index("BUILDME"):
            waiting[t["id"]] = wf.path[wf.cursor]
    if not waiting:
        return []
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "log", "main", "--format=@@%H%x09%cI%x09%s", "--name-only"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", **windowless_kwargs())
    if proc.returncode != 0:
        return [_finding("built_before_buildme", "main",
                         "the cairn repo's main is readable by git log", expected=True,
                         actual=False, stderr=(proc.stderr or "")[-300:])]
    named: dict[str, list[tuple[str, datetime]]] = {}
    sha = when = None
    ids: list[str] = []
    code = False

    def _close() -> None:
        if sha and code:
            for tid in ids:
                named.setdefault(tid, []).append((sha, when))

    for line in proc.stdout.splitlines():
        if line.startswith("@@"):
            _close()
            sha, iso, subject = (line[2:].split("\t", 2) + ["", ""])[:3]
            when = datetime.fromisoformat(iso).astimezone().replace(tzinfo=None)
            lead = subject.split(":", 1)[0] if ":" in subject else ""
            ids = [i for i in _TICKET_ID.findall(lead) if i in waiting]
            code = False
        elif line.strip() and ids:
            if _is_build_path(line.strip()):
                code = True
    _close()
    # The live world reads as None, the key every other sieve's crossing read pins under
    # (crossings.pinned_journals keys its listing by the roots dict, and address.ROOTS carries
    # ``instance`` beside repo and commons): a two-key dict for the live repo was a second key,
    # so one pinned inspect() walked the tree twice (measured 2026-11-22 by 7bdcd8a801df's
    # clause 1, stacked). A fixture root keeps its explicit dict.
    from cairn.tools.base.address import ROOTS
    roots = _crossing_roots()
    if roots is None and not (Path(ROOTS["repo"]).resolve() == repo_root.resolve()
                              and Path(ROOTS["commons"]).resolve() == commons.resolve()):
        roots = {"repo": repo_root, "commons": commons}
    findings = []
    for tid, commits in sorted(named.items()):
        crossed = crossings.buildme_crossing(tid, roots)
        since = datetime.fromisoformat(crossed["at"]) if crossed and crossed.get("at") else None
        newer = [c for c, w in commits if since is None or w > since]
        if newer:
            findings.append(_finding(
                "built_before_buildme", tid,
                "a ticket whose build is on main has crossed BUILDME", expected=True,
                actual=False, ticket=tid, cursor=waiting[tid], commits=newer,
                buildme_crossed_at=crossed.get("at") if crossed else None))
    return findings


def durable_state_declared(row: dict, comp_dir: Path) -> list[dict]:
    """A charter declares durable_state outside db_domain.

    Provenance: ticket relational-state-goes-through-the-one-door — the data-path
    face of the sole-path rule. import_sieve catches the DRIVER (psycopg2, sqlite3);
    this catches the DATA: a charter that says where its durable state lives, and that
    answer is not db_domain. A charter with no durable_state field passes silently —
    making the field required is a separate ticket (learning-as-a-pattern).
    """
    charter_path = comp_dir / "intention+why.json"
    if not charter_path.is_file():
        return []
    try:
        charter = json.loads(charter_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    decl = charter.get("durable_state")
    if not isinstance(decl, str) or not decl.strip():
        return []
    if decl.strip().lower() == "db_domain":
        return []
    return [_finding(
        "durable_state_declared", row["component"],
        "durable state outside db_domain",
        expected="db_domain", actual=decl,
        charter=str(charter_path),
    )]


def learning_declared(row: dict, comp_dir: Path) -> list[dict]:
    """A charter does not answer 'how does this component learn?' with exactly one mouth.

    Provenance: ticket learning-as-a-pattern (8820913d7a09) — every component's charter
    answers the question; 'it does not, because X' is valid; blank or missing is not. Then
    ticket 96f71a89a0fa (one-mouth-answers-the-learning-question): the 2026-08-31 backfill
    wrote ``learns`` beside the considered ``how_it_learns`` without reading it, and this
    sieve read the backfill's field, so 69 charters answered twice and 19 contradicted
    themselves flatly (measured 2026-11-11) while it read green over every one.

    So the one field is ``how_it_learns``, and there are three ways to red, all under this
    one method so the jurisdiction stays one sieve:
      (a) ``how_it_learns`` absent, not a string, or blank;
      (b) the retired key ``learns`` present at all, whatever its value — a retired field
          that can be re-added is a second mouth waiting to reopen;
      (c) the charter cannot be read or parsed, or is not a JSON object — a silent ``[]``
          here was a green over a corrupt file.
    Content quality is not this sieve's jurisdiction.
    """
    charter_path = comp_dir / "intention+why.json"
    if not charter_path.is_file():
        return []
    try:
        charter = json.loads(charter_path.read_text(encoding="utf-8"))
        if not isinstance(charter, dict):
            raise ValueError(f"top-level value is {type(charter).__name__}, not an object")
    except (json.JSONDecodeError, OSError, ValueError, UnicodeDecodeError) as exc:
        return [_finding(
            "learning_declared", row["component"],
            "charter parses, so the learning question can be read",
            expected=True, actual=False,
            charter=str(charter_path), error=str(exc),
        )]
    found = []
    answer = charter.get("how_it_learns")
    if not (isinstance(answer, str) and answer.strip()):
        found.append(_finding(
            "learning_declared", row["component"],
            "charter answers 'how does this component learn?'",
            expected=True, actual=False,
            charter=str(charter_path), field="how_it_learns",
        ))
    if "learns" in charter:
        found.append(_finding(
            "learning_declared", row["component"],
            "charter answers the learning question with one mouth (learns is retired)",
            expected=True, actual=False,
            charter=str(charter_path), retired="learns",
        ))
    return found


def probe_thresholds_declare_provenance(row: dict, comp_dir: Path) -> list[dict]:
    """A probe's ``enough`` carries a number that says nothing of what set it.

    Provenance: ticket 336a781018ba (a-probes-enough-threshold-declares-what-set-it). At the
    build 103 of 105 probe modules carried an ``enough=`` and not one could say which ticket or
    observation set the number inside it, so nothing could ever move the number against
    evidence (I-learns-its-gates). The census (``cairn.tools.base.threshold_census``) reads
    each probe's SOURCE with ``ast``, never importing it; this sieve reds every probe in the
    component's own ``probes/`` and ``probes_disabled/`` folders whose enough carries no
    ``Threshold`` with a non-blank ``of`` and ``set_by``. The disabled band reds beside the
    live one, never folded in (D8): re-enabling a probe carries its threshold back with it.
    A guess that says it is a guess is declared; only BLANK provenance reds (D3).
    """
    found = []
    for folder in threshold_census.PROBE_FOLDERS:
        d = comp_dir / folder
        if not d.is_dir():
            continue
        for r in threshold_census.census(d)["probes"]:
            if not r["provenance_less"]:
                continue
            band = "disabled" if r["disabled"] else "live"
            found.append(_finding(
                "probe_thresholds_declare_provenance", row["component"],
                f"{r['path']} ({band}): {r['why']} — declare thresholds=(Threshold(<constant>, "
                f"<what it is of>, set_by=<the ticket or observation that set it>),) beside enough=",
                expected=0, actual=1,
                file=r["path"], band=band, thresholds=r["thresholds"], error=r["error"],
            ))
    return found


def claim_provenance(row: dict, comp_dir: Path) -> list[dict]:
    """A charter does not carry per-claim attribution (akien vs cc-read).

    Provenance: ticket a-claim-carries-its-provenance — twice in two days a CC
    definition propagated at full confidence with no mark that Akien never gave
    it.  Checks presence and non-emptiness of the 'claim_provenance' dict only —
    content quality is not this sieve's jurisdiction.
    """
    charter_path = comp_dir / "intention+why.json"
    if not charter_path.is_file():
        return []
    try:
        charter = json.loads(charter_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    cp = charter.get("claim_provenance")
    if isinstance(cp, dict) and cp:
        return []
    return [_finding(
        "claim_provenance", row["component"],
        "charter carries per-claim attribution (claim_provenance)",
        expected=True, actual=False,
        charter=str(charter_path),
    )]




_CLAIM_FIELDS = ("role", "what", "why")
_CLAIM_MIN_WORDS = 8
_CLAIM_MARKS = ("akien", "cc-read")


def _claim_sentences(text: str) -> list[str]:
    """The definitional claims in one charter field: each sentence of eight or more words,
    lowercased, punctuation stripped, whitespace collapsed (ticket d48d54dccde6, D-a)."""
    out = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        norm = " ".join(re.sub(r"[^\w\s]", "", sentence.lower()).split())
        if len(norm.split()) >= _CLAIM_MIN_WORDS:
            out.append(norm)
    return out


def _claim_carried(marks: list) -> bool:
    """A recurring claim is attributed when ANY artifact carrying it marks the field
    'akien' or 'cc-read' (D-c green): one attributed carrier is the provenance trail."""
    return any(m in _CLAIM_MARKS for m in marks)


def _claim_corpus(repo: Path, commons: Path | None) -> list[Path]:
    """Both roots (clause 4, D-b): every charter in the cairn repo, and every JSON
    intention in the commons' intentions-not-beside-code. intentions-congruency-lab is
    NOT read — it is a derived copy of all of these and would double every sentence."""
    files = sorted(p for p in repo.rglob("intention+why.json") if ".git" not in p.parts)
    if commons is not None:
        home = commons / "intentions-not-beside-code"
        if home.is_dir():
            files += sorted(home.rglob("*.json"))
    return files


def claim_propagates_with_provenance(row: dict, comp_dir: Path, *, repo: Path | None = None,
                                     commons: Path | None = None) -> list[dict]:
    """A definitional claim that recurs across artifacts carries its provenance somewhere.

    Provenance: ticket d48d54dccde6 (a-claim-carries-its-provenance) — twice in two days a
    CC definition propagated at full confidence into other artifacts with no mark that Akien
    never gave it. ``claim_provenance`` above checks a charter HAS the field; this reads what
    the field is FOR: a normalized sentence (D-a) appearing in two or more artifacts across
    BOTH roots (D-b), none of which marks that field 'akien' or 'cc-read', reds (D-c).
    A corpus-level check, so it runs once, on build_inspector's own row (the same scoping
    question_links_agree uses for its corpus). Measured on the live corpus at the build,
    2026-10-13: 102 artifacts, 10 recurring sentences, 0 unattributed.
    """
    if row.get("component") != "build_inspector":
        return []
    if repo is None:
        repo = comp_dir
        while repo.name and not (repo / ".git").exists():
            repo = repo.parent
        if not (repo / ".git").exists():
            return []
    if commons is None:
        from cairn.tools.artifact import artifact as door
        commons = door.roots().get("CairnCommons")
    seen: dict[str, list[tuple[str, object]]] = {}
    for path in _claim_corpus(Path(repo), Path(commons) if commons else None):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict):
            continue
        marks = doc.get("claim_provenance")
        marks = marks if isinstance(marks, dict) else {}
        for field in _CLAIM_FIELDS:
            text = doc.get(field)
            if not isinstance(text, str):
                continue
            for claim in _claim_sentences(text):
                seen.setdefault(claim, []).append((str(path), marks.get(field)))
    findings = []
    for claim, carriers in sorted(seen.items()):
        if len({p for p, _ in carriers}) < 2 or _claim_carried([m for _, m in carriers]):
            continue
        findings.append(_finding(
            "claim_propagates_with_provenance", row["component"],
            "a claim recurring across artifacts carries 'akien' or 'cc-read' on a carrier",
            expected=True, actual=False,
            claim=claim, carriers=sorted({p for p, _ in carriers})))
    return findings


_JOURNAL_REL = ".artifact-journal.jsonl"


def _is_own_log(rel: str, tid: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return rel.startswith("tickets/") and rel.count("/") == 1 and name.startswith(f"{tid}-") \
        and name.endswith(".log.jsonl")


def _only_own_dialog(repo: Path, rel: str, tid: str) -> bool:
    """True when ``rel`` in ``repo`` is ticket ``tid``'s log or the artifact journal and its only
    change since HEAD is ``tid``'s own gate dialog (ticket 3ba20f30a585). Anything else,
    unreadable included, is dirt.

    THE LOG is append-only: its committed bytes are a line-boundary prefix of the working copy,
    and every line appended since is kind gate_dialog with actor ``tid``.

    THE JOURNAL IS AN INDEX (ticket 8e26b0664bb0). Since b15da5656579 it holds one line per path,
    the newest, and a door write REPLACES that path's line rather than appending one. So the
    journal's change is read as the lines it gained or lost, ``set(HEAD) ^ set(working)``: it is
    excused when that difference is non-empty and every line in it parses and names ``tid``'s
    log. A line for any other path, changed or added, is dirt."""
    import subprocess
    is_log = _is_own_log(rel, tid)
    if not is_log and rel != _JOURNAL_REL:
        return False
    try:
        work = (repo / rel).read_bytes()
    except OSError:
        return False
    shown = subprocess.run(["git", "-C", str(repo), "show", f"HEAD:{rel}"], capture_output=True, **windowless_kwargs())
    head = shown.stdout if shown.returncode == 0 else b""
    if is_log:
        if not work.startswith(head) or (head and not head.endswith(b"\n")) or len(work) == len(head):
            return False
        changed = work[len(head):].decode("utf-8", errors="replace").splitlines()
    else:
        def lines(b: bytes) -> set[str]:
            return {ln for ln in b.decode("utf-8", errors="replace").splitlines() if ln.strip()}
        changed = sorted(lines(head) ^ lines(work))
        if not changed:
            return False
    for raw in changed:
        try:
            line = json.loads(raw)
        except ValueError:
            return False
        if not isinstance(line, dict):
            return False
        if is_log and not (line.get("kind") == "gate_dialog" and line.get("actor") == tid):
            return False
        if not is_log and not _is_own_log(str(line.get("path") or ""), tid):
            return False
    return True


def crossing_lands_on_main(row: dict, comp_dir: Path) -> list[dict]:
    """The repo holding a crossed component stands on main (ticket 7ba0135fc1ac).

    A crossing's records commit on whatever branch is checked out, and the land goes from
    another: measured 2026-11-29, 33 crossing-records entries stood on akiendell side branches
    and never reached main (CairnCommons tickets/7ba0135fc1ac-stranded-crossings.measured.jsonl),
    forward crossings, back-edges and dispositions alike. So the emit chokepoint asks this judge
    at every journaled crossing, and a red refuses before anything is written (outline 3.3.4.1:
    the gates are CodeMother's).

    main is the short name of ``refs/remotes/origin/HEAD`` minus ``origin/``, else ``main``; the
    branch is ``git symbolic-ref --short HEAD``, and a failure there is ``detached HEAD``. A dir
    in no repo, or a repo with no origin remote, returns [] — a scratch world has nothing to
    strand against. Git runs with GIT_* dropped, so a crossing under a commit hook reads the
    component's repo and not the committing one."""
    import subprocess
    from cairn.tools.windowless_spawn.windowless_spawn import windowless_kwargs
    comp_dir = Path(comp_dir).resolve()
    repo = next((d for d in (comp_dir, *comp_dir.parents) if (d / ".git").exists()), None)
    if repo is None:
        return []
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(*args: str) -> tuple[int, str]:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env, timeout=30,
                           **windowless_kwargs())
        return r.returncode, r.stdout.strip()

    if git("remote", "get-url", "origin")[0] != 0:
        return []
    rc, ref = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    main = ref.removeprefix("origin/") if rc == 0 and ref else "main"
    rc, branch = git("symbolic-ref", "--short", "HEAD")
    branch = branch if rc == 0 and branch else "detached HEAD"
    if branch == main:
        return []
    return [_finding(
        "crossing_lands_on_main", row["component"],
        f"the repo holding the crossed component stands on {main}",
        expected=main, actual=branch, repo=str(repo), branch=branch, main=main,
    )]


def working_tree_clean(row: dict, comp_dir: Path, *, repos: list[Path] | None = None) -> list[dict]:
    """Uncommitted changes anywhere in cairn or CairnCommons at a crossing.

    Provenance: ticket nothing-rides-loose — the crossing half of durability physics: a stone cannot be promoted out of PROVEME while the code it claims exists only in a working tree. Widened by ticket c1cca2e3dc23 (rulings 8w/F11/8x): the one measured orphan, 3fef5a02da2d's lab lines, sat in CairnCommons outside every component subtree, and the subtree-only check passed PROVED twice over it. Reads every repo's dirty paths through orient's repo_truth; any path means dirt.

    EXCEPT THE CROSSING TICKET'S OWN DIALOG (ticket 3ba20f30a585). When ``row['crossing_ticket']``
    names T, a path whose only change is T's own appended gate dialog (``_only_own_dialog``) is
    not dirt: a refused crossing writes exactly that, and it records the crossing, not work.
    The excused paths ride the finding as ``excused`` when anything else still refuses.
    """
    if repos is None:
        repo_root = comp_dir
        while repo_root.name and not (repo_root / ".git").exists():
            repo_root = repo_root.parent
        if not (repo_root / ".git").exists():
            return []
        repos = [repo_root]
        commons = repo_root.parent / "CairnCommons"
        if (commons / ".git").exists() and commons.resolve() != repo_root.resolve():
            repos.append(commons)
    if not repos:
        # repo_truth reads an empty list as "the live trees" — never hand it one.
        return []
    rows = repo_truth(repos=list(repos))["measured"]["repos"]
    tid = row.get("crossing_ticket")
    dirty: dict[str, list[str]] = {}
    excused: dict[str, list[str]] = {}
    for r, rw in zip(repos, rows):
        for rel in rw.get("dirty") or []:
            own = bool(tid) and _only_own_dialog(Path(r), rel, tid)
            (excused if own else dirty).setdefault(str(r), []).append(rel)
    if not dirty:
        return []
    return [_finding(
        "working_tree_clean", row["component"],
        "both trees are clean (no uncommitted changes in any repo)",
        expected=True, actual=False,
        dirty_count=sum(len(v) for v in dirty.values()),
        dirty=dirty,
        **({"excused": excused} if excused else {}),
    )]


_VALID_RUNTIME_ROLES = {"tool", "machine", "device"}


def runtime_role_declared(row: dict, comp_dir: Path) -> list[dict]:
    """A charter does not declare its runtime_role on the complexity axis.

    Provenance: ticket the-axis-is-named-and-ruled — every component declares
    what it acts as at runtime (tool/machine/device). Checks presence and
    membership in the valid set only — directory-rung consistency is not this
    sieve's jurisdiction.
    """
    charter_path = comp_dir / "intention+why.json"
    if not charter_path.is_file():
        return []
    try:
        charter = json.loads(charter_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    role = charter.get("runtime_role")
    if isinstance(role, str) and role in _VALID_RUNTIME_ROLES:
        return []
    return [_finding(
        "runtime_role_declared", row["component"],
        "charter declares runtime_role (tool/machine/device)",
        expected=True, actual=False,
        charter=str(charter_path),
    )]


def gated_by_declared(row: dict, comp_dir: Path) -> list[dict]:
    """A charter does not declare its gated_by — the hands its owner-gate admits.

    Provenance: ticket an-intention-declares-its-gated-hands — every charter
    that owns crossings declares which hands the clearance gate admits, so
    the Law 6 check is physics at every address rather than at the one that
    needed it first.
    """
    charter_path = comp_dir / "intention+why.json"
    if not charter_path.is_file():
        return []
    try:
        charter = json.loads(charter_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    gb = charter.get("gated_by")
    if isinstance(gb, list) and gb and all(isinstance(h, str) and h for h in gb):
        return []
    return [_finding(
        "gated_by_declared", row["component"],
        "charter declares gated_by (list of admitted hands)",
        expected=True, actual=False,
        charter=str(charter_path),
    )]


# RULE 1 (Akien, agreed 2026-10-01; ticket 56d1aff4455e): every component talks to every other
# only through that component's public interface. ONE predicate replaces device_isolation_holds
# and machine_imports_no_device, whose rules are strict subsets of it. A breach is computed once
# per pass over the whole repository (import_sieve.import_sites) and attributed per row.
_BREACH_CACHE: dict[str, list[dict]] = {}
_DEVICE_PREFIX = "cairn/devices/"


def _repo_of(census_root: Path) -> Path:
    """The repo a census root belongs to: its parent when it is named ``cairn`` (the live shape,
    <repo>/cairn), else the census root itself, never the directory that happens to hold it.

    Provenance: 2026-11-16, ticket 5dc2364a8adb. Measured on ticket 6ea3a8548493: a fixture's
    census root at /tmp/tmpXXX/<name> made encapsulation_holds read /tmp as the repo, and
    import_sites parsed 13,947 foreign .py files per gated crossing, ~97 s each.

    Provenance: 2026-11-18, ticket 46a93ddcc122. A census root that itself holds a cairn/ package is a
    repo root (the gate hands bin's crossing the repo, which is named cairn), and its parent is
    ~/dev/src: import_sites parsed all 85 worktrees there and the clearance never answered."""
    census_root = Path(census_root)
    for here in (census_root, *census_root.parents):
        if (here / ".git").exists() and (here / "cairn").is_dir():
            return here
    if (census_root / "cairn").is_dir():
        return census_root
    return census_root.parent if census_root.name == "cairn" else census_root


def _components(repo_root: str) -> list[str]:
    """Every directory (repo-relative, posix) holding an intention+why.json, SKIP_DIRS pruned."""
    out = []
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = sorted(d for d in dirnames if d not in import_sieve.SKIP_DIRS)
        if "intention+why.json" in filenames:
            rel = os.path.relpath(dirpath, repo_root).replace(os.sep, "/")
            if rel != ".":
                out.append(rel)
    return sorted(out)


def _device_of(path: str) -> str | None:
    """The cairn/devices/<x> a repo-relative posix path sits under, or None. The package's own
    cairn/devices/__init__.py sits in no device."""
    if not path.startswith(_DEVICE_PREFIX):
        return None
    head, sep, _ = path[len(_DEVICE_PREFIX):].partition("/")
    return _DEVICE_PREFIX + head if sep else None


def _published_tool(target: str, repo_root: str) -> bool:
    """Does the target sit under cairn/devices/<y>/tools/<t>/ whose charter says
    published_by_device true? Only that one key of that one charter is read."""
    parts = target.split("/")
    if len(parts) < 6 or parts[3] != "tools":
        return False
    charter = Path(repo_root, *parts[:5], "intention+why.json")
    try:
        return json.loads(charter.read_text()).get("published_by_device") is True
    except (OSError, ValueError, AttributeError):
        return False


def encapsulation_breaches(repo_root: str) -> list[dict]:
    """Every import that reaches into a device from outside it, read off the paths alone. The
    rows of reason 'into_device' from the one import walk (``_import_reaches``).

    Outline 17.13.1 (Akien, Q#77, 2026-11-09): code inside device bar may not import
    cairn.devices.foo, except a tool foo publishes (cairn.devices.foo.tools.<x>, its charter
    saying published_by_device). Inside one device nothing is checked, and no charter's
    public_interface is read. Code outside every device (tools/, machines/, skills/, bin/)
    reaching into one is red the same way (ticket 124c0312c2d8). A site counts iff its target
    sits under cairn/devices/<y>/, its file does not, and the target is not under a tool of y
    that y publishes. Each row is {source, target, reason, file, line, module}: reason is
    'into_device'; source is the innermost component holding the file (None if none), target
    the innermost holding the target, else cairn/devices/<y>. Opaque (computed) imports are
    not returned here — ``encapsulation_opaque`` counts them.
    """
    return [b for b in _import_reaches(repo_root) if b["reason"] == "into_device"]


def named_user_breaches(repo_root: str) -> list[dict]:
    """Every import of a component whose charter names its users, from a file in no device the
    list names (outline 6.6.3.8.3, 17.26.2; ticket 71375fdabc76). The rows of reason
    'not_a_named_user' from the one import walk: {source, target, reason, file, line, module,
    users}, target the innermost component holding the imported module whose charter carries
    'users'. A file inside that component imports it freely; a file outside cairn/devices/ is a
    device nobody named. A users list that is not well formed names nobody (``users_lack``)."""
    return [b for b in _import_reaches(repo_root) if b["reason"] == "not_a_named_user"]


def users_lack(users, repo_root: str) -> str | None:
    """Why a charter's 'users' value is not a declaration of users, or None when it is: a
    non-empty list of device names, each a directory under <repo_root>/cairn/devices/. A
    malformed list is never read as open to all (ticket 71375fdabc76, clause 3)."""
    if not isinstance(users, list) or not users:
        return f"is {users!r}, not a non-empty list of device names"
    bad = [u for u in users if not isinstance(u, str) or not u or "/" in u or u.startswith(".")
           or not Path(repo_root, _DEVICE_PREFIX, u).is_dir()]
    if bad:
        return f"names {bad!r}, which resolve to no device under {_DEVICE_PREFIX}"
    return None


def _declared_users(repo_root: str, comps: list[str]) -> dict[str, list[str]]:
    """{component: the device names that may import it} for every component whose charter
    carries a 'users' key. A malformed list maps to [] — nobody — so it can never open the
    component to all."""
    out = {}
    for c in comps:
        try:
            doc = json.loads(Path(repo_root, c, "intention+why.json").read_text())
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and "users" in doc:
            users = doc["users"]
            out[c] = [] if users_lack(users, repo_root) else list(users)
    return out


def _import_reaches(repo_root: str) -> list[dict]:
    """THE ONE IMPORT WALK both device-path rules read (ticket 71375fdabc76: one scan, two
    reasons). 'into_device' is RULE 1's reach (encapsulation_breaches); 'not_a_named_user' is a
    reach into a component whose charter names its users from a device it does not name."""
    comps = _components(repo_root)
    by_len = sorted(comps, key=len, reverse=True)
    declared = _declared_users(repo_root, comps)
    by_len_declared = [c for c in by_len if c in declared]

    def comp_of(path: str) -> str | None:
        return next((c for c in by_len if path == c or path.startswith(c + "/")), None)

    def rel(path: str) -> str:
        path = str(path)
        if os.path.isabs(path):
            path = os.path.relpath(path, repo_root)
        return path.replace(os.sep, "/")

    out = []
    for site in import_sieve.import_sites(repo_root):
        if not site.get("target"):
            continue
        f, t = rel(site["file"]), rel(site["target"])
        dev = _device_of(t)
        if not (dev is None or f.startswith(dev + "/") or _published_tool(t, repo_root)):
            out.append({"source": comp_of(f), "target": comp_of(t) or dev, "reason": "into_device",
                        "file": f, "line": site["line"],
                        "module": import_sieve.module_name(site["target"])})
        held = next((c for c in by_len_declared if t == c or t.startswith(c + "/")), None)
        if held is None or f == held or f.startswith(held + "/"):
            continue
        fdev = _device_of(f)
        if fdev is not None and fdev[len(_DEVICE_PREFIX):] in declared[held]:
            continue
        out.append({"source": comp_of(f), "target": held, "reason": "not_a_named_user",
                    "file": f, "line": site["line"], "module": import_sieve.module_name(site["target"]),
                    "users": declared[held]})
    return out


def encapsulation_opaque(repo_root: str) -> list[dict]:
    """The import_sites records of kind 'opaque' whose file sits in a component — counted on
    the whole-repo sweep, never a red (a computed import names no target to judge)."""
    comps = _components(repo_root)
    return [s for s in import_sieve.import_sites(repo_root) if s["kind"] == "opaque"
            and any(s["file"].replace(os.sep, "/").startswith(c + "/") for c in comps)]


def _breaches(repo_root: str) -> list[dict]:
    """The one import walk, once per repo per inspect — both reasons; each sieve filters its own."""
    if repo_root not in _BREACH_CACHE:
        _BREACH_CACHE[repo_root] = _import_reaches(repo_root)
    return _BREACH_CACHE[repo_root]


def _row_scope(row: dict, comp_dir: Path) -> tuple[str, str, set[str]]:
    """(repo_root, the row's repo-relative address, the census's repo-relative addresses) for a
    device-path sieve at one census row."""
    root = Path(comp_dir).resolve()
    for _ in row["dir"].split("/"):
        root = root.parent                       # the census root: <repo_root>/cairn
    repo_root = str(_repo_of(root))

    def _rel(d: str) -> str:            # a row's address relative to the repo (ticket 46a93ddcc122)
        return os.path.relpath(root / d, repo_root).replace(os.sep, "/")

    key = (repo_root, str(root))
    if key not in _CENSUS_DIRS:
        census = {_rel(r["dir"]) for r in device_census(root=root)["measured"]["components"]}
        full = Path(repo_root) / "cairn"
        if full.is_dir() and full.resolve() != root:
            census |= {os.path.relpath(full / r["dir"], repo_root).replace(os.sep, "/")
                       for r in device_census(root=full)["measured"]["components"]}
        _CENSUS_DIRS[key] = census
    return repo_root, _rel(row["dir"]), _CENSUS_DIRS[key]


def encapsulation_holds(row: dict, comp_dir: Path) -> list[dict]:
    """RULE 1 at one census row: the row's own breaches, plus breaches whose reacher sits
    outside the census (skills/, bin/) landing on this row.

    Provenance: 2026-11-09, ticket 124c0312c2d8 under outline 17.13.1 (Akien, Q#77): the check
    is a device-path check. Measured that day: 76 of the sieve's 79 rows were cross-device
    reaches; the other 3 were reaches inside one device, which has one owner, and every charter's
    public_interface was read for a check the outline says does not read it.

    Provenance: 2026-10-01, ticket 56d1aff4455e under RULE 1 (agreed with Akien that day:
    every component talks to every other only through its public interface). Measured
    that day: device_isolation_holds and machine_imports_no_device each guarded one edge
    of the rule, and neither could see a tool reaching into a device or a machine reaching
    into another machine's private module. One sieve over every boundary replaces both."""
    repo_root, here, census = _row_scope(row, comp_dir)
    return [_finding("encapsulation_holds", row["component"],
                     f"{b['file']}:{b['line']} imports {b['module']} — {b['reason']}: {b['target']}",
                     expected=True, actual=False, file=b["file"], source=b["source"],
                     target=b["target"], reason=b["reason"])
            for b in _breaches(repo_root) if b["reason"] == "into_device"
            if b["source"] == here or (b["source"] not in census and b["target"] == here)]


def only_named_users_import_a_tool(row: dict, comp_dir: Path) -> list[dict]:
    """A tool or machine whose charter names its users (a top-level 'users' list of device names)
    is imported by no other device. At one census row: the row's own charter, when its 'users' is
    not a well-formed list (a finding, never open to all); the row's own imports of a component
    that does not name its device; and such imports from outside the census (skills/, bin/)
    landing on the component they reach. A charter with no 'users' key is not checked.

    Provenance: 2026-12-09, ticket 71375fdabc76 under outline 6.6.3.8 (Akien's answer to Q#279:
    the system device and Recovery share the host-reading code through tools and machines, and
    only those two devices use them) and 6.6.3.8.3 ("a rule about users, and nothing enforces it
    yet"); 17.26.2 has such a tool's charter name its two users. Measured that day: no charter
    under cairn/ carried a users list, and 11 non-proof files outside system_rackmount imported
    its host and launch tools, so nothing could red a third device reaching the shared host code.
    The rule is one more reason in the import walk encapsulation_holds reads (``_breaches``)."""
    repo_root, here, census = _row_scope(row, comp_dir)
    out = []
    try:
        doc = json.loads((Path(comp_dir) / "intention+why.json").read_text())
    except (OSError, ValueError):
        doc = None
    if isinstance(doc, dict) and "users" in doc:
        lack = users_lack(doc["users"], repo_root)
        if lack:
            out.append(_finding("only_named_users_import_a_tool", row["component"],
                                f"{here}/intention+why.json users {lack}",
                                expected="a non-empty list of device names under cairn/devices/",
                                actual=doc["users"], file=f"{here}/intention+why.json",
                                reason="users_not_well_formed"))
    out += [_finding("only_named_users_import_a_tool", row["component"],
                     f"{b['file']}:{b['line']} imports {b['module']} — not a named user of "
                     f"{b['target']} (users: {b['users']!r})",
                     expected=True, actual=False, file=b["file"], source=b["source"],
                     target=b["target"], reason=b["reason"], users=b["users"])
            for b in _breaches(repo_root) if b["reason"] == "not_a_named_user"
            if b["source"] == here or (b["source"] not in census and b["target"] == here)]
    return out


_CENSUS_DIRS: dict[tuple[str, str], set[str]] = {}


# The one class every class with code must reach, and the one root that decides per subclass —
# matched by QUALIFIED NAME, so the sieve never has to read the target to know it.
_MIXIN = ("cairn.tools.base.diagnostic", "DiagnosticBase")
_PROBE_ROOT = ("cairn.tools.base.probe", "Probe")
_OUTSIDE, _REACHES, _NO_ROUTE = "outside", "reaches", "no route"


class _Modules(DiagnosticBase):
    """One reading of the repo's modules for one sieve call: a module name resolves to its file
    under ``repo_root`` (``a.b.c`` -> ``a/b/c.py`` or ``a/b/c/__init__.py``), and each file is
    parsed once into the names its own text binds — the classes it defines and what its
    imports alias. Nothing it judges is ever imported (D7: a deterministic AST read)."""

    def __init__(self, repo_root: Path):
        super().__init__()
        self.repo_root = repo_root
        self._tables: dict[str, dict | None] = {}

    def file_of(self, module: str) -> Path | None:
        base = self.repo_root.joinpath(*module.split("."))
        for cand in (base.with_suffix(".py"), base / "__init__.py"):
            if cand.is_file():
                return cand
        return None

    def table(self, module: str) -> dict | None:
        if module not in self._tables:
            path = self.file_of(module)
            self._tables[module] = None if path is None else self._read(module, path)
        return self._tables[module]

    def _read(self, module: str, path: Path) -> dict | None:
        try:
            tree = ast.parse(path.read_text())
        except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
            return None
        package = module.split(".") if path.name == "__init__.py" else module.split(".")[:-1]
        classes: dict[str, ast.ClassDef] = {}
        aliases: dict[str, tuple] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                classes.setdefault(node.name, node)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    if a.asname:
                        aliases[a.asname] = ("module", a.name)
                    else:
                        head = a.name.split(".")[0]
                        aliases.setdefault(head, ("module", head))
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    keep = package[:len(package) - (node.level - 1)] if node.level > 1 else package
                    src = ".".join(keep + ([node.module] if node.module else []))
                else:
                    src = node.module or ""
                for a in node.names:
                    if a.name != "*":
                        aliases[a.asname or a.name] = ("symbol", src, a.name)
        top = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
        return {"tree": tree, "classes": {**classes, **top}, "aliases": aliases}


def _reach_class(mods: _Modules, module: str, name: str, seen: set) -> tuple[str, str | None]:
    """Does class ``module.name`` reach the mixin? -> (verdict, the first unresolvable base)."""
    if (module, name) == _MIXIN:
        return _REACHES, None
    if (module, name) in seen:
        return _NO_ROUTE, None                     # a cycle routes nowhere
    seen.add((module, name))
    table = mods.table(module)
    if table is None:
        return _OUTSIDE, None
    node = table["classes"].get(name)
    if node is None:
        alias = table["aliases"].get(name)
        if alias and alias[0] == "symbol":
            return _reach_symbol(mods, alias[1], alias[2], seen)
        return _NO_ROUTE, name
    return _reach_bases(mods, module, node, seen)


def _reach_bases(mods: _Modules, module: str, node: ast.ClassDef, seen: set):
    unresolved = None
    for base in node.bases:
        verdict, bad = _reach_expr(mods, module, base, seen)
        if verdict == _REACHES:
            return _REACHES, None
        unresolved = unresolved or bad
    return _NO_ROUTE, unresolved


def _reach_symbol(mods: _Modules, src: str, name: str, seen: set):
    """``from src import name`` used as a base: the class in ``src``, or a submodule of it."""
    if (src, name) == _MIXIN:
        return _REACHES, None
    if mods.file_of(src) is None:
        return _OUTSIDE, None                      # stdlib, third-party, or not on disk here
    return _reach_class(mods, src, name, seen)


def _reach_expr(mods: _Modules, module: str, expr: ast.expr, seen: set):
    if isinstance(expr, ast.Subscript):            # Generic[T], Mapping[str, X]
        return _reach_expr(mods, module, expr.value, seen)
    if isinstance(expr, ast.Call):                 # type(Path()) — built at runtime, outside
        return _OUTSIDE, None
    parts = []
    while isinstance(expr, ast.Attribute):
        parts.insert(0, expr.attr)
        expr = expr.value
    if not isinstance(expr, ast.Name):
        return _NO_ROUTE, ast.unparse(expr)
    head, written = expr.id, ".".join([expr.id] + parts)
    table = mods.table(module) or {"classes": {}, "aliases": {}}
    if not parts and head in table["classes"]:
        return _reach_class(mods, module, head, seen)
    alias = table["aliases"].get(head)
    if alias is None:
        if not parts and hasattr(builtins, head):
            return _OUTSIDE, None                  # Exception, dict, object
        return _NO_ROUTE, written
    if alias[0] == "symbol":
        if not parts:
            return _reach_symbol(mods, alias[1], alias[2], seen)
        dotted = f"{alias[1]}.{alias[2]}" if alias[1] else alias[2]
    else:
        dotted = alias[1]
    # ``mod.sub.Class``: the longest prefix that is a module on disk holds the class.
    chain = dotted.split(".") + parts
    for cut in range(len(chain) - 1, 0, -1):
        mod_name = ".".join(chain[:cut])
        if (mod_name, chain[cut]) == _MIXIN and cut == len(chain) - 1:
            return _REACHES, None
        if mods.file_of(mod_name) is not None:
            if cut != len(chain) - 1:
                return _NO_ROUTE, written          # an attribute of a class: not a class we know
            return _reach_class(mods, mod_name, chain[cut], seen)
    if mods.file_of(chain[0]) is None and not (mods.repo_root / chain[0]).is_dir():
        return _OUTSIDE, None                      # the package is not in this repo
    return _NO_ROUTE, written


def every_class_reaches_the_diagnostic_mixin(row: dict, comp_dir: Path) -> list[dict]:
    """Every class whose own body defines a function reaches DiagnosticBase through its bases.

    Provenance: 2026-10-27, ticket 339a45cee6a1. Akien, that day (open-4141d959b634): "any class
    with code it in should be able to run a diagnostic report when we need it" — "everybody must
    inherit it. that's why it's a mixin." The diagnostic surface is a microscope used when we are
    stuck, so it has to sit in the lowest class everything inherits from; until this sieve only
    devices and shims carried it by construction (census that day: 94 classes with a method body
    in cairn/, 31 reaching the mixin). The inspector's own classes are in scope: it may write its
    own logs, it may not decide from them (open-d32047bb1759). The Probe ROOT is exempt and each
    subclass is judged: "determination isn't made at the rootmost level, but as each subclass
    needs" (open-d7983cf68dd2).

    REACH IS READ FROM THE MODULE'S OWN IMPORTS, never by importing it: a base resolves through
    the names its file binds, recursively across repo modules with cycle protection. A base from
    outside the repo (stdlib, third-party, a runtime call) does not reach, and the class is judged
    by its other bases. A base that resolves to nothing is reported by name, never passed (Law 7).

    THE EXEMPTIONS ARE A RULE OF THREE MEMBERS, not a list that grows: the mixin itself, the Probe
    root, and anything under ``proofs/`` (fixtures measure the system rather than run in it — the
    address_rule precedent). Attribution is by deepest owner, as in
    ``address_is_resolved_never_spelled``: a nested component's class is that component's row.
    """
    pkg_root = comp_dir
    for _ in Path(row["dir"]).parts:
        pkg_root = pkg_root.parent
    # The package root is the ancestor that HOLDS THE MIXIN, not whatever the row was relative
    # to: the PROVEME gate inspects with root = the component's parent, so row["dir"] there is
    # "base", and counting its parts named cairn/tools the package — every module lost its
    # ``cairn.`` prefix and DiagnosticBase itself read "no route" (measured 2026-10-28,
    # e8b58520aeb9 bounced at PROVED). The row's count stays the fallback for a tree without one.
    mixin_rel = Path(*_MIXIN[0].split(".")[1:]).with_suffix(".py")
    for cand in (comp_dir, *comp_dir.parents):
        if (cand / mixin_rel).is_file() and cand.name == _MIXIN[0].split(".")[0]:
            pkg_root = cand
            break
    repo_root = pkg_root.parent
    mods = _Modules(repo_root)
    here = comp_dir.resolve()
    owners: dict[str, Path | None] = {}
    findings = []
    for path_s in import_sieve.walk_py(str(comp_dir)):
        path = Path(path_s)
        if "proofs" in path.relative_to(comp_dir).parts:
            continue
        parent = str(path.parent)
        if parent not in owners:
            owners[parent] = address.component_of(path, pkg_root=pkg_root)
        owner = owners[parent]
        if owner is not None and owner.resolve() != here:
            continue                    # a nested component's file is that component's row
        rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
        module = import_sieve.module_name(rel)
        table = mods.table(module)
        if table is None:
            continue
        for node in ast.walk(table["tree"]):
            if not isinstance(node, ast.ClassDef):
                continue
            if not any(isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) for b in node.body):
                continue
            if (module, node.name) in (_MIXIN, _PROBE_ROOT):
                continue
            verdict, bad = _reach_bases(mods, module, node, set())
            if verdict == _REACHES:
                continue
            findings.append(_finding(
                "every_class_reaches_the_diagnostic_mixin", row["component"],
                f"{rel}:{node.lineno} class {node.name} has code and does not reach DiagnosticBase",
                expected=True, actual=False, file=rel, line=node.lineno, cls=node.name,
                reason=f"unresolvable base: {bad}" if bad else _NO_ROUTE,
            ))
    return findings


def green_seal_names_a_tooth(row: dict, comp_dir: Path) -> list[dict]:
    """A STANDING green seal whose evidence names no green tooth.

    Provenance: 2026-09-15, ticket 77f15efd5a96 (a-green-seal-names-at-least-one-tooth).
    Measured that day: 31 of 224 green seals in the corpus recorded ``teeth_green: []`` —
    proofs with no ``__main__`` block that exit 0 having defined some functions, pytest
    subprocess runners whose ``-v`` percent trailer defeats the reader, and aggregate
    printers that say ``7/7 green`` and name nothing. Every one read green to
    ``component_color`` and to the hollow reader, and a green that names no tooth is the
    hollow build Law 8 exists to refuse, leaned on by a peer (Law 8's why). The tester now
    refuses to MINT one (``run_proof``: exit 0 with zero teeth printed seals RED); this
    sieve refuses to KEEP one, so a seal minted before the rule, or posed by hand, reds at
    the next inspection instead of standing quietly green. It walks the SEALS, not the
    proofs, so an orphan seal (proof deleted, seal still standing) is caught too — those
    are invisible to ``component_color``, which starts from ``proofs/``. A red seal draws
    nothing here: it already reads as distrusted. Absent and empty ``teeth_green`` are
    reported apart (Law 7 — they are different claims about what was measured).
    """
    vals_dir = comp_dir / "validations"
    if not vals_dir.is_dir():
        return []
    findings = []
    for val_file in sorted(vals_dir.glob("*.json")):
        try:
            records = json.loads(val_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue  # component_color reports the unreadable seal; one mouth per defect
        seal = records[-1] if isinstance(records, list) and records else records
        if not isinstance(seal, dict) or seal.get("verdict") != "green":
            continue
        evidence = seal.get("evidence") or {}
        teeth = evidence.get("teeth_green") if isinstance(evidence, dict) else None
        if isinstance(teeth, list) and teeth:
            continue
        findings.append(_finding(
            "green_seal_names_a_tooth", row["component"],
            f"green seal {val_file.name} names at least one tooth",
            expected=">= 1", actual=0,
            seal=val_file.name,
            teeth_green="absent" if teeth is None else "empty",
            reason=("the seal is green but its evidence names no green tooth — the run "
                    "proved nothing that can be named (ticket 77f15efd5a96)"),
        ))
    return findings


_RUNNERS_FILE = Path(__file__).resolve().parent / "sieves" / "runners_leave_trails.json"


def declared_runners() -> list[dict]:
    """The runners whose failure-to-run must still leave a trail (ticket ba4166fe51c4 D19):
    rows {runner, component, failure, trail, drive}, read from sieves/runners_leave_trails.json."""
    return json.loads(_RUNNERS_FILE.read_text())


def a_run_that_fails_to_run_leaves_a_trail(row: dict, comp_dir: Path, *,
                                           runners: list | None = None) -> list[dict]:
    """A RUN THAT FAILS TO RUN IS STILL A RUN (ticket ba4166fe51c4; Akien, 2026-09-29: *"shouldn't
    a rehsersal pass be counted like a testing pass?"*). For each declared runner whose component
    is this row's, drive its failure path on purpose — its own public CLI verb, under a scratch
    dir (RULE 1: never an import of its code) — and glob its trail there. No trail, or a drive
    that cannot be run, is one finding. Measured by running, never by reading code.

    Provenance: 2026-10-11, ticket ba4166fe51c4 (a-failed-run-is-counted). Measured 2026-09-29 on
    cd8096f9eeca: two rehearsal passes refused with exit 2 wrote no record and did not count."""
    import subprocess  # local, as in _git: the sieve's only reach is the runner's own verb
    from cairn.tools.scratch.scratch import scratch_dir
    findings = []
    for r in (declared_runners() if runners is None else runners):
        if r.get("component") != row.get("component"):
            continue
        scratch = scratch_dir("runner-trail-testing-")
        argv = [str(scratch) if a == "{scratch}" else a for a in r["drive"]]
        try:
            exit_code = subprocess.run(argv, cwd=_REPO_ROOT, capture_output=True, text=True,
                                       timeout=180, **windowless_kwargs()).returncode
        except (OSError, subprocess.SubprocessError) as e:
            exit_code = f"un-runnable: {type(e).__name__}: {e}"
        if sorted(scratch.glob(r["trail"])):
            continue
        findings.append(_finding(
            "a_run_that_fails_to_run_leaves_a_trail", row["component"],
            f"runner {r['runner']}'s failure ({r['failure']}) leaves a trail at {r['trail']}",
            expected=">= 1", actual=0,
            runner=r["runner"], failure=r["failure"], trail=r["trail"], exit=exit_code,
            reason="a run that failed to run wrote nothing — the record says it never happened (Law 7)",
        ))
    return findings


# The word, and the renamed resting debts the falsifier's WRONG INTENT names (ticket
# f5dbfddea8c6, decision D11 clause 3). The word is matched case-sensitively and whole, as
# `git grep -w` does; the phrases case-folded.
_IOU_WORD = "IOU"
_IOU_SYNONYMS = ("tracked debt", "declared debt", "not yet enforced", "awaiting physics",
                 "ticket owed", "owed to the ticket")
# Door-written records quote what was said when and are never edited (D7, Law 7), and the
# census is one of them (D12). The sieve's own module and its proof say the word to define
# and plant it (D3).
_IOU_RECORD_NAMES = ("history.json", "state.json", "dated_append_judgments.json",
                     "iou_census.json")
_IOU_ALLOW = ("cairn/devices/codemother/machines/build_inspector/inspector.py",
              "cairn/devices/codemother/machines/build_inspector/proofs/test_no_iou_stands.py")
_IOU_HOME = "cairn/devices/codemother/machines/build_inspector"
_IOU_CACHE: dict[str, list[dict]] = {}


_OUTSIDE_TOPS = ("bin", "skills", "press_office")
_HOME_CACHE: dict[str, list[str]] = {}


def _census_home(repo_root: str, path: str) -> str:
    """The census row a repo-relative site lands on: the deepest component under the census root
    (``cairn/``) holding it, else build_inspector's. bin/ and skills/<x>/ carry charters, so
    ``_components`` lists them, but no inspection runs a row outside the census root, and a site
    homed there would never be shaken (ticket b862f6ca7be4, measured 2026-12-07: the lane and retired
    spelling sieves went silent on bin/ and on a skills dir with a charter)."""
    if repo_root not in _HOME_CACHE:
        census = _IOU_HOME.split("/", 1)[0] + "/"
        _HOME_CACHE[repo_root] = sorted((c for c in _components(repo_root) if c.startswith(census)),
                                        key=len, reverse=True)
    return next((r for r in _HOME_CACHE[repo_root] if path.startswith(r + "/")), _IOU_HOME)


def _iou_is_record(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return (name in _IOU_RECORD_NAMES or name.endswith(".jsonl")
            or "/validations/" in f"/{path}")


def _iou_grep(repo_root: str, *args: str) -> list[tuple[str, int, str]]:
    """`git grep -n` over the repo's tracked files, as (path, line, text). Exit 1 is no match;
    any other failure is loud (Law 7) — a grep that could not run reads as no IOU otherwise.
    A tree with no ``.git`` at its root (a sieve fixture) has no tracked files, so it has no
    sites; a tree that has one and still cannot be read is the loud case."""
    import subprocess  # local, as in _git_lines
    if not (Path(repo_root) / ".git").exists():
        return []
    r = subprocess.run(["git", "-C", repo_root, "grep", "-n", "-I", *args],
                       capture_output=True, text=True, timeout=60, **windowless_kwargs())
    if r.returncode not in (0, 1):
        raise ScanRefused(f"no_iou_stands: git grep failed in {repo_root}: {r.stderr.strip()}")
    out = []
    for ln in r.stdout.splitlines():
        path, num, text = ln.split(":", 2)
        out.append((path, int(num), text))
    return out


def _iou_sites(repo_root: str) -> list[dict]:
    """Every standing site in the repo: the word in an authored file, and a synonym in a file
    the census names. Each carries the census row it lands on (D9): the deepest component
    holding it, else build_inspector."""
    if repo_root in _IOU_CACHE:
        return _IOU_CACHE[repo_root]
    sites = [{"file": p, "line": n, "text": t.strip()[:200], "kind": "word", "said": _IOU_WORD}
             for p, n, t in _iou_grep(repo_root, "-w", "-e", _IOU_WORD)
             if p not in _IOU_ALLOW and not _iou_is_record(p)]
    census = Path(repo_root) / _IOU_HOME / "iou_census.json"
    named = []
    if census.is_file():
        named = sorted({r["path"] for r in json.loads(census.read_text()).get("rows", [])
                        if not _iou_is_record(r["path"]) and r["path"] not in _IOU_ALLOW
                        and (Path(repo_root) / r["path"]).is_file()})
    if named:
        pattern = "|".join(re.escape(s) for s in _IOU_SYNONYMS)
        for p, n, t in _iou_grep(repo_root, "-i", "-E", "-e", pattern, "--", *named):
            said = next(s for s in _IOU_SYNONYMS if s in t.lower())
            sites.append({"file": p, "line": n, "text": t.strip()[:200], "kind": "synonym",
                          "said": said})
    for s in sites:
        s["row"] = _census_home(repo_root, s["file"])
    _IOU_CACHE[repo_root] = sites
    return sites


def class_verbs_are_executable(row: dict, comp_dir: Path) -> list[dict]:
    """A class verb the floor links is executable in git: every cairn/devices/<d>/0/bin/* entry (and
    cc's superclaude.py) must hold index mode 100755; one finding per entry that does not.

    The mode is read from the INDEX (``git ls-files -s``), never the filesystem: Windows has no exec
    bit, which is also how the bug was born.

    Provenance: 2026-11-23, ticket edea73e1b281. Measured on akiendelllinux: 60de22e64, a build made
    on Windows, created cairn/devices/cc/superclaude.py as 100644; bin/cairn.py _wire_instances links
    it as the live verb, the dispatch refuses a file without the exec bit, and ``cairn superclaude``
    answered 127 for ten hours. Of the 28 files the floor links, it was the only one not 100755.
    A git failure is a finding, never silence (Law 7); a row holding no class verb reads [] unread."""
    root = Path(comp_dir).resolve()
    for _ in row["dir"].split("/"):
        root = root.parent                       # the census root: <repo_root>/cairn
    repo_root = _repo_of(root)
    here = os.path.relpath(Path(comp_dir).resolve(), repo_root).replace(os.sep, "/")
    parts = here.split("/")
    if not (len(parts) == 3 and parts[1] == "devices"):
        return []                                # only a device row holds class verbs
    specs = [here + "/0/bin/"]
    if parts[2] == "cc":
        specs.append(here + "/superclaude.py")
    if not any((repo_root / s).exists() for s in specs):
        return []
    try:
        lines = _git_lines(repo_root, "ls-files", "-s", "--", *specs)
    except GitUnreadable as e:
        return [_finding("class_verbs_are_executable", row["component"],
                         f"git would not list the class verbs of {here}: {e}",
                         expected=True, actual=False)]
    out = []
    for line in lines:
        meta, _, path = line.partition("\t")
        mode = meta.split(" ", 1)[0]
        if mode != "100755":
            out.append(_finding("class_verbs_are_executable", row["component"],
                                f"{path} is a class verb the floor links but git holds it at mode "
                                f"{mode}, not 100755 — `git update-index --chmod=+x {path}`",
                                expected="100755", actual=mode, file=path, mode=mode))
    return out


def no_iou_stands(row: dict, comp_dir: Path) -> list[dict]:
    """No IOU stands: an authored file in the repo saying IOU reds, and so does a renamed
    resting debt in a file the census names. A site reds on the row that holds it; a site
    outside every row reds here, on build_inspector's row.

    Provenance: 2026-09-29, ticket f5dbfddea8c6 (Akien: "THERE ARE TO BE NO IOUS EVER", after
    answering it repeatedly). Measured 2026-11-12: 120 lines in 67 tracked files carried the
    word, among them residues whose physics had shipped and comments calling a hand-set
    probe constant a debt that probe.py's set_by already declares."""
    root = Path(comp_dir).resolve()
    for _ in row["dir"].split("/"):
        root = root.parent                       # the census root: <repo_root>/cairn
    repo_root = str(_repo_of(root))
    here = os.path.relpath(Path(comp_dir).resolve(), repo_root).replace(os.sep, "/")
    return [_finding("no_iou_stands", row["component"],
                     f"{s['file']}:{s['line']} says {s['said']!r} — a rule resting as policy; "
                     "cite the enforcing address or the ticket instead",
                     expected=0, actual=1, file=s["file"], line=s["line"], kind=s["kind"],
                     text=s["text"])
            for s in _iou_sites(repo_root) if s["row"] == here]


_RETIRED = "a_retired_spelling_stays_retired"
_RETIRED_ROW_KEYS = ("spelling", "suffixes", "retired_by", "example")


def _retired_rows() -> list[dict]:
    """The declared list of retired spellings, read from this sieve's seed dial ``retired``. Each
    row is data, never a literal in this file: a source that spelled one would be the very site
    the sieve reds. A seed that is missing, unreadable, or holds a row without spelling,
    suffixes, retired_by and example raises, and the sieve turns that into a finding (Law 7)."""
    seed = sieve_seeds().get(_RETIRED) or {}
    rows = (seed.get("dials") or {}).get("retired")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"seed has no retired dial: {seed}")
    out = []
    for i, r in enumerate(rows):
        lacks = [k for k in _RETIRED_ROW_KEYS if not r.get(k)] if isinstance(r, dict) else ["row"]
        if lacks:
            raise ValueError(f"retired row {i} lacks {lacks}: {r}")
        out.append({**r, "_re": re.compile(r["spelling"]),
                    "_with": re.compile(r["with"]) if r.get("with") else None})
    return out


def _retired_live(f: Path, rel_parts: tuple, rows: list[dict]) -> list[dict]:
    """The retired rows that read file ``f``, given its path parts under the tree being read."""
    live = []
    for r in rows:
        skip = set(r.get("skip_parts") or ("proofs", "validations", "__pycache__"))
        if skip & set(rel_parts[:-1]):
            continue
        if r.get("within_part") and r["within_part"] not in rel_parts[:-1]:
            continue
        if any(x in f.name for x in r.get("skip_name_contains") or []):
            continue
        live.append(r)
    return live


def _retired_hits(f: Path, live: list[dict]) -> list[tuple[dict, int, str]]:
    """Each (row, line, text) of file ``f`` spelling a live retired row; line 0 is its name."""
    hits, text = [], None
    for r in live:
        if r["_re"].search(f.name):
            hits.append((r, 0, f.name))
        if f.suffix in r["suffixes"]:
            if text is None:
                try:
                    text = "" if f.stat().st_size > 2_000_000 else f.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    text = ""
            if not r["_with"] or r["_with"].search(text):
                hits += [(r, n, ln) for n, ln in enumerate(text.splitlines(), 1) if r["_re"].search(ln)]
    return hits


def a_retired_spelling_stays_retired(row: dict, comp_dir: Path) -> list[dict]:
    """No file this component owns spells a retired spelling, or each one reds naming file, line
    and the ticket that retired it (ticket 7ce64198f7b4).

    Provenance: four proofs each held one retired spelling by reading the whole tree, so each
    seal staled on any edit anywhere (census 2026-12-06): learning_block's flat trace address
    (17d4d1899545, 2050 files), chart_gate's deleted floor guard (446e42bb2b17, 1399),
    outline_check's retired outline file name (e4a12d8e0cbf) and watchme's probes that posted
    watch to the harbor (386ea8131006). This seat holds every one of them, one component at a
    time, at its inspection, so a component spells nothing retired when it crosses.

    A row of the seed's ``retired`` dial is the rule: ``spelling`` (a regex), ``suffixes`` (the
    file kinds read; "" is a file with none), ``skip_parts`` (directory names under the
    component never read; default proofs, validations, __pycache__), ``within_part`` (read only
    files under a directory of that name), ``with`` (a second regex the same file must also
    hold), ``except`` (component addresses, as path tails, that may spell it: its own home),
    ``skip_name_contains``, ``retired_by`` and ``example`` (a line the spelling matches, which
    the proof plants). A file whose NAME matches the spelling reds too: a retired file is a
    retired spelling. Attribution is by deepest owner; a file under bin/, skills/ or
    press_office/ reds on build_inspector's row, where no ``except`` applies (ticket b862f6ca7be4)."""
    try:
        rows = _retired_rows()
    except (ValueError, re.error) as e:
        return [_finding(_RETIRED, row["component"], "retired spellings readable",
                         expected=True, actual=False, refusal=f"{type(e).__name__}: {e}")]
    here = comp_dir.resolve().as_posix()
    every = rows
    rows = [r for r in rows if not any(here.endswith("/" + x.strip("/")) for x in r.get("except") or [])]
    findings = []

    def red(r, site, ln):
        findings.append(_finding(
            _RETIRED, row["component"],
            f"spells a spelling {r['retired_by']} retired: {site}", expected=True, actual=False,
            site=site, line=ln.strip()[:200], retired_by=r["retired_by"],
        ))

    for f in sorted(comp_dir.rglob("*")):
        if not f.is_file():
            continue
        live = _retired_live(f, f.relative_to(comp_dir).parts, rows)
        if not live or not _owned_here(f, row, comp_dir):
            continue
        rel = f.relative_to(comp_dir).as_posix()
        for r, n, ln in _retired_hits(f, live):
            red(r, f"{row['dir']}/{rel}:{n}" if n else f"{row['dir']}/{rel} (its name)", ln)
    # Outside the census root (bin/, skills/, press_office/) no row is inspected, so build_inspector's
    # row reads it (ticket b862f6ca7be4): the proofs this sieve retired read those trees too.
    root = Path(comp_dir).resolve()
    for _ in row["dir"].split("/"):
        root = root.parent                       # the census root: <repo_root>/cairn
    repo_root = _repo_of(root)
    if Path(comp_dir).resolve() == (repo_root / _IOU_HOME).resolve():
        for top in _OUTSIDE_TOPS:
            for f in sorted((repo_root / top).rglob("*")):
                if not f.is_file():
                    continue
                live = _retired_live(f, f.relative_to(repo_root).parts, every)
                rel = f.relative_to(repo_root).as_posix()
                for r, n, ln in _retired_hits(f, live):
                    red(r, f"{rel}:{n}" if n else f"{rel} (its name)", ln)
    return findings


_LANES = "a_file_lane_is_never_asked_over_the_bus"
_LANE_ROW_KEYS = ("to", "retired_by", "example")
_LANE_SKIP = {"proofs", "validations"}
_LANE_CACHE: dict[str, list[dict]] = {}


def _lane_rows() -> list[dict]:
    """The declared file lanes, read from this sieve's seed dial ``lanes``: data, never a literal in
    this file. A seed that is missing, unreadable, or holds a row without to, retired_by and
    example raises, and the sieve turns that into a finding (Law 7)."""
    seed = sieve_seeds().get(_LANES) or {}
    rows = (seed.get("dials") or {}).get("lanes")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"seed has no lanes dial: {seed}")
    for i, r in enumerate(rows):
        lacks = [k for k in _LANE_ROW_KEYS if not r.get(k)] if isinstance(r, dict) else ["row"]
        if lacks:
            raise ValueError(f"lane row {i} lacks {lacks}: {r}")
    return rows


def lane_asks(text: str, suffix: str, rows: list[dict]) -> list[dict]:
    """The bus asks one file's text makes of a declared lane: ``[{line, to, how}]``. A .py is read
    as an AST: a call carrying ``to=`` and ``verb=`` whose destination is the lane, as a literal or
    a module-level string constant, is ``asks``; a call carrying one of the row's ``send_verbs``
    to a destination no static read resolves is ``unresolved`` (a scan that passes what it could
    not read is the hollow green). A .py that does not parse is ``unparseable``, never skipped.
    Any other file carries its Python as text, so ``to="<lane>"`` there is ``asks``."""
    if suffix != ".py":
        out = []
        for r in rows:
            pat = re.compile(r"""\bto\s*=\s*['"]""" + re.escape(r["to"]) + r"""['"]""")
            out += [{"line": text.count("\n", 0, m.start()) + 1, "to": r["to"], "how": "asks"}
                    for m in pat.finditer(text)]
        return out
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return [{"line": 0, "to": r["to"], "how": "unparseable"} for r in rows[:1]]
    consts = {t.id: n.value.value for n in tree.body if isinstance(n, ast.Assign)
              and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
              for t in n.targets if isinstance(t, ast.Name)}

    def _str(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        return consts.get(node.id) if isinstance(node, ast.Name) else None

    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        kw = {k.arg: k.value for k in node.keywords if k.arg}
        if "to" not in kw or "verb" not in kw:
            continue
        dest, verb = _str(kw["to"]), _str(kw["verb"])
        for r in rows:
            if dest == r["to"]:
                out.append({"line": node.lineno, "to": r["to"], "how": "asks"})
            elif dest is None and verb in (r.get("send_verbs") or []):
                out.append({"line": node.lineno, "to": r["to"], "how": "unresolved"})
    return out


def _lane_sites(repo_root: str, rows: list[dict]) -> list[dict]:
    """Every ask of a declared lane in the repo's .py, .sh and suffix-less files, proofs and
    validations aside (a proof plants one to prove the scan). Each carries the census row it
    lands on: the deepest component holding it, else build_inspector's (bin/ and skills/ are
    read too, and land there when no row holds them)."""
    if repo_root in _LANE_CACHE:
        return _LANE_CACHE[repo_root]
    sites = []
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = sorted(d for d in dirnames if d not in import_sieve.SKIP_DIRS
                             and d not in _LANE_SKIP and not d.startswith("."))
        for fn in sorted(filenames):
            suffix = os.path.splitext(fn)[1]
            if suffix not in (".py", ".sh", ""):
                continue
            path = os.path.join(dirpath, fn)
            try:
                if os.path.getsize(path) > 2_000_000:
                    continue
                with open(path, encoding="utf-8") as fh:
                    text = fh.read()
            except (UnicodeDecodeError, OSError):
                continue                          # not text: no Python rides in it
            rel = os.path.relpath(path, repo_root).replace(os.sep, "/")
            sites += [{**a, "file": rel, "row": _census_home(repo_root, rel)}
                      for a in lane_asks(text, suffix, rows)]
    _LANE_CACHE[repo_root] = sites
    return sites


def a_file_lane_is_never_asked_over_the_bus(row: dict, comp_dir: Path) -> list[dict]:
    """No code asks a file lane over the bus: each ask lands on the row that holds it, naming file,
    line and the ticket that made the lane a file (ticket c4f97c7f1e2c).

    Provenance: 2026-12-07. Trouble's two proofs held this by walking the whole tree (census
    2026-12-06: test_trouble.py read 1407 files outside trouble): nothing_asks_trouble_over_the_bus
    and SENDING_to_the_trouble_lane_NEVER_DIALS_THE_BUS. Their import teeth were already
    encapsulation_holds' (measured: a device, machine or tool importing trouble's non-published
    code, and a tool re-exporting TroubleDevice, each red there), so this seat holds only the ask,
    the one reach an import scan cannot see. A row of the seed's ``lanes`` dial is the rule:
    ``to`` (the lane's bus name), ``send_verbs`` (verbs whose unreadable destination reds),
    ``retired_by`` and ``example`` (an ask the proof plants)."""
    try:
        rows = _lane_rows()
    except ValueError as e:
        return [_finding(_LANES, row["component"], "file lanes readable",
                         expected=True, actual=False, refusal=f"{type(e).__name__}: {e}")]
    root = Path(comp_dir).resolve()
    for _ in row["dir"].split("/"):
        root = root.parent                       # the census root: <repo_root>/cairn
    repo_root = str(_repo_of(root))
    here = os.path.relpath(Path(comp_dir).resolve(), repo_root).replace(os.sep, "/")
    by = {r["to"]: r["retired_by"] for r in rows}
    return [_finding(_LANES, row["component"],
                     f"{s['file']}:{s['line']} {s['how']} the {s['to']} lane over the bus, a file lane "
                     f"since {by[s['to']]}", expected=0, actual=1, file=s["file"], line=s["line"],
                     lane=s["to"], how=s["how"], retired_by=by[s["to"]])
            for s in _lane_sites(repo_root, rows) if s["row"] == here]


_CARRY = "a_probe_carries_its_ticket_as_a_path"
_CARRY_NAME = re.compile(r'"ticket":\s*(_[A-Z_]+)')
_CARRY_LITERAL = re.compile(r'"ticket":\s*"([^"/]+)"')
_CARRY_CACHE: dict[str, list[dict]] = {}


def carry_offenders(text: str) -> list[dict]:
    """What one probe's text carries as a bare id: ``[{line, what, how}]``. A probe that never
    says ``carry=`` carries nothing and reads clean. A name carried as ``"ticket": _NAME`` must
    be bound in the same file by ``_NAME = owning_ticket(``, which resolves the ticket's path
    wherever it berths; a name bound any other way is ``unbound``. A string literal carried as
    ``"ticket": "<no slash>"`` is a bare id, ``literal``."""
    if "carry=" not in text:
        return []

    def line(m):
        return text.count("\n", 0, m.start()) + 1

    out = [{"line": line(m), "what": m.group(1), "how": "unbound"}
           for m in _CARRY_NAME.finditer(text) if f"{m.group(1)} = owning_ticket(" not in text]
    return out + [{"line": line(m), "what": m.group(1), "how": "literal"}
                  for m in _CARRY_LITERAL.finditer(text)]


def _carry_sites(repo_root: str) -> list[dict]:
    """Every bare id carried by a probe under ``**/probes/*.py`` in the repo (``_``-named files
    and ``__pycache__`` aside). A probe that cannot be read as text is ``unreadable``, never
    skipped (Law 7). Each carries the row it lands on, ``_census_home``: bin/, skills/ and
    press_office/ land on build_inspector's row, never on a row no inspection reads."""
    if repo_root in _CARRY_CACHE:
        return _CARRY_CACHE[repo_root]
    sites = []
    for path in sorted(Path(repo_root).glob("**/probes/*.py")):
        if "__pycache__" in path.parts or path.name.startswith("_"):
            continue
        rel = path.relative_to(repo_root).as_posix()
        try:
            found = carry_offenders(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, OSError) as e:
            found = [{"line": 0, "what": type(e).__name__, "how": "unreadable"}]
        home = _census_home(repo_root, rel)
        sites += [{**f, "file": rel, "row": home} for f in found]
    _CARRY_CACHE[repo_root] = sites
    return sites


def a_probe_carries_its_ticket_as_a_path(row: dict, comp_dir: Path) -> list[dict]:
    """Every probe that carries a ticket carries its path, resolved by ``owning_ticket``, never a
    bare id: each bare id lands on the row holding the probe, naming file, line and what it
    carried (ticket 768f4c460f4a).

    Provenance: Akien's ruling, recorded at ``cairn/tools/base/probe.py`` ``owning_ticket``: the
    receiver had to know where tickets live, so a probe carries the address, and a ticket that
    migrates beside its code keeps resolving. Base's test_probe_carry held this by walking every
    probe in the repo (census 2026-12-06: test_probe_carry.py read 107 files outside base),
    test_every_live_probe_carries_its_ticket_as_a_PATH_not_an_id; this seat holds it per
    component."""
    root = Path(comp_dir).resolve()
    for _ in row["dir"].split("/"):
        root = root.parent                       # the census root: <repo_root>/cairn
    repo_root = str(_repo_of(root))
    here = os.path.relpath(Path(comp_dir).resolve(), repo_root).replace(os.sep, "/")
    return [_finding(_CARRY, row["component"],
                     f"{s['file']}:{s['line']} carries {s['what']} as a bare id ({s['how']}), "
                     "not a path owning_ticket resolved", expected=0, actual=1,
                     file=s["file"], line=s["line"], how=s["how"])
            for s in _carry_sites(repo_root) if s["row"] == here]


_LOOPSTART = "the_ground_loop_starts_only_in_the_base"
_LOOPSTART_CALL = "ensure_ground_loop("
_LOOPSTART_STARTS = ("-m cairn.devices.ground_loop", "-m cairn.devices.cairn.machines.ground_loop", "_ensure_loop")
_LOOPSTART_CACHE: dict[str, list[dict]] = {}


def _loopstart_sites(repo_root: str) -> list[dict]:
    """Every place outside the base that starts the ground loop: a device shim
    (``cairn/devices/<d>/shim.py``) that calls ``ensure_ground_loop(``, and a device launcher
    (``cairn/devices/<d>/<i>/bin/*``) that spawns the loop module itself or carries
    ``_ensure_loop``. A file that cannot be read is ``unreadable``, never skipped (Law 7). Each
    site carries the row it lands on, ``_census_home``."""
    if repo_root in _LOOPSTART_CACHE:
        return _LOOPSTART_CACHE[repo_root]
    devices = Path(repo_root) / "cairn" / "devices"
    sites = []
    for path, needles, how in ([(p, (_LOOPSTART_CALL,), "shim") for p in sorted(devices.glob("*/shim.py"))]
                               + [(p, _LOOPSTART_STARTS, "launcher") for p in sorted(devices.glob("*/*/bin/*"))
                                  if p.is_file()]):
        rel = path.relative_to(repo_root).as_posix()
        home = _census_home(repo_root, rel)
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            sites.append({"file": rel, "line": 0, "what": type(e).__name__, "how": "unreadable", "row": home})
            continue
        for needle in needles:
            at = text.find(needle)
            while at >= 0:
                sites.append({"file": rel, "line": text.count("\n", 0, at) + 1, "what": needle, "how": how,
                              "row": home})
                at = text.find(needle, at + 1)
    _LOOPSTART_CACHE[repo_root] = sites
    return sites


def the_ground_loop_starts_only_in_the_base(row: dict, comp_dir: Path) -> list[dict]:
    """The ground loop is started from one place, the base shim (``cairn/tools/base/shim.py``,
    ``ensure_ground_loop``): no device shim calls it beside the base, and no device launcher spawns
    the loop module itself. Each second starter lands on the row holding it, naming file, line and
    what it carried (ticket 303ff0ff7bf5).

    Provenance: ticket d6eb399ab6ad clause 4 and D19. The librarian's launcher once carried its own
    ``_ensure_loop`` and started a module path that no longer resolved, so it silently started
    nothing. Base's test_shim_starts_the_loop held this by reading every device's shim and launcher
    (test_check_lives_in_the_base_only); this seat holds it per component."""
    root = Path(comp_dir).resolve()
    for _ in row["dir"].split("/"):
        root = root.parent                       # the census root: <repo_root>/cairn
    repo_root = str(_repo_of(root))
    here = os.path.relpath(Path(comp_dir).resolve(), repo_root).replace(os.sep, "/")
    return [_finding(_LOOPSTART, row["component"],
                     f"{s['file']}:{s['line']} starts the ground loop beside the base shim "
                     f"({s['how']}: {s['what']})", expected=0, actual=1,
                     file=s["file"], line=s["line"], how=s["how"])
            for s in _loopstart_sites(repo_root) if s["row"] == here]


def _text_read_resolve(node, env: dict, proof: str, depth: int = 0):
    """A path expression in a proof, evaluated statically: ``("path", abs)``, ``("glob", abs
    pattern)``, a plain ``("str", s)``, or None when it is built at runtime (an f-string, a
    call result, a name bound to something else). Only the anchors proofs are measured to use
    resolve: ``Path(__file__)`` and its ``.resolve()``/``.parent``/``.parents[k]``, ``/`` and
    ``os.path.join`` over string constants, and names bound to those."""
    import ast as _ast
    import os as _os
    if node is None or depth > 40:
        return None
    r = lambda n: _text_read_resolve(n, env, proof, depth + 1)  # noqa: E731

    def as_path(v):
        if v is None:
            return None
        if v[0] in ("path", "glob"):
            return v
        if v[0] == "str" and _os.path.isabs(v[1]):
            return ("path", _os.path.normpath(v[1]))
        return None

    def join(base, tail):
        b = as_path(base)
        if b is None or tail is None or tail[0] != "str":
            return None
        if b[0] == "glob":
            return ("glob", b[1] + "/" + tail[1])
        return ("path", _os.path.normpath(_os.path.join(b[1], tail[1])))

    if isinstance(node, _ast.Constant) and isinstance(node.value, str):
        return ("str", node.value)
    if isinstance(node, _ast.Name):
        if node.id == "__file__":
            return ("path", proof)
        if node.id in env:
            bound = env[node.id]
            if isinstance(bound, tuple):   # a loop variable bound to a glob, already resolved
                return bound
            return r(bound)
        return None
    if isinstance(node, _ast.BinOp) and isinstance(node.op, _ast.Div):
        return join(r(node.left), r(node.right))
    if isinstance(node, _ast.Attribute):
        if node.attr == "parent":
            v = as_path(r(node.value))
            return ("path", _os.path.dirname(v[1])) if v and v[0] == "path" else None
        if node.attr == "__file__":
            return None
        return None
    if isinstance(node, _ast.Subscript) and isinstance(node.value, _ast.Attribute) \
            and node.value.attr == "parents":
        v = as_path(r(node.value.value))
        k = node.slice
        if v and v[0] == "path" and isinstance(k, _ast.Constant) and isinstance(k.value, int):
            p = _os.path.dirname(v[1])
            for _ in range(k.value):
                p = _os.path.dirname(p)
            return ("path", p)
        return None
    if isinstance(node, _ast.Call):
        f = node.func
        name = f.id if isinstance(f, _ast.Name) else (f.attr if isinstance(f, _ast.Attribute) else None)
        if name in ("Path", "PurePath", "PosixPath") and node.args:
            out = as_path(r(node.args[0])) or r(node.args[0])
            for a in node.args[1:]:
                out = join(out, r(a))
            return as_path(out)
        if isinstance(f, _ast.Attribute) and name in ("resolve", "absolute") and not node.args:
            return as_path(r(f.value))
        if name in ("str", "fspath", "abspath", "realpath", "normpath") and len(node.args) == 1:
            return r(node.args[0])
        if name == "dirname" and len(node.args) == 1:
            v = as_path(r(node.args[0]))
            return ("path", _os.path.dirname(v[1])) if v and v[0] == "path" else None
        if name == "join" and isinstance(f, _ast.Attribute) and node.args \
                and isinstance(f.value, _ast.Attribute) and f.value.attr == "path":
            out = r(node.args[0])
            for a in node.args[1:]:
                out = join(out, r(a))
            return out
        if name == "joinpath" and isinstance(f, _ast.Attribute):
            out = r(f.value)
            for a in node.args:
                out = join(out, r(a))
            return out
    return None


def _text_read_glob(node, env: dict, proof: str):
    """The pattern a loop iterates when its iterable is ``<path>.glob(pat)``/``.rglob(pat)``/
    ``glob.glob(<path>)``, possibly wrapped in ``sorted``/``list``; None otherwise."""
    import ast as _ast
    while isinstance(node, _ast.Call) and isinstance(node.func, _ast.Name) \
            and node.func.id in ("sorted", "list", "set", "tuple") and node.args:
        node = node.args[0]
    if not isinstance(node, _ast.Call) or not isinstance(node.func, _ast.Attribute):
        return None
    attr = node.func.attr
    if attr in ("glob", "rglob") and node.args:
        pat = _text_read_resolve(node.args[0], env, proof)
        base = _text_read_resolve(node.func.value, env, proof)
        if isinstance(node.func.value, _ast.Name) and node.func.value.id == "glob":
            v = pat if pat and pat[0] in ("path", "glob") else None
            return ("glob", v[1]) if v else None
        if base is None or base[0] != "path" or pat is None or pat[0] != "str":
            return None
        return ("glob", base[1] + "/" + ("**/" if attr == "rglob" else "") + pat[1])
    return None


_TEXT_READ_ATTRS = ("read_text", "read_bytes")


def _text_reads_of(source: str, proof: str) -> tuple[list[tuple[int, tuple]], int]:
    """Each text read in a proof's source as ``(line, resolved)``, and the count of reads whose
    path could not be resolved statically (the residue: built at runtime, never claimed)."""
    import ast as _ast
    tree = _ast.parse(source)
    module_env: dict = {}
    for n in tree.body:
        if isinstance(n, _ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], _ast.Name):
            module_env[n.targets[0].id] = n.value
        elif isinstance(n, _ast.AnnAssign) and isinstance(n.target, _ast.Name) and n.value is not None:
            module_env[n.target.id] = n.value
    scopes = [(tree, module_env)]
    for fn in _ast.walk(tree):
        if isinstance(fn, (_ast.FunctionDef, _ast.AsyncFunctionDef)):
            local = dict(module_env)
            params = {a.arg for a in fn.args.args + fn.args.kwonlyargs + fn.args.posonlyargs}
            for p in params:
                local.pop(p, None)
            scopes.append((fn, local))
    reads, residue, seen = [], 0, set()
    for scope, env in scopes:
        body = scope.body
        stack = list(body)
        nodes = []
        while stack:                       # this scope's nodes, never a nested function's
            n = stack.pop(0)
            nodes.append(n)
            for c in _ast.iter_child_nodes(n):
                if not isinstance(c, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef, _ast.Lambda)):
                    stack.append(c)
        for n in nodes:                    # bind locals and loop variables first
            if scope is not tree and isinstance(n, _ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], _ast.Name):
                env[n.targets[0].id] = n.value
            if isinstance(n, (_ast.For, _ast.comprehension)) and isinstance(n.target, _ast.Name):
                g = _text_read_glob(n.iter, env, proof)
                if g is not None:
                    env[n.target.id] = g
                else:
                    env.pop(n.target.id, None)
        for n in nodes:
            if not isinstance(n, _ast.Call) or id(n) in seen:
                continue
            target = None
            f = n.func
            if isinstance(f, _ast.Attribute) and f.attr in _TEXT_READ_ATTRS:
                target = f.value
            elif isinstance(f, _ast.Attribute) and f.attr == "open" and not _text_read_writes(n, 0):
                if not (isinstance(f.value, _ast.Name) and f.value.id in ("os", "io", "codecs")):
                    target = f.value
                elif n.args:
                    target = n.args[0] if not _text_read_writes(n, 1) else None
            elif isinstance(f, _ast.Name) and f.id == "open" and n.args and not _text_read_writes(n, 1):
                target = n.args[0]
            if target is None:
                continue
            seen.add(id(n))
            v = _text_read_resolve(target, env, proof)
            if v is None or v[0] == "str" and not v[1]:
                residue += 1
                continue
            reads.append((n.lineno, v))
    return reads, residue


def _text_read_writes(call, mode_pos: int) -> bool:
    """Whether an ``open`` call opens for writing: its mode (positional ``mode_pos`` or the
    ``mode=`` keyword) carries w, a, x or +."""
    import ast as _ast
    mode = call.args[mode_pos] if len(call.args) > mode_pos else None
    for k in call.keywords:
        if k.arg == "mode":
            mode = k.value
    return isinstance(mode, _ast.Constant) and isinstance(mode.value, str) \
        and any(c in mode.value for c in "wax+")


def _text_read_imports(source: str, proof: str, repo: str) -> set:
    """The repo files a proof imports by name or loads by path (``spec_from_file_location``),
    repo-relative: what its seal's closure already holds, so a text read of one is covered."""
    import ast as _ast
    import os as _os
    out = set()
    tree = _ast.parse(source)

    def mod(dotted: str):
        base = _os.path.join(repo, *dotted.split("."))
        for cand in (base + ".py", _os.path.join(base, "__init__.py")):
            if _os.path.isfile(cand):
                out.add(_os.path.relpath(cand, repo).replace(_os.sep, "/"))
    for n in _ast.walk(tree):
        if isinstance(n, _ast.Import):
            for a in n.names:
                mod(a.name)
        elif isinstance(n, _ast.ImportFrom) and n.module and not n.level:
            mod(n.module)
            for a in n.names:
                mod(n.module + "." + a.name)
        elif isinstance(n, _ast.Call) and isinstance(n.func, _ast.Attribute) \
                and n.func.attr in ("spec_from_file_location", "SourceFileLoader") and len(n.args) > 1:
            v = _text_read_resolve(n.args[1], {}, proof)
            if v and v[0] == "path" and v[1].startswith(repo + _os.sep):
                out.add(_os.path.relpath(v[1], repo).replace(_os.sep, "/"))
    return out


def _text_read_scans(source: str, repo: str) -> tuple[list[str], set]:
    """The proof's SCANS globs, read by ``ast.literal_eval`` (never by import, and never through
    the tester: RULE 1), and the repo files they match under the tester's own matching rule
    (validation_store.scan_matches: recursive glob from the repo root, files only, no
    __pycache__). Matching is re-stated here only because scan_matches is bound to its own
    repo root and a fixture world is not that repo."""
    import ast as _ast
    import glob as _glob
    import os as _os
    globs = []
    for n in _ast.parse(source).body:
        targets = n.targets if isinstance(n, _ast.Assign) else (
            [n.target] if isinstance(n, _ast.AnnAssign) and n.value is not None else [])
        if any(isinstance(t, _ast.Name) and t.id == "SCANS" for t in targets):
            try:
                v = _ast.literal_eval(n.value)
            except (ValueError, SyntaxError, TypeError):
                v = []
            globs = [g for g in (v if isinstance(v, (list, tuple)) else []) if isinstance(g, str) and g]
            break
    matched = set()
    real_repo = _os.path.realpath(repo)
    for g in globs:
        if _os.path.isabs(g) or ".." in g.replace("\\", "/").split("/"):
            continue
        for full in _glob.glob(_os.path.join(real_repo, g), recursive=True):
            real = _os.path.realpath(full)
            if _os.path.isfile(real) and real.startswith(real_repo + _os.sep):
                rel = _os.path.relpath(real, real_repo).replace(_os.sep, "/")
                if "__pycache__" not in rel.split("/"):
                    matched.add(rel)
    return globs, matched


def _text_read_targets(v: tuple, repo: str) -> list[str]:
    """The repo files a resolved read reaches, repo-relative: one file for a path, every
    current match for a glob. A path outside the repo, a directory, or a file that does not
    exist reaches nothing a SCANS glob could name."""
    import glob as _glob
    import os as _os
    real_repo = _os.path.realpath(repo)
    if v[0] == "str":
        full = [_os.path.join(real_repo, v[1])] if not _os.path.isabs(v[1]) else [v[1]]
    elif v[0] == "path":
        full = [v[1]]
    else:
        full = _glob.glob(v[1], recursive=True)
    out = []
    for f in full:
        real = _os.path.realpath(f)
        if _os.path.isfile(real) and real.startswith(real_repo + _os.sep):
            rel = _os.path.relpath(real, real_repo).replace(_os.sep, "/")
            parts = rel.split("/")
            # A SEAL IS NOT A SCAN (df5bc66e8afa): a glob over validations/ puts each seal
            # the proof writes into its own closure, stale the moment it lands. The tester
            # traces the seals a run opens itself (a76fac6b650a), so they are never asked for.
            if "__pycache__" not in parts and not (len(parts) > 1 and parts[-2] == "validations"
                                                   and rel.endswith(".json")):
                out.append(rel)
    return sorted(set(out))


def _text_read_sealed_closure(proof: Path) -> set:
    """The repo files the proof's latest seal recorded in its runtime import closure.

    A file in that closure already stales the seal when its bytes change, so declaring it in
    SCANS again would be redundant (orchestrator, 2026-12-03). Measured the same day: the
    recorded closures covered 28 of the 142 proofs the static reads alone redded. Read through
    validation_store's ``closure_of``, the one reader of a seal's recipe (RULE 1: a published
    tool). No seal, a seal taken before closures existed, or a seal of any other shape than a
    list of records covers nothing: the shape is a_validation_has_one_writer_and_one_record's
    finding to make, never a crash here (measured 2026-12-08: a dict-shaped fixture seal raised
    KeyError: -1 through component_color's run)."""
    from cairn.tools.validation_store.validation_store import closure_of, read_validations
    seal_file = proof.parent.parent / "validations" / f"{proof.stem}.json"
    if not seal_file.is_file():
        return set()
    try:
        trail = read_validations(path=str(seal_file))
    except (OSError, ValueError):
        return set()
    if not isinstance(trail, list) or not trail or not isinstance(trail[-1], dict):
        return set()
    return set(closure_of(trail[-1]) or [])


def a_proof_declares_what_it_reads_as_text(row: dict, comp_dir: Path) -> list[dict]:
    """A proof that reads a repo file as text names it in SCANS, or imports it.

    Provenance: 2026-12-03, ticket d6b28bb73a08. 76a5e369f7b6 made a proof's SCANS globs count
    in its seal's fingerprint, but SCANS is opt-in: measured 2026-12-02, 190 of 909 standing
    proofs read a repo-anchored path as text and 0 declared one, so an edit to the bytes they
    read leaves their green standing (test_a_proof_declares_its_own_time_limit stood green a
    day over a tooth its read files had falsified). This sieve reds the proof instead of
    waiting for the false green.

    It reads each ``proofs/*.py`` of the row by AST: ``read_text``/``read_bytes``/``open`` (not
    for writing) whose path resolves statically from ``__file__`` or a string to an existing
    file in the repo, including every current match of a loop over ``.glob``/``.rglob``. A
    read is covered when a SCANS glob matches the file, the proof imports it, or its latest
    seal's recorded runtime closure holds it. A path built at runtime escapes a static finder; those are counted in
    ``values.unresolved`` on a finding, never claimed covered, and never red. Nothing is
    imported from the tester (RULE 1): SCANS is re-read by ``ast.literal_eval``."""
    import os as _os
    proofs_dir = Path(comp_dir) / "proofs"
    if not proofs_dir.is_dir():
        return []
    census_root = Path(comp_dir).resolve()
    for _ in row["dir"].split("/"):
        census_root = census_root.parent
    repo = _os.path.realpath(str(_repo_of(census_root)))
    findings = []
    for proof in sorted(proofs_dir.glob("*.py")):
        try:
            source = proof.read_text(encoding="utf-8")
            reads, unresolved = _text_reads_of(source, str(proof.resolve()))
            _globs, scanned = _text_read_scans(source, repo)
            imported = _text_read_imports(source, str(proof.resolve()), repo)
        except (OSError, SyntaxError, ValueError) as e:
            findings.append(_finding(
                "a_proof_declares_what_it_reads_as_text", row["component"],
                f"{proof.name} cannot be read as Python, so what it reads as text is unknown",
                expected="parsed", actual=f"{type(e).__name__}: {e}", proof=proof.name))
            continue
        own = _os.path.relpath(_os.path.realpath(proof), repo).replace(_os.sep, "/")
        sealed = _text_read_sealed_closure(proof)
        uncovered = {}
        for line, v in reads:
            for rel in _text_read_targets(v, repo):
                if rel != own and rel not in scanned and rel not in imported and rel not in sealed:
                    uncovered.setdefault(rel, line)
        if uncovered:
            paths = sorted(uncovered)
            findings.append(_finding(
                "a_proof_declares_what_it_reads_as_text", row["component"],
                f"{proof.name} reads {len(paths)} repo file(s) as text that no SCANS glob "
                f"covers and it does not import: {', '.join(paths[:5])}"
                + (f" (+{len(paths) - 5} more)" if len(paths) > 5 else "")
                + " — an edit to them leaves its seal standing",
                expected=0, actual=len(paths), proof=proof.name, paths=paths,
                lines={p: uncovered[p] for p in paths}, unresolved=unresolved))
    return findings



_ONE_WRITER_CACHE: dict[tuple, list[str]] = {}


def the_house_commons_has_one_writer(row: dict, comp_dir: Path) -> list[dict]:
    """A commit in the house commons after the one-writer cutover that the machine did not sign.

    Provenance: ticket c605d4e8fe69, the sieve sibling of 696eac5779a5 (outline 9.4.15).
    Codemother's commons machine is the one writer of the house commons. Every commit it makes
    there carries ``Commons-Writer: codemother``. one_writer_holds names the commits after the
    charter's cutover that lack it. Like working_tree_clean, every crossing reads this check, so
    the builder who made a hand commit meets the red at its next crossing, whatever it crosses
    (orchestrator, 2026-12-13). A cutover or history this cannot read is a finding, never [].
    One git read per (house, cutover, HEAD) per process, so a whole-census run reads git once.
    The house and the check come from the tool cairn/tools/commons_house, because the inspector
    reaches no device, its own included (test_encapsulation_holds tooth 7); the cutover is read off
    the commons machine's charter, which an inspector reads as it reads every charter.
    """
    from cairn.tools.commons_house import commons_house

    about = "the house commons has one writer (every commit after the cutover is signed by codemother)"
    comp = row.get("component", "")
    try:
        root = Path(commons_house.house())
    except Exception as exc:  # noqa: BLE001 — an unresolvable house is said, never green (Law 7)
        return [_finding("the_house_commons_has_one_writer", comp, about, expected="a house commons",
                         actual=f"unresolvable: {exc}")]
    try:
        cut = commons_house.cutover(_REPO_ROOT / "cairn/devices/codemother/machines/commons/intention+why.json")
    except Exception as exc:  # noqa: BLE001
        return [_finding("the_house_commons_has_one_writer", comp, about, expected="a cutover sha",
                         actual=f"the commons machine's charter carries no readable cutover: {exc}",
                         house=str(root))]
    head = commons_house.head(root)
    key = (str(root), cut, head)
    if key not in _ONE_WRITER_CACHE:
        try:
            _ONE_WRITER_CACHE[key] = commons_house.one_writer_holds(root, cut)
        except commons_house.CutoverUnreadable as exc:
            return [_finding("the_house_commons_has_one_writer", comp, about,
                             expected="a history readable from the cutover", actual=str(exc),
                             house=str(root), cutover=cut)]
    unsigned = _ONE_WRITER_CACHE[key]
    if not unsigned:
        return []
    return [_finding("the_house_commons_has_one_writer", comp, about,
                     expected=commons_house.TRAILER, actual=f"{sha} carries no Commons-Writer trailer",
                     house=str(root), cutover=cut, sha=sha)
            for sha in unsigned]


SIEVES = {
    "charter_on_disk": charter_on_disk,
    "intention_fidelity": intention_fidelity,
    "proofs_exist": proofs_exist,
    "silent_device": silent_device,
    "state_is_projection": state_is_projection,
    "forwarding_order_resolves": forwarding_order_resolves,
    "charted_refs_resolve": charted_refs_resolve,
    "constraint_traces": constraint_traces,
    "constraint_bounds_complete": constraint_bounds_complete,
    "survey_holdings_resolve": survey_holdings_resolve,
    "survey_coverage_complete": survey_coverage_complete,
    "decompose_composes_holdings": decompose_composes_holdings,
    "decompose_builds_absences": decompose_builds_absences,
    "triage_covers_the_split": triage_covers_the_split,
    "triage_reasons_the_order": triage_reasons_the_order,
    "hypothesize_covers_the_ranked": hypothesize_covers_the_ranked,
    "hypothesize_falsifiable_measured": hypothesize_falsifiable_measured,
    "validate_measures_done": validate_measures_done,
    "validate_covers_the_build": validate_covers_the_build,
    "sole_path_holds": sole_path_holds,
    "fire_path_unreachable": fire_path_unreachable,
    "address_is_resolved_never_spelled": address_is_resolved_never_spelled,
    "charter_asserts_file_present": charter_asserts_file_present,
    "crossing_fingerprints_verified": crossing_fingerprints_verified,
    "constraint_enforcement_holds": constraint_enforcement_holds,
    "every_exemption_cites_a_ruling_or_an_impossibility":
        every_exemption_cites_a_ruling_or_an_impossibility,
    "sole_path_admissions_are_entered": sole_path_admissions_are_entered,
    "history_integrity": history_integrity,
    "question_links_agree": question_links_agree,
    "component_color": component_color,
    "durable_state_declared": durable_state_declared,
    "learning_declared": learning_declared,
    "probe_thresholds_declare_provenance": probe_thresholds_declare_provenance,
    "claim_provenance": claim_provenance,
    "claim_propagates_with_provenance": claim_propagates_with_provenance,
    "runtime_role_declared": runtime_role_declared,
    "gated_by_declared": gated_by_declared,
    "encapsulation_holds": encapsulation_holds,
    "only_named_users_import_a_tool": only_named_users_import_a_tool,
    "class_verbs_are_executable": class_verbs_are_executable,
    "every_class_reaches_the_diagnostic_mixin": every_class_reaches_the_diagnostic_mixin,
    "working_tree_clean": working_tree_clean,
    "the_house_commons_has_one_writer": the_house_commons_has_one_writer,
    "green_seal_names_a_tooth": green_seal_names_a_tooth,
    "a_run_that_fails_to_run_leaves_a_trail": a_run_that_fails_to_run_leaves_a_trail,
    "no_iou_stands": no_iou_stands,
    "every_with_scratch_dir_site_enters": every_with_scratch_dir_site_enters,
    "no_proof_reaches_temp_bare": no_proof_reaches_temp_bare,
    "no_proof_drops_a_table_by_hand": no_proof_drops_a_table_by_hand,
    "no_source_spells_the_home_commons": no_source_spells_the_home_commons,
    "every_third_party_import_is_declared": every_third_party_import_is_declared,
    "a_retired_spelling_stays_retired": a_retired_spelling_stays_retired,
    "the_ground_loop_starts_only_in_the_base": the_ground_loop_starts_only_in_the_base,
    "a_probe_carries_its_ticket_as_a_path": a_probe_carries_its_ticket_as_a_path,
    "a_file_lane_is_never_asked_over_the_bus": a_file_lane_is_never_asked_over_the_bus,
    "a_proof_declares_what_it_reads_as_text": a_proof_declares_what_it_reads_as_text,
}


_NEST_CACHE: list | None = None


def the_nest() -> list:
    """The sieves assembled coarsest-first, as [(phase, [sieve names]), ...].

    BANDS ARE PHASES (Akien, 2026-08-12, ruled; confirmed 2026-08-21). Three phases:
    preprocess (produces subjects), record (scores subjects — every current sieve),
    postprocess (picks from results — "the which is smallest is simply a post
    processing sieve"). DERIVED from what the sieve reads, never authored.
    """
    global _NEST_CACHE
    if _NEST_CACHE is None:
        phases = import_sieve.phase_of(Path(__file__).read_text())
        _NEST_CACHE = base_nest.nest(
            {name: phases.get(fn.__name__, 1) for name, fn in SIEVES.items()})
    return _NEST_CACHE


# SIEVES AND _PROVEN_SPACE OVER THE BUS (ticket 7ea59855b1f4, D3). Proofs outside codemother
# read the registry and the proven-space set; neither is a callable codemother's ``inspect``
# verb can answer, and a sieve function does not cross a bus. These three answer for them.
def sieve_names() -> list[str]:
    """Every registered sieve's name, sorted."""
    return sorted(SIEVES)


def sieve_seeds() -> dict:
    """Each sieve seed under sieves/ as {stem: parsed JSON}; an unreadable seed reads as
    {"__unreadable__": <reason>} under its stem, never skipped (Law 7). Outside readers ask this
    over the inspect verb instead of joining a path into codemother (ticket 93fa3e3a6199, D5)."""
    out = {}
    for f in sorted((Path(__file__).resolve().parent / "sieves").glob("*.json")):
        try:
            out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            out[f.stem] = {"__unreadable__": f"{type(e).__name__}: {e}"}
    return out


def run_sieve(name: str, *args, **kwargs):
    """The registered sieve ``name`` run on ``args``. An unregistered name raises KeyError
    naming it, so a caller asking for a sieve that is gone reads red, not empty."""
    if name not in SIEVES:
        raise KeyError(f"no sieve {name!r} in SIEVES")
    return SIEVES[name](*args, **kwargs)


def proven_space() -> list[str]:
    """The workflow states that count as proven-space, sorted."""
    return sorted(_PROVEN_SPACE)


def yellow_set(*, root: Path | None = None, rows: list | None = None,
               reds: set | None = None) -> list[dict]:
    """The yellow list inspect() carries, read alone (ticket 3ecc37cfc29a).

    Two kinds, in inspect()'s order: a proof whose reached component moved
    (a_reached_component_moved, per row), then a component in service whose dependents wait for
    the hourly reseal (ticket ee4e874a2d61, outline 9.4.2.3.7.1). A component component_color
    reds is red, never yellow: red wins.

    WHY IT STANDS ALONE. The hourly tier needs only this list, and until 2026-12-17 it asked the
    whole-repo inspect for it: every sieve over every row, ~854 s CPU inside the bus process,
    every hour. Measured that day: envelope f556b3784b78 (21:00:02 UTC) held codemother's ask
    thread at 593 s CPU at 21:10, and codemother answered no commons ask from 20:46 to 21:14.
    This list alone read in 57.7 s wall over the same tree (census 3.1, component_color 2.3,
    a_reached_component_moved 51.7, dependents 0.6).

    inspect() passes its own rows and the reds its shake found, so one reading serves both;
    called alone, the census gives the rows and the nest, narrowed to component_color and shaken
    as inspect() shakes it, gives the reds (outline 9.4.3.3.3: built with the nest machine).
    No other sieve runs. The scans here hold no module cache, so nothing is cleared."""
    root = root or (_REPO_ROOT / "cairn")
    if rows is None:
        rows = device_census(root=root)["measured"]["components"]
    if reds is None:
        # Through the nest machine (outline 9.4.3.3.3, open-2149625321b1): the_nest() narrowed to
        # component_color, shaken as inspect() shakes it, so the reds are its reds by construction.
        narrowed = [(band, [n for n in names if n == "component_color"]) for band, names in the_nest()]
        narrowed = [(band, names) for band, names in narrowed if names]

        def fire(name, row):
            return SIEVES[name](row, root / row["dir"])
        shaken = base_nest.shake(narrowed, {row["dir"]: row for row in rows}, fire)
        reds = {f["component"] for f in shaken["findings"]}
    yellow = []
    repo_root = Path(root).resolve().parent
    for row in rows:
        for f in a_reached_component_moved(row, root / row["dir"], repo_root=repo_root):
            f["at"] = row["dir"]
            yellow.append(f)
    seals = _reached_seals(repo_root)
    for row in rows:
        if row["component"] in reds:
            continue
        waits = yellow_until_dependents_reseal(row, root / row["dir"], repo_root, seals=seals)
        if waits:
            yellow.append({"kind": "component-waits-on-dependents", "component": row["component"],
                           "at": row["dir"],
                           "waiting_on": [w["dependent_proof"] for w in waits]})
    return yellow


def inspect(*, root: Path | None = None, component: str | None = None,
            ticket: str | None = None) -> dict:
    """The sweep, inside one pinned journal listing (ticket 7bdcd8a801df): the tree does not
    change within one inspect(), so crossings walks each root for history.json once rather
    than once per lookup (measured 2026-11-22: 2041 walks, 164 s, in proof_covers_the_ticket
    alone). The body is _inspect."""
    from cairn.tools.base import crossings  # lazy, as at the sieves that read the journals
    with crossings.pinned_journals():
        return _inspect(root=root, component=component, ticket=ticket)


def _inspect(*, root: Path | None = None, component: str | None = None,
             ticket: str | None = None) -> dict:
    """Shake the nest over the measured census. One component (post-build) or the whole
    tree (the one-time sweep). Findings are judgments over measurements only.

    ONE SHAKE (ruling 2026-08-06-a-stack-of-sieves-is-a-nest): every sieve in the nest
    runs once, coarse band first, and nothing is fired-read-and-refired. What comes out
    is a GRADATION — a score per sieve per component — rather than a pass/fail, and the
    findings are the detail behind the zeroes.
    """
    root = root or (_REPO_ROOT / "cairn")
    _BREACH_CACHE.clear()
    _CENSUS_DIRS.clear()
    _IOU_CACHE.clear()
    _LOOPSTART_CACHE.clear()
    _CARRY_CACHE.clear()
    _LANE_CACHE.clear()
    _HOME_CACHE.clear()
    census = device_census(root=root)  # refuses bad roots loudly — inherited, not re-built
    rows = census["measured"]["components"]
    if component is not None:
        rows = [r for r in rows if r["component"] == component]
        if not rows:
            raise ScanRefused(
                f"inspect: no component {component!r} under {root} — the census sees "
                f"{[r['component'] for r in census['measured']['components']]}. A gate "
                "that silently inspects nothing passes everything (Law 8)."
            )
    if ticket:
        # The crossing's ticket rides each row, so SIEVES keep their (row, comp_dir) signature
        # (ticket 3ba20f30a585: working_tree_clean excuses that ticket's own gate dialog).
        rows = [{**r, "crossing_ticket": ticket} for r in rows]
    nest = the_nest()
    # The shake is the general half (cairn.machines.nest.nest; in base 2026-08-07 to 2026-11-10); what stays
    # here is the tenant's convention — which sieve meets which subject, and how:
    # SIEVES[name](row, comp_dir). Binary scores, absence-not-a-third-value, and the
    # min() roll-up are the general side's contract now, stated at its berth.
    # THE SUBJECT KEY IS THE ADDRESS, NOT THE NAME, and comp_dir is the measured dir
    # rather than a re-spelled ``root / name``. Both halves were the same 2026-08-13 defect,
    # found by moving the seven pre-build stages under the builder device: keyed by name,
    # the two components called ``orient`` (the tool and the builder's machine) collapsed
    # into one dict entry, so one of them was shaken twice and the other never — a component
    # silently exempt from every sieve, which is precisely "a gate that inspects nothing
    # passes everything". And ``root / row["component"]`` had been the FLAT-era spelling
    # since the rung move: it pointed at cairn/<name>/, which no longer exists for any
    # component, so every sieve reading comp_dir (state_is_projection, the charted-packet
    # judges, _component_tickets) was reading an absent directory and returning clean.
    # Vacuously green is the worst colour a gate can be.
    def fire(name, row):
        """Stamp every finding with the address it was caught at. ``component`` stays the
        bare NAME because the sieves compare on it (``!= "chart"``, the sole_path prefix),
        and because a reader wants the name first. ``at`` is what correlates a finding back
        to its row in the gradation, which is keyed by address — one place, so a finding
        cannot disagree with the subject that produced it."""
        caught = SIEVES[name](row, root / row["dir"])
        for f in caught:
            f["at"] = row["dir"]
        return caught

    shaken = base_nest.shake(nest, {row["dir"]: row for row in rows}, fire)
    # Unbuilt intentions — the site-plan scan for lots nobody has broken ground on.
    # Not a sieve (no census row), so it runs after the shake and reports separately —
    # it cannot be in gradation (no census row to grade) or in SIEVES (it is a scan,
    # not a per-row sieve), so mixing it into findings would break the invariants
    # the proof record relies on.
    unbuilt = []
    stale_slates = []
    stale_histories = []
    uncovered_tickets = []
    built_uncrossed = []
    outside_census = []
    opaque_sites = 0
    if component is None:
        unbuilt = unbuilt_intentions(rows, root)
        stale_slates = slate_reach(root)
        stale_histories = history_reach(root)
        uncovered_tickets = proof_covers_the_ticket(root)
        built_uncrossed = built_before_buildme(root)
        # RULE 1 breaches no census row can carry: neither reacher nor target is a row.
        census_dirs = {"cairn/" + r["dir"] for r in rows}
        outside_census = [b for b in _breaches(str(Path(root).resolve().parent))
                          if b["source"] not in census_dirs and b["target"] not in census_dirs]
        opaque_sites = len(encapsulation_opaque(str(Path(root).resolve().parent)))
    # ONE record, read twice. Building it twice would let the report and the verdict be
    # about different things — the exact drift a proof record exists to make impossible.
    # Yellow rides beside the findings, never among them: the build gate renders from the proof
    # record below, and a yellow there would refuse a crossing (ticket 50e0581737e8).
    reds = {f["component"] for f in shaken["findings"] if f["method"] == "component_color"}
    yellow = yellow_set(root=root, rows=rows, reds=reds)
    record = proof_record(shaken["gradation"], shaken["findings"])
    return {
        "inspector": "build_inspector",
        "scope": component or "whole-repo sweep",
        "components_inspected": len(rows),
        "sieves_run": sorted(SIEVES),
        "nest": [{"band": b, "band_name": base_nest.BAND_NAMES[b], "sieves": names}
                 for b, names in nest],
        # The vector Akien drew, one per component: [1.0, 1.0, 0.0, 1.0, 1.0] = 0.0.
        "gradation": shaken["gradation"],
        "component_scores": shaken["roll_up"],
        "findings": shaken["findings"],
        "yellow": yellow,
        "unbuilt_intentions": unbuilt,
        "stale_slates": stale_slates,
        "stale_histories": stale_histories,
        "uncovered_tickets": uncovered_tickets,
        "built_before_buildme": built_uncrossed,
        "encapsulation_outside_census": outside_census,
        "encapsulation_opaque_sites": opaque_sites,
        "clean": (not shaken["findings"] and not unbuilt and not stale_slates
                  and not stale_histories and not uncovered_tickets and not outside_census
                  and not built_uncrossed),
        # THE PROOF RECORD — every sieve that ran against every component, expected beside
        # actual, PASSES INCLUDED. Akien, 2026-08-13: "The build inspector must list EVERY
        # TEST THAT HAS PASSED ... EVERYTHING ALWAYS PROVED AND LISTING WHAT IT PROVED."
        "proof_record": record,
        # THE GATE, and the exit code comes from it rather than from a longhand `not`.
        "gate": gate.verdict(record),
    }


def proof_record(gradation: dict, findings: list) -> list[dict]:
    """Every sieve × every component as one proof entry: expected 1.0, actual the score.

    THE LIST OF WHAT PASSED IS THE POINT, and it is what a findings report throws away. A
    findings list is only the failures, so an empty one means "everything passed" and "no
    sieve ran" and "the census found no components" all at once, and nothing downstream can
    tell them apart — which is a gate whose green is a green about SILENCE. Here a sieve
    that stops running vanishes from the record, so the list gets SHORTER rather than
    CLEANER, and the difference is readable.

    The scores are already measured; this does not re-judge anything. It states the
    expectation (1.0 — a sieve passes) beside what the shake actually came to rest on, in
    the seed shape every gate in the system emits (gate.proved).
    """
    by_site = {}
    for f in findings:
        by_site.setdefault((f.get("method"), f.get("at")), []).append(f)
    out = []
    for at in sorted(gradation):
        for sieve_name in sorted(gradation[at]):
            score = gradation[at][sieve_name]
            out.append(gate.proved(
                identity=sieve_name,
                location=at,
                code=f"cairn/devices/codemother/machines/build_inspector/inspector.py:{sieve_name}",
                expected=1.0,
                actual=score,
                source="build_inspector",
                findings=by_site.get((sieve_name, at), []),
            ))
    return out


_BASELINE_PATH = Path(__file__).parent / "finding_baseline.json"


def check_baseline(findings: list[dict], *, baseline_path: Path | None = None) -> list[dict]:
    """Compare findings against the known baseline. Returns findings NOT in the baseline."""
    bp = baseline_path or _BASELINE_PATH
    if not bp.exists():
        return list(findings)
    try:
        baseline = json.loads(bp.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return list(findings)
    known = {(k["method"], k["at"]) for k in baseline.get("known", [])}
    return [f for f in findings if (f.get("method"), f.get("at")) not in known]


def _finding_trouble_id(method: str) -> str:
    """ONE TROUBLE PER SIEVE (ticket cd27b72ba964). The identity names the DEFECT — the sieve
    that fired — never the component it fired at (the raise contract, diagnostic.py). Until
    2026-10-18 it carried ``at`` too, so one sieve finding stood as one trouble per component:
    45 ``encapsulation_holds`` troubles and 3 ``device_isolation_holds`` that day. Akien: *"A
    trouble is ONLY EVER ONE ... They should be incrementing a counter, not adding another
    trouble."* The components ride the detail; the count rises at trouble's fold."""
    raw = f"inspector-new-finding-{method}"
    return _TROUBLE_SLUG.sub("-", raw.lower()).strip("-")


_TROUBLE_SLUG = __import__("re").compile(r"[^a-z0-9-]+")


def _finding_why(f: dict, *, where: str | None = None) -> str:
    """The sentence a human meets in the SessionStart banner — carrying the MEASUREMENT.

    THE FIX IS `expected`/`actual` (idea fc075d9df7da), and it is small on the page and
    large at the surface. A finding is a stamped condition — ``{about, expected, actual}``
    (Akien, 2026-08-12) — and until now the raise rendered ``about`` alone. ``about`` names
    the CHECK; the two fields the check actually produced are the reading. A banner line
    saying only "history_integrity at devices/tester" tells a reader which sieve fired and
    nothing about what it saw, so the reader opens the report to learn the one thing the
    trouble existed to carry — which is Law 1 charging a re-derivation for a settled
    answer, once per glance, forever."""
    about = f.get("about", "")
    head = (f"build inspector finding appeared above baseline: "
            f"{f.get('method', 'unknown')} at {where or f.get('at', 'unknown')}")
    if about:
        head += f" — {about}"
    # THE READING IS IN ``values``, NOT IN ``expected``/``actual`` — measured 2026-09-07 by
    # rendering the two against real findings. Nearly every sieve compares a bool, so those
    # two fields say "expected True; actual: False" on line after line, which is a shape,
    # not a measurement. What the sieve actually SAW is ``values``: ``dirty_count: 4`` with a
    # sample of the paths, or ``reason: "code changed since seal"`` with both fingerprints.
    # So the rendering carries values and keeps ``about`` as the expectation it fell short
    # of, which is what idea fc075d9df7da asked for in the first place.
    values = f.get("values") or {}
    if values:
        head += ". actual: " + ", ".join(f"{k}={v!r}" for k, v in values.items())
    return (f"{head}. This finding has no covering ticket in finding_baseline.json "
            f"— it accumulated silently.")


def _raiser():
    """The inspector's own surface on the trouble lane — an emission, not a device.

    ASKED, NOT HELD (ticket 9579a6f9cec6). This machine used to instantiate a
    ``TroubleDevice`` and write the commons store from inside an inspection run. Two
    inspections racing meant two hands on one JSON file, and the isolation sieve — this
    file's OWN sieve — was red about the same shape everywhere else. Now the raise is a
    breadcrumb under ``logs/build_inspector/0/`` and the trouble device folds it, in the
    one process that owns the store.

    NO BUS IS NEEDED HERE, and that is the property worth keeping: the inspector runs as a
    bare ``python3 -m`` with nothing else up, and a raise that required a live recipient
    would fail exactly when the system is unhealthy enough to be worth reporting."""
    from cairn.tools.base.diagnostic import ModuleRaiser
    return ModuleRaiser("build_inspector")


_FINDINGS_CARRIED = 10   # whole findings a sieve's trouble carries; the rest are counted, never dropped silently


def _by_sieve(findings: list[dict]) -> dict[str, list[dict]]:
    """The findings grouped by the sieve that raised them, in first-seen order."""
    groups: dict[str, list[dict]] = {}
    for f in findings:
        groups.setdefault(f.get("method", "unknown"), []).append(f)
    return groups


def _sieve_why(group: list[dict]) -> str:
    """One sieve's sentence: how many components it flagged, the first few, and the first reading."""
    ats = [f.get("at", "unknown") for f in group]
    where = (f"{len(ats)} component(s) (" + ", ".join(ats[:3])
             + (", ..." if len(ats) > 3 else "") + ")")
    return _finding_why(group[0], where=where)


def _file_troubles_for_new_findings(new_findings: list[dict]) -> int:
    """Raise ONE trouble per sieve with findings above baseline. Returns the raises made.

    A second run that finds the same sieve still firing raises the same identity, and
    trouble's fold counts it — the count is the "still standing" signal, not a new file."""
    if not new_findings:
        return 0
    raiser = _raiser()
    groups = _by_sieve(new_findings)
    for method, group in groups.items():
        raiser.raise_trouble(
            _finding_trouble_id(method),
            why=_sieve_why(group),
            detail={"method": method,
                    "components": [f.get("at", "unknown") for f in group],
                    "findings": group[:_FINDINGS_CARRIED],
                    "findings_omitted": max(0, len(group) - _FINDINGS_CARRIED)},
        )
    return len(groups)


def _standing_finding_ids(findings: list[dict], *, baseline_path: Path | None = None) -> list[str]:
    """The trouble identities the current findings SUSTAIN: one per SIEVE above baseline.

    The raise side and the reconcile side read the same set, and the set is the ABOVE-BASELINE
    findings, because that is what a finding trouble IS ("appeared above baseline ... no
    covering ticket", `_finding_why`). Measured 2026-09-13: the reconcile was handed every
    finding, baselined or not, so a trouble raised before its ticket landed in the baseline
    stood forever — the inspector re-read the covered finding as still-standing on every run
    and never emitted the clear. Covering a finding by ticket is exactly the condition that
    retires its trouble; this is where that condition is read.

    Per sieve since 2026-10-18 (ticket cd27b72ba964), so every old per-component identity
    under the prefix falls outside this set and clears at trouble's next drain."""
    return sorted({
        _finding_trouble_id(f.get("method", "unknown"))
        for f in check_baseline(findings, baseline_path=baseline_path)
    })


def _reconcile_cleared_findings(current_findings: list[dict]) -> int:
    """Hand trouble the current ABOVE-BASELINE finding set; it clears what no longer stands.

    Returns the number of identities reported still-standing — NOT a count of clears, which
    this side no longer knows and no longer should. That is the whole change (2026-09-08,
    completing ticket 9579a6f9cec6).

    WHAT THIS REPLACED AND WHY THE OLD SHAPE'S REASONING SURVIVES INTACT. Until today this
    asked trouble for its live list over the bus, computed the difference here, and sent a
    `clear` per stale one — on the reasoning that clearing is a read-modify-write and so
    belongs to the one hand that owns the store. That reasoning was correct. The conclusion
    was not: it put the READ and the DIFFERENCE on this side and only the WRITE on trouble's,
    and it made this module a bus client. ``cairn.tools.bus_client`` imports
    ``inferenceproxy`` and, through the bus device, ``db_domain`` — so the build inspector,
    the one machine that must be able to reach no graph tree, no database and no host, could
    statically reach all three. Its OWN sieve caught it: ``fire_path_unreachable``, 4 findings,
    tracing ``inspector -> bus_client -> {bus.bus, inferenceproxy.domain, inferenceproxy.host}``.
    The gate refused a PROVED crossing on it, which is the gate doing exactly its job.

    So the ask became an emission and the whole read-modify-write moved to the owner. The
    asymmetry the old docstring defended is not gone — it MOVED to where it was always true:
    sending is a tool (this side, one file under our own log home, no dial), holding is owned
    (trouble's shim reads its store, computes the difference, and writes).

    A lane we cannot reach leaves the stale troubles standing. That is still the safe
    direction: an uncleared trouble is loud and wrong, a silently-cleared one is quiet and
    wrong (Law 7). The emission is on disk either way, and the beat drains it."""
    still = _standing_finding_ids(current_findings)
    _raiser().reconcile_troubles(
        "inspector-new-finding-", still, by="cc",
        what_changed=("build inspector reconcile: the condition that raised this trouble no "
                      "longer appears in the current findings"))
    return len(still)


def recheck(identities: list[str], *, root: Path | None = None,
            baseline_path: Path | None = None) -> dict:
    """Re-run only the sieves behind the named finding troubles, over EVERY component, and
    clear each trouble whose sieve no longer fires above baseline (ticket 95557c2ed44f).

    THE EVENT IS A VOYAGE ENDING, NOT A BEAT. Nothing schedules the whole-repo sweep, and a
    one-component run may not clear (ticket 044020db63c0), so a finding trouble whose cause a
    voyage fixed stood until someone swept by hand. ``cairn cleanup`` ends every voyage, and
    it hands this the standing ``inspector-new-finding-*`` ids. The cost is bounded by the
    troubles standing, not by the repo: one sieve per trouble, never the nest.

    THE SAME RULE AS THE WHOLE-REPO RECONCILE: a trouble stands while its sieve has a finding
    above baseline anywhere (``_standing_finding_ids``), so the two clear paths cannot
    disagree. The clear names the exact identity (``clear_trouble``), never a prefix, so a
    trouble this run did not recheck is never touched. An identity naming no registered sieve
    is left standing and reported: this run cannot say its cause is gone, and the whole-repo
    sweep's reconcile is the one that retires a vanished sieve's trouble."""
    root = root or (_REPO_ROOT / "cairn")
    by_id = {_finding_trouble_id(name): name for name in SIEVES}
    wanted = sorted({i for i in identities if i})
    unknown = [i for i in wanted if i not in by_id]
    names = [by_id[i] for i in wanted if i in by_id]
    _BREACH_CACHE.clear()
    _CENSUS_DIRS.clear()
    _IOU_CACHE.clear()
    _LOOPSTART_CACHE.clear()
    _CARRY_CACHE.clear()
    _LANE_CACHE.clear()
    _HOME_CACHE.clear()
    rows = device_census(root=root)["measured"]["components"]
    findings = []
    for name in names:
        for row in rows:
            for f in SIEVES[name](row, root / row["dir"]):
                f["at"] = row["dir"]
                findings.append(f)
    still = set(_standing_finding_ids(findings, baseline_path=baseline_path))
    cleared = [_finding_trouble_id(n) for n in names if _finding_trouble_id(n) not in still]
    raiser = _raiser() if cleared else None
    for identity in cleared:
        raiser.clear_trouble(
            identity, by="cc",
            what_changed=(f"cairn cleanup recheck: sieve {by_id[identity]} ran over all "
                          f"{len(rows)} components and no longer fires above baseline"))
    return {"rechecked": names, "components": len(rows), "cleared": cleared,
            "standing": sorted(still), "unknown": unknown}


def _main(argv: list[str]) -> int:
    if argv[:1] == ["--recheck"]:
        result = recheck(argv[1:])
        print(json.dumps(result, indent=2))
        return 0
    report = inspect(component=argv[0] if argv else None)
    all_findings = report.get("findings", [])
    new = check_baseline(all_findings)
    if new:
        raises = _file_troubles_for_new_findings(new)
        report["unbaselined_findings"] = new
        print(f"!! {len(new)} finding(s) above baseline in {raises} sieve(s) — trouble(s) filed",
              file=sys.stderr)
    # ONLY THE WHOLE-REPO RUN RECONCILES (ticket 044020db63c0). A finding trouble is one per
    # sieve, its components riding the detail, so a run narrowed to one component cannot say
    # a sieve stopped firing anywhere else; reconciling from it cleared troubles whose causes
    # still stood (Law 7). A one-component run raises and never clears.
    if argv:
        print("-- reconcile skipped: a one-component run cannot say what stands elsewhere",
              file=sys.stderr)
    else:
        standing = _reconcile_cleared_findings(all_findings)
        print(f"-- reconcile emitted: {standing} finding identit(ies) still standing; trouble "
              f"clears the rest at its drain", file=sys.stderr)
    print(json.dumps(report, indent=2))
    return 0 if report["gate"]["opens"] else 1


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
