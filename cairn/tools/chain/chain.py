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

import json
import os
import sys
import types

from cairn.tools.base.diagnostic import DiagnosticBase
from cairn.tools.chain import reader as _reader
from cairn.tools.chain.reader import (  # noqa: F401 — the readers, re-exported for every caller
    BERTHS_ROOT,
    CHAIN_STAGES,
    INSTANCE_DIR,
    ChartNoteRefused,
    DISPOSITIONS,
    OUTCOMES,
    STAGES,
    _DISPOSITION_FIELDS,
    _INDEX_BUILDS,
    _MIN_NOTE,
    _VERDICT_FIELDS,
    _berths_token,
    _commons_mirror,
    _default_tickets_dir,
    _mirror_for,
    _packet_index,
    carriers,
    chain_for_ticket,
    charted_paths,
    claiming_packet_paths,
    claiming_packets,
    drop_stored_chart_chain,
    latest_claiming_artifact,
    resolve_berth,
    scan,
    uncharted_modifications,
    validate_chart_notes,
    verdict_error,
)

# THE KNOBS LIVE IN reader.py (ticket 0cfcf634b484). A proof that rebinds one of them on this module
# (``chain.BERTHS_ROOT = ...``, ``chain._commons_mirror = ...``) still points every reader at its
# world: the assignment is forwarded to reader.py, where the readers look the name up.
_KNOBS = frozenset({"BERTHS_ROOT", "_commons_mirror", "_INDEX_BUILDS", "_INDEX_CACHE"})


class _ForwardKnobs(DiagnosticBase, types.ModuleType):
    def __setattr__(self, name, value):
        if name in _KNOBS:
            setattr(_reader, name, value)
        super().__setattr__(name, value)

    def __getattribute__(self, name):
        if name in _KNOBS:
            return getattr(_reader, name)
        return super().__getattribute__(name)


sys.modules[__name__].__class__ = _ForwardKnobs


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
    store = os.path.realpath(os.path.expanduser(str(_reader.BERTHS_ROOT)))
    if os.path.dirname(os.path.dirname(os.path.dirname(path))) != store:
        return None
    mirror = _reader._commons_mirror()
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


