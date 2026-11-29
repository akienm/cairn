"""Proof: every PROVED ticket names an owner, the owner resolves to a charter, and each fill was read.

Ticket 39f238fe4767 (2026-11-16). Measured that day: 100 of 813 PROVED tickets under
CairnCommons/tickets/ carried a blank owning_intention, so intention_fidelity could not pair the
charters they proved with any ticket. The 100 fills landed on 2026-11-16. Measured 2026-11-28:
0 PROVED tickets are blank, but 102 name a charter at an address a later move took away
(57 at cairn/machines/build_inspector/, moved by 93fa3e3a6199), 19 of them this ticket's own fills.

Teeth, one per outcome, over the LIVE commons (invariants, never a snapshot):

  1. No PROVED ticket's owning_intention is blank.
  2. Every PROVED ticket's owning_intention resolves to a file on disk: a charter in the repo,
     or a commons intention.
  3. Every fill this ticket wrote (an artifact-journal line at tickets/<id>.json whose why cites
     39f238fe4767) carries a why naming what was read; a why that is only the ticket's title,
     or the bare id, is red.

    python3 cairn/tools/base/proofs/test_every_proved_ticket_names_its_owner.py   # exit 0 = green
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "39f238fe4767": {
        "1": "test_no_proved_ticket_has_a_blank_owner",
        "2": "test_every_proved_owner_resolves_to_a_charter",
        "3": "test_every_fill_names_what_was_read",
    },
}

TICKET = "39f238fe4767"
# The live commons. A hollow run sits in a /tmp worktree with no commons beside it.
_BESIDE = _REPO_ROOT.parent / "CairnCommons"
COMMONS = _BESIDE if (_BESIDE / "tickets").is_dir() else Path.home() / "dev" / "src" / "CairnCommons"
# Owners are repo paths; a hollow worktree carries the same tree, so the house repo is the reader.
_HOUSE = Path.home() / "dev" / "src" / "cairn"


def _proved():
    """(id, owner, ticket path) for every ticket whose cursor stands at PROVED."""
    out = []
    for state in sorted((COMMONS / "tickets").glob("*.state.json")):
        try:
            wf = json.loads(state.read_text(encoding="utf-8")).get("workflow_and_state", "")
        except Exception as exc:  # Law 7: an unreadable state is a red, not a skip
            raise AssertionError(f"{state.name} does not parse: {exc}")
        if "[PROVED" not in wf:
            continue
        doc_path = state.with_name(state.name[: -len(".state.json")] + ".json")
        doc = json.loads(doc_path.read_text(encoding="utf-8"))
        out.append((doc.get("id", doc_path.name[:12]), str(doc.get("owning_intention") or "").strip(),
                    doc_path))
    assert len(out) > 100, f"read only {len(out)} PROVED tickets from {COMMONS}: an empty read proves nothing"
    return out


def _resolves(owner: str) -> bool:
    for base in (_REPO_ROOT, _HOUSE, COMMONS, COMMONS.parent):
        if (base / owner).is_file():
            return True
    return False


def test_no_proved_ticket_has_a_blank_owner():
    blank = [i for i, owner, _ in _proved() if not owner]
    assert not blank, f"{len(blank)} PROVED ticket(s) name no owner: {blank[:10]}"


def test_every_proved_owner_resolves_to_a_charter():
    lost = [(i, owner) for i, owner, _ in _proved() if owner and not _resolves(owner)]
    assert not lost, (f"{len(lost)} PROVED ticket(s) name an owner that is not on disk "
                      f"(an address a move took away?): {lost[:8]}")


def test_every_fill_names_what_was_read():
    titles = {p.name: json.loads(p.read_text(encoding="utf-8")).get("title", "")
              for p in (COMMONS / "tickets").glob("*.json")
              if not p.name.endswith((".state.json", ".log.jsonl"))}
    fills, hollow = 0, []
    for line in (COMMONS / ".artifact-journal.jsonl").read_text(encoding="utf-8").splitlines():
        if TICKET not in line:
            continue
        rec = json.loads(line)
        path = rec.get("path", "")
        name = path.rsplit("/", 1)[-1]
        if not path.startswith("tickets/") or name.startswith(TICKET) or name not in titles:
            continue
        fills += 1
        why = str(rec.get("why", ""))
        rest = why.replace(titles[name], " ")
        rest = re.sub(r"cast ticket|" + TICKET + r"|\([^)]*\)|[^a-z ]", " ", rest.lower())
        if len(rest.split()) < 5:
            hollow.append((name[:12], why[:120]))
    assert fills >= 90, f"found only {fills} fills citing {TICKET}: the journal read missed them"
    assert not hollow, f"{len(hollow)} fill(s) whose why names nothing read: {hollow[:5]}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
