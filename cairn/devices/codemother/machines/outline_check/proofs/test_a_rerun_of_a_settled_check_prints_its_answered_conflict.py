"""Proof for ticket 745fa1bc55db — a re-run of a settled outline check prints its answered conflict.

Measured 2026-12-26: `cairn outlinecheck 5df82631b2f6` re-run over its fresh record (1 conflict, its
question already answered: questions_opened [], questions_already_answered [open-f4e40c2421ae]) raised
StopIteration at outline_check.py:726. check()'s reuse branch built qids from questions_opened +
questions_already_open only, and run() paired ids with conflicts by position.

The teeth, one per outcome:
  1. run() over a fresh reused record whose one conflict's question is answered prints the conflict
     and the answered id, raises nothing, and returns 0;
  2. check()'s reuse of that record returns qids holding the answered id.

Every tooth runs over the scratch World of the neighbouring proof
(test_the_outline_check_opens_a_question_per_conflict.py): a fixture commons and outline handed to the
artifact door, and a stub reader. Nothing reads or writes the live commons.

Run bare:  PYTHONPATH=. python3 cairn/devices/codemother/machines/outline_check/proofs/test_a_rerun_of_a_settled_check_prints_its_answered_conflict.py
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[6]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_the_outline_check_opens_a_question_per_conflict as N  # noqa: E402  the World fixture

PROVES = {
    "745fa1bc55db": {
        "1": "test_a_rerun_prints_the_answered_conflict_and_exits_clean",
        "2": "test_a_reuse_names_the_answered_question",
    },
}


def _settled(w):
    """A conflict found, its question answered, a second check that names it answered: the record
    the third call reuses. Returns (the answered id, a stub reader)."""
    from cairn.tools.question import question as Q
    reader = N.Stub(N._read(conflicts=[N.CONFLICT]))
    first = w.check(reader)["record"]
    assert len(first["questions_opened"]) == 1, first
    qid = first["questions_opened"][0]
    Q.answer(qid, "the outline stands; measured in a fixture record", spawned=[],
             root=w.commons / "questions")
    second = w.check(reader, force=True)["record"]
    assert second.get("questions_already_answered") == [qid], second
    assert second["questions_opened"] == [] and second["questions_already_open"] == [], second
    return qid, reader


def test_a_rerun_prints_the_answered_conflict_and_exits_clean():
    with N.World() as w:
        qid, reader = _settled(w)
        calls = reader.calls
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = N.OC.run([N.TID], reader=reader, root=w.commons)
        out = buf.getvalue()
        assert reader.calls == calls, f"the re-run must reuse the fresh record, not call the reader: {reader.calls} vs {calls}"
        assert rc == 0, f"an answered-only record must exit 0, got {rc}: {out}"
        assert N.CONFLICT["number"] in out and qid in out, f"the re-run must print the conflict and its answered id {qid}: {out!r}"


def test_a_reuse_names_the_answered_question():
    with N.World() as w:
        qid, reader = _settled(w)
        out = w.check(reader)
        assert out.get("reused") is True, out
        assert qid in out["qids"], f"a reuse must name the answered question {qid}: {out['qids']}"


TEETH = [test_a_rerun_prints_the_answered_conflict_and_exits_clean,
         test_a_reuse_names_the_answered_question]


def main() -> int:
    failed = []
    for tooth in TEETH:
        try:
            tooth()
        except BaseException as e:                   # noqa: BLE001 — StopIteration is the measured red
            failed.append(tooth.__name__)
            print(f"  FAIL  {tooth.__name__}: {type(e).__name__}: {str(e)[:300]}")
            continue
        print(f"  PASS  {tooth.__name__}")
    if failed:
        print(f"red — {len(failed)} of {len(TEETH)} teeth: {', '.join(failed)}")
        return 1
    print(f"green — {len(TEETH)} teeth: a settled re-run prints its answered conflict")
    return 0


if __name__ == "__main__":
    sys.exit(main())
