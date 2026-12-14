"""Proof: the PROVED gate reads the sealed hollow verdict (ticket cc2aa2dbd259).

Measured 2026-12-13 on c811a8b1b8c7: the hollow run returned RED (token.py named by the
decompose berth and never written), yet ``clearance.hollow_lacks`` returned [] because it read
only the per-file map, where every measured file had redded a tooth. Since af696cbaa7b8 the
tester seals the run's ``verdict`` and ``reasons`` in ``evidence.hollow_anchor[<ticket>]``,
beside the reading. This rung reads them:

  1. c811's own seal shape with a red verdict -> a ``hollow_verdict_red`` lack naming token.py.
  2. an ``unplanned:`` reason -> a ``hollow_verdict_red`` lack naming that file.
  3. a green verdict over a reading where every file redded a tooth -> [] (unchanged).
  4. a reading with no verdict at all -> ``hollow_verdict_legacy``, "legacy: no verdict" — the
     named third state, never read as covered.

The fake ``seal_reader`` hands hollow_lacks the seal directly, so this measures the rung and
nothing else (RULE 1). ``hollow_lacks`` is resolved at call time so reverting clearance.py
reds a tooth instead of breaking the import.
    python3 cairn/devices/codemother/machines/clearance/proofs/test_the_gate_reads_the_sealed_hollow_verdict.py
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "cc2aa2dbd259": {
        "1": "test_c811s_red_seal_names_the_unwritten_file",
        "2": "test_an_unplanned_reason_names_its_file",
        "3": "test_a_green_verdict_over_a_covered_reading_is_clean",
        "4": "test_a_verdictless_seal_is_legacy_and_cannot_cross",
    },
}

_TID = "c811a8b1b8c7"
_PROOF = "cairn/devices/cairn/proofs/test_cairns_list_asks_the_tester_for_each_tier.py"
_TOKEN = "cairn/devices/cairn/machines/sleep_cycle/token.py"
# c811's reading as it stands sealed on akiendelllinux, 2026-12-14.
_READING = {
    "cairn/devices/cairn/0/schedule.json":
        ["test_the_list_sends_the_hourly_and_weekly_asks_once_without_holding_the_pulse"],
    "cairn/devices/cairn/device.py":
        ["test_a_refused_or_bounced_ask_is_raised_and_never_reads_as_done",
         "test_sleep_on_the_list_sends_the_daily_ask_once_inside_cairns_own_sleep",
         "test_the_list_sends_the_hourly_and_weekly_asks_once_without_holding_the_pulse"],
}
_ANCHOR = {"anchor_rule": "journal", "anchor_journal": "9498bda5d81f9ff7b79d69b7b92cd5e847ae855f",
           "anchor_first_build": "091c53401dae874e647cbb06f9fa3447e9a339ee",
           "commit": "9498bda5d81f9ff7b79d69b7b92cd5e847ae855f"}
_UNWRITTEN = (f"unwritten: {_TOKEN} is byte-identical at the pre-build commit — the decompose berth "
              "names it as written by this build and the build did not write it (a finding "
              "against the chart's writes_to, not against the proof)")


def _lacks(reading, anchor) -> list[dict]:
    clearance = importlib.import_module("cairn.devices.codemother.machines.clearance.clearance")
    evidence = {"hollow": {_TID: reading}}
    if anchor is not None:
        evidence["hollow_anchor"] = {_TID: anchor}

    def seal_reader(path, artifact=False):
        return {"evidence": evidence}

    return clearance.hollow_lacks({"id": _TID, "node_class": "code-seam"}, [_PROOF],
                                  repo_root=_REPO_ROOT, seal_reader=seal_reader)


def _one(lacks, kind) -> dict:
    hits = [l for l in lacks if l["kind"] == kind]
    assert len(hits) == 1, (kind, lacks)
    return hits[0]


def test_c811s_red_seal_names_the_unwritten_file():
    lacks = _lacks(_READING, {**_ANCHOR, "verdict": "red", "reasons": [_UNWRITTEN]})
    lack = _one(lacks, "hollow_verdict_red")
    assert lack["values"]["files"] == [_TOKEN], lack
    assert lack["values"]["reasons"] == [_UNWRITTEN], lack
    assert "--hollow " + _TID in lack["why"], lack


def test_an_unplanned_reason_names_its_file():
    f = "cairn/devices/cairn/machines/sleep_cycle/idle.py"
    why = (f"unplanned: {f} was changed by build commit 0123456789ab but the decompose berth's "
           "writes_to does not name it, so nothing here reverts it and nothing measures it")
    lack = _one(_lacks(_READING, {**_ANCHOR, "verdict": "red", "reasons": [why]}),
                "hollow_verdict_red")
    assert lack["values"]["files"] == [f], lack
    assert lack["values"]["reasons"] == [why], lack


def test_a_green_verdict_over_a_covered_reading_is_clean():
    assert _lacks(_READING, {**_ANCHOR, "verdict": "green", "reasons": []}) == []


def test_a_verdictless_seal_is_legacy_and_cannot_cross():
    for anchor in (_ANCHOR, None):
        lack = _one(_lacks(_READING, anchor), "hollow_verdict_legacy")
        assert "legacy: no verdict" in lack["why"], lack
        assert "--hollow " + _TID in lack["why"], lack


def main() -> int:
    failed = 0
    for name in PROVES["cc2aa2dbd259"].values():
        try:
            globals()[name]()
            print(f"  ok   {name}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print("GREEN" if not failed else f"RED ({failed} failed)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
