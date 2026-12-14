"""Proof for ticket bcbd91dcaa7a — prove.sh reads a sealed red hollow as red, not as unfinished.

Measured 2026-12-13 on c811a8b1b8c7: the hollow verb ran to the end and sealed a red verdict (exit 1),
and prove.sh said 'HOLLOW DID NOT FINISH (exit 1)' — exit 6, whose meaning (ae531c6b49db) is that no
reading exists. A red reading is a reading. Each tooth runs prove.sh's hollow step as written (from its
`--- hollow` line to the end of the script) in a scratch house whose bin/cairn is a stub exiting the
code under test, the harness of test_a_hollow_that_does_not_finish_stops_the_prove.py.

    python3 cairn/devices/cc/proofs/test_prove_reads_a_sealed_red_hollow_as_red.py
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROVE = HERE.parent / "scripts" / "prove.sh"
_BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"  # ticket f2a3b90c2931

PROVES = {"bcbd91dcaa7a": {
    "1": "test_a_hollow_exiting_1_stops_the_prove_with_exit_8_hollow_red",
    "2": "test_a_hollow_exiting_2_or_124_still_did_not_finish_with_exit_6",
    "3": "test_a_hollow_exiting_0_leaves_the_prove_at_exit_0",
}}

# The repo files this proof reads as text, in its seal's fingerprint (ticket d6b28bb73a08).
SCANS = ["cairn/devices/cc/scripts/prove.sh"]

ID = "aaaaaaaaaaaa"
STUB_CAIRN = """#!/bin/bash
echo "$*" >> "$PROOF_CAIRN_LOG"
echo "hollow: RED — unwritten: some/file.py is byte-identical at the pre-build commit"
exit "$PROOF_STUB_EXIT"
"""


def _hollow_step() -> str:
    text = PROVE.read_text(encoding="utf-8")
    at = text.find('echo "--- hollow"')
    assert at >= 0, "prove.sh has no '--- hollow' step"
    return text[at:]


def _run(stub_exit: int) -> tuple[int, str, list[str]]:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        house = tmp / "cairn"
        stub = house / "bin" / "cairn"
        stub.parent.mkdir(parents=True)
        stub.write_text(STUB_CAIRN, encoding="utf-8")
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        clog = tmp / "cairn.log"
        env = {**os.environ, "PROOF_STUB_EXIT": str(stub_exit), "PROOF_CAIRN_LOG": str(clog)}
        prog = f"set -u\nID={ID}\ncd {house.as_posix()}\n" + _hollow_step()
        r = subprocess.run([_BASH, "-c", prog], env=env, capture_output=True, text=True, timeout=120)
        calls = clog.read_text(encoding="utf-8").splitlines() if clog.is_file() else []
        return r.returncode, r.stdout + r.stderr, calls


def test_a_hollow_exiting_1_stops_the_prove_with_exit_8_hollow_red():
    code, out, calls = _run(1)
    assert any("--hollow" in c for c in calls), f"the hollow step never ran the hollow verb: {out!r}"
    assert code == 8, f"a hollow exiting 1 left prove.sh at exit {code}, not 8: {out!r}"
    assert "HOLLOW RED" in out, f"no 'HOLLOW RED' line: {out!r}"
    assert "HOLLOW DID NOT FINISH" not in out, f"a sealed red was read as unfinished: {out!r}"
    assert "unwritten: some/file.py" in out, f"the hollow's reasons were not shown: {out!r}"
    print("a hollow exiting 1 stops prove.sh with exit 8 and 'HOLLOW RED', its reasons shown")


def test_a_hollow_exiting_2_or_124_still_did_not_finish_with_exit_6():
    for n in (2, 124):
        code, out, _ = _run(n)
        assert code == 6, f"a hollow exiting {n} left prove.sh at exit {code}, not 6: {out!r}"
        assert f"HOLLOW DID NOT FINISH (exit {n})" in out, f"no 'HOLLOW DID NOT FINISH (exit {n})': {out!r}"
        assert "HOLLOW RED" not in out, f"an unfinished hollow was called red: {out!r}"
    print("a hollow exiting 2 or 124 stops prove.sh with exit 6 and 'HOLLOW DID NOT FINISH'")


def test_a_hollow_exiting_0_leaves_the_prove_at_exit_0():
    code, out, _ = _run(0)
    assert code == 0, f"a hollow exiting 0 left prove.sh at exit {code}: {out!r}"
    assert "HOLLOW RED" not in out and "HOLLOW DID NOT FINISH" not in out, out
    print("a hollow exiting 0 leaves prove.sh at exit 0")


def main() -> int:
    bad = 0
    for name in PROVES["bcbd91dcaa7a"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except Exception as exc:  # noqa: BLE001 — a tooth's failure is its verdict
            bad += 1
            print(f"  FAIL  {name}\n        {type(exc).__name__}: {str(exc)[:400]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
