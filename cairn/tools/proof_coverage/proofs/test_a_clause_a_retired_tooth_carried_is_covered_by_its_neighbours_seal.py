"""Teeth for ticket 7d2c7178ee9f, clause 7 — a clause a retired tooth carried is covered by the
seals of the neighbours its retire record names (outline 9.4.2.3.2.3; 1.3.7.1.1.1).

Charter: cairn/tools/proof_coverage/intention+why.json
Run: python3 cairn/tools/proof_coverage/proofs/test_a_clause_a_retired_tooth_carried_is_covered_by_its_neighbours_seal.py

When ``cairn codemother retire --tooth <proof>::<tooth> --to <neighbour>`` retires a tooth that
another ticket's PROVES cited, that ticket's clause loses its declared tooth. The record names the
(ticket, clause) and the neighbour proofs whose seals now stand for it, so proof_coverage reads the
clause as covered exactly while each neighbour's latest seal is green and its fingerprint current.

The fixture world: a proof declaring clauses 1 and 2 of fixture01 (clause 3's tooth was retired),
sealed green; a neighbour proof, sealed; the journal naming the first as proven_by; and, in the
commons, the retire record re-pointing (fixture01, 3) to the neighbour. One tooth, each reading:
  - no record: clause 3 is ``clause_declared``, as before this ticket;
  - the record and a green, current neighbour seal: covered, no lack;
  - an older record pointing elsewhere does not outrank the newest;
  - the neighbour's seal red, its fingerprint stale, or the neighbour gone from disk: one
    ``clause_repointed_to_an_unsealed_neighbour``, naming the neighbour.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT))

PROVES = {
    "7d2c7178ee9f": {
        "7": "test_a_clause_a_retired_tooth_carried_is_covered_by_its_neighbours_seal",
    },
}

TID = "fixture01"
FALSIFIER = "DONE when (1) a holds (2) b holds (3) c holds."


def _ticket() -> dict:
    return {"id": TID, "node_class": "code-seam",
            "workflow_and_state": "code-seam@v2: THINKME -> TICKETME -> BUILDME -> "
                                  "[PROVEME:waiting] -> PROVED",
            "falsifier": {"proves_green": "the fixture is green", "proves_red": FALSIFIER}}


def _seal(proof: Path, teeth: list[str], verdict: str = "green") -> None:
    from cairn.tools.base.validation import source_fingerprint
    record = {"claim": f"proof {proof.name} passes", "date": "2026-12-03T00:00:00Z",
              "method": "ran the proof as a subprocess", "verdict": verdict,
              "evidence": {"returncode": 0 if verdict == "green" else 1,
                           "source_fingerprint": source_fingerprint(str(proof)),
                           "teeth_green": teeth if verdict == "green" else [],
                           "teeth_red": [] if verdict == "green" else teeth},
              "falsifier": "re-run reds", "horizon": "until the code changes"}
    v = proof.parent.parent / "validations" / (proof.stem + ".json")
    v.parent.mkdir(parents=True, exist_ok=True)
    v.write_text(json.dumps([record], indent=2), encoding="utf-8")


def _world(tmp: Path) -> tuple[Path, Path, dict]:
    widget, near = tmp / "widget", tmp / "neighbour"
    (widget / "proofs").mkdir(parents=True)
    (near / "proofs").mkdir(parents=True)
    proof = widget / "proofs" / "test_widget.py"
    proof.write_text('PROVES = {"fixture01": {"1": "test_a", "2": "test_b"}}\n'
                     'print("  ok   test_a")\nprint("  ok   test_b")\n', encoding="utf-8")
    _seal(proof, ["test_a", "test_b"])
    neighbour = near / "proofs" / "test_near.py"
    neighbour.write_text('PROVES = {"other0000001": {"1": "test_n"}}\nprint("  ok   test_n")\n',
                         encoding="utf-8")
    _seal(neighbour, ["test_n"])
    journal = tmp / "cairn" / "fixture" / "history.json"
    journal.parent.mkdir(parents=True)
    journal.write_text(json.dumps({"entries": [
        {"ticket": TID, "at": "2026-12-03T10:00:00", "direction": "forward",
         "actor": "CC", "to": "BUILDME", "proven_by": str(proof)}]}, indent=2), encoding="utf-8")
    roots = {"repo": tmp, "commons": tmp / "CairnCommons", "instance": tmp / ".cairn"}
    (tmp / "CairnCommons").mkdir()
    return proof, neighbour, roots


def _record(roots: dict, stamp: str, neighbours: list[str]) -> None:
    d = Path(roots["commons"]) / "measurements" / "retire"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"aaaaaaaaaaaa-{stamp}.json").write_text(json.dumps({
        "ticket": "aaaaaaaaaaaa", "mode": "tooth", "callers": [],
        "repoints": [{"ticket": TID, "clause": "3", "tooth": "widget/proofs/test_old.py::test_c",
                      "neighbours": neighbours}]}), encoding="utf-8")


def _found(tmp: Path, roots: dict) -> list[tuple[str, str | None, str | None]]:
    from cairn.tools import proof_coverage as pc
    return [(f["kind"], f["values"].get("clause"), f["values"].get("proof"))
            for f in pc.lacks(_ticket(), repo_root=tmp, roots=roots)]


def test_a_clause_a_retired_tooth_carried_is_covered_by_its_neighbours_seal():
    from cairn.tools.scratch.scratch import scratch_dir
    tmp = scratch_dir("retired-tooth-")
    _, neighbour, roots = _world(tmp)
    rel = neighbour.relative_to(tmp).as_posix()

    got = _found(tmp, roots)
    assert [(k, c) for k, c, _ in got] == [("clause_declared", "3")], got

    _record(roots, "20261201T000000000000Z", ["neighbour/proofs/test_gone.py"])
    _record(roots, "20261202T000000000000Z", [rel])
    assert _found(tmp, roots) == [], "the newest record's green, current neighbour covers clause 3"

    _seal(neighbour, ["test_n"], verdict="red")
    got = _found(tmp, roots)
    assert got == [("clause_repointed_to_an_unsealed_neighbour", "3", rel)], got

    _seal(neighbour, ["test_n"])
    neighbour.write_text(neighbour.read_text(encoding="utf-8") + "# moved\n", encoding="utf-8")
    got = _found(tmp, roots)
    assert got == [("clause_repointed_to_an_unsealed_neighbour", "3", rel)], got

    neighbour.unlink()
    got = _found(tmp, roots)
    assert got == [("clause_repointed_to_an_unsealed_neighbour", "3", rel)], got


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
