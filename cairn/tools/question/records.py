"""THE QUESTION STORE, READ — what a reader of question state imports (ticket af66095efcff).

Every function here reads ``<commons>/questions/open-*.json`` and the ticket a question names,
and nothing else: no commons_client, no base.cross, so build_inspector's verdict path reads
question state without reaching a bus, a socket or a database (fire_path_unreachable). The
writers stay in ``question.py``, which re-exports every name here so its callers are unchanged.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from cairn.tools.artifact import artifact as door
from cairn.tools.base.address import ROOTS
from cairn.tools.base.ticket_file import find_ticket, read_ticket

QUESTIONS_DIR = Path(os.environ.get("CAIRN_QUESTIONS_DIR", ROOTS["commons"] / "questions"))
PREFIX = "open-"


def _dir(root: Path | str | None) -> Path:
    return Path(root) if root is not None else QUESTIONS_DIR


def _ticket_file(ticket: str) -> Path | None:
    """The ticket file an id names, or None. ``<commons>/tickets/<id>-*.json`` by id prefix —
    the ``transitions._find_ticket`` shape — over the door's roots, so the scratch world a
    proof hands the door is the world this reads. A berth path, a bare word, or an id with no
    file resolve to None: that is a real answer (the question side alone is written)."""
    if not isinstance(ticket, str) or not ticket or "/" in ticket:
        return None
    commons = door.roots().get("CairnCommons")
    if commons is None:
        return None
    tdir = commons / "tickets"
    return find_ticket(ticket, tdir) if tdir.is_dir() else None


def links_of(doc: dict) -> list[str]:
    """The question ids a ticket document links — only ``open-*`` strings count."""
    have = doc.get("questions")
    if not isinstance(have, list):
        return []
    return [x for x in have if isinstance(x, str) and x.startswith(PREFIX)]


def spawned_of(record: dict) -> list[str]:
    """The ids an answer spawned; pre-2026-09-14 records say ``follow_ups``."""
    have = record.get("spawned")
    if have is None:
        have = record.get("follow_ups")  # pre-2026-09-14 records
    return [x for x in (have or []) if isinstance(x, str)]


def _berth_of(ticket: str) -> str | None:
    tk = _ticket_file(ticket)
    if tk is None:
        return None
    try:
        berth = read_ticket(tk).get("intent_berth")
    except (OSError, ValueError):
        return None
    berth = _fold(berth)
    return berth if isinstance(berth, str) and "/" in berth else None


def _fold(p):
    """A berth path with its separators folded to forward slashes, the fold a crossing's proof
    paths already take (cross.posix_proofs, ticket 703d3ec3619c): a ticket cast on Windows
    stores ``C:\\Users\\...`` while its question may name ``C:/Users/...``, the same file
    (ticket 32a38d536b1a). Anything but a string comes back unchanged. The fold is spelled here,
    not imported from base.cross: cross reaches transitions and the bus, and this module is what
    build_inspector reads (ticket af66095efcff)."""
    if not isinstance(p, str):
        return p
    return p.replace("\\", "/")


def _all(root: Path | str | None = None) -> list[dict]:
    d = _dir(root)
    out = []
    for p in sorted(d.glob(f"{PREFIX}*.json")) if d.exists() else []:
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError):
            # Law 7: an unreadable question counts as UNRESOLVED — it cannot be read as answered.
            out.append({"id": p.stem, "ticket": None, "question": "UNREADABLE — counts as unresolved",
                        "resolved": False, "unreadable": True})
    return out


def open_for(ticket: str, root: Path | str | None = None) -> list[dict]:
    """Every unresolved question citing the ticket — what the BUILDME gate reads. A question
    still bound to the ticket's intent berth path (opened at /intent, not yet rebound) counts:
    the lane holds either way, and rebind only changes the name on the record."""
    names = {ticket}
    berth = _berth_of(ticket)
    if berth:
        names.add(berth)
    return [q for q in _all(root) if not q.get("resolved") and _fold(q.get("ticket")) in names]


def for_ticket(ticket: str, root: Path | str | None = None) -> list[dict]:
    """Every question citing the ticket (or its intent berth), answered or not."""
    names = {ticket}
    berth = _berth_of(ticket)
    if berth:
        names.add(berth)
    return [q for q in _all(root) if _fold(q.get("ticket")) in names]


def list_open(root: Path | str | None = None) -> list[dict]:
    return [q for q in _all(root) if not q.get("resolved")]
