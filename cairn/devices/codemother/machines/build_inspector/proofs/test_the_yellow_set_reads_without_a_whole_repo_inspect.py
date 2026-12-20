"""Proof for ticket 3ecc37cfc29a: the yellow set reads alone, without the whole-repo shake.

Measured 2026-12-17: the hourly tier (cairn/devices/tester/tiers.py reseal_yellow) asked codemother's
whole-repo ``inspect`` for one list, its ``yellow``: every sieve over every row, ~854 s CPU inside
the bus process, every hour. Envelope f556b3784b78 (21:00:02 UTC) held codemother's ask thread at
593 s CPU at 21:10, and codemother answered no commons ask from 20:46 to 21:14. The list alone
read in 57.7 s over the same tree.

Fixture (the shape of test_a_component_reads_yellow_until_its_dependents_reseal.py): a scratch
repo with cairn/a, cairn/b and cairn/c. B's proof sealed reaching A, then A resealed, so A waits on
B and B's proof reached a component that moved. C is the same over a stale seal (red).

  1. yellow_set over the scratch census equals inspect()['yellow'] over the same tree, both kinds
     present, and the red component C carries no waits entry;
  2. yellow_set fires no sieve but component_color: with every SIEVES entry but component_color
     replaced by one that raises, it returns the same list, and its reds come through one shake
     of the nest machine narrowed to component_color (outline 9.4.3.3.3).

Clause 3 (codemother's lane answers yellow_set as the direct call does) is a case in
cairn/devices/codemother/proofs/test_codemother_answers_inspect_over_the_bus.py, whose allow-list
tooth requires one case per listed judge.

    bin/cairn test cairn/devices/codemother/machines/build_inspector/proofs/test_the_yellow_set_reads_without_a_whole_repo_inspect.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[6]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"3ecc37cfc29a": {
    "1": "test_the_yellow_set_is_inspects_yellow",
    "2": "test_the_yellow_set_fires_no_sieve_but_component_color"}}


def _seal(comp: Path, stem: str, fingerprint: str, reached: dict | None = None) -> None:
    evidence = {"source_fingerprint": fingerprint}
    if reached is not None:
        evidence["reached"] = reached
    (comp / "validations").mkdir(exist_ok=True)
    (comp / "validations" / f"{stem}.json").write_text(json.dumps([{
        "claim": stem, "caller": "fixture", "date": "2026-12-17T00:00:00", "method": "fixture",
        "verdict": "green", "evidence": evidence, "falsifier": "fixture", "horizon": "fixture"}]),
        encoding="utf-8")


def _component(root: Path, name: str) -> Path:
    c = root / "cairn" / name
    (c / "proofs").mkdir(parents=True)
    (c / "intention+why.json").write_text(json.dumps({"component": name}), encoding="utf-8")
    (c / "proofs" / f"test_{name}.py").write_text(f"# proof {name}\n", encoding="utf-8")
    return c


def _world() -> Path:
    """A and C each reached by a dependent's seal, then resealed; C's own seal then goes stale."""
    from cairn.devices.codemother.machines.build_inspector.inspector import _source_fingerprint
    from cairn.tools.validation_store.validation_store import seal_digest
    root = Path(scratch_dir("testing-3ecc-yellow-"))
    a, b, c = _component(root, "a"), _component(root, "b"), _component(root, "c")
    _seal(a, "test_a", _source_fingerprint(a))
    _seal(c, "test_c", _source_fingerprint(c))
    _seal(b, "test_b", _source_fingerprint(b),
          reached={"cairn/a": seal_digest(str(a)), "cairn/c": seal_digest(str(c))})
    for comp, name in ((a, "a"), (c, "c")):
        (comp / "proofs" / f"test_{name}2.py").write_text(f"# {name} changed\n", encoding="utf-8")
        _seal(comp, f"test_{name}", _source_fingerprint(comp))
        _seal(comp, f"test_{name}2", _source_fingerprint(comp))
    (c / "code.py").write_text("x = 1\n", encoding="utf-8")   # C's seal is stale: red
    return root / "cairn"


def _norm(yellow: list) -> list:
    return sorted(json.dumps(y, sort_keys=True, default=str) for y in yellow)


def test_the_yellow_set_is_inspects_yellow():
    from cairn.devices.codemother.machines.build_inspector.inspector import inspect, yellow_set
    root = _world()
    want = inspect(root=root)["yellow"]
    got = yellow_set(root=root)
    kinds = {y.get("kind") or y.get("method") for y in got}
    assert "component-waits-on-dependents" in kinds and len(kinds) >= 2, (
        f"the fixture does not carry both kinds, so the equality is weaker than claimed: {got}")
    assert _norm(got) == _norm(want), f"yellow_set differs from inspect()['yellow']:\n{got}\n{want}"
    waits = {y["component"] for y in got if y.get("kind") == "component-waits-on-dependents"}
    assert waits == {"a"}, f"expected A alone waiting (C is red, and red wins): {waits}"
    print(f"ok test_the_yellow_set_is_inspects_yellow ({len(got)} entries, kinds {sorted(kinds)})")


def test_the_yellow_set_fires_no_sieve_but_component_color():
    from cairn.devices.codemother.machines.build_inspector import inspector
    root = _world()
    want = inspector.yellow_set(root=root)
    fired = []

    def refuse(name):
        def sieve(*a, **k):
            fired.append(name)
            raise AssertionError(f"yellow_set fired sieve {name}")
        return sieve
    saved = dict(inspector.SIEVES)
    real_shake, shaken = inspector.base_nest.shake, []

    def shake(nest, subjects, fire):
        shaken.append([(band, list(names)) for band, names in nest])
        return real_shake(nest, subjects, fire)
    try:
        for name in saved:
            if name != "component_color":
                inspector.SIEVES[name] = refuse(name)
        inspector.base_nest.shake = shake
        got = inspector.yellow_set(root=root)
    finally:
        inspector.base_nest.shake = real_shake
        inspector.SIEVES.clear()
        inspector.SIEVES.update(saved)
    assert not fired, f"yellow_set fired {fired}"
    # outline 9.4.3.3.3: built with the nest machine, so the reds come through its shake
    assert [names for nest in shaken for _, names in nest] == [["component_color"]], (
        f"the reds did not come through one nest shake narrowed to component_color: {shaken}")
    assert _norm(got) == _norm(want), "the list moved when every other sieve was taken away"
    print(f"ok test_the_yellow_set_fires_no_sieve_but_component_color ({len(saved) - 1} sieves barred)")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
