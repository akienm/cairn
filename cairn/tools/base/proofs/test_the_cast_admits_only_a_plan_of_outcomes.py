"""Proof for ticket d415ab2bcf29 — the cast door admits only a plan of outcomes (outline
9.3.5.1.2.1: "The change ends at the cast door: it refuses a plan with no outcomes, or one that
carries decisions, so a ticket is born in the new shape ... the door seeds no decisions").

1. a_plan_carrying_decisions_is_refused: a doc carrying a decisions field (alone, and beside
   outcomes) is refused, a lack naming decisions and outline 9.3.5.1.2.1, and no ticket file lands;
2. a_plan_without_outcomes_is_refused: a doc whose outcomes is absent (an old falsifier plan) or
   empty is refused, a lack naming outcomes, and nothing lands; a well-formed outcomes doc casts;
3. the_door_seeds_no_decisions: an outcomes cast whose sorted berth carries a builder_check lands
   with no decisions key, and cast_ticket's source no longer calls _sorted_builder_check nor
   carries the (d3) decisions-line check;
6. the_base_cast_proofs_cast_outcomes: the two proofs whose teeth asserted the old door
   (test_a_cast_seeds_decisions_from_builder_check, test_the_cast_refuses_decisions_a_rehearsal_
   cannot_read) and their validations are gone, and each base proof that casts a fixture names
   outcomes in it (the chart's criteria run the eight and read them green).

Every tooth casts into a SCRATCH commons through ``artifact.set_diagnostic_roots``, restored in
``finally``; the store charter is copied from the commons beside this checkout (else the home one).

Run:  bin/cairn test cairn/tools/base/proofs/test_the_cast_admits_only_a_plan_of_outcomes.py
"""
from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "d415ab2bcf29": {
        "1": "a_plan_carrying_decisions_is_refused",
        "2": "a_plan_without_outcomes_is_refused",
        "3": "the_door_seeds_no_decisions",
        "6": "the_base_cast_proofs_cast_outcomes",
    },
}

FAILURES: list[str] = []
WORKFLOW = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"
READ = "cairn/tools/base/transitions.py"
OUTCOMES = [{"n": 1, "claim": "testing: the door admits outcomes", "writes_to": [READ],
             "reads": [READ], "after": []}]
BOUNDS = {"in": [READ], "out": ["every other component"]}
MEASURED = [{"when": "2026-11-30", "saw": "testing: the door seeded decisions", "how": "a grep"}]
DECISIONS = [{"n": 1, "text": "D1: testing", "writes_to": [READ], "reads": [READ]}]
FALSIFIER = {"clauses": [{"n": 1, "claim": "testing: an old plan"}]}


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        {detail[:700]}")
    if not ok:
        FAILURES.append(name)


def _copy(x):
    return json.loads(json.dumps(x))


def _doc(tmp: Path, tid: str, **over) -> dict:
    """A complete OUTCOMES cast whose sorted berth agrees with it and carries a builder_check (so
    a seeded decision would show). A key given as None is dropped."""
    sorted_berth = tmp / f"sorted-{tid}.json"
    sorted_berth.write_text(json.dumps({"skill": "sorted", "answers": {
        "workflow": WORKFLOW, "node_class": "code-seam",
        "builder_check": "testing: what does outcome 1 write?"}}), encoding="utf-8")
    intent_berth = tmp / "intent.json"
    intent_berth.write_text(json.dumps({"skill": "intent"}), encoding="utf-8")
    doc = {
        "id": tid, "title": f"testing outcomes only fixture {tid}", "date": "2026-11-30",
        "owner": "codemother", "owning_intention": "cairn/tools/base/intention+why.json",
        "intention": "testing: only outcomes cast", "why": "proof", "traces_to": "Law 4",
        "how": "cast_ticket", "constraints": ["testing: a constraint"], "outcomes": _copy(OUTCOMES),
        "bounds": _copy(BOUNDS), "measured": _copy(MEASURED),
        "node_class": "code-seam", "workflow_and_state": WORKFLOW,
        "watchme": "none, because cairn/tools/base/transitions.py",
        "sorted_berth": str(sorted_berth), "intent_berth": str(intent_berth),
    }
    doc.update(over)
    return {k: v for k, v in doc.items() if v is not None}


def _cast(tickets: Path, doc: dict):
    """(the path written or None, the lacks if refused else None, the files the id holds)."""
    from cairn.tools.base.transitions import CastRefused, cast_ticket
    try:
        p, lacks = cast_ticket(doc, actor="proof-actor", tickets_dir=tickets), None
    except CastRefused as exc:
        p, lacks = None, list(exc.lacks)
    return p, lacks, sorted(x.name for x in tickets.glob(f"{doc['id']}-*"))


def _refused(tickets: Path, tmp: Path, cases, needles) -> list[str]:
    bad = []
    for label, tid, over in cases:
        _, lacks, landed = _cast(tickets, _doc(tmp, tid, **over))
        named = lacks is not None and any(all(n in x for n in needles) for x in lacks)
        if not named or landed:
            bad.append(f"{label}: lacks={lacks} landed={landed}")
    return bad


def tooth_1(tmp: Path, tickets: Path) -> None:
    name = PROVES["d415ab2bcf29"]["1"]
    try:
        cases = [
            ("decisions alone", "d415000a0001",
             {"outcomes": None, "falsifier": _copy(FALSIFIER), "decisions": _copy(DECISIONS)}),
            ("decisions beside outcomes", "d415000a0002", {"decisions": _copy(DECISIONS)}),
        ]
        bad = _refused(tickets, tmp, cases, ("decisions", "9.3.5.1.2.1"))
        check(name, not bad, "; ".join(bad) or "both refused naming decisions and 9.3.5.1.2.1")
    except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
        check(name, False, f"{type(exc).__name__}: {exc}")


def tooth_2(tmp: Path, tickets: Path) -> None:
    name = PROVES["d415ab2bcf29"]["2"]
    try:
        cases = [
            ("outcomes absent (an old falsifier plan)", "d415000b0001",
             {"outcomes": None, "falsifier": _copy(FALSIFIER)}),
            ("outcomes empty", "d415000b0002", {"outcomes": []}),
        ]
        bad = _refused(tickets, tmp, cases, ("outcomes",))
        p, lacks, _ = _cast(tickets, _doc(tmp, "d415000b0003"))
        if p is None:
            bad.append(f"a well-formed outcomes doc was refused: {lacks}")
        check(name, not bad, "; ".join(bad) or "absent and empty refused; outcomes casts")
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def tooth_3(tmp: Path, tickets: Path) -> None:
    name = PROVES["d415ab2bcf29"]["3"]
    try:
        from cairn.tools.base import transitions as T
        p, lacks, _ = _cast(tickets, _doc(tmp, "d415000c0001"))
        got = json.loads(p.read_text(encoding="utf-8")) if p else {}
        unseeded = p is not None and "decisions" not in got
        src = inspect.getsource(T.cast_ticket)
        gone = ("_sorted_builder_check(" not in src and "is not a line" not in src
                and "decisions carries D" not in src)
        check(name, unseeded and gone,
              f"cast={p is not None} lacks={lacks} unseeded={unseeded}; seed and (d3) gone={gone}")
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


RETIRED = ["test_a_cast_seeds_decisions_from_builder_check",
           "test_the_cast_refuses_decisions_a_rehearsal_cannot_read"]
CASTERS = ["test_a_cast_carries_its_berths_to_the_commons", "test_the_census_reads_a_house_cast_by_the_machine_trailer",
           "test_the_cast_refuses_a_plan_that_is_prose", "test_a_ticket_names_its_model",
           "test_a_cast_refuses_another_tickets_sorted_berth", "test_a_bug_that_brings_a_new_proof_is_refused_at_cast",
           "test_a_cast_is_a_commit_by_the_commons_machine", "test_a_bug_ticket_casts_with_the_red_it_fixes"]


def tooth_6() -> None:
    name = PROVES["d415ab2bcf29"]["6"]
    try:
        base = REPO / "cairn" / "tools" / "base"
        left = [str(x.relative_to(REPO)) for r in RETIRED
                for x in (base / "proofs" / f"{r}.py", base / "validations" / f"{r}.json") if x.exists()]
        bare = [c for c in CASTERS
                if '"outcomes"' not in (base / "proofs" / f"{c}.py").read_text(encoding="utf-8")]
        check(name, not left and not bare, f"retired still present={left}; casters naming no outcomes={bare}")
    except Exception as exc:  # noqa: BLE001
        check(name, False, f"{type(exc).__name__}: {exc}")


def main() -> int:
    from cairn.tools.artifact import artifact as A
    from cairn.tools.scratch.scratch import scratch_dir
    tmp = scratch_dir("testing-d415ab2bcf29-outcomes-only-")
    commons = tmp / "CairnCommons"
    tickets = commons / "tickets"
    tickets.mkdir(parents=True)
    beside = REPO.parent / "CairnCommons" / "tickets" / "_charter+why.json"
    charter = beside if beside.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    (tickets / "_charter+why.json").write_bytes(charter.read_bytes())
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": REPO})
    try:
        tooth_1(tmp, tickets)
        tooth_2(tmp, tickets)
        tooth_3(tmp, tickets)
        tooth_6()
    finally:
        A.set_diagnostic_roots(None)
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    for f in FAILURES:
        print(f"  - {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
