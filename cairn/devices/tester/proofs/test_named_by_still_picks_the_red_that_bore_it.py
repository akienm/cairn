"""Proof for ticket 38766e251ed4: --named-by still picks the red that bore it.

Ticket a52f0742edda added `cairn test --reseal --named-by <ticket>`. A red seal is re-run when its
tail shares an identifier with the ticket's plan. Its motivating case was measured 2026-12-16: bus
test_serve_returns_after_its_threads read red ~5 h (seal at commit 442da4b93) over a world
d575633a4bc3 had fixed. The red tail and d575's plan share bus_proc_1766394_1713453607.

a52f's own teeth use a made-up token (bus_proc_11_22). Before landing, a52f tightened its rule by
measurement (10+ characters, not a date, not a house word). Nothing yet checks that a further
tightening still picks the real case. This proof replays it. The lines are frozen verbatim from
commit 442da4b93 and from d575's plan as they stood 2026-12-17. The house count is frozen too: the
token stood in 2 of 2014 plans.

1. a red seal carrying the frozen 442da4b93 tail is picked for d575's frozen plan lines, with
   house words drawn from a corpus where the token stands in 2 texts of 2014;
2. the same tail under a green verdict (the seal that followed, b99b95a74, was green) is not
   picked for the same plan.

The seals live in a scratch root; nothing reads the house. Tooth 1 also keys a52f0742edda's
outcome 1, so the hollow reading reverts a52f's build and both teeth red.

    bin/cairn test cairn/devices/tester/proofs/test_named_by_still_picks_the_red_that_bore_it.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# a52f0742edda's outcome 1 (selection by a shared identifier) is what tooth 1 replays on the real case,
# so the hollow reading reverts a52f's reseal.py and both teeth must red without it.
PROVES = {
    "a52f0742edda": {
        "1": "test_the_real_red_is_picked_for_the_plan_that_fixed_it",
    },
    "38766e251ed4": {
        "1": "test_the_real_red_is_picked_for_the_plan_that_fixed_it",
        "2": "test_the_green_that_followed_is_not_picked",
    },
}

_TOKEN = "bus_proc_1766394_1713453607"

# Frozen verbatim: the red seal's evidence at commit 442da4b93 (stdout_tail line, teeth_red).
_RED_STDOUT = ("  FAIL  test_no_bus_table_lacks_an_owner  — AssertionError: 1 ownerless bus "
               "table(s) stand, e.g. ['bus_proc_1766394_1713453607']")
_RED_TEETH = ["test_no_bus_table_lacks_an_owner"]

# Frozen verbatim: the lines of d575633a4bc3's plan carrying the token, as they stood 2026-12-17.
_D575_PLAN = "\n".join([
    "cairn_testing: bus_proc_1766394_1713453607 stood with 0 rows, no cairn_owned row (cairn_owned "
    "there: 9 rows, earliest 2026-11-20 05:37) and no cairn_scratch row; live cairn: 20 "
    "bus_proc_*_delivery tables with owner rows, no parents, no scratch rows, created 2026-10-08 "
    "to 11-05",
    "test_serve_returns_after_its_threads: teeth 1 and 2 green, tooth 3 red naming "
    "bus_proc_1766394_1713453607; after the 21 tables were dropped through store.drop_table, 3/3 green",
])

# Frozen count, measured 2026-12-17 over the live commons: the token stood in 2 of 2014 plans.
_PLANS_TOTAL = 2014
_PLANS_WITH_TOKEN = 2

_STEM = "test_serve_returns_after_its_threads"


def _house(door):
    corpus = [_D575_PLAN] * _PLANS_WITH_TOKEN + ["filler plan text"] * (_PLANS_TOTAL - _PLANS_WITH_TOKEN)
    return door.house_words(corpus)


def _root(tag: str, record: dict) -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    root = Path(scratch_dir(f"named-by-{tag}-"))
    comp = root / "cairn" / "devices" / "cairn" / "machines" / "bus"
    (comp / "proofs").mkdir(parents=True)
    (comp / ("valid" "ations")).mkdir(parents=True)
    (comp / "proofs" / f"{_STEM}.py").write_text("# fixture proof\n")
    (comp / ("valid" "ations") / f"{_STEM}.json").write_text(json.dumps([record]))
    return root


def test_the_real_red_is_picked_for_the_plan_that_fixed_it():
    from cairn.devices.tester import reseal as door
    house = _house(door)
    assert _TOKEN not in house, f"the frozen count made {_TOKEN} a house word"
    root = _root("red", {"verdict": "red", "evidence": {
        "stdout_tail": _RED_STDOUT, "stderr_tail": "", "teeth_red": _RED_TEETH}})
    got = door.reds_named_by(_D575_PLAN, root=root, common=house)
    assert [p.name for p in got] == [f"{_STEM}.py"], (
        f"d575's plan no longer picks the red that bore --named-by: {got}")


def test_the_green_that_followed_is_not_picked():
    from cairn.devices.tester import reseal as door
    root = _root("green", {"verdict": "green", "evidence": {
        "stdout_tail": _RED_STDOUT, "stderr_tail": "", "teeth_red": []}})
    got = door.reds_named_by(_D575_PLAN, root=root, common=_house(door))
    assert got == [], f"a green seal was picked: {got}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402
    raise SystemExit(print_teeth_main(__file__))
