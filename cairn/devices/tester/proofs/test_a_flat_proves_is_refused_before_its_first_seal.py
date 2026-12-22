"""Teeth for ticket 395b97633146: a proof whose PROVES is not {ticket_id: {clause: tooth}} is
refused at the commit-tier reseal, before its first seal, so no ladder opens over the wrong shape.

MEASURED on 71ff46bd8f47 (2026-12-18/19): red-first 5599097f6 sealed a proof with a flat PROVES
{"1", "2", "3"}. proof_coverage.declared() drops a non-dict value silently, so the proof read as
declaring nothing, and the coverage check refused it only after red-first was on main. The re-key
d5eacd718 moved the proof's bytes under the ladder the red seal had opened, the build reseal
refused at rung 4, and the orchestrator had to rule on the diff (582d8b74f). Caught at the
commit, a wrong shape costs one edit; caught after the red seal, it costs a ruling.

The pre-commit hook runs the reseal with `|| true` on purpose (cairn/devices/tester/hooks/
pre-commit: "WHY THE RESEAL NEVER BLOCKS"), so the refusal does not stop the commit. What it
stops is the seal: no seal is written, so no ladder opens, and the re-key that follows is a first
seal at rung 1, not a rung-4 ruling. The command still exits non-zero and prints the shape.

Every tooth runs over a SCRATCH component, so the validations read and written are its own. The
tester is faked and sinks through the real store door, on the pattern of
test_a_reseal_names_the_tickets_whose_hollow_it_voids.py.

  1. a staged proof with a flat PROVES is refused: the refusal names the proof and the
     {ticket_id: {clause: tooth}} shape, the tester never runs it, and no seal is written;
  2. a staged proof keyed by ticket seals exactly as before: it runs once and its first seal lands;
  3. proof_coverage.declared() answers as it does today over both: {} for the flat one, the
     ticket's clauses for the keyed one.

    bin/cairn test cairn/devices/tester/proofs/test_a_flat_proves_is_refused_before_its_first_seal.py
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.validation_store.validation_store import (  # noqa: E402
    persist_validation, read_validations, source_fingerprint,
)
from cairn.tools.proof_coverage.proof_coverage import declared, print_teeth_main  # noqa: E402

PROVES = {
    "395b97633146": {
        "1": "test_a_flat_proves_is_refused_and_writes_no_seal",
        "2": "test_a_keyed_proves_seals_as_before",
        "3": "test_declared_answers_as_it_does_today",
    },
}

TID = "395bf1x70001"   # a scratch ticket id: never a real ticket's

FLAT = ('"""testing: a proof whose PROVES is flat."""\n'
        'PROVES = {"1": "test_one", "2": "test_two"}\n\n\n'
        'def test_one():\n    assert True\n\n\n'
        'def test_two():\n    assert True\n')
KEYED = ('"""testing: a proof whose PROVES is keyed by ticket."""\n'
         f'PROVES = {{"{TID}": {{"1": "test_one", "2": "test_two"}}}}\n\n\n'
         'def test_one():\n    assert True\n\n\n'
         'def test_two():\n    assert True\n')


def _component(tag: str, body: str) -> Path:
    root = scratch_dir(f"testing-395b-{tag}-") / "widget"
    (root / "proofs").mkdir(parents=True)
    (root / "code.py").write_text("VALUE = 2\n", encoding="utf-8")
    proof = root / "proofs" / "test_widget.py"
    proof.write_text(body, encoding="utf-8")
    return proof


def _record(proof: Path) -> dict:
    return {"claim": f"{proof.name} passes", "caller": "the faked seal run",
            "date": datetime.now().isoformat(timespec="seconds"), "method": "fixture",
            "verdict": "green",
            "evidence": {"source_fingerprint": source_fingerprint(str(proof)), "returncode": 0,
                         "seal": {"verdict": "open"}},
            "falsifier": "the proof exits non-zero", "horizon": "until the proof changes"}


class _Tester:
    def __init__(self):
        self.ran = []

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        self.ran.append(str(proof_path))
        record = _record(Path(proof_path))
        if sink == "validations":
            persist_validation(record, proof_path=str(proof_path))
        return record


class _Raiser:
    def raise_trouble(self, identity, *, why, detail=None):
        pass

    def clear_trouble(self, identity, *, by, what_changed):
        pass


def test_a_flat_proves_is_refused_and_writes_no_seal():
    from cairn.devices.tester.reseal import reseal_all
    proof = _component("flat", FLAT)
    tester = _Tester()
    outcome = reseal_all([proof], tester=tester, raiser=_Raiser())
    refusals = outcome["refusals"]
    assert len(refusals) == 1, f"a flat PROVES was not refused: {outcome}"
    text = refusals[0]["refusal"]
    assert "test_widget.py" in refusals[0]["proof"] and "test_widget.py" in text, \
        f"the refusal does not name the proof: {refusals[0]}"
    assert "{ticket_id: {clause: tooth}}" in text, f"the refusal does not name the shape: {text}"
    assert tester.ran == [], f"the flat proof ran before it was refused: {tester.ran}"
    assert read_validations(str(proof)) == [], "a seal was written over a flat PROVES"
    assert outcome["results"] == [], f"a refused proof carried a result: {outcome['results']}"


def test_a_keyed_proves_seals_as_before():
    from cairn.devices.tester.reseal import reseal_all
    proof = _component("keyed", KEYED)
    tester = _Tester()
    outcome = reseal_all([proof], tester=tester, raiser=_Raiser())
    assert outcome["refusals"] == [], f"a keyed PROVES was refused: {outcome['refusals']}"
    assert tester.ran == [str(proof.resolve())] or tester.ran == [str(proof)], \
        f"the keyed proof did not run once: {tester.ran}"
    assert [r["outcome"] for r in outcome["results"]] == ["sealed"], outcome["results"]
    assert read_validations(str(proof)), "the keyed proof's first seal did not land"


def test_declared_answers_as_it_does_today():
    assert declared(_component("decl-flat", FLAT)) == {}, "declared() changed its answer for a flat PROVES"
    assert declared(_component("decl-keyed", KEYED)) == {TID: {"1": "test_one", "2": "test_two"}}, \
        "declared() changed its answer for a keyed PROVES"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
