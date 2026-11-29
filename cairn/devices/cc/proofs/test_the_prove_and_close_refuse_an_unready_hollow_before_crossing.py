"""Proof for ticket f4d289446dba — prove.sh and close.sh refuse an unready hollow before any crossing.

Measured 2026-11-29: four tickets (3f544e08a783, 39f238fe4767, 8c829d9b38b8, c64c5b034099) were sent to
FIXME at the PROVED ask, for hollow_nothing_measured (a proofs-only build whose plan's top-level writes_to
did not name its proof, ticket bf1cd5d79805) or hollow_evidence_absent (a proof with no hollow reading).
Both lacks can be read off the records before anything crosses. cairn/devices/cc/scripts/hollow_ready.py
reads them: `seal` before prove.sh's reflection step (exit 7), `proved` before close.sh's cross (exit 6).

Each tooth builds a scratch house and commons: a plan and state under tickets/, a decompose berth
named by the state's chart_claim, and proofs with their validations. The house's scripts/ holds a link
to the real helper, so each script's own check line (found by its 'hollow_ready.py' text) runs as
written, with C set to the scratch house.

    python3 cairn/devices/cc/proofs/test_the_prove_and_close_refuse_an_unready_hollow_before_crossing.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
PROVE, CLOSE, HELPER = SCRIPTS / "prove.sh", SCRIPTS / "close.sh", SCRIPTS / "hollow_ready.py"
_BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"  # ticket f2a3b90c2931

PROVES = {"f4d289446dba": {
    "1": "test_a_proofs_only_build_the_plan_does_not_name_stops_the_prove_with_exit_7",
    "2": "test_a_build_the_plan_names_or_that_writes_source_passes_the_seal_check",
    "3": "test_a_proof_with_no_hollow_reading_stops_the_close_with_exit_6",
    "4": "test_a_proof_whose_reading_stands_passes_the_proved_check",
}}

ID = "f4d2fixture1"
PROOF = "cairn/x/proofs/test_fixture.py"
OTHER = "cairn/x/proofs/test_another_tickets.py"
SOURCE = "cairn/x/x.py"


@contextmanager
def _world(*, decompose: list[str], writes_to: list[str] | None, readings: dict | None = None):
    """A scratch house + commons. ``readings`` maps a proof path to the hollow reading its seal carries
    for ID (the key ABSENT when the value is None); every proof in it declares ID in PROVES, except OTHER."""
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        house, commons = tmp / "cairn", tmp / "CairnCommons"
        link = house / "cairn" / "devices" / "cc" / "scripts" / "hollow_ready.py"
        link.parent.mkdir(parents=True)
        link.symlink_to(HELPER)
        (commons / "tickets").mkdir(parents=True)
        berth = tmp / "decompose.json"
        berth.write_text(json.dumps({"sub_problems": [{"writes_to": decompose}]}), encoding="utf-8")
        plan = {"id": ID, "title": "a fixture", "decisions": [{"n": 1, "writes_to": decompose}],
                "bounds": {"in": decompose + [OTHER], "out": []}}
        if writes_to is not None:
            plan["writes_to"] = writes_to
        (commons / "tickets" / f"{ID}-a-fixture.json").write_text(json.dumps(plan), encoding="utf-8")
        (commons / "tickets" / f"{ID}-a-fixture.state.json").write_text(
            json.dumps({"node_class": "code-seam", "chart_claim": {"decompose_berth": str(berth)}}),
            encoding="utf-8")
        for rel, reading in (readings or {}).items():
            p = house / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            tid = "0ther0ticket" if rel == OTHER else ID
            p.write_text(f'PROVES = {{"{tid}": {{"1": "test_one"}}}}\n', encoding="utf-8")
            v = p.parent.parent / "validations" / (p.stem + ".json")
            v.parent.mkdir(parents=True, exist_ok=True)
            hollow = {} if reading is None else {ID: reading}
            v.write_text(json.dumps([{"verdict": "pass", "evidence": {"hollow": hollow}}]), encoding="utf-8")
        for rel in decompose:
            (house / rel).parent.mkdir(parents=True, exist_ok=True)
            if not (house / rel).exists():
                (house / rel).write_text("# fixture\n", encoding="utf-8")
        yield house, commons


def _helper(house: Path, commons: Path, step: str) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(house / "cairn/devices/cc/scripts/hollow_ready.py"), ID,
                        str(commons), step], cwd=house, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def _check_line(script: Path) -> tuple[str, list[str]]:
    lines = script.read_text(encoding="utf-8").splitlines()
    hits = [ln for ln in lines if "hollow_ready.py" in ln and not ln.lstrip().startswith("#")]
    assert len(hits) == 1, f"{script.name} carries {len(hits)} hollow_ready.py check lines, not 1: {hits}"
    return hits[0], lines


def _script_line(script: Path, house: Path, commons: Path) -> tuple[int, str]:
    line, _ = _check_line(script)
    prog = f'set -u\nC={house.as_posix()}\nCC={commons.as_posix()}\nID={ID}\n{line}\necho CHECK-PASSED\n'
    r = subprocess.run([_BASH, "-c", prog], capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def _before(script: Path, marker: str) -> None:
    line, lines = _check_line(script)
    at = lines.index(line)
    guarded = [i for i, ln in enumerate(lines) if marker in ln and not ln.lstrip().startswith("#")]
    assert guarded, f"{script.name} has no line carrying {marker!r}"
    assert at < guarded[0], (f"{script.name}'s check (line {at + 1}) does not stand before {marker!r} "
                             f"(line {guarded[0] + 1})")


def test_a_proofs_only_build_the_plan_does_not_name_stops_the_prove_with_exit_7():
    for writes_to in (None, []):
        with _world(decompose=[PROOF], writes_to=writes_to) as (house, commons):
            code, out = _helper(house, commons, "seal")
            assert code != 0, f"writes_to={writes_to!r}: the seal check passed a proofs-only build: {out!r}"
            assert PROOF in out and "bf1cd5d79805" in out, f"the refusal names neither the proof nor bf1c: {out!r}"
            code, out = _script_line(PROVE, house, commons)
            assert code == 7 and "CHECK-PASSED" not in out, f"prove.sh's check line exited {code}, not 7: {out!r}"
    _before(PROVE, 'echo "--- reflection"')
    print("a proofs-only build its plan does not name stops prove.sh with exit 7, before the reflection step")


def test_a_build_the_plan_names_or_that_writes_source_passes_the_seal_check():
    for decompose, writes_to in (([PROOF], [PROOF]), ([SOURCE, PROOF], None)):
        with _world(decompose=decompose, writes_to=writes_to) as (house, commons):
            code, out = _helper(house, commons, "seal")
            assert code == 0, f"decompose={decompose} writes_to={writes_to}: refused: {out!r}"
            code, out = _script_line(PROVE, house, commons)
            assert code == 0 and "CHECK-PASSED" in out, f"prove.sh's check line stopped: {code} {out!r}"
    print("a plan-named proofs-only build and a build writing source both pass the seal check")


def test_a_proof_with_no_hollow_reading_stops_the_close_with_exit_6():
    for reading, lack in ((None, "no hollow reading"), ({}, "an empty hollow reading")):
        with _world(decompose=[SOURCE, PROOF], writes_to=None, readings={PROOF: reading}) as (house, commons):
            code, out = _helper(house, commons, "proved")
            assert code != 0, f"reading={reading!r}: the proved check passed: {out!r}"
            assert PROOF in out and lack in out, f"the refusal does not name {PROOF} and {lack!r}: {out!r}"
            code, out = _script_line(CLOSE, house, commons)
            assert code == 6 and "CHECK-PASSED" not in out, f"close.sh's check line exited {code}, not 6: {out!r}"
    _before(CLOSE, "python3 $X cross")
    print("a proof with no or an empty hollow reading stops close.sh with exit 6, before the cross")


def test_a_proof_whose_reading_stands_passes_the_proved_check():
    for reading in ({SOURCE: ["test_one"]}, {PROOF: {"approved": "plan"}}):
        # OTHER is plan-named but declares another ticket in PROVES and carries no reading: not this ticket's
        with _world(decompose=[SOURCE, PROOF], writes_to=None,
                    readings={PROOF: reading, OTHER: None}) as (house, commons):
            code, out = _helper(house, commons, "proved")
            assert code == 0, f"reading={reading!r}: refused: {out!r}"
            code, out = _script_line(CLOSE, house, commons)
            assert code == 0 and "CHECK-PASSED" in out, f"close.sh's check line stopped: {code} {out!r}"
    print("a measured reading and an approved reading both pass; another ticket's proof is not read")


def main() -> int:
    bad = 0
    for name in PROVES["f4d289446dba"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            bad += 1
            print(f"  FAIL  {name}\n        {type(exc).__name__}: {str(exc)[:400]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
