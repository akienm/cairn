#!/usr/bin/env python3
"""Proof that a proofs-only hollow reads a recorded red-first pair as its measurement (ticket fd515be1da4b).

Akien answered open-3b931bbc451f on 2026-12-21 with "option A": when the fix is the tooth itself,
a red-first pair is the measurement, meaning the old tooth red against the code before the fix and
the new one green after, recorded by commit. Before this, measure_subject passed a proofs-only build
with no revertible subject only on an answered question bound to that one ticket (a65c57253113
needed open-3b931bbc451f bound by hand). The pair was already in git: a seal's evidence.teeth_red
holds the printed tooth, and the PROVES values are those printed teeth.

Every tooth runs over a scratch git repo holding one proof and its validation JSON committed in
versions, never the house history and never a real tester run:
  (1) red on a declared tooth, then green: the pair, naming both commits and the tooth;
  (2) only green; red on a tooth this ticket does not declare; red with no later green: no pair;
  (3) measure_subject with no subject readings: a pair gives no reasons and rides the return,
      and with neither a pair nor an answered question it is still UNMEASURED.

    PYTHONPATH=. python3 cairn/devices/tester/proofs/test_a_recorded_red_first_pair_measures_a_proofs_only_hollow.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from cairn.devices.tester import hollow  # noqa: E402

PROVES = {"fd515be1da4b": {
    "1": "test_a_red_then_green_seal_is_the_pair",
    "2": "test_no_pair_without_a_red_on_a_declared_tooth_then_a_green",
    "3": "test_measure_subject_passes_on_a_pair_and_stays_unmeasured_without_one",
}}

FAILURES: list[str] = []
_TID = "aaaaaaaaaaaa"
_TOOTH = "the declared tooth catches the code it guards"
_OTHER = "a tooth some other ticket declares"
_PROOF = "comp/proofs/test_scratch.py"
_VAL = "comp/validations/test_scratch.json"


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def _git(root: Path, *args: str) -> str:
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
           "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "proof", "GIT_AUTHOR_EMAIL": "proof@scratch",
           "GIT_COMMITTER_NAME": "proof", "GIT_COMMITTER_EMAIL": "proof@scratch"}
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          text=True, env=env, stdin=subprocess.DEVNULL).stdout.strip()


def _repo(seals: list[tuple[str, list[str]]], root: Path) -> list[str]:
    """A scratch repo whose proof's validation is committed once per (verdict, teeth_red)."""
    _git(root, "init", "-q")
    proof = root / _PROOF
    proof.parent.mkdir(parents=True)
    proof.write_text(f"PROVES = {{{_TID!r}: {{'1': {_TOOTH!r}}}}}\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "proof")
    shas, records = [], []
    val = root / _VAL
    val.parent.mkdir(parents=True, exist_ok=True)
    for i, (verdict, red) in enumerate(seals):
        records.append({"verdict": verdict, "evidence": {"teeth_red": red, "teeth_green": []}})
        val.write_text(json.dumps(records))
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", f"seal {i}")
        shas.append(_git(root, "rev-parse", "HEAD"))
    return shas


def test_a_red_then_green_seal_is_the_pair() -> None:
    with tempfile.TemporaryDirectory(prefix="rfp-") as d:
        root = Path(d)
        shas = _repo([("green", []), ("red", [_TOOTH]), ("green", [])], root)
        got = hollow.red_first_pair(_PROOF, [_TOOTH], root)
        want = {"proof": _PROOF, "validation": _VAL, "tooth": _TOOTH, "red": shas[1], "green": shas[2]}
    check("test_a_red_then_green_seal_is_the_pair", got == want, f"got {got}, want {want}")


def test_no_pair_without_a_red_on_a_declared_tooth_then_a_green() -> None:
    lacks = []
    cases = {"only green": [("green", []), ("green", [])],
             "red on a tooth this ticket does not declare": [("red", [_OTHER]), ("green", [])],
             "red with no later green": [("green", []), ("red", [_TOOTH])],
             "green that still reds the tooth": [("red", [_TOOTH]), ("green", [_TOOTH])]}
    for name, seals in cases.items():
        with tempfile.TemporaryDirectory(prefix="rfp-") as d:
            _repo(seals, Path(d))
            got = hollow.red_first_pair(_PROOF, [_TOOTH], Path(d))
        if got is not None:
            lacks.append(f"{name}: read as a pair {got}")
    check("test_no_pair_without_a_red_on_a_declared_tooth_then_a_green", not lacks, "; ".join(lacks))


def _subject(seals, root: Path) -> dict:
    _repo(seals, root)
    commons = root / "commons"
    (commons / "questions").mkdir(parents=True)
    head = _git(root, "rev-parse", "HEAD")
    return hollow.measure_subject(
        _TID, {"id": _TID}, [_PROOF], {_PROOF: [_TOOTH]}, frozenset({_PROOF}), root, root,
        commons, head, run_all=lambda: ({_PROOF: set()}, {_PROOF: 0}, {}),
        baseline={_PROOF: {_TOOTH}})


def test_measure_subject_passes_on_a_pair_and_stays_unmeasured_without_one() -> None:
    lacks = []
    with tempfile.TemporaryDirectory(prefix="rfp-") as d:
        got = _subject([("red", [_TOOTH]), ("green", [])], Path(d))
        if got["reasons"] or not got.get("red_first_pair") or got["readings"]:
            lacks.append(f"with a pair: reasons {got['reasons']}, pair {got.get('red_first_pair')}, "
                         f"readings {got['readings']}")
    with tempfile.TemporaryDirectory(prefix="rfp-") as d:
        got = _subject([("green", [])], Path(d))
        if hollow.UNMEASURED not in got["reasons"] or got.get("red_first_pair"):
            lacks.append(f"without one: reasons {got['reasons']}, pair {got.get('red_first_pair')}")
    check("test_measure_subject_passes_on_a_pair_and_stays_unmeasured_without_one", not lacks,
          "; ".join(lacks))


def main() -> int:
    for tooth in (test_a_red_then_green_seal_is_the_pair,
                  test_no_pair_without_a_red_on_a_declared_tooth_then_a_green,
                  test_measure_subject_passes_on_a_pair_and_stays_unmeasured_without_one):
        try:
            tooth()
        except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
            check(tooth.__name__, False, f"raised {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
