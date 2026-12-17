"""Proof for ticket 4df5829e57b8 — a run whose teeth are all unmeasured writes no red seal: it seals OWED.

Measured 2026-12-17 on akiendelllinux: cairn/devices/system_rackmount/tools/windowless_bash/validations/
test_the_windowless_bash_opens_no_console.json was sealed red at 01:55 with returncode 0, no tooth green, and
every tooth printed '  UNMEASURED  <tooth>: not a Windows box'. The zero-teeth rule (77f15efd5a96) turned the
exit 0 red, and unran_only (64ae0df3f1f3) read only 'FAIL ... UNRAN' lines, so a Windows-only proof counted
red in a Linux host's tally. Outline 9.4.8.1: a tooth this host cannot run reads not-run, never red. And
(the orchestrator for Akien, 2026-12-17, Law 7) a proof nobody ran must never read as one that passed either:
the seal records "unmeasured here, owed by a host that can", and the tallies count it apart.

Each seal tooth runs the REAL tester over a fixture proof under a scratch root, through BOTH doors (run_proof
--seal and reseal), and reads the validations file. The UNMEASURED is printed by the fixture, so it runs on
any host.

  1. exit 0, no green tooth, every named tooth UNMEASURED: both doors seal verdict 'owed', naming this host
     and each tooth with its reason; reseal returns outcome 'owed'.
  2. the cairn test tally counts an owed proof in its own column, in neither green nor red; the nightly
     tier's reply and its run-every-proof record carry the owed count, and red stays empty.
  3. exit 0 and no tooth printed at all: red is still written (77f15efd5a96 stands).
  4. exit non-zero with UNMEASURED lines and no FAIL line: red is still written.

    bin/cairn test cairn/devices/tester/proofs/test_a_run_whose_teeth_are_all_unmeasured_writes_no_red_seal.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.system_rackmount.tools.host import host  # the system device names the box (5ccc7f05c932)

PROVES = {"4df5829e57b8": {
    "1": "test_an_all_unmeasured_run_seals_owed_by_name",
    "2": "test_the_tallies_count_owed_apart_from_green_and_red",
    "3": "test_a_run_naming_no_tooth_still_writes_red",
    "4": "test_a_crashed_run_with_unmeasured_lines_still_writes_red",
}}

_UNMEASURED = ("print('  UNMEASURED  tooth_a: not a Windows box: the shim is a Windows executable')\n"
               "print('  UNMEASURED  tooth_b  — no Git Bash here')\n"
               "print('0 passed, 0 failed, 2 unmeasured')\n")
_SILENT = "print('nothing to say')\n"
_CRASHED = ("print('  UNMEASURED  tooth_a: not a Windows box')\n"
            "raise RuntimeError('the rig fell over')\n")
_GREEN = "print('  ok   tooth_a')\nprint('  ok   tooth_b')\n"


class _Raiser:
    def raise_trouble(self, identity, *, why, detail=None):
        pass

    def clear_trouble(self, identity, *, by, what_changed):
        pass


def _fixture(body: str) -> tuple[Path, Path]:
    """A scratch component holding a proof with a green seal, its closure moved so the seal is stale."""
    from cairn.tools.scratch.scratch import scratch_dir
    from cairn.tools.validation_store.validation_store import (
        persist_validation, source_fingerprint, validations_path_for)
    root = scratch_dir("testing-4df5829e57b8-") / "widget"
    (root / "proofs").mkdir(parents=True)
    code = root / "code.py"
    code.write_text("VALUE = 1\n", encoding="utf-8")
    proof = root / "proofs" / "test_hostbound.py"
    proof.write_text(_GREEN, encoding="utf-8")
    persist_validation({
        "claim": f"{proof.name} passes", "caller": "4df5829e57b8 fixture (the host's seal)",
        "date": datetime.now().isoformat(timespec="seconds"),
        "method": "ran the proof as a subprocess and read its exit code", "verdict": "green",
        "evidence": {"source_fingerprint": source_fingerprint(str(proof)), "returncode": 0,
                     "teeth_green": ["tooth_a", "tooth_b"], "teeth_red": []},
        "falsifier": "the proof exits non-zero, or the fingerprint of the code it proves moves",
        "horizon": "valid until the proof file or the code it proves changes",
    }, proof_path=str(proof))
    code.write_text("VALUE = 2\n", encoding="utf-8")
    proof.write_text(body, encoding="utf-8")
    return proof, Path(validations_path_for(str(proof)))


def _run_proof_door(proof: Path) -> None:
    from cairn.devices.tester.device import TesterDevice
    TesterDevice().run_proof(proof, sink="validations", caller="4df5829e57b8 clause", isolation="none",
                             scratch_sweep={"dropped": 0, "tables": []})


def _reseal_door(proof: Path) -> dict:
    from cairn.devices.tester.device import TesterDevice
    from cairn.devices.tester.reseal import reseal
    return reseal(proof, tester=TesterDevice(), raiser=_Raiser())


def _last(val: Path) -> dict:
    return json.loads(val.read_text(encoding="utf-8"))[-1]


def test_an_all_unmeasured_run_seals_owed_by_name():
    for door in ("run_proof", "reseal"):
        proof, val = _fixture(_UNMEASURED)
        out = _run_proof_door(proof) if door == "run_proof" else _reseal_door(proof)
        seal = _last(val)
        assert seal["verdict"] == "owed", f"{door}: an all-UNMEASURED run sealed {seal['verdict']!r}, not 'owed'"
        ev = seal["evidence"]
        owed = ev.get("owed_teeth") or {}
        assert set(owed) == {"tooth_a", "tooth_b"}, f"{door}: the owed teeth read {owed!r}"
        assert "not a Windows box" in owed["tooth_a"] and "no Git Bash here" in owed["tooth_b"], (
            f"{door}: the owed teeth lost their reasons: {owed!r}")
        here = ev.get("unmeasured_on") or {}
        assert here.get("host") == host.host_name(), f"{door}: the seal names host {here!r}"
        if door == "reseal":
            assert out.get("outcome") == "owed", f"reseal reported {out.get('outcome')!r}, not 'owed'"


def test_the_tallies_count_owed_apart_from_green_and_red():
    from cairn.devices.tester.cli import tally_line
    line = tally_line(3, 1, 0, 0, 1)
    assert "1 green · 1 red · 1 owed" in line, f"the cairn test tally read {line!r}"
    from cairn.devices.tester import tiers
    from cairn.devices.tester.device import TesterDevice
    proof, val = _fixture(_UNMEASURED)
    repo, home = proof.parents[2], proof.parents[2] / "home"
    home.mkdir()
    reply = tiers._run([proof], repo, tester=TesterDevice(), raiser=_Raiser(),
                       ticketer=lambda *a, **k: None, home=home, commit=False, timeout=120,
                       trouble_root=None, rerun_proven=False, scan_orphans=False,
                       label="testing-4df5829e57b8", record="run-every-proof.jsonl")
    assert reply.get("owed") == ["widget/proofs/test_hostbound.py"], f"the nightly reply's owed: {reply.get('owed')!r}"
    assert reply.get("red") == [], f"the owed proof counted red in the nightly reply: {reply.get('red')!r}"
    rec = json.loads((home / "run-every-proof.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert rec.get("owed") == 1 and rec.get("red") == 0, f"the nightly record read {rec!r}"


def test_a_run_naming_no_tooth_still_writes_red():
    for door in ("run_proof", "reseal"):
        proof, val = _fixture(_SILENT)
        _run_proof_door(proof) if door == "run_proof" else _reseal_door(proof)
        assert _last(val)["verdict"] == "red", f"{door}: an exit 0 naming no tooth did not write red"


def test_a_crashed_run_with_unmeasured_lines_still_writes_red():
    for door in ("run_proof", "reseal"):
        proof, val = _fixture(_CRASHED)
        _run_proof_door(proof) if door == "run_proof" else _reseal_door(proof)
        assert _last(val)["verdict"] == "red", f"{door}: a non-zero run with only UNMEASURED lines did not write red"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
