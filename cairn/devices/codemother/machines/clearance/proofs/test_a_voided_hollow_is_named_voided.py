"""Proof for ticket 069d417e052d: clearance names a voided hollow reading as voided, not never taken.

Measured 2026-12-08: clearance refused 9157e6a83ff9 and cda2dec497f1 on hollow_evidence_absent
saying "the green on this proof has never been distinguished", although each reading had been
sealed and then voided by a reseal over moved code. The expiry was right (Law 3); the cause it
stated was false (Law 7). Since c1f4737ead44 the validation store's carry writes
``evidence.hollow_voided[T]`` when it drops a reading, and hollow_lacks now reads the cause there.

Teeth, each calling the real hollow_lacks with seal_reader injected (no git, no bus):
  1. a seal carrying hollow_voided[T] -> the detail says voided by a later seal over moved code
     and names the reading fingerprint and the new one;
  2. a seal carrying neither hollow[T] nor hollow_voided[T] -> the detail says none is recorded,
     names no fingerprint, and does not say "never";
  3. with subprocess.run made to raise, both details are unchanged (the cause is read off the
     seal alone);
  4. every detail carries the FIX command.

    python3 cairn/devices/codemother/machines/clearance/proofs/test_a_voided_hollow_is_named_voided.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"069d417e052d": {
    "1": "test_a_voided_reading_is_named_voided_with_its_fingerprints",
    "2": "test_a_seal_with_no_reading_and_no_voiding_never_says_never",
    "3": "test_the_cause_is_read_off_the_seal_without_git",
    "4": "test_every_detail_carries_the_fix_command"}}

T = "aaaaaaaaaaaa"
READ_FP, NEW_FP = "d8a6bd96" * 8, "db4d0e85" * 8
PROOF = "cairn/x/proofs/test_x.py"


def _seal(evidence: dict) -> dict:
    return {"verdict": "green", "evidence": {"source_fingerprint": NEW_FP, **evidence}}


VOIDED = _seal({"hollow_voided": {T: {"seal_fingerprint": READ_FP,
                                      "reading_fingerprint": READ_FP,
                                      "new_fingerprint": NEW_FP}}})
BARE = _seal({})


def _detail(seal: dict) -> str:
    from cairn.devices.codemother.machines.clearance import clearance
    lacks = clearance.hollow_lacks({"id": T, "node_class": "code-seam"}, [PROOF],
                                   repo_root=_REPO_ROOT, seal_reader=lambda p, artifact=False: seal)
    hits = [x for x in lacks if "hollow_evidence_absent" in str(x)]
    assert len(hits) == 1, f"expected one hollow_evidence_absent lack, got {lacks}"
    return str(hits[0])


def test_a_voided_reading_is_named_voided_with_its_fingerprints():
    d = _detail(VOIDED)
    assert "voided by a later seal over moved code" in d, d
    assert READ_FP in d and NEW_FP in d, d
    assert "never" not in d, d


def test_a_seal_with_no_reading_and_no_voiding_never_says_never():
    d = _detail(BARE)
    assert "records no hollow reading" in d and "no voiding" in d, d
    assert "never" not in d, d
    assert READ_FP not in d and "voided by" not in d, d


def test_the_cause_is_read_off_the_seal_without_git():
    want = (_detail(VOIDED), _detail(BARE))
    def _refuse(*a, **k):
        raise AssertionError(f"hollow_lacks ran a subprocess: {a}")
    with mock.patch.object(subprocess, "run", _refuse):
        got = (_detail(VOIDED), _detail(BARE))
    assert got == want, (got, want)


def test_every_detail_carries_the_fix_command():
    for seal in (VOIDED, BARE):
        d = _detail(seal)
        assert f"cairn test --hollow {T} --seal" in d, d


if __name__ == "__main__":
    bad = 0
    for name in PROVES["069d417e052d"].values():
        try:
            globals()[name]()
            print("  PASS ", name)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print("  FAIL ", name, repr(e))
    sys.exit(1 if bad else 0)
