"""Proof: the plan_writes tool reads a ticket plan's writes_to (ticket 1aae1aacbdad).

One tooth, outcome 1: ``of`` is the top-level list then every outcome's, in order, deduped;
``of_outcomes`` is the outcomes' alone; malformed shapes yield nothing rather than raising or
iterating a string by character. The module is imported at call time, so the hollow reading
(the module taken away) reds the tooth instead of breaking the import.
    python3 cairn/tools/plan_writes/proofs/test_plan_writes.py
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {
    "1aae1aacbdad": {
        "1": "test_the_plan_is_the_top_level_then_every_outcome_deduped",
    },
}


def test_the_plan_is_the_top_level_then_every_outcome_deduped():
    pw = importlib.import_module("cairn.tools.plan_writes.plan_writes")
    t = {"writes_to": ["a.py", "b.py"],
         "outcomes": [{"n": 1, "writes_to": ["b.py", "c.py"]},
                      {"n": 2, "writes_to": ["d.py", "c.py"]},
                      {"n": 3}]}
    assert pw.of(t) == ["a.py", "b.py", "c.py", "d.py"], pw.of(t)
    assert pw.of_outcomes(t) == ["b.py", "c.py", "d.py"], pw.of_outcomes(t)
    only_outcomes = {"outcomes": [{"n": 1, "writes_to": ["p.py"]}, {"n": 2, "writes_to": ["q.py"]}]}
    assert pw.of(only_outcomes) == ["p.py", "q.py"], pw.of(only_outcomes)
    assert pw.of({"writes_to": ["x.py"]}) == ["x.py"]
    for bad in (None, "x.py", [], {}, {"writes_to": "p.py"}, {"outcomes": "p.py"},
                {"outcomes": ["p.py", {"writes_to": "q.py"}, {"writes_to": [3, None]}]}):
        assert pw.of(bad) == [], (bad, pw.of(bad))
        assert pw.of_outcomes(bad) == [], (bad, pw.of_outcomes(bad))


def main() -> int:
    failed = 0
    for name in [n for teeth in PROVES.values() for n in teeth.values()]:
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
