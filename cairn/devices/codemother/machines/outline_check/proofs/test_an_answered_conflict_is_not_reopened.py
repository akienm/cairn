"""Proof for ticket a0648e1d1477 — the outline check opens no new question for a conflict that an
answered question on the same ticket and the same outline line already settles.

Measured 2026-12-04: ticket 4a43b322742f's conflict on outline 9.4.2.3.3.1 was answered by
measurement (Q#221, open-0be1c6da0fb3); the recheck opened Q#225 (open-282b16f0fab4) on the same
line, because _open_what_stands consulted only open questions.

The teeth, one per falsifier clause:

  1. a check finds the conflict on 2.1 and opens a question; that question is answered; a second
     check re-finding the conflict on 2.1 opens no question and names the answered id in
     questions_already_answered;
  2. after that answer, a second check re-finding a conflict on a line no answered question
     names (2.1.1) still opens one; and a conflict whose question is still open is reused as
     before (questions_already_open), not listed as answered.

Every tooth runs over the scratch World of the neighbouring proof
(test_the_outline_check_opens_a_question_per_conflict.py): a fixture commons and outline handed
to the artifact door, and a stub reader. Nothing reads or writes the live commons.

Run bare:  PYTHONPATH=. python3 cairn/devices/codemother/machines/outline_check/proofs/test_an_answered_conflict_is_not_reopened.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[6]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_the_outline_check_opens_a_question_per_conflict as N  # noqa: E402  the World fixture

PROVES = {
    "a0648e1d1477": {
        "1": "test_an_answered_conflict_opens_no_question_and_is_named_answered",
        "2": "test_a_new_line_still_opens_and_an_open_question_is_still_reused",
    },
}
LINE_211 = "The widget is a tool."
CONFLICT_211 = {"number": "2.1.1", "ticket_says": "the widget keeps its own log on disk",
                "why": "a tool keeping a log of its own gates writes at its own address"}


def _answer(w, qid: str) -> None:
    from cairn.tools.question import question as Q
    Q.answer(qid, "the outline stands; measured in a fixture record", spawned=[],
             root=w.commons / "questions")


def test_an_answered_conflict_opens_no_question_and_is_named_answered():
    with N.World() as w:
        first = w.check(N.Stub(N._read(conflicts=[N.CONFLICT])))["record"]
        assert len(first["questions_opened"]) == 1, first
        qid = first["questions_opened"][0]
        _answer(w, qid)
        out = w.check(N.Stub(N._read(conflicts=[N.CONFLICT])))
        rec = out["record"]
        assert rec["questions_opened"] == [], rec["questions_opened"]
        assert rec["questions_already_open"] == [], rec["questions_already_open"]
        assert rec.get("questions_already_answered") == [qid], rec.get("questions_already_answered")
        assert out["qids"] == [qid], out["qids"]
        assert [q["id"] for q in w.questions()] == [qid], [q["id"] for q in w.questions()]


def test_a_new_line_still_opens_and_an_open_question_is_still_reused():
    with N.World() as w:
        first = w.check(N.Stub(N._read(conflicts=[N.CONFLICT])))["record"]
        answered = first["questions_opened"][0]
        _answer(w, answered)
        second = w.check(N.Stub(N._read(conflicts=[N.CONFLICT, CONFLICT_211])))["record"]
        assert second["questions_already_answered"] == [answered], second
        assert len(second["questions_opened"]) == 1, second
        fresh = second["questions_opened"][0]
        opened = next(q for q in w.questions() if q["id"] == fresh)
        assert f'"{LINE_211}"' in opened["question"], opened["question"]
        third = w.check(N.Stub(N._read(conflicts=[CONFLICT_211])))["record"]
        assert third["questions_opened"] == [], third
        assert third["questions_already_open"] == [fresh], third
        assert third["questions_already_answered"] == [], third


def main() -> int:
    teeth = [test_an_answered_conflict_opens_no_question_and_is_named_answered,
             test_a_new_line_still_opens_and_an_open_question_is_still_reused]
    failed = []
    for tooth in teeth:
        try:
            tooth()
        except Exception as e:                       # noqa: BLE001 — the reason is the record
            failed.append(tooth.__name__)
            print(f"  FAIL  {tooth.__name__}: {type(e).__name__}: {str(e)[:300]}")
            continue
        print(f"  PASS  {tooth.__name__}")
    if failed:
        print(f"red — {len(failed)} of {len(teeth)} teeth: {', '.join(failed)}")
        return 1
    print(f"green — {len(teeth)} teeth: an answered conflict question stands for its outline "
          "line on a recheck, and only that line")
    return 0


if __name__ == "__main__":
    sys.exit(main())
