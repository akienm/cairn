"""Proof for ticket 93d96791abf7: the tester carries no test-tier run.

Akien's regime of 2026-12-21, relayed by the orchestrator: "When we change code, we run that
code's tests. and it's intention's tests. but not everything else"; "anything that has to do with
hourly, we just close". Sibling 363e0c8415aa took the daily and weekly asks off Cairn's list and
rewrote outline 9.4.2.3.7.2-4 to "Retired". With no caller left, the tier verbs, tiers.py and the
proofs that measured only them are code no one runs, and every tester-suite reseal pays for them.
The commit tier (reseal.py) stays.

  1. the tester device's verb table holds none of reseal-yellow, run-every-proof, weekly-run, and
     TesterDevice carries none of their three handlers.
  2. cairn/devices/tester/tiers.py does not exist and importing cairn.devices.tester.tiers raises
     ModuleNotFoundError; the six tier-only proofs and their validations are gone; no tester proof
     left imports tiers; and red_tickets keeps no branch only a tier reached (the "failed" kind
     reseal-yellow raised, the "unmeasured" kind the weekly run raised, and the ticketer's
     ``failed``/``unmeasured``/``orphans`` arguments only the tiers passed).

Reads code and the tree only; runs no tier and writes nothing.

    bin/cairn test cairn/devices/tester/proofs/test_the_tester_carries_no_tier_run.py
"""
from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"93d96791abf7": {
    "1": "test_the_verb_table_carries_no_tier_verb_and_no_tier_handler",
    "2": "test_tiers_and_its_only_proofs_and_branches_are_gone",
}}

# tooth 2 reads every tester proof as text for a tier import (a_proof_declares_what_it_reads_as_text)
SCANS = ["cairn/devices/tester/proofs/*.py"]

TESTER = _REPO_ROOT / "cairn" / "devices" / "tester"
TIER_VERBS = ("reseal-yellow", "run-every-proof", "weekly-run")
TIER_HANDLERS = ("_handle_reseal_yellow", "_handle_run_every_proof", "_handle_weekly_run")
TIER_ONLY = (
    "test_run_every_proof_seals_each_and_tickets_reds",
    "test_the_weekly_run_rehollows_and_runs_this_boxs_proofs",
    "test_one_reseal_yellow_pass_seals_dependencies_before_dependents",
    "test_reseal_yellow_reseals_yellow_and_its_dependents",
    "test_reseal_yellow_names_an_orphan_and_never_aborts_on_one_component",
    "test_a_tier_run_that_raises_after_its_last_component_still_records",
)


def test_the_verb_table_carries_no_tier_verb_and_no_tier_handler():
    from cairn.devices.tester.device import TesterDevice
    verbs = TesterDevice.declared_verbs(TesterDevice.__new__(TesterDevice))
    assert "run" in verbs, f"the fixture read no verb table at all: {sorted(verbs)}"
    held = [v for v in TIER_VERBS if v in verbs]
    assert not held, f"the tester still answers the tier verbs {held}"
    kept = [h for h in TIER_HANDLERS if hasattr(TesterDevice, h)]
    assert not kept, f"TesterDevice still carries the tier handlers {kept}"


def test_tiers_and_its_only_proofs_and_branches_are_gone():
    assert not (TESTER / "tiers.py").exists(), "cairn/devices/tester/tiers.py still exists"
    sys.modules.pop("cairn.devices.tester.tiers", None)
    try:
        importlib.import_module("cairn.devices.tester.tiers")
    except ModuleNotFoundError:
        pass
    else:
        raise AssertionError("importing cairn.devices.tester.tiers did not raise ModuleNotFoundError")
    left = [n for n in TIER_ONLY
            if (TESTER / "proofs" / f"{n}.py").exists() or (TESTER / "validations" / f"{n}.json").exists()]
    assert not left, f"tier-only proofs or their validations still stand: {left}"
    importers = sorted(p.name for p in (TESTER / "proofs").glob("*.py")
                       if p.name != Path(__file__).name
                       and ("tester import tiers" in p.read_text(encoding="utf-8")
                            or "tester.tiers" in p.read_text(encoding="utf-8")))
    assert not importers, f"tester proofs still reach tiers: {importers}"
    from cairn.devices.tester import red_tickets
    importlib.reload(red_tickets)
    params = set(inspect.signature(red_tickets.ticket_what_is_new).parameters)
    tier_args = sorted(params & {"failed", "unmeasured", "orphans"})
    assert not tier_args, f"ticket_what_is_new still takes the tier-only arguments {tier_args}"
    src = (TESTER / "red_tickets.py").read_text(encoding="utf-8")
    for phrase in ("reseal-yellow", "weekly run", '"unmeasured"', '== "failed"'):
        assert phrase not in src, f"red_tickets still carries a tier-only branch: {phrase!r} stands"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
