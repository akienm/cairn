"""Proof for ticket 9157e6a83ff9: proofgate's rewrite names its launcher in POSIX form.

Measured 2026-12-08 on yoga9i: ``bin/cmd/proofgate`` rewrote a proof run to
``<root>/bin/cairn test --exec ...`` with the root spelled by Windows (backslashes). Git Bash
reads a backslash before an ordinary letter as an escape and drops it, so it looked for
``C:automationlocalcairn/bin/cairn`` and every Bash-tool proof run on that box exited 127.

1. the rewritten command's first word holds no backslash and names an existing file; on
   Windows the PATH bash (ticket 69075b0e8212) finds it with ``test -f``.

The gate is loaded by path in a subprocess and asked to judge; it is run, never read.

    bin/cairn test bin/proofs/test_proofgate_names_its_launcher_in_posix.py
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GATE = REPO / "bin" / "cmd" / "proofgate"

# This proof reads no repo file as text (ticket 0b0e12ba2521): the gate is run, never read.
SCANS: list[str] = []

PROVES = {"9157e6a83ff9": {"1": "test_the_rewrite_names_a_launcher_bash_can_find"}}

BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"


def _judged(command: str) -> dict:
    code = ("import json, importlib.machinery as m; "
            "g = m.SourceFileLoader('proofgate', %r).load_module(); "
            "print(json.dumps(g.judge(%r)))" % (str(GATE), command))
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         cwd=str(REPO), env=dict(os.environ, PYTHONPATH=str(REPO)), timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_the_rewrite_names_a_launcher_bash_can_find():
    got = _judged("python3 bin/proofs/test_proof_gate.py")
    assert got and got.get("action") == "rewrite", got
    launcher = shlex.split(got["command"])[0]
    assert "\\" not in launcher, ("the launcher is spelled with backslashes", launcher)
    assert Path(launcher).is_file(), ("the launcher names no file", launcher)
    found = subprocess.run([BASH, "-c", "test -f %s" % shlex.quote(launcher)], timeout=60)
    assert found.returncode == 0, ("bash cannot find the launcher", launcher)


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main

    raise SystemExit(print_teeth_main(__file__))
