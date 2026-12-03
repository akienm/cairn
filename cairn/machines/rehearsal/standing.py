"""A REHEARSAL'S STANDING, READ — what a reader of rehearsal records imports (ticket 9f219f88d5a2).

The BUILDME lane ``buildme_rides_the_rehearsal`` and the outline-check lane read whether a
rehearsal stands over a ticket's live design. Those reads live here, in a module that imports no
commons_client, so build_inspector's verdict path reads them without reaching a bus or a socket
(fire_path_unreachable). ``rehearsal.py`` keeps the writes and re-exports these readers, each
resolving its root through its own ``commons`` first.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from cairn.tools.artifact import artifact as door

REPO = Path(__file__).resolve().parents[3]


def commons(root: Path | str | None = None) -> Path:
    """The commons the door is pointed at — a scratch world in a proof, the live one in the
    field. ``root`` overrides for a caller that has one in hand."""
    if root is not None:
        return Path(root)
    return door.roots()["CairnCommons"]


def records_dir(root: Path | str | None = None) -> Path:
    return commons(root) / "rehearsals"


def ticket_file(ticket: str, root: Path | str | None = None) -> Path | None:
    """The ticket file an id names under the commons the door sees, or None. Rides the one
    locator (``grammar.ticket_path``) so this and the gate cannot disagree about the file."""
    from cairn.tools.chain.grammar import ticket_path
    if not isinstance(ticket, str) or not ticket.strip() or "/" in ticket:
        return None
    hit = ticket_path(ticket.strip(), root=str(REPO), tickets_dir=str(commons(root) / "tickets"))
    return Path(hit) if hit else None


def _sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def design_sha(blob: bytes) -> str:
    """The sha256 of a ticket's DESIGN: its JSON with ``workflow_and_state`` (the cursor) and
    ``rehearsal`` (the pointer to this very record) removed, serialized with sorted keys. A
    clean record stands over this, so the cursor moving through the workflow leaves it
    standing and any edit to what the builder reads still makes it stale (ticket 9fb045a476dc)."""
    doc = json.loads(blob)
    doc.pop("workflow_and_state", None)
    doc.pop("rehearsal", None)
    return _sha(json.dumps(doc, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def _collision_n(path: Path, ticket: str) -> int:
    """The ``n`` of ``<ticket>-<stamp>-<n>.json``; 1 for ``<ticket>-<stamp>.json``."""
    tail = path.stem[len(ticket) + 1:].split("-")
    return int(tail[1]) if len(tail) == 2 and tail[1].isdigit() else 1


def records_for(ticket: str, root: Path | str | None = None) -> list[tuple[Path, dict]]:
    """Every readable rehearsal record for the ticket, oldest first.

    Order rides the record's own ``at``, then the de-collision number ``_record_path`` minted
    (``-2`` is the second record inside one second). Not ``pass`` — a decide resets it, so a
    gappy pass 1 and the clean pass 1 after it tie — and not the name, whose ``-2`` sorts
    BEFORE ``.json`` (ticket 5f2e99bff577: the newest record is what the lane reads).
    """
    d = records_dir(root)
    out = []
    for p in d.glob(f"{ticket}-*.json") if d.is_dir() else []:
        try:
            out.append((p, json.loads(p.read_text(encoding="utf-8"))))
        except (OSError, json.JSONDecodeError):
            continue
    out.sort(key=lambda pd: (str(pd[1].get("at", "")), _collision_n(pd[0], ticket), pd[0].name))
    return out


def standing(ticket: str, root: Path | str | None = None) -> dict:
    """What the BUILDME lane reads: ``{ok, lack, record, clean, gaps, ticket_sha256,
    live_sha256, design_sha256}``. ``ok`` iff a rehearsal RAN over the ticket and the newest
    such record's ``design_sha256`` equals ``design_sha`` of the live ticket — the DESIGN, so
    the cursor moving does not stale it (ticket 9fb045a476dc). A record written before that,
    or a pass the ticket moved under, carries no ``design_sha256`` and stands on the whole
    bytes (``ticket_sha256``). Clean or not: Akien 2026-11-01 (ticket 5f2e99bff577), a clean
    rehearsal is "what we're aiming for not the minimum requirement", so the lane needs the
    attempt recorded and the gaps stay on the record as data (``clean``, ``gaps``). A
    ``ran: false`` record is a run that read nothing and is not a rehearsal."""
    tk = ticket_file(ticket, root)
    if tk is None:
        return {"ok": False, "lack": "no ticket file", "record": None}
    try:
        blob = tk.read_bytes()
        json.loads(blob)
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "lack": f"ticket unreadable: {exc}", "record": None}
    ran = [(p, d) for p, d in records_for(ticket, root) if d.get("ran") is not False]
    if not ran:
        return {"ok": False, "lack": "no rehearsal has run over the ticket — `cairn rehearse <id>`",
                "record": None, "live_sha256": _sha(blob)}
    path, rec = ran[-1]
    ptr = rec.get("record") or str(path.relative_to(commons(root)))
    if rec.get("design_sha256"):
        stale = rec["design_sha256"] != design_sha(blob)
    else:   # before ticket 9fb045a476dc, or the ticket moved under the read: the whole bytes
        stale = rec.get("ticket_sha256") != _sha(blob)
    out = {"record": ptr, "clean": bool(rec.get("clean")), "gaps": len(rec.get("gaps") or []),
           "ticket_sha256": rec.get("ticket_sha256"), "live_sha256": _sha(blob),
           "design_sha256": rec.get("design_sha256")}
    if stale:
        return {"ok": False, "lack": "the ticket was edited after its rehearsal — rehearse again", **out}
    return {"ok": True, "lack": None, **out}
