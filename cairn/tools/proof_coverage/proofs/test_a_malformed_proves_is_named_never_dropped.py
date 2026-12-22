"""Teeth for ticket f94c3532a16f: a PROVES that is not {ticket_id: {clause: tooth}} is named
as malformed, in its own words at the coverage check, never read as a proof declaring nothing.

MEASURED 2026-12-19: declared() drops a non-dict PROVES value silently, so ticket 71ff46bd8f47's
flat PROVES {"1", "2", "3"} read at the coverage check as "the proof declares nothing for this
ticket", a lack naming the wrong cause. It surfaced only after red-first was on main and cost a
rung-4 ruling (5599097f6, d5eacd718, 582d8b74f). Coverage that quietly reads zero at a
diagnostic surface is a Law 7 defect.

  1. malformed() names each malformed shape (not a literal, not a dict, a flat value, a clause
     or tooth that is not a string) and returns [] for a well-formed or absent PROVES;
  2. the coverage check over a ticket whose proof is flat reports proves_is_well_formed naming
     the shape, in place of proof_declares_the_ticket;
  3. declared() answers exactly as it does today over the same files.

Every file is a scratch proof file; no house proof is read.

    bin/cairn test cairn/tools/proof_coverage/proofs/test_a_malformed_proves_is_named_never_dropped.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.proof_coverage import proof_coverage as pc  # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "f94c3532a16f": {
        "1": "test_malformed_names_each_shape_and_passes_the_well_formed",
        "2": "test_the_coverage_check_names_a_flat_proves_not_declares_nothing",
        "3": "test_declared_answers_as_it_does_today",
    },
}

BODIES = {
    "not_literal": 'def _make():\n    return {}\n\n\nPROVES = _make()\n',
    "not_dict": 'PROVES = ["fixture01", "1"]\n',
    "flat": 'PROVES = {"1": "test_one", "2": "test_two"}\n',
    "mixed": 'PROVES = {"fixture01": {"1": "test_one"}, "2": "test_two"}\n',
    "clause_not_str": 'PROVES = {"fixture01": {1: "test_one"}}\n',
    "tooth_not_str": 'PROVES = {"fixture01": {"1": 7}}\n',
    "well_formed": 'PROVES = {"fixture01": {"1": "test_one"}}\n',
    "absent": 'VALUE = 2\n',
}


def _files() -> dict[str, Path]:
    root = scratch_dir("testing-f94c-shapes-")
    out = {}
    for name, body in BODIES.items():
        out[name] = root / f"test_{name}.py"
        out[name].write_text(body, encoding="utf-8")
    return out


def test_malformed_names_each_shape_and_passes_the_well_formed():
    f = _files()
    said = {name: pc.malformed(path) for name, path in f.items()}
    assert said["well_formed"] == [] and said["absent"] == [], said
    for name in ("not_literal", "not_dict", "flat", "mixed", "clause_not_str", "tooth_not_str"):
        assert said[name] and all(isinstance(s, str) and s for s in said[name]), \
            f"{name} was not named: {said[name]}"
    assert "literal" in " ".join(said["not_literal"]), said["not_literal"]
    assert "list" in " ".join(said["not_dict"]), said["not_dict"]
    flat = " ".join(said["flat"])
    assert "'1'" in flat and "'2'" in flat, f"a flat PROVES did not name its keys: {flat}"
    mixed = " ".join(said["mixed"])
    assert "'2'" in mixed and "fixture01" not in mixed, f"mixed named the wrong key: {mixed}"
    assert "clause" in " ".join(said["clause_not_str"]), said["clause_not_str"]
    assert "tooth" in " ".join(said["tooth_not_str"]), said["tooth_not_str"]


def _world(proof_body: str):
    tmp = scratch_dir("testing-f94c-world-")
    comp = tmp / "widget"
    (comp / "proofs").mkdir(parents=True)
    (comp / "validations").mkdir(parents=True)
    proof = comp / "proofs" / "test_widget.py"
    proof.write_text(proof_body, encoding="utf-8")
    from cairn.tools.base.validation import source_fingerprint
    record = {"claim": "proof test_widget.py passes", "date": "2026-12-21T00:00:00Z",
              "method": "fixture", "verdict": "green",
              "evidence": {"returncode": 0, "source_fingerprint": source_fingerprint(str(proof)),
                           "teeth_green": ["test_one"], "teeth_red": []},
              "falsifier": "re-run reds", "horizon": "until the code changes"}
    (comp / "validations" / "test_widget.json").write_text(json.dumps([record]), encoding="utf-8")
    journal = tmp / "cairn/fixture/history.json"
    journal.parent.mkdir(parents=True)
    journal.write_text(json.dumps({"entries": [
        {"ticket": "fixture01", "at": "2026-12-21T10:00:00", "direction": "forward",
         "actor": "CC", "to": "BUILDME", "proven_by": str(proof)}]}), encoding="utf-8")
    ticket = {"id": "fixture01", "node_class": "code-seam",
              "workflow_and_state": "code-seam@v2: THINKME -> TICKETME -> BUILDME -> "
                                    "[PROVEME:waiting] -> PROVED",
              "falsifier": {"proves_green": "the fixture is green",
                            "proves_red": "DONE when (1) the widget holds."}}
    roots = {"repo": tmp, "commons": tmp / "CairnCommons", "instance": tmp / ".cairn"}
    return pc.lacks(ticket, repo_root=tmp, roots=roots)


def test_the_coverage_check_names_a_flat_proves_not_declares_nothing():
    found = _world('PROVES = {"1": "test_one"}\nprint("  ok   test_one")\n')
    kinds = [x["kind"] for x in found]
    assert "proves_is_well_formed" in kinds, f"a flat PROVES was not named malformed: {found}"
    assert "proof_declares_the_ticket" not in kinds, f"a flat PROVES read as declaring nothing: {kinds}"
    lack = next(x for x in found if x["kind"] == "proves_is_well_formed")
    assert "'1'" in lack["why"], f"the lack does not name the malformed key: {lack}"
    keyed = [x["kind"] for x in _world('PROVES = {"fixture01": {"1": "test_one"}}\n'
                                       'print("  ok   test_one")\n')]
    assert "proves_is_well_formed" not in keyed, f"a keyed PROVES was named malformed: {keyed}"


def test_declared_answers_as_it_does_today():
    f = _files()
    got = {name: pc.declared(path) for name, path in f.items()}
    assert got == {
        "not_literal": {}, "not_dict": {}, "flat": {},
        "mixed": {"fixture01": {"1": "test_one"}},
        "clause_not_str": {"fixture01": {"1": "test_one"}},
        "tooth_not_str": {"fixture01": {"1": "7"}},
        "well_formed": {"fixture01": {"1": "test_one"}},
        "absent": {},
    }, got


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
