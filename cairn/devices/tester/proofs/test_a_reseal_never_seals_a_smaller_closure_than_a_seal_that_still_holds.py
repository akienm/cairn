"""A green reseal never seals a smaller closure than the seal it replaces while that seal holds
(ticket 4a2ea166a202, precedent 71ff46bd8f47).

MEASURED 2026-12-20: cairn/tools/base test_console_pane sealed a 14-file closure in 11 of its last
12 seals; at 2026-12-19T17:39 it read cairn/tools/base/scheduler.py too (15), at 00:26 it did not
(14), with no code moved. Each flip moved base's seal_digest, and 694 seals in 80 components that
reached base read stale: the hourly tier resealed all 80 for a closure that varied, not for code.

The fixture is THIS FILE run with ``CAIRN_UNION_FIXTURE`` set: with ``CAIRN_UNION_LOAD=1`` it loads
cairn/devices/tester/scratch_sweep.py (a tester leaf with no cairn imports) by path, otherwise it
loads nothing; it exits green either way. The tester seals it through ``TesterDevice().run_proof``
(sink none), and the seal it replaces is handed to the run through ``device._standing_seal``.

  1. resealed by a run that did not read M while a seal that read M still holds, the new seal keeps
     M in its closure and the same source_fingerprint;
  2. so a component's seal_digest is the same over the second seal as over the first;
  3. when the replaced seal no longer holds (its fingerprint does not recompute: a file it measured
     changed), the reseal seals only what this run read: the union never outlives a code change.

    bin/cairn test cairn/devices/tester/proofs/test_a_reseal_never_seals_a_smaller_closure_than_a_seal_that_still_holds.py
"""

from __future__ import annotations

import os
import sys

_FIXTURE_ENV, _LOAD_ENV = "CAIRN_UNION_FIXTURE", "CAIRN_UNION_LOAD"

if os.environ.get(_FIXTURE_ENV) == "1":
    if os.environ.get(_LOAD_ENV) == "1":
        import importlib.util
        from pathlib import Path
        _leaf = Path(__file__).resolve().parents[1] / "scratch_sweep.py"
        _spec = importlib.util.spec_from_file_location("tester_leaf_for_the_union", _leaf)
        _spec.loader.exec_module(importlib.util.module_from_spec(_spec))
    print("  ok   test_the_fixture_ran")
    raise SystemExit(0)

import json  # noqa: E402
from pathlib import Path  # noqa: E402

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"4a2ea166a202": {
    "1": "test_a_reseal_that_read_less_keeps_the_holding_closure",
    "2": "test_the_components_seal_digest_does_not_move",
    "3": "test_a_seal_that_no_longer_holds_is_not_unioned"}}

_SELF = Path(__file__).resolve()
_LEAF = "cairn/devices/tester/scratch_sweep.py"
_RUNS: dict = {}


def _run(load: bool, prior: dict | None) -> dict:
    from cairn.devices.tester import device as D
    saved = {k: os.environ.get(k) for k in (_FIXTURE_ENV, _LOAD_ENV)}
    # getattr, never D._standing_seal: a build with no such seam must fail these teeth for their
    # named reasons (the closure shrank, the digest moved), not on an AttributeError.
    saved_standing = getattr(D, "_standing_seal", None)
    os.environ[_FIXTURE_ENV] = "1"
    os.environ[_LOAD_ENV] = "1" if load else "0"
    D._standing_seal = lambda proof_path: prior
    try:
        record = D.TesterDevice().run_proof(_SELF, sink="none", isolation="none")
    finally:
        if saved_standing is None:
            del D._standing_seal
        else:
            D._standing_seal = saved_standing
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    assert record["verdict"] == "green", record["evidence"].get("stderr_tail")
    assert isinstance(record["evidence"].get("fingerprint_closure"), list), \
        record["evidence"].get("fingerprint_closure_absent")
    return record


def _first() -> dict:
    if "first" not in _RUNS:
        first = _run(load=True, prior=None)
        assert _LEAF in first["evidence"]["fingerprint_closure"], "the fixture's first run did not read M"
        bare = _run(load=False, prior=None)
        assert _LEAF not in bare["evidence"]["fingerprint_closure"], \
            "a run that did not read M sealed it with no prior: the fixture cannot tell the union apart"
        _RUNS.update(first=first, bare=bare)
    return _RUNS["first"]


def _second() -> dict:
    if "second" not in _RUNS:
        _RUNS["second"] = _run(load=False, prior=_first())
    return _RUNS["second"]


def test_a_reseal_that_read_less_keeps_the_holding_closure():
    first, second = _first(), _second()
    assert _LEAF in second["evidence"]["fingerprint_closure"], \
        f"the reseal dropped {_LEAF} while the seal that read it still held"
    assert second["evidence"]["source_fingerprint"] == first["evidence"]["source_fingerprint"]
    assert (second["evidence"].get("closure_kept_from") or {}).get("files") == [_LEAF], \
        "the widening is not named on the seal"


def _digest_of(record: dict, tmp: Path) -> str:
    from cairn.tools.validation_store.validation_store import seal_digest
    comp = tmp / "comp"
    (comp / "validations").mkdir(parents=True, exist_ok=True)
    (comp / "validations" / (_SELF.stem + ".json")).write_text(json.dumps([record]), encoding="utf-8")
    return seal_digest(str(comp))


def test_the_components_seal_digest_does_not_move(tmp_path):
    a = _digest_of(_first(), tmp_path / "a")
    b = _digest_of(_second(), tmp_path / "b")
    c = _digest_of(_RUNS["bare"], tmp_path / "c")
    assert a != c, "the digest does not see a closure change: the tooth would pass for nothing"
    assert a == b, "the reseal moved the component's seal_digest on an unchanged tree"


def test_a_seal_that_no_longer_holds_is_not_unioned():
    first = _first()
    expired = json.loads(json.dumps(first))
    expired["evidence"]["source_fingerprint"] = "0" * len(first["evidence"]["source_fingerprint"])
    third = _run(load=False, prior=expired)
    assert _LEAF not in third["evidence"]["fingerprint_closure"], \
        "a seal that no longer holds was unioned: the union outlived a code change"
    assert "closure_kept_from" not in third["evidence"]


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
