"""Proof: a healed red ticket is retired only before its build starts (ticket acc06118727a).

Measured 2026-12-27: f0e7f3a6fe28's fix landed at BUILDME (2666f2cbc), its proof sealed green,
and reseal()'s retire-a-heal moved f0e7 itself BUILDME -> SUPERSEDED (commons c663770b5); the
PROVEME cross then refused, and the build never reached its hollow or PROVED. ``_open_red_tickets``
skipped only terminal cursors, so a ticket under build was retirable. The orchestrator ruled it a
wart (2026-12-27): retire_healed retires only at TICKETME. The dedup (``carried``) keeps every
non-terminal ticket as open, so a recurring red casts no second ticket beside a build.

Two teeth, one per outcome:

  1. A scratch store holds four copies of the healed 05912c132e46, each at one cursor (TICKETME,
     BUILDME, PROVEME, FIXME); retire_healed retires exactly the TICKETME copy, and the other
     three keep their bytes.
  2. ``carried`` over a store whose only copy stands at BUILDME still names the proof among the
     files open tickets fix, so ticket_what_is_new casts no duplicate for it.

Every write lands in a scratch commons (scratch_dir); the house commons is never written.

    python3 cairn/devices/tester/proofs/test_a_red_ticket_under_build_is_not_retired.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.base import ticket_file  # noqa: E402

PROVES = {
    "acc06118727a": {
        "1": "test_a_healed_red_ticket_under_build_keeps_its_voyage",
        "2": "test_a_red_ticket_under_build_still_counts_as_carried",
    },
}

PROOF_TIMEOUT_S = 240

_HOUSE_TICKETS = Path.home() / "dev" / "src" / "CairnCommons" / "tickets"
_HEALED = "05912c132e46"
_REL = "cairn/devices/cairn/machines/ground_loop/proofs/test_ground_loop.py"
# the FIXME cursor a code-seam stands at after a kickback, as the live store spells it
_FIXME = "code-seam@v2: THINKME -> TICKETME -> [FIXME:waiting] -> BUILDME -> PROVEME -> PROVED"
_IDS = {"TICKETME": "a1ticketme01", "BUILDME": "a1buildme001",
        "PROVEME": "a1proveme001", "FIXME": "a1fixme00001"}


def _cursor(here: str) -> str:
    if here == "FIXME":
        return _FIXME
    from cairn.tools.base.transitions import Workflow, load_class_def, render
    path = tuple(load_class_def("code-seam")["workflow_versions"]["v2"]["path"])
    return render(Workflow(node_class="code-seam", version="v2", path=path, cursor=0,
                           objects=tuple(None for _ in path)), here)


def _store(cursors) -> Path:
    """A scratch store holding one copy of 05912c132e46 per cursor, under the ids in _IDS."""
    tickets = scratch_dir("red_ticket_under_build_commons_") / "tickets"
    tickets.mkdir()
    shutil.copyfile(_HOUSE_TICKETS / "_charter+why.json", tickets / "_charter+why.json")
    src = [f for f in _HOUSE_TICKETS.glob(f"{_HEALED}-*")]
    for here in cursors:
        tid = _IDS[here]
        for f in src:
            shutil.copyfile(f, tickets / (tid + f.name[len(_HEALED):]))
        hits = [p for p in ticket_file.plans_of(tid, tickets)]
        assert len(hits) == 1, (tid, hits)
        doc = ticket_file.read_ticket(hits[0])
        doc["id"] = tid
        doc["workflow_and_state"] = _cursor(here)
        doc.pop("superseded_by", None)
        for wpath, _verb, text in ticket_file.rewrite_writes(hits[0], doc, verb="cast"):
            Path(wpath).write_text(text, encoding="utf-8")
    return tickets


def _bytes(tickets: Path, tid: str) -> dict:
    return {f.name: f.read_bytes() for f in sorted(tickets.glob(f"{tid}-*"))}


def test_a_healed_red_ticket_under_build_keeps_its_voyage():
    from cairn.devices.tester import red_tickets
    tickets = _store(_IDS)
    held = [_IDS[h] for h in ("BUILDME", "PROVEME", "FIXME")]
    before = {t: _bytes(tickets, t) for t in held}
    out = red_tickets.retire_healed(_REL, repo=_REPO_ROOT, tickets_dir=tickets)
    assert list(out) == [_IDS["TICKETME"]], out
    for t in held:
        assert _bytes(tickets, t) == before[t], f"{t} (under build) changed"


def test_a_red_ticket_under_build_still_counts_as_carried():
    from cairn.devices.tester import red_tickets
    tickets = _store(["BUILDME"])
    fixes, _bounds = red_tickets.carried(_REPO_ROOT, tickets)
    assert _REL in fixes, sorted(fixes)


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
