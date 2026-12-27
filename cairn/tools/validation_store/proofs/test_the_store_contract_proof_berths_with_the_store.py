"""Proof for ticket 452d4e2eb479 — the validation store's contract proof berths with the store.

Measured 2026-12-25: 9319e731c0b7 changed validation_store.py, its close ran only the store's own
proofs, and cairn/devices/tester/proofs/test_validation_store.py went stale-green, because a change
runs the proofs at its own address and the store's contract proof stood in the tester. Measured
2026-12-27 in the build worktree: that file held 21 teeth, 19 of them the store's contract and two
(the closure teeth) the tester's own claim about its runner; moved whole, it reached into
cairn.devices.tester.device three times (RULE 1). So the file splits: the store's teeth stand at the
store's address, the closure teeth stay with the tester (orchestrator, 2026-12-27).

Every tooth reads through the store's own public interface (standing, read_validations,
validations_path_for) and the filesystem. No file text is read, so this proof carries no SCANS.

    bin/cairn test cairn/tools/validation_store/proofs/test_the_store_contract_proof_berths_with_the_store.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from cairn.tools.validation_store import validation_store as vs  # noqa: E402

PROVES = {"452d4e2eb479": {
    "1": "test_the_stores_teeth_stand_sealed_green_at_the_store",
    "2": "test_no_test_validation_store_stands_in_the_tester",
    "3": "test_the_sink_round_trip_tooth_stays_with_the_tester",
    "4": "test_the_closure_teeth_stand_sealed_green_in_the_tester",
}}

STORE_PROOF = "cairn/tools/validation_store/proofs/test_validation_store.py"
OLD_PROOF = "cairn/devices/tester/proofs/test_validation_store.py"
CLOSURE_PROOF = "cairn/devices/tester/proofs/test_the_runner_seals_its_closure.py"
TESTER_PROOF = "cairn/devices/tester/proofs/test_tester.py"

# The 19 teeth that assert the store's contract, and the two that assert the tester's runner.
STORE_TEETH = {
    "test_a_real_validation_round_trips_beside_its_proof",
    "test_a_RERUN_REPLACES_the_standing_record",
    "test_a_drifted_record_is_refused",
    "test_evidence_that_is_not_a_STRUCTURE_is_refused",
    "test_the_NAIVE_overwrite_cannot_land_bytes",
    "test_the_FINGERPRINT_is_what_a_FORCED_write_cannot_fake_and_the_LIMIT_is_asserted_too",
    "test_standing_answers_all_FOUR_outcomes_and_says_which",
    "test_a_CHANGED_verdict_is_ANNOUNCED_before_the_replace_lands",
    "test_an_AGREEING_rerun_announces_NOTHING",
    "test_the_announcement_fires_in_BOTH_directions",
    "test_a_FAILING_announcement_does_not_lose_the_NEW_measurement",
    "test_a_FIXTURE_seal_under_the_TEMP_ROOT_announces_NOTHING",
    "test_NO_SECOND_WRITER_EXISTS_IN_THE_CORPUS",
    "test_EVERY_VALIDATIONS_FILE_IN_THE_CORPUS_HOLDS_EXACTLY_ONE_RECORD",
    "test_an_edit_to_a_file_the_proof_never_IMPORTS_leaves_the_fingerprint_STILL",
    "test_the_CLOSURE_names_only_repo_files_and_always_names_its_own_proof",
    "test_a_file_that_VANISHED_from_the_closure_MOVES_the_digest_rather_than_raising",
    "test_a_closure_that_does_not_name_THIS_proof_is_DISCARDED_not_compared",
    "test_a_PRE_CLOSURE_seal_is_still_re_checked_the_way_it_was_TAKEN",
}
CLOSURE_TEETH = {
    "test_a_proof_OUTSIDE_the_repo_SEALS_no_closure_rather_than_an_EMPTY_one",
    "test_the_RUNNER_actually_REPORTS_a_closure_end_to_end",
}
SINK_TOOTH = "test_run_proof_REQUIRES_a_sink_and_has_no_default_for_it"


def _sealed_teeth(rel: str) -> set[str]:
    """The teeth the standing seal of ``rel`` names green, asserting the seal is proven now."""
    path = REPO / rel
    assert path.is_file(), f"{rel} does not stand"
    st = vs.standing(str(path))
    assert st["proven"], f"{rel} is not in proven-space: {st['why']}"
    records = vs.read_validations(str(path))
    assert len(records) == 1, f"{rel} holds {len(records)} records"
    return set(records[0]["evidence"].get("teeth_green") or [])


def test_the_stores_teeth_stand_sealed_green_at_the_store():
    teeth = _sealed_teeth(STORE_PROOF)
    assert teeth == STORE_TEETH, (
        f"missing {sorted(STORE_TEETH - teeth)}, extra {sorted(teeth - STORE_TEETH)}")
    assert "test_NO_SECOND_WRITER_EXISTS_IN_THE_CORPUS" in teeth  # f9513954f1c1's PROVES tooth
    print(f"{STORE_PROOF}: {len(teeth)} store teeth sealed green")


def test_no_test_validation_store_stands_in_the_tester():
    old_validation = Path(vs.validations_path_for(str(REPO / OLD_PROOF)))
    assert not (REPO / OLD_PROOF).exists(), f"{OLD_PROOF} still stands"
    assert not old_validation.exists(), f"{old_validation} still stands"
    print("nothing named test_validation_store stands in the tester")


def test_the_sink_round_trip_tooth_stays_with_the_tester():
    # Outcome 3, classified 2026-12-27: test_tester.py's tooth asserts run_proof hands back the
    # record it landed, the tester's claim. It stays sealed in the tester, and the store's file
    # does not carry it.
    assert SINK_TOOTH in _sealed_teeth(TESTER_PROOF), f"{SINK_TOOTH} is not sealed in {TESTER_PROOF}"
    assert SINK_TOOTH not in STORE_TEETH
    print(f"{SINK_TOOTH} stays sealed in {TESTER_PROOF}")


def test_the_closure_teeth_stand_sealed_green_in_the_tester():
    teeth = _sealed_teeth(CLOSURE_PROOF)
    assert teeth == CLOSURE_TEETH, (
        f"missing {sorted(CLOSURE_TEETH - teeth)}, extra {sorted(teeth - CLOSURE_TEETH)}")
    print(f"{CLOSURE_PROOF}: the two closure teeth sealed green")


def main() -> int:
    checks = [
        test_the_stores_teeth_stand_sealed_green_at_the_store,
        test_no_test_validation_store_stands_in_the_tester,
        test_the_sink_round_trip_tooth_stays_with_the_tester,
        test_the_closure_teeth_stand_sealed_green_in_the_tester,
    ]
    declared = [k for k in globals() if k.startswith("test_")]
    assert len(checks) == len(declared), f"{len(declared)} declared, {len(checks)} listed"
    failed = 0
    for check in checks:
        try:
            check()
            print(f"  PASS  {check.__name__}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            failed += 1
            print(f"  FAIL  {check.__name__}")
            print(f"        {type(exc).__name__}: {str(exc)[:300]}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
