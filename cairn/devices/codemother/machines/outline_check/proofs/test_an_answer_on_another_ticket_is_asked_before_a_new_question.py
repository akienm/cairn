"""Proof for ticket b346504188e2 — a conflict on an outline line another ticket's question has
already answered is put to the reader with that answer before a question opens (outline
9.3.5.1.3.1).

Measured 2026-12-09: outline 1.3.7.1.1 was misread as a conflict on five sibling deletion tickets
(ec61405732ab, 3475b5294fbe, 2e6398999ad2, 1790107f2d08, f9513954f1c1); each opened a question,
each was answered by the same measurement, and each stopped its land chain. a0648e1d1477 reuses an
answer only from the same ticket, so it never fired. Akien, asked whether a settled conflict may
open nothing (open-30a4cfae9dc9): "generally I trust you FAR MORE than you do. it's ok."

The teeth, one per outcome:

  1. another ticket's answered question quotes line 2.1 and the re-asked reader judges settled
     true: no question opens, the earlier id stands in questions_already_answered and the qids,
     and prior_answers carries {number, earlier, settled: true, why, qid: null};
  2. judged settled false: one question opens naming the earlier id, quoting its answer and the
     reader's why; prior_answers carries the opened id;
  3. no other ticket's answered question quotes the line: a question opens as before, the reader
     is not re-asked, prior_answers is empty;
  4. a re-ask failing the schema twice still opens the question, naming the earlier id and saying
     no judgement was read; prior_answers carries settled null;
  5. a same-ticket answered question still settles its conflict with no re-ask;
  6. the check answers nothing: every question record the branches touch keeps its resolved state;
  7. outline 9.3.5.1.3.1 states the rule.

Teeth 1-6 run over the scratch World of the neighbouring proof
(test_the_outline_check_opens_a_question_per_conflict.py) with a stub reader; nothing reads or
writes the live commons. Tooth 7 reads the outline piece as text.

Run it:  bin/cairn test cairn/devices/codemother/machines/outline_check/proofs/test_an_answer_on_another_ticket_is_asked_before_a_new_question.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_the_outline_check_opens_a_question_per_conflict as N  # noqa: E402  the World fixture

PROVES = {
    "b346504188e2": {
        "1": "test_a_settled_answer_on_another_ticket_opens_nothing_and_is_named",
        "2": "test_an_unsettled_answer_opens_a_question_carrying_the_earlier_answer",
        "3": "test_a_line_no_other_ticket_answered_opens_as_before_with_no_reask",
        "4": "test_a_reask_failing_the_schema_twice_still_opens_naming_the_earlier_id",
        "5": "test_a_same_ticket_answer_settles_without_a_reask",
        "6": "test_the_check_answers_nothing",
        "7": "test_outline_9_3_5_1_3_1_states_the_rule",
    },
}
# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["cairn/devices/cairn/requirements/09-codemother-device.md"]
OTHER = "0badc0ffee03"
OTHER_STEM = f"{OTHER}-another-fixture-ticket-on-the-same-line"
EARLIER_ANSWER = "the outline stands for every deletion ticket; measured in a fixture record"
READ = N._read(conflicts=[N.CONFLICT])


def _earlier(w, *, resolved: bool = True) -> str:
    """Another ticket's outline_check question on line 2.1, answered unless told otherwise."""
    from cairn.tools.question import question as Q
    t = dict(N.TICKET, id=OTHER, title="another fixture ticket on the same line")
    (w.commons / "tickets" / f"{OTHER_STEM}.json").write_text(json.dumps(t, indent=2) + "\n",
                                                               newline="\n")
    c = dict(N.CONFLICT, text=N.LINE_21)
    q = Q.open_question(OTHER, f'Ticket {OTHER} says {c["ticket_says"]!r}, but outline 2.1 reads '
                        f'"{N.LINE_21}" ({c["why"]}). Which stands, the ticket or the outline?',
                        "fixture", source="outline_check", root=w.commons / "questions")
    if resolved:
        Q.answer(q["id"], EARLIER_ANSWER, spawned=[], root=w.commons / "questions")
    return q["id"]


def _settles(settled, why="the earlier answer is about this same line and this same claim"):
    return {"settled": settled, "why": why}


def _by_id(w):
    return {q["id"]: q for q in w.questions()}


def test_a_settled_answer_on_another_ticket_opens_nothing_and_is_named():
    with N.World() as w:
        earlier = _earlier(w)
        stub = N.Stub(READ, READ, READ, _settles(True))
        out = w.check(stub)
        rec = out["record"]
        assert stub.calls == 4, stub.calls
        assert earlier in stub.last_text and EARLIER_ANSWER in stub.last_text, stub.last_text[-800:]
        assert rec["questions_opened"] == [], rec["questions_opened"]
        assert rec["questions_already_answered"] == [earlier], rec["questions_already_answered"]
        assert out["qids"] == [earlier], out["qids"]
        assert rec["prior_answers"] == [{"number": "2.1", "earlier": earlier, "settled": True,
                                         "why": _settles(True)["why"], "qid": None}], rec["prior_answers"]
        assert list(_by_id(w)) == [earlier], list(_by_id(w))


def test_an_unsettled_answer_opens_a_question_carrying_the_earlier_answer():
    with N.World() as w:
        earlier = _earlier(w)
        why = "the earlier ticket deletes a file; this one keeps a log, a different claim"
        out = w.check(N.Stub(READ, READ, READ, _settles(False, why)))
        rec = out["record"]
        assert len(rec["questions_opened"]) == 1, rec
        qid = rec["questions_opened"][0]
        text = _by_id(w)[qid]["question"]
        assert earlier in text and EARLIER_ANSWER in text and why in text, text
        assert f'"{N.LINE_21}"' in text, text
        assert rec["prior_answers"] == [{"number": "2.1", "earlier": earlier, "settled": False,
                                         "why": why, "qid": qid}], rec["prior_answers"]
        assert rec["questions_already_answered"] == [], rec["questions_already_answered"]


def test_a_line_no_other_ticket_answered_opens_as_before_with_no_reask():
    with N.World() as w:
        _earlier(w, resolved=False)   # an OPEN question on another ticket settles nothing
        stub = N.Stub(READ)
        rec = w.check(stub)["record"]
        assert stub.calls == 3, stub.calls
        assert len(rec["questions_opened"]) == 1, rec
        assert rec["prior_answers"] == [], rec["prior_answers"]


def test_a_reask_failing_the_schema_twice_still_opens_naming_the_earlier_id():
    with N.World() as w:
        earlier = _earlier(w)
        stub = N.Stub(READ, READ, READ, {"settled": "yes"}, None)
        rec = w.check(stub)["record"]
        assert stub.calls == 5, stub.calls
        assert len(rec["questions_opened"]) == 1, rec
        qid = rec["questions_opened"][0]
        text = _by_id(w)[qid]["question"]
        assert earlier in text and "no judgement was read" in text, text
        assert rec["prior_answers"] == [{"number": "2.1", "earlier": earlier, "settled": None,
                                         "why": None, "qid": qid}], rec["prior_answers"]


def test_a_same_ticket_answer_settles_without_a_reask():
    from cairn.tools.question import question as Q
    with N.World() as w:
        _earlier(w)
        # the first check: the other ticket's answer is put to the reader, judged not settled
        first = w.check(N.Stub(READ, READ, READ, _settles(False)))["record"]
        mine = first["questions_opened"][0]
        Q.answer(mine, "the outline stands; measured in a fixture record", spawned=[],
                 root=w.commons / "questions")
        stub = N.Stub(READ)
        rec = w.check(stub, force=True)["record"]
        assert stub.calls == 3, stub.calls
        assert rec["questions_opened"] == [], rec
        assert rec["questions_already_answered"] == [mine], rec["questions_already_answered"]
        assert rec["prior_answers"] == [], rec["prior_answers"]


def test_the_check_answers_nothing():
    with N.World() as w:
        earlier = _earlier(w)
        w.check(N.Stub(READ, READ, READ, _settles(True)))
        w.check(N.Stub(READ, READ, READ, _settles(False)), force=True)
        qs = _by_id(w)
        assert qs[earlier]["resolved"] is True and qs[earlier]["answer"] == EARLIER_ANSWER, qs[earlier]
        mine = [q for q in qs.values() if q["id"] != earlier]
        assert len(mine) == 1 and not mine[0]["resolved"], mine
    with N.World() as w:
        earlier = _earlier(w)
        w.check(N.Stub(READ, READ, READ, None, None))
        mine = [q for q in w.questions() if q["id"] != earlier]
        assert len(mine) == 1 and not mine[0]["resolved"], mine


def test_outline_9_3_5_1_3_1_states_the_rule():
    import importlib
    oc = importlib.import_module("cairn.devices.codemother.machines.outline_check.outline_check")
    text = (REPO / SCANS[0]).read_text(encoding="utf-8")
    line = {e["number"]: e["text"] for e in oc.parse(text)}.get("9.3.5.1.3.1", "")
    for words in ("another ticket's question", "opens nothing", "answers no question",
                  "open-30a4cfae9dc9"):
        assert words in line, (words, line)


def main() -> int:
    teeth = [test_a_settled_answer_on_another_ticket_opens_nothing_and_is_named,
             test_an_unsettled_answer_opens_a_question_carrying_the_earlier_answer,
             test_a_line_no_other_ticket_answered_opens_as_before_with_no_reask,
             test_a_reask_failing_the_schema_twice_still_opens_naming_the_earlier_id,
             test_a_same_ticket_answer_settles_without_a_reask,
             test_the_check_answers_nothing,
             test_outline_9_3_5_1_3_1_states_the_rule]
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
    print(f"green — {len(teeth)} teeth: another ticket's answer on the same line is put to the "
          "reader before a question opens, and the check answers nothing")
    return 0


if __name__ == "__main__":
    sys.exit(main())
