#!/usr/bin/env python3
"""Proof that proof_coverage.teeth_printed reads a tooth only from what the proof printed, never
from the report pytest echoes after a failure (ticket a2b3c7116684).

Measured 2026-12-29: over a real print_teeth_main run, teeth_printed read pytest's echoed
traceback source and summary as tooth lines. The context line ``red = item["kind"] == "red"``
minted the red tooth '= item["kind"] == "red"', ``ok = red`` minted the GREEN tooth '= red', and
the FAILED summary line minted the file stem 'test_echo'. Five tester red tickets carry the key
'::=' that no green seal can ever cover; a fake green reads as a tooth proved.

Both fixtures are captured stdouts of real runs, stored once, never hand-written:
  fixtures/pytest_report_mixed.txt  — scratch proof test_echo.py through print_teeth_main: one
      green test, one red test whose helper carries ``red = ...`` and ``ok = red``, and a label
      the red test printed (pytest shows it under Captured stdout call).
  fixtures/pytest_report_green.txt  — a green run whose proof prints ``PASS <stem>`` itself.

  (1) the mixed fixture parses to exactly green ['test_passes'] and red ['test_fails', the
      Captured-stdout label]: the echoed context, ``ok = red`` and the FAILED summary mint none;
  (2) the cut loses no real tooth: every tooth line the plugin printed in the mixed fixture is
      read, and the green fixture's ``PASS <stem>`` line still reads its tooth.

    PYTHONPATH=. python3 cairn/tools/proof_coverage/proofs/test_a_tooth_is_read_from_what_the_proof_printed_never_from_pytests_report.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO))

from cairn.tools.proof_coverage import proof_coverage as pc  # noqa: E402

PROVES = {"a2b3c7116684": {
    "1": "test_pytests_echoed_report_mints_no_tooth",
    "2": "test_every_tooth_the_proof_printed_is_still_read",
}}

_FIX = Path(__file__).resolve().parent / "fixtures"
_LABEL = "a label the proof printed before failing"


def _read(name: str) -> str:
    return (_FIX / name).read_text(encoding="utf-8")


def test_pytests_echoed_report_mints_no_tooth():
    got = pc.teeth_printed(_read("pytest_report_mixed.txt"))
    assert got == {"green": ["test_passes"], "red": ["test_fails", _LABEL]}, got


def test_every_tooth_the_proof_printed_is_still_read():
    mixed = pc.teeth_printed(_read("pytest_report_mixed.txt"))
    lacks = [t for t in ("test_passes",) if t not in mixed["green"]]
    lacks += [t for t in ("test_fails", _LABEL) if t not in mixed["red"]]
    green = pc.teeth_printed(_read("pytest_report_green.txt"))
    lacks += [t for t in ("test_holds", "test_green_echo") if t not in green["green"]]
    assert not lacks and green["red"] == [], (lacks, mixed, green)


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
