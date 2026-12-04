"""Proof for ticket 32a38d536b1a: a question bound to a ticket's intent berth is the ticket's
question whichever separator either side spelled the berth with, and ``rebind`` moves it.

Measured 2026-11-30: ticket 46b04f7a0563, cast on Windows, carries its intent_berth as
``C:\\Users\\akien\\...\\intent-20261123T120251-7761475d0625.json`` while question
open-56e08f4ba5cb is bound to ``C:/Users/akien/...`` — the same file. ``cairn question rebind
46b04f7a0563`` printed "nothing bound to the intent berth": question.py returned early on a berth
with no "/" and compared the two strings exactly, so the build_inspector's question_links_agree
reds component 'question' and no ticket's PROVED crossing can pass.

The fold is the one cross.posix_proofs already does for a crossing's proof paths (ticket
703d3ec3619c): backslashes read as forward slashes.

The world is a scratch commons under the artifact door's diagnostic roots with one ticket filed
whose intent_berth is spelled with backslashes, the question bound to the forward-slash spelling.

    bin/cairn test --exec 'python3 cairn/tools/question/proofs/test_a_berth_matches_across_path_separators.py'
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"32a38d536b1a": {
    "1": "test_a_berth_bound_question_counts_whichever_separator_spelled_it",
    "2": "test_rebind_moves_a_question_bound_to_the_other_spelling",
}}

_TID = "32a3f0a7e000"
_BACK = "C:\\Users\\proof\\.cairn\\devices\\skill_block\\0\\berths\\intent\\intent-20261130T000000-32a3f0a7e000.json"
_FWD = _BACK.replace("\\", "/")


class _World:
    """A scratch commons with one ticket filed through the door, its intent_berth spelled ``berth``."""

    def __init__(self, berth: str) -> None:
        from cairn.tools.artifact import artifact as A
        self.A = A
        from cairn.tools.scratch.scratch import scratch_dir
        self.base = scratch_dir("cairn-32a3-berth-proof-")
        self.commons = self.base / "CairnCommons"
        self.qdir = self.commons / "questions"
        self.qdir.mkdir(parents=True)
        (self.commons / "tickets").mkdir()
        (self.base / "cairn").mkdir()
        A.set_diagnostic_roots({"CairnCommons": self.commons, "cairn": self.base / "cairn",
                                "parked": self.base / "parked"})
        doc = {"id": _TID, "intent_berth": berth, "sorted_berth": "none, because a proof world",
               "questions": "none, because the proof opens them through the door",
               "workflow_and_state": "code-seam@v2: THINKME -> TICKETME -> [BUILDME:waiting] -> PROVEME -> PROVED"}
        (self.commons / "tickets" / "_charter+why.json").write_text(json.dumps({"plan_fields": sorted(doc)}) + "\n")
        self.ticket = self.commons / "tickets" / f"{_TID}-a-berth-separator-proof-ticket.json"
        A.write_json(self.ticket, doc, verb="cast", why="the scratch ticket the proof's question is about")

    def links(self) -> list:
        from cairn.tools.question import question as Q
        return Q.links_of(json.loads(self.ticket.read_text(encoding="utf-8")))

    def close(self) -> None:
        self.A.set_diagnostic_roots(None)
        shutil.rmtree(self.base, ignore_errors=True)


def test_a_berth_bound_question_counts_whichever_separator_spelled_it():
    from cairn.tools.question import question as Q  # at call time: hollow reverts the subject
    for ticket_berth, question_berth in ((_BACK, _FWD), (_FWD, _BACK)):
        w = _World(ticket_berth)
        try:
            q = Q.open_question(question_berth, "raised at /intent on another box?", "edge (a)", root=w.qdir)
            opened = {x["id"] for x in Q.open_for(_TID, root=w.qdir)}
            cited = {x["id"] for x in Q.for_ticket(_TID, root=w.qdir)}
            assert q["id"] in opened, f"open_for misses a question bound to {question_berth!r} (ticket berth {ticket_berth!r})"
            assert q["id"] in cited, f"for_ticket misses a question bound to {question_berth!r} (ticket berth {ticket_berth!r})"
        finally:
            w.close()


def test_rebind_moves_a_question_bound_to_the_other_spelling():
    from cairn.tools.question import question as Q
    for ticket_berth, question_berth in ((_BACK, _FWD), (_FWD, _BACK)):
        w = _World(ticket_berth)
        try:
            q = Q.open_question(question_berth, "raised at /intent on another box?", "edge (a)", root=w.qdir)
            moved = Q.rebind(_TID, root=w.qdir)
            assert [m["id"] for m in moved] == [q["id"]], \
                f"rebind moved {[m['id'] for m in moved]} (ticket berth {ticket_berth!r}, question {question_berth!r})"
            assert Q.read(q["id"], root=w.qdir)["ticket"] == _TID, "the question does not name the ticket"
            assert q["id"] in w.links(), "the ticket does not list the question back"
            assert Q.rebind(_TID, root=w.qdir) == [], "a second rebind moved something"
        finally:
            w.close()


def main() -> int:
    failed = 0
    for name in PROVES["32a38d536b1a"].values():
        try:
            globals()[name]()
            print(f"ok   {name}")
        except Exception as exc:  # noqa: BLE001 — every tooth runs; each red is named
            failed += 1
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{len(PROVES['32a38d536b1a']) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
