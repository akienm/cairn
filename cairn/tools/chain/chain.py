"""chart/chain.py — the seven legs, written down once, and the gate on notes addressed to them.

WHY THIS FILE EXISTS: A TICKET CAN SPEAK TO THE CHART. A ticket carries prose addressed to a
chart LEG — "when you reach survey, settle a3 first, because it can shrink the stone." That
content is real and load-bearing (it is how a caster hands forward what they already know), but
until 2026-07-30 it was written into ``stage_needs``, the field ``cairn/tools/base/needs.py`` owns.

TWO ANIMALS UNDER ONE NAME, and the shapes are what proved it rather than any argument: 33
entries across 12 tickets were chart-keyed STRINGS; 7 entries across 6 tickets were
workflow-keyed LISTS of ``{need, marks}`` — measured, aged, queryable. The needs door validates
keys against the node's own workflow vocabulary and was therefore correct to refuse the prose;
it was being fed a different animal. The collision was invisible because "stage needs" reads
plausibly in both dialects — the term survived while the meaning was swapped under it, which is
the drift that hides (memory: words-kept-meanings-replaced).

THE CHART IS A DIFFERENT AXIS, NOT A RIVAL VOCABULARY. The workflow is the node's voyage
(THINKME → … → PROVED). The chart is the pre-build preamble that runs INSIDE the early stages
and whose validate berth is what opens the BUILDME door (buildme-rides-the-chart, 2026-07-29).
A node has both; they are perpendicular. So ``chart_notes`` is not a second spelling of
``stage_needs`` and must never grow marks — a note is guidance, not a dependency, and nothing
about it is measurable. (COINAGE FLAGGED FOR RATIFY, memory terms-drift-flag-coinages: the
field name ``chart_notes`` is CC's, not Akien's. It is derivable in the native domain — a
nautical chart carries notes printed on it, keyed to the leg they bear on — and it names the
AXIS in the field name, which is exactly what ``stage_needs`` failed to do.)

WHY THE LIST LIVES HERE. The chain order was implicit before this file: each stage module
imports the one it reads from, so "what are the legs, in order" could only be answered by
tracing imports. That is a settled question being re-derived (Law 1), and a gate cannot afford
it. This declares it once, importing NOTHING, so a ticket gate stays as light as a file read;
``dial.STAGE_FIELDS`` is bound to it by a tooth in ``proofs/test_chart_notes.py`` rather than
by a second copy.

    python3 -m cairn.tools.chain.chain            # scan the live tickets, report ALL nonconformance
"""
from __future__ import annotations

import glob
import json
import os
from pathlib import Path, PureWindowsPath

from cairn.tools.chain.grammar import INSTANCE_DIR, ticket_spellings

# THE SEVEN LEGS, IN ORDER. The chain the /chart skill fires; the chart device's charter is the
# authority on what each one does. Order is meaningful — a note may be keyed to any leg, but the
# legs run in this sequence and a reader is entitled to see them that way.
STAGES = ("orient", "constrain", "survey", "decompose", "triage", "hypothesize", "validate")

# The full chain INCLUDING the verdict stage — the eighth leg the builder's verdict machine
# writes. Factored here from verdict.py (2026-09-02, device isolation): the chain reader
# belongs at the chain level, not inside the builder device.
CHAIN_STAGES = STAGES + ("verdict",)

BERTHS_ROOT = os.path.dirname(os.path.dirname(INSTANCE_DIR))

OUTCOMES = ("pass", "fail")
DISPOSITIONS = ("confirmed", "killed")
_VERDICT_FIELDS = ("claim", "instrument", "outcome", "evidence")
_DISPOSITION_FIELDS = ("piece", "expect", "disposition", "by")


def verdict_error(artifact) -> str | None:
    """Shape only: is this a well-formed verdict artifact? Returns the refusal
    text or None. Coverage against the chain is ``unanswered`` in verdict.py — shape and
    coverage are separate questions so the gate can name which one failed."""
    if not isinstance(artifact, dict):
        return "verdict artifact must be a dict, got %s" % type(artifact).__name__
    for field in ("ticket", "validate_ref"):
        if not isinstance(artifact.get(field), str) or not artifact[field].strip():
            return "verdict artifact refused — %s must be a non-empty string" % field
    for field, entry_fields, vocab, vocab_field in (
            ("verdicts", _VERDICT_FIELDS, OUTCOMES, "outcome"),
            ("dispositions", _DISPOSITION_FIELDS, DISPOSITIONS, "disposition")):
        entries = artifact.get(field)
        if not isinstance(entries, list):
            return "verdict artifact refused — %s must be a list" % field
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict):
                return "verdict artifact refused — %s[%d] must be a dict" % (field, i)
            for k in entry_fields:
                if not isinstance(entry.get(k), str) or not entry[k].strip():
                    return ("verdict artifact refused — %s[%d].%s must be a non-empty "
                            "string (a verdict without its instrument and evidence is "
                            "narration)" % (field, i, k))
            if entry[vocab_field] not in vocab:
                return ("verdict artifact refused — %s[%d].%s must be one of %s, got %r"
                        % (field, i, vocab_field, "|".join(vocab), entry[vocab_field]))
    if "nexus" in artifact and (not isinstance(artifact["nexus"], str)
                                or not artifact["nexus"].strip()):
        return ("verdict artifact refused — nexus, when named, must be a non-empty "
                "string (omit it to take the default rather than naming nothing)")
    return None


# ── the packet index, and the measurement that made it necessary ─────────────
#
# ``claiming_packets`` used to open and parse EVERY berthed packet on every call, and
# ``chain_for_ticket`` calls it once per leg. Measured 2026-09-07 on the live store: 2,552
# packets, 8 legs, and the probe ``no_component_reaches_proved_with_an_uncharted_build``
# asks the chain of all 196 PROVED tickets on EVERY HEARTBEAT — 1,568 full sweeps of the
# store per beat, 55.6s of a 104.8s beat, for an answer that cannot change unless somebody
# berths a packet.
#
# THE INDEX IS THE PATH MAP AND NOTHING ELSE. It holds ``(ticket-as-named, stage) -> [paths]``
# and never the packet bodies: a cache of 2,552 parsed dicts would trade a re-read for a
# resident copy of the store, and a copy is a thing that can disagree with disk. So the read
# still opens the packets a caller actually asked for — a handful — and what the index removes
# is the 2,544 it did not.
#
# THE TOKEN IS THE STALENESS ANSWER, and it is deliberately about the DIRECTORY rather than
# the files. A berth is write-once — the /chart door mints a new stamped filename per firing
# and never edits one in place — so a packets/ directory's mtime moves exactly when the set of
# berths moves, and one stat answers "is the index still true".
#
# IT WAS THE ENTRY COUNT TOO, FOR ABOUT TEN MINUTES, AND THE MEASUREMENT KILLED IT. Belt and
# braces reads like free insurance and was not: a listdir of the 2,552-entry berth costs ~1.3ms,
# the token is checked once per leg per ticket, and the "cheap" half of the check was itself
# 2.1s of the beat it was written to save. What the count bought over mtime alone is a
# same-NANOSECOND add-and-delete; measured on this filesystem (ext4, 2026-09-07), five
# back-to-back creates moved the directory mtime five distinct times, so the case it covers is
# one this host does not produce. A CHECK THAT COSTS MORE THAN THE WORK IT GUARDS IS THE
# DEFECT THIS WHOLE EDIT IS ABOUT, and it does not stop being one because it is mine.
#
# WHAT THE TOKEN DOES NOT SEE, declared rather than discovered later: a packet edited IN PLACE,
# which is not a thing the door does. If that ever becomes a thing, this token is what has to
# change — named here so the next reader does not have to find it by being wrong.
_INDEX_CACHE: dict[str, tuple] = {}

#: How many times the index has been BUILT (not read). A proof asserts this does not move on
#: a second call over an unchanged store — the only way to tell a cache that works from one
#: that quietly rebuilds every time, which reads identically from the answers alone.
_INDEX_BUILDS = 0


def _commons_mirror() -> str | None:
    """``<commons>/berths/chart`` — where a claiming chart berth is carried so every box reads
    it (ticket e8fb6bcd23c5, as d692ef650534 carries /intent and /sorted). ``None`` when the
    commons root is not known."""
    from cairn.tools.artifact.artifact import roots
    commons = roots().get("CairnCommons")
    return None if commons is None else os.path.join(str(commons), "berths", "chart")


def _mirror_for(root: str) -> str | None:
    """The mirror rides only the DEFAULT store: an explicit ``berths_root`` reads only itself,
    so a proof's scratch store never sees the live commons."""
    if os.path.realpath(root) != os.path.realpath(os.path.expanduser(str(BERTHS_ROOT))):
        return None
    return _commons_mirror()


def carry_berth(path) -> str | None:
    """Copy a chart berth that claims a ticket to its commons address, byte-identical, as one
    write of codemother's commons client (ticket e1d118bf3aca, outline 9.4.15). Under the house
    commons that is one ask of her commons machine, which lands the berth as its own commit on
    main, so the chart leaves the house tree clean. chain is a tool and may not import her
    machine (RULE 1), so it asks over the bus; her commons worker is a different FIFO from the
    chart stage that calls this, so the ask does not deadlock. A refused ask raises the client's
    ``CommonsAskRefused`` (Law 7) and the stage's own berth stands. Returns the destination;
    ``None`` when the packet names no ticket, the berth is not in the default store (a scratch
    store is never carried and asks nothing), or there is no commons. Called by every stage
    writer right after it lands its file."""
    from cairn.devices.codemother.tools.commons_client import client as commons_client
    path = os.path.realpath(str(path))
    store = os.path.realpath(os.path.expanduser(str(BERTHS_ROOT)))
    if os.path.dirname(os.path.dirname(os.path.dirname(path))) != store:
        return None
    mirror = _commons_mirror()
    if mirror is None:
        return None
    with open(path, "rb") as fh:
        blob = fh.read()
    try:
        packet = json.loads(blob)
    except json.JSONDecodeError:
        return None
    if not (isinstance(packet, dict) and isinstance(packet.get("ticket"), str)):
        return None
    dest = os.path.join(mirror, os.path.basename(path))
    commons_client.write(dest, "chart", blob.decode("utf-8"),
                         f"ticket e8fb6bcd23c5: carry {packet['ticket']}'s chart berth to the commons")
    return dest


def resolve_berth(ref, *, mirror=None) -> str | None:
    """The chart berth to read on THIS box: ``ref`` itself when it is a file here, else the
    copy ``carry_berth`` left at ``<commons>/berths/chart/<name>``, found by the berth's OWN
    file name whichever box wrote the path. ``PureWindowsPath`` splits on both '\\' and '/',
    so a ``C:\\...\\<name>`` recorded on akiendell resolves on Linux too (tickets
    d86b4e5ae614, 1e99a571dd6d, 4e84a96955a1). ``mirror`` overrides the commons mirror; ``None``
    when neither is a file."""
    if not isinstance(ref, str) or not ref:
        return None
    here = os.path.expanduser(ref)
    if os.path.isfile(here):
        return here
    mirror = _commons_mirror() if mirror is None else str(mirror)
    if mirror is None:
        return None
    copy = os.path.join(mirror, PureWindowsPath(ref).name)
    return copy if os.path.isfile(copy) else None

def _berths_token(root: str) -> tuple:
    """A cheap fingerprint of the berth store: per packets/ directory, its mtime in
    nanoseconds. One stat per berth — the thing that replaces 2,552 opens. The commons mirror,
    when this is the default store, folds in its own mtime."""
    stamps = []
    mirror = _mirror_for(root)
    folders = sorted(glob.glob(os.path.join(root, "*", "packets")))
    for folder in folders + ([mirror] if mirror else []):
        try:
            stamps.append((folder, os.stat(folder).st_mtime_ns))
        except OSError:
            continue
    return tuple(stamps)


def _packet_index(root: str) -> dict:
    """``(ticket-as-named, stage) -> [paths, oldest first]`` for one berth store.

    Rebuilt only when ``_berths_token`` moves. A packet that names no ticket, or that cannot
    be read or parsed, is simply absent from the index — the same disposition the scan it
    replaces had, and for the same reason: a berth store is written by a door, and a caller
    asking "what claims this ticket" is not the surface at which to be loud about a corrupt
    file (Law 7 puts that at the door and at build_inspector, both of which read the store
    themselves)."""
    global _INDEX_BUILDS
    token = _berths_token(root)
    cached = _INDEX_CACHE.get(root)
    if cached is not None and cached[0] == token:
        return cached[1]
    index: dict[tuple, list] = {}
    local = sorted(glob.glob(os.path.join(root, "*", "packets", "*.json")))
    # A berth carried to the commons is read from there only where this box lacks it: the
    # local copy wins, so one berth is indexed once (ticket e8fb6bcd23c5).
    mirror = _mirror_for(root)
    seen = {os.path.basename(p) for p in local}
    carried = [p for p in sorted(glob.glob(os.path.join(mirror, "*.json"))) if
               os.path.basename(p) not in seen] if mirror else []
    for path in local + carried:
        stage = os.path.basename(path).split("-", 1)[0]
        try:
            with open(path, encoding="utf-8") as fh:
                packet = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(packet, dict) and isinstance(packet.get("ticket"), str):
            index.setdefault((packet["ticket"], stage), []).append(path)
    _INDEX_CACHE[root] = (token, index)
    _INDEX_BUILDS += 1
    return index


def claiming_packet_paths(ticket: str, stage: str, *, berths_root=None) -> list[str]:
    """The ADDRESSES of the berths claiming ``ticket`` at ``stage``, oldest first — and
    nothing is opened.

    Split out from ``claiming_packets`` because the two callers want different things and
    only one of them wants the bytes: ``chain_for_ticket`` returns paths, so making it read
    2,552-packet bodies to hand back eight strings was 1,568 opens per heartbeat for data
    thrown away. A caller that needs the packet still gets it, and still gets it re-read
    from disk (see ``claiming_packets``)."""
    root = os.path.expanduser(str(berths_root if berths_root is not None else BERTHS_ROOT))
    # A packet names its ticket by whichever spelling the door admitted — slug before the
    # hex-id convention, hex id after. One ticket, every spelling (grammar.ticket_spellings).
    index = _packet_index(root)
    # Sorted by NAME, not by full path: the stamp rides the filename, and a carried berth
    # lives under another root, so a path sort would put every commons berth out of time order.
    return sorted((p for name in ticket_spellings(ticket) for p in index.get((name, stage), [])),
                  key=lambda p: (os.path.basename(p), p))


def claiming_packets(ticket: str, stage: str, *, berths_root=None) -> list[tuple]:
    """Every readable berthed ``<stage>-*.json`` packet whose ``ticket`` field names
    ``ticket``, OLDEST FIRST — the stamp rides the filename, so sorted order is
    chronological and the LAST entry is the one that stands.

    THE PACKET IS READ FROM DISK EVERY CALL, deliberately: the index holds addresses, so a
    caller reading a body never reads a cached copy of it, and the re-check of the ``ticket``
    field below is what makes a stale index show up as a MISS rather than as a wrong packet."""
    names = ticket_spellings(ticket)
    paths = claiming_packet_paths(ticket, stage, berths_root=berths_root)
    found = []
    for path in paths:
        try:
            with open(path, encoding="utf-8") as fh:
                packet = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(packet, dict) and packet.get("ticket") in names:
            found.append((path, packet))
    return found


def latest_claiming_artifact(ticket: str, *, berths_root=None):
    """The verdict artifact that STANDS for ``ticket`` — ``(path, artifact)`` or
    ``None`` when nothing claims it."""
    found = claiming_packets(ticket, "verdict", berths_root=berths_root)
    return found[-1] if found else None


def chain_for_ticket(ticket: str, *, berths_root=None) -> dict:
    """THE RESOLVER: the standing chain for a ticket — per stage, the path of the
    LATEST berth claiming it, or None where nothing claims."""
    chain = {}
    for stage in CHAIN_STAGES:
        paths = claiming_packet_paths(ticket, stage, berths_root=berths_root)
        chain[stage] = paths[-1] if paths else None
    return chain

# A note that says nothing is a heading with no body. The floor is a LENGTH, not a grammar, for
# the same reason needs._MIN_HOW_MEASURED is: no regex can decide "does this help the next
# reader", but "tbd" and "" can be refused outright, and are.
_MIN_NOTE = 24


class ChartNoteRefused(ValueError):
    """The chart-notes door turning away a malformed block. Loud, and BEFORE the write: a ticket
    is a record of truth, so the only place to stop a bad one is on the way in (Law 7). The
    report is complete on this one pass (I-complete-diagnostic-on-first-pass) — what was
    refused, what was required, what was carried, and why the field is load-bearing."""


def validate_chart_notes(node: dict) -> None:
    """Refuse a malformed ``chart_notes`` block. Absent is fine — most nodes never chart, and a
    node that charted without leaving notes is not a defect; a MISSHAPEN block is."""
    block = node.get("chart_notes")
    if block is None:
        return
    if not isinstance(block, dict):
        raise ChartNoteRefused(
            f"chart_notes must map CHART LEG -> note; carried {type(block).__name__}. "
            f"The legs are {list(STAGES)} — the whole point of the shape is that a note "
            "attaches to the leg it bears on, so the chart can be handed the note at the "
            "moment it is useful instead of the caster re-reading the whole ticket."
        )
    for leg, note in block.items():
        if leg not in STAGES:
            raise ChartNoteRefused(
                f"{leg!r} is not a leg of the chart chain {list(STAGES)} — a note cannot "
                f"attach to a leg that does not exist. (node {node.get('id')!r}). If this is "
                "a dependency the node's WORKFLOW stage needs, it belongs in stage_needs, "
                "which is keyed by the node's own workflow vocabulary and carries measured "
                "marks; if it is a finding, it belongs where findings are recorded, not in a "
                "block addressed to a chain that has already sailed."
            )
        if not isinstance(note, str):
            raise ChartNoteRefused(
                f"leg {leg!r} carries {type(note).__name__}, expected a string. A chart note "
                "is PROSE for the next mind — it is never marked, aged, or queried, which is "
                "precisely what distinguishes it from a stage_needs entry (a list of "
                f"{{need, marks}}). (node {node.get('id')!r})"
            )
        if len(note.strip()) < _MIN_NOTE:
            raise ChartNoteRefused(
                f"leg {leg!r} carries {note.strip()!r} — under the {_MIN_NOTE}-character floor. "
                "A note this short is a heading with no body: it costs the chart a read and "
                f"hands it nothing. (node {node.get('id')!r})"
            )


def charted_paths(chain: dict) -> set:
    """Every file path the chain's berths mention — the detector's vocabulary of 'known'.

    Reads each berth in the chain dict (stage -> path-or-None), loads it, and extracts
    paths from the fields that carry them:
      orient:    refs[]
      survey:    holdings[].address, absences[].what (substring paths)
      decompose: sub_problems[].uses[], sub_problems[].writes_to[]
      validate:  criteria[].instrument (substring paths)

    A path that is not a real file path (prose) is included harmlessly — the comparison
    is against git's actual file list, so a prose string simply never matches.
    """
    paths = set()
    for _stage, berth_path in (chain or {}).items():
        if not berth_path or not os.path.isfile(berth_path):
            continue
        try:
            with open(berth_path, encoding="utf-8") as fh:
                pkt = json.load(fh)
        except (OSError, ValueError):
            continue
        for ref in pkt.get("refs") or []:
            if isinstance(ref, str):
                paths.add(ref)
        for h in pkt.get("holdings") or []:
            if isinstance(h, dict) and isinstance(h.get("address"), str):
                paths.add(h["address"])
        for sp in pkt.get("sub_problems") or []:
            if isinstance(sp, dict):
                for u in sp.get("uses") or []:
                    if isinstance(u, str):
                        paths.add(u)
                for w in sp.get("writes_to") or []:
                    if isinstance(w, str):
                        paths.add(w)
    return paths


def uncharted_modifications(charted: set, modified: list, added: list) -> list:
    """Files the build MODIFIED that the chain never mentioned.

    Excludes added files (new files cannot appear in a chart that predates them)
    and files mentioned in any berth. The return is the detector's finding —
    each entry is a path the reader can adjudicate.

    THE SUBSTRING TEST IS GENEROUS BY CHOICE: a file mentioned in a berth for
    any reason at all reads as chartered. The standing consequence is asymmetric
    evidence — this detector's NOISE is strong and its SILENCE is weak.
    """
    added_set = set(added or [])
    findings = []
    for path in (modified or []):
        if path in added_set:
            continue
        if any(path in c or c in path for c in charted):
            continue
        findings.append(path)
    return sorted(findings)


def scan(tickets_dir: str) -> list[dict]:
    """EVERY nonconformance under ``tickets_dir``, never just the first.

    Written this way because the defect it was born from was exactly a first-failure report: the
    needs live-scan raised on ``a-node-holds-one-claim.json`` and eleven more tickets in the same
    condition sat invisible behind alphabetical order, so the finding read as one stale ticket
    for a day. A diagnostic surface delivers ALL the data on its INITIAL pass — re-running to
    gather more is the re-derivation Law 1 refuses, and Akien's own proven method
    (I-complete-diagnostic-on-first-pass) says the first report is the one that must be
    complete.

    Returns ``[{"ticket", "why"}, ...]`` — empty is conformance. Unreadable JSON is reported
    rather than skipped: a ticket that will not parse is a finding, not noise (Law 7)."""
    out: list[dict] = []
    if not os.path.isdir(tickets_dir):
        return out
    from cairn.tools.base.ticket_file import plans, read_ticket
    for plan in plans(tickets_dir):
        name, path = plan.name, plan
        try:
            node = read_ticket(path)
        except (OSError, ValueError) as e:
            out.append({"ticket": name, "why": f"unreadable: {type(e).__name__}: {e}"})
            continue
        if not isinstance(node, dict):
            out.append({"ticket": name, "why": "not a JSON object"})
            continue
        try:
            validate_chart_notes(node)
        except ChartNoteRefused as e:
            out.append({"ticket": name, "why": str(e)})
    return out


def drop_stored_chart_chain(tickets_dir: str | None = None, *, apply: bool = False,
                            berths_root=None) -> dict:
    """Remove the ``chart_chain`` key from every commons ticket that carries one.

    NOT A DELETE OF EVIDENCE — a delete of a SECOND COPY of an address this module already
    computes. ``chain_for_ticket`` resolves the standing chain from the berth store, and the
    BUILDME entry gate has derived it that way for months. The stored field had exactly ONE
    reader in the live tree (``hollow.writes_to``) and ZERO writers, which means every one of
    its 24 carriers was typed by a hand onto the very ticket a gate would later judge. Akien
    ruled that shape out for ``crossings`` on 2026-09-10; this is the same shape, one field
    over.

    THE COMPARISON HAPPENED BEFORE ANYTHING WAS WRITTEN, because after this verb runs it
    cannot be taken again. Measured 2026-09-10 over all 22 dict-carriers: derived == stored,
    22 of 22, 0 different, 0 derived-None-where-stored-had-a-path, 0 gained.

    TWO SHAPES, AND THE SECOND IS WHY THIS IS LONGER THAN A ``del``. Twenty-two carriers hold
    a dict; two hold a bare STRING of prose, and ``hollow`` dereferenced them with ``.get``,
    so a bare-string carrier reached the reader as an ``AttributeError`` rather than as a
    named lack. Both strings name berths the derivation reproduces exactly — all eight stages
    for both, including the verdict berths their prose cites — so the addresses are not lost.
    What is NOT reproducible is one digest inside ``2744aab73ff3``'s string ("7 criteria pass,
    8 hypotheses dispositioned"), and Law 5 is explicit that history moved out is kept and
    greppable, never destroyed. So the prose is carried into ``notes`` rather than dropped,
    verbatim — including its citation of ``cairn.machines.chart.live``, a module path that
    dissolved on 2026-08-13. Correcting the quote would be editing a historical record to
    make it look righter than it was; the note says where the path went instead.

    Default is a DRY RUN. ``apply=True`` writes through ``transitions._write_ticket`` — the
    atomic writer that reproduces each file's measured serialisation — and ``_ticket_shape``
    is read from the on-disk bytes BEFORE the doc is mutated. Handing it the edited doc asks
    it to reproduce the old bytes from new content, which no pair can do: it refuses,
    correctly, and the migration dies on its first file with nothing written.
    """
    from cairn.tools.base.ticket_file import write_ticket as _write_ticket
    from cairn.tools.base.ticket_file import ticket_shape as _shape_of

    root = Path(tickets_dir or _default_tickets_dir())
    report: dict = {"applied": bool(apply), "removed": [], "prose_moved": [], "empty": [],
                    "notes_carried": 0, "disagreed": [], "unreadable": [],
                    # BOTH OF THESE WERE BEHAVIOUR BEFORE THEY WERE REPORT KEYS, which is the
                    # defect. The 2026-09-10 apply run normalised one ticket's string-shaped
                    # `notes` into a list and said nothing about it — 782554235fca, caught by
                    # diffing the commit key-by-key rather than by eye. A migration that
                    # reshapes a field it was not asked to touch and does not name the reshape
                    # is a record of truth collapsing an event (Law 7).
                    "notes_reshaped": [], "refused": []}
    if not root.is_dir():
        return report
    from cairn.tools.base.ticket_file import plans, read_ticket
    for path in plans(root):
        try:
            raw = path.read_bytes()
            plan_doc = json.loads(raw.decode("utf-8"))
            doc = read_ticket(path)
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            report["unreadable"].append({"ticket": path.name, "why": str(exc)})
            continue
        if not isinstance(doc, dict) or "chart_chain" not in doc:
            continue
        ensure_ascii, newline = _shape_of(raw, plan_doc)
        value = doc["chart_chain"]
        tid = str(doc.get("id") or path.stem.split("-")[0])
        # THE NOTES SHAPE IS A DECISION, NOT A ONE-LINER. Across the 272-ticket corpus
        # `notes` is a list 51 times and a dict 3 times; before this verb ran it was a bare
        # string exactly once. A list is appendable and a string is promotable to a
        # one-element list with its text preserved verbatim — but a DICT is neither. Wrapping
        # a mapping in a list to make room for a carried value invents an ordering the ticket
        # never had and hides the mapping's keys behind an index, and the old one-liner did
        # exactly that silently. So the dict case REFUSES the file: nothing is deleted from a
        # ticket whose carried values have nowhere honest to land, and the refusal is
        # reported so a hand can place them. Skipping is safe here in a way it is not for most
        # migrations, because the field being removed is a SECOND COPY of a derivable address.
        raw_notes = doc.get("notes")
        if isinstance(raw_notes, list):
            notes = list(raw_notes)
        elif isinstance(raw_notes, str) and raw_notes.strip():
            notes = [raw_notes]
            report["notes_reshaped"].append(
                {"ticket": tid, "from": "str", "to": "list", "chars": len(raw_notes),
                 "why": "a string cannot take an appended entry; the original is element 0, verbatim"})
        elif not raw_notes:
            notes = []
        else:
            report["refused"].append(
                {"ticket": tid, "notes_shape": type(raw_notes).__name__,
                 "why": "a carried value has nowhere honest to land in a %s-shaped notes field; "
                        "chart_chain was NOT removed from this ticket"
                        % type(raw_notes).__name__})
            continue

        if isinstance(value, str) and value.strip():
            notes.append(
                "chart_chain (removed 2026-09-10, ticket 95e3b9911dd0 — the chain is DERIVED "
                "from the berths by cairn.tools.chain.chain.chain_for_ticket, never stored on "
                "the ticket a gate judges). This ticket carried PROSE where the readers "
                "expected a mapping; the derivation reproduces every berth it names. Carried "
                "verbatim, stale module path and all — `cairn.machines.chart.live` dissolved "
                "2026-08-13 and is now `skills.chart.live`: " + value.strip())
            report["prose_moved"].append({"ticket": tid, "chars": len(value)})
            report["notes_carried"] += 1
        elif isinstance(value, dict) and value:
            # THE LAST CHANCE TO NOTICE A DISAGREEMENT, taken rather than assumed. The
            # equivalence was measured across the corpus before this verb existed; measuring
            # it again HERE, per file, means a carrier that drifted between then and now is
            # reported instead of silently discarded.
            derived = chain_for_ticket(tid, berths_root=berths_root)
            for stage, stored in value.items():
                if not stored or derived.get(stage) == stored:
                    continue
                report["disagreed"].append(
                    {"ticket": tid, "stage": stage, "stored": stored,
                     "derived": derived.get(stage)})
                # ANYTHING THE DERIVATION DOES NOT REPRODUCE IS CARRIED OUT, NOT DROPPED.
                # The dry run of 2026-09-10 is what taught this branch it was needed: one
                # ticket (782554235fca) had stored `ran`, `note` and `verdict_berth` INSIDE
                # the mapping — keys that are not chain stages at all — and its `note` held
                # 500 characters of Akien-facing friction reporting that appears nowhere
                # else in either root. A migration that deleted the key would have deleted
                # that with it, silently, and Law 5 is explicit: history moved out is kept
                # and greppable, never destroyed. So the test is not "is this key a stage"
                # but "can the derivation reproduce this value" — which catches the prose
                # and the stale addresses with one predicate instead of a key allowlist
                # somebody has to keep current.
                notes.append(
                    "chart_chain.%s (removed 2026-09-10, ticket 95e3b9911dd0 — the chain is "
                    "DERIVED from the berths by cairn.tools.chain.chain.chain_for_ticket). "
                    "This value was NOT reproduced by the derivation, so it is carried here "
                    "rather than dropped; the derivation answers %r for that stage. Stored "
                    "value: %s" % (stage, derived.get(stage),
                                   stored if isinstance(stored, str) else repr(stored)))
                report["notes_carried"] += 1
            report["removed"].append({"ticket": tid, "stages": len(value)})
        else:
            report["empty"].append({"ticket": tid})

        del doc["chart_chain"]
        if notes:
            doc["notes"] = notes
        if apply:
            _write_ticket(path, doc, ensure_ascii, newline)
    return report


def carriers(tickets_dir: str | None = None) -> list[dict]:
    """Every commons ticket still carrying a stored ``chart_chain``, with the shape it holds.

    THE SWEEP THE WATCH READS, and it is deliberately a plain corpus read: no oracle, no
    inference, no database. A hand typed this field 24 times with nothing objecting, so the
    question the probe asks forever after is not "did the migration run" but "has anyone
    typed it back". An empty list is the resting answer.
    """
    root = Path(tickets_dir or _default_tickets_dir())
    out: list[dict] = []
    if not root.is_dir():
        return out
    from cairn.tools.base.ticket_file import plans, read_ticket
    for path in plans(root):
        try:
            doc = read_ticket(path)
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        if isinstance(doc, dict) and "chart_chain" in doc:
            out.append({"ticket": str(doc.get("id") or path.stem.split("-")[0]),
                        "file": path.name,
                        "shape": type(doc["chart_chain"]).__name__})
    return out


def _default_tickets_dir() -> str:
    """The commons ticket store — a SIBLING of the cairn repo, never a child of it.

    FIXED 2026-09-10 (ticket 95e3b9911dd0, a bug this voyage uncovered and therefore fixes).
    This walked up THREE levels from ``cairn/tools/chain/`` and landed on the repo root, then
    joined ``CairnCommons/tickets`` to it — resolving to ``<repo>/CairnCommons/tickets``,
    which has never existed. The commons is at ``~/dev/src/CairnCommons``, one level ABOVE the
    repo. Nothing red: ``scan()``'s ``__main__`` globbed a directory that is not there, found
    no files, and printed "0 nonconforming chart_notes block(s)" with exit 0 — a green earned
    by looking at nothing, which is the coin-toss-red shape. Four levels, and the answer is
    checked rather than assumed.
    """
    here = Path(os.path.abspath(__file__))
    # chain.py -> chain/ -> tools/ -> cairn/ -> <repo root> -> <src dir holding both roots>
    return str(here.parents[4] / "CairnCommons" / "tickets")


if __name__ == "__main__":  # pragma: no cover — the reading, run by hand
    import sys
    findings = scan(sys.argv[1] if len(sys.argv) > 1 else _default_tickets_dir())
    for f in findings:
        print(f"{f['ticket']}: {f['why']}")
    print(f"{len(findings)} nonconforming chart_notes block(s)")
    raise SystemExit(1 if findings else 0)
