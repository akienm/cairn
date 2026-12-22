#!/usr/bin/env python3
"""Proof that a recorded red-first pair measures every declared tooth the subject readings missed
(ticket 305ed2ee6202).

Measured 2026-12-22: 00b9507d055b was refused at PROVED (hollow_verdict_red, crossing records
86f8ccb89). Two of its proof's teeth redded under the subject reverts. The third, (f), redded under
none, yet its red-first pair was on record: sealed red at d164883f4, green at b2ecf9d69.
measure_subject consulted red_first_pair (fd515be1da4b, Akien's answer open-3b931bbc451f, "option
A") only when no subject reading ran at all, so a partly-read build redded the one tooth a revert
cannot reach even with its measurement in git.

One tooth, run over a scratch git repo holding one proof (declaring teeth X and Y) and its
validation committed in versions; the subject revert is stubbed so the reading catches X only:
  - with a recorded red->green pair for Y: no reasons, and Y's pair rides the return;
  - with no pair for Y: it still reds, naming Y.
Both outcomes share the tooth, because the second alone passes before the build and a hollow revert
could never red it.

    PYTHONPATH=. python3 cairn/devices/tester/proofs/test_the_red_first_pair_measures_every_tooth_the_readings_missed.py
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

PROVES = {"305ed2ee6202": {
    "1": "test_a_pair_measures_the_tooth_the_readings_missed_and_its_absence_still_reds",
    "2": "test_a_pair_measures_the_tooth_the_readings_missed_and_its_absence_still_reds",
}}

FAILURES: list[str] = []
_TID = "aaaaaaaaaaaa"
_X = "tooth X redded under the subject revert"
_Y = "tooth Y no revert can reach"
_PROOF = "comp/proofs/test_scratch.py"
_VAL = "comp/validations/test_scratch.json"
_CODE = "comp/code.py"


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


def _measure(seals: list[tuple[str, list[str]]], root: Path) -> dict:
    """A scratch repo whose proof's validation is committed once per (verdict, teeth_red); the
    subject revert is stubbed so the one reading reds X and leaves Y green."""
    _git(root, "init", "-q")
    for rel, text in ((_PROOF, f"PROVES = {{{_TID!r}: {{'1': {_X!r}, '2': {_Y!r}}}}}\n"),
                      (_CODE, "x = 1\n")):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "proof")
    base = _git(root, "rev-parse", "HEAD")
    records = []
    (root / _VAL).parent.mkdir(parents=True, exist_ok=True)
    for i, (verdict, red) in enumerate(seals):
        records.append({"verdict": verdict, "evidence": {"teeth_red": red, "teeth_green": []}})
        (root / _VAL).write_text(json.dumps(records))
        _git(root, "add", "-A")
        _git(root, "commit", "-q", "-m", f"seal {i}")
    (root / "commons" / "questions").mkdir(parents=True)
    head = _git(root, "rev-parse", "HEAD")
    saved = {n: getattr(hollow, n) for n in ("subject_files", "proves_anchor", "_revert", "_restore")}
    hollow.subject_files = lambda *a, **k: [_CODE]
    hollow.proves_anchor = lambda *a, **k: (base, "bbbbbbbbbbbb")
    hollow._revert = lambda *a, **k: "reverted"
    hollow._restore = lambda *a, **k: None
    try:
        return hollow.measure_subject(
            _TID, {"id": _TID}, [_PROOF], {_PROOF: [_X, _Y]}, frozenset({_PROOF}), root, root,
            root / "commons", head, run_all=lambda: ({_PROOF: {_Y}}, {_PROOF: 2}, {}),
            baseline={_PROOF: {_X, _Y}})
    finally:
        for n, f in saved.items():
            setattr(hollow, n, f)


def test_a_pair_measures_the_tooth_the_readings_missed_and_its_absence_still_reds() -> None:
    lacks = []
    with tempfile.TemporaryDirectory(prefix="rfp-") as d:
        got = _measure([("red", [_Y]), ("green", [])], Path(d))
        pairs = got.get("red_first_pairs") or []
        if not got["readings"]:
            lacks.append("the stubbed revert gave no reading, so the fixture measures nothing")
        if got["reasons"] or [p["tooth"] for p in pairs] != [_Y]:
            lacks.append(f"with Y's pair recorded: reasons {got['reasons']}, pairs {pairs}")
    with tempfile.TemporaryDirectory(prefix="rfp-") as d:
        got = _measure([("green", [])], Path(d))
        if not any(_Y in r for r in got["reasons"]) or any(_X in r for r in got["reasons"]):
            lacks.append(f"without Y's pair: reasons {got['reasons']} must name Y and only Y")
    check("test_a_pair_measures_the_tooth_the_readings_missed_and_its_absence_still_reds",
          not lacks, "; ".join(lacks))


_TEETH = [test_a_pair_measures_the_tooth_the_readings_missed_and_its_absence_still_reds]


def main() -> int:
    for tooth in _TEETH:
        try:
            tooth()
        except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
            check(tooth.__name__, False, f"raised {type(exc).__name__}: {exc}")
    print(f"\n{'GREEN' if not FAILURES else 'RED — ' + str(len(FAILURES)) + ' failure(s)'}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
