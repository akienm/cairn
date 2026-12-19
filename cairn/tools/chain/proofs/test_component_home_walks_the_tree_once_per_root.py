"""Proof for ticket 0efb6a807fcd: component_home answers from one component walk per root.

Measured 2026-12-18: the orient proof test_orient_probes_report_to_the_watch timed out at its
120s budget on 20 runs since 2026-12-13 (trouble orient-probes-proof-times-out-at-its-budget).
A cProfile of floor_earns_its_label.survey_the_berths put 105.3s of 110.6s in
grammar.component_home -> address.component_dir -> address.component_dirs: 5056 lookups, each
a fresh walk of the whole package tree. The tree does not change inside one pass, so where a
component lives is a settled answer re-derived 5056 times (Law 1).

1. clause_1_many_lookups_walk_once: N component_home lookups under one root call
   address.component_dirs once, and each returns the home the walk says;
2. clause_2_forgetting_finds_a_component_written_after_the_walk: a component written after the
   first lookup is found once forget_roster(root) is called (and again after forget_roster()),
   each forgetting costing exactly one new walk — so a stale memo is a red, not invisible;
3. clause_3_refusals_are_answered_every_time: a name two rungs answer to raises
   AmbiguousComponent on every call, and a name no component answers to returns None on every
   call, both from the one walk.

Counts CALLS INTO the walker, not the clock: a timing tooth would read red on a slow box and
green on a fast one holding the identical defect. A scratch package root, so no live tree is
walked.

Run bare:  PYTHONPATH=. python3 cairn/tools/chain/proofs/test_component_home_walks_the_tree_once_per_root.py
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PROVES = {
    "0efb6a807fcd": {
        "1": "clause_1_many_lookups_walk_once",
        "2": "clause_2_forgetting_finds_a_component_written_after_the_walk",
        "3": "clause_3_refusals_are_answered_every_time",
    },
}

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if detail:
        print(f"        {detail[:600]}")
    if not ok:
        FAILURES.append(name)


def _component(root: Path, rel: str) -> None:
    d = root / "cairn" / rel
    d.mkdir(parents=True)
    (d / (d.name + ".py")).write_text("x = 1\n", encoding="utf-8")


def _root() -> Path:
    from cairn.tools.scratch.scratch import scratch_dir
    root = scratch_dir("testing-rex-component-home-")
    for rel in ("tools/alpha", "tools/beta", "devices/delta",
                "tools/orient", "devices/codemother/machines/orient"):
        _component(root, rel)
    return root


class _Counted:
    """Wraps address.component_dirs in this process and counts the walks."""

    def __init__(self):
        from cairn.tools.base import address
        self.address, self.real, self.walks = address, address.component_dirs, 0

    def __enter__(self):
        def counted(*a, **kw):
            self.walks += 1
            return self.real(*a, **kw)
        self.address.component_dirs = counted
        return self

    def __exit__(self, *exc):
        self.address.component_dirs = self.real


def tooth(name: str, fn) -> None:
    try:
        ok, detail = fn()
        check(name, ok, detail)
    except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
        check(name, False, f"{type(exc).__name__}: {exc}")


def one(root: Path):
    from cairn.tools.chain import grammar
    r = str(root)
    grammar.forget_roster(r)
    with _Counted() as c:
        asks = ["alpha", "beta", "delta", "alpha", "nobody", "beta", "delta", "alpha"]
        got = [grammar.component_home(n, r) for n in asks]
    want = ["cairn/tools/alpha", "cairn/tools/beta", "cairn/devices/delta",
            "cairn/tools/alpha", None, "cairn/tools/beta", "cairn/devices/delta",
            "cairn/tools/alpha"]
    return (got == want and c.walks == 1,
            f"{len(asks)} lookups, {c.walks} walks (want 1); got={got}")


def two(root: Path):
    from cairn.tools.chain import grammar
    r = str(root)
    grammar.forget_roster(r)
    with _Counted() as c:
        before = grammar.component_home("gamma", r)
        grammar.component_home("alpha", r)
        _component(root, "tools/gamma")
        grammar.forget_roster(r)
        after_root = [grammar.component_home("gamma", r), grammar.component_home("alpha", r)]
        walks_after_root = c.walks
        _component(root, "machines/epsilon")
        grammar.forget_roster()
        after_all = [grammar.component_home("epsilon", r), grammar.component_home("gamma", r)]
    ok = (before is None
          and after_root == ["cairn/tools/gamma", "cairn/tools/alpha"]
          and after_all == ["cairn/machines/epsilon", "cairn/tools/gamma"]
          and walks_after_root == 2 and c.walks == 3)
    return ok, (f"before={before} after_root={after_root} after_all={after_all} "
                f"walks: {walks_after_root} after forget_roster(root) (want 2), "
                f"{c.walks} after forget_roster() (want 3)")


def three(root: Path):
    from cairn.tools.chain import grammar
    r = str(root)
    grammar.forget_roster(r)
    raised = []
    with _Counted() as c:
        for _ in range(3):
            try:
                grammar.component_home("orient", r)
                raised.append(False)
            except grammar.AmbiguousComponent:
                raised.append(True)
        missing = [grammar.component_home("nobody", r) for _ in range(3)]
    return (raised == [True, True, True] and missing == [None, None, None] and c.walks == 1,
            f"orient raised={raised} nobody={missing} walks={c.walks} (want 1)")


def main() -> int:
    from cairn.tools.chain import grammar
    root = _root()
    k = PROVES["0efb6a807fcd"]
    try:
        tooth(k["1"], lambda: one(root))
        tooth(k["2"], lambda: two(root))
        tooth(k["3"], lambda: three(root))
    finally:
        grammar.forget_roster(str(root))
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    for f in FAILURES:
        print(f"  - {f}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
