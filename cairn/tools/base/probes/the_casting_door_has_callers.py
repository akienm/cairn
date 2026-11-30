"""WATCHME(the-casting-door-has-callers) — does the casting door keep its callers, and does
anything still arrive beside it? (ticket 23089d52d805, 2026-09-18)

THE FAILURE SHAPE THIS WATCHES FOR IS THE ONE THE DOOR NEXT TO IT MEASURED. The phase door
in transitions.py was built 2026-09-08, took 13 records in four days, and then had no
caller at all — physics from the outside, writes going round it on the inside. The
ticket's WRONG INTENT clause names exactly that for the casting door: "a door with no
callers is worse than no door."

WHAT IT READS: the commons artifact TRAIL, and only that — the door writes nothing else.
Since b15da5656579 the journal in the commons is an index of each path's newest entry, so a
creation is read from the trail (``artifact.read_trail``, ticket 3a977523f644): THIS BOX's
entries, 30 DAYS deep. The watch counts what that horizon holds, and its finding says so. A
ticket the index names but the trail does not is ``past_horizon`` — cast on another box or
longer ago — never ``unjournaled``.
An ARRIVAL is a creation entry (``sha_before == "absent"``) naming ``tickets/<x>.json``,
in journal order, at or after the LANDING (the earliest entry carrying transitions.py's
own ``cast_ticket`` frame — derived every pulse, stored nowhere). Each arrival is classed
by ``cairn.tools.base.cast.classify``: ``through_the_door`` or ``journaled_beside``. A
ticket standing in tickets/ with NO journal entry at all is ``unjournaled`` — the hand
that dropped a file — and counts against the watch the moment it appears.

ENOUGH (the ticket's watchme.enough, verbatim in its numbers): ten consecutive casts
journaled through the door with zero arrivals beside it, across at least three distinct
calendar days. One arrival beside the door re-opens it — the last ten are re-read every
pulse, so enough goes back down rather than coasting on a run that was true last week.

NO ``thresholds=`` HERE, DELIBERATELY: HEAD's Probe carries no such field. Ticket
336a781018ba's migration (uncommitted at this build) declares every probe's numbers and
must declare these two — ``_ENOUGH_CASTS`` and ``_ENOUGH_DAYS`` — when it lands.

The commons root comes from the pulse context's roots table (``context["roots"]["commons"]``)
when the holder hands one, else the live commons beside the repo; a proof hands it a scratch
one. The probe carries no authority (Law 6): it deposits and pokes.
"""
from __future__ import annotations

import json
from pathlib import Path

from cairn.tools.base.cast import HORIZON, classify, machine_casts
from cairn.tools.base.probe import Probe, Threshold, once, owning_ticket, watch_carry

_TICKET_ID = "23089d52d805"

_REPO_ROOT = Path(__file__).resolve().parents[4]
_COMMONS = _REPO_ROOT.parent / "CairnCommons"

_OWNING_TICKET = "23089d52d805"

_ENOUGH_CASTS = 10
_ENOUGH_DAYS = 3
_HORIZON = 1000


def _commons_root(context: dict | None) -> Path:
    roots = (context or {}).get("roots") if isinstance(context, dict) else None
    if isinstance(roots, dict) and roots.get("commons"):
        return Path(roots["commons"])
    return _COMMONS


def survey_the_casts(commons_root: Path | None = None) -> dict:
    """One read of the trail: the landing, every arrival since it in order, and the
    hand-dropped files standing in tickets/ with no entry in the trail or the index."""
    root = _COMMONS if commons_root is None else Path(commons_root)
    try:
        from cairn.tools.artifact import artifact as door
        entries = door.read_trail(root)
    except Exception:  # noqa: BLE001 — a trail the probe cannot read is a loud empty, not a crash
        entries = []
    try:
        indexed = {e.get("path") for e in door.read_journal(root)}
    except Exception:  # noqa: BLE001 — an unreadable index names nothing: unjournaled, the loud side
        indexed = set()
    creations = [e for e in entries
                 if isinstance(e.get("path"), str) and e["path"].startswith("tickets/")
                 and not e["path"].split("/")[-1].startswith("_")
                 and e.get("sha_before") == "absent" and e.get("verb") != "genesis"]
    by_machine = machine_casts(root)  # a house cast carries no door frame (ticket be1746341e9d)
    landing = next((e for e in creations if classify(e, by_machine) == "through_the_door"), None)
    arrivals: list[dict] = []
    if landing is not None:
        seen = False
        for e in creations:
            if e is landing:
                seen = True
            if seen:
                arrivals.append({"path": e["path"], "at": str(e.get("at") or ""),
                                 "class": classify(e, by_machine)})
    named = {e["path"] for e in entries if isinstance(e.get("path"), str)}
    tickets_dir = root / "tickets"
    try:
        from cairn.tools.base.ticket_file import plans
        standing = ["tickets/" + p.name for p in plans(tickets_dir)]
    except OSError:
        standing = []
    unjournaled = sorted(r for r in standing if r not in named and r not in indexed)
    past_horizon = sorted(r for r in standing if r not in named and r in indexed)
    beside = [a["path"] for a in arrivals if a["class"] != "through_the_door"]
    last = arrivals[-_ENOUGH_CASTS:]
    run_clean = (len(last) >= _ENOUGH_CASTS
                 and all(a["class"] == "through_the_door" for a in last))
    days = sorted({a["at"][:10] for a in last if a["at"]})
    return {
        "landing": None if landing is None else landing.get("at"),
        "arrivals": len(arrivals),
        "through_the_door": sum(1 for a in arrivals if a["class"] == "through_the_door"),
        "journaled_beside": beside,
        "unjournaled": unjournaled,
        "past_horizon": len(past_horizon),
        "horizon": HORIZON,
        "last_run_clean": run_clean,
        "days_in_last_run": days,
    }


def _survey(context: dict) -> dict:
    return once(context, "casts", lambda: survey_the_casts(_commons_root(context)))


def _enough(context: dict) -> bool:
    s = _survey(context)
    return (s["arrivals"] >= _ENOUGH_CASTS and s["last_run_clean"]
            and len(s["days_in_last_run"]) >= _ENOUGH_DAYS
            and not s["journaled_beside"] and not s["unjournaled"])


def _trigger(now, context: dict) -> bool:
    """TRUE once anything has arrived since the landing and the watch is not yet enough —
    a door with one caller and then silence, or a door with arrivals beside it."""
    s = _survey(context)
    return s["arrivals"] >= 1 and not _enough(context)


def _holds(context: dict) -> bool:
    """The falsifier holds while no ticket arrives beside the door: none journaled beside it
    and none unjournaled. The trigger cannot say this — it fires on ANY arrival, including the
    casts through the door that are the claim succeeding (8ecb99998254)."""
    s = _survey(context)
    return not s["journaled_beside"] and not s["unjournaled"]


def _carry(context: dict) -> dict:
    s = _survey(context)
    if s["journaled_beside"] or s["unjournaled"]:
        finding = "tickets are arriving beside the casting door"
    elif s["arrivals"] < _ENOUGH_CASTS:
        finding = "the casting door has fewer than ten casts since it landed"
    else:
        finding = "the last ten casts span fewer than three calendar days"
    return {
        "finding": f"{finding} (read from {HORIZON})",
        "counts": s,
        "ticket": owning_ticket(_OWNING_TICKET),
        "against_falsifier": ("WRONG INTENT if the door lands and hand-written tickets continue "
                              "beside it — a door with no callers reads as physics from the "
                              "outside while the writes go round it."),
        "suggests": ("ask which is true: nothing fires `cairn cast` at the moment /sorted "
                     "resolves, or casting through the door costs more than writing the file."),
    }


PROBE = Probe(
    why="does the casting door keep its callers, and does anything still arrive beside it? — "
        "the phase door beside it took 13 records in four days and then sat with no caller",
    trigger=_trigger,
    to="codemother",
    body={"nexus": "hypothesize", "kind": "efficacy"},
    verb="machines/watchme/watch",
    carry=watch_carry(_TICKET_ID, _carry, holds=_holds),
    enough=_enough,
    thresholds=(
        Threshold(_ENOUGH_CASTS, "casts",
                  set_by="ticket 23089d52d805 names the number"),
        Threshold(_ENOUGH_DAYS, "days",
                  set_by="ticket 23089d52d805 names the number"),
    ),
    horizon=_HORIZON,
)


if __name__ == "__main__":
    print(json.dumps(survey_the_casts(), indent=2))
