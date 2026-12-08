"""Proof for ticket d14c4d56cbea: every hook launches through Cairn's interpreter, and a hook
that cannot start exits 2.

Measured 2026-12-08 on akienlivingroom: ``bin/cairn hook bin/cmd/proofgate`` exited 127, and
the registrations in .claude/settings.json ran each gate by its ``#!/usr/bin/env python3``
shebang. Claude Code treats any exit but 2 as non-blocking, so a PreToolUse gate that cannot
start lets the tool run ungated.

1. ``bin/cairn hook <script>`` runs the script under CAIRN_VENV's interpreter, never a
   python3 found on PATH, with stdin and the script's exit code passed through;
2. with no interpreter at CAIRN_VENV it exits 2, its stderr names the interpreter it looked
   for, and the script did not run;
3. every hook command in .claude/settings.json launches through ``bin/cairn hook`` and none
   names python3.

Each run puts a PATH ``python3`` (and ``python``) stub first that exits 0 silently: the
fail-open a lean on PATH would give.

    bin/cairn test bin/proofs/test_hooks_launch_through_the_venv_python.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CAIRN = REPO / "bin" / "cairn"
SETTINGS = REPO / ".claude" / "settings.json"

SCANS = [".claude/settings.json"]

PROVES = {"d14c4d56cbea": {
    "1": "test_a_hook_runs_under_the_venv_interpreter_not_path_python3",
    "2": "test_a_hook_that_cannot_find_its_interpreter_exits_2",
    "3": "test_every_registration_launches_through_the_hook_verb",
}}

BASH = (shutil.which("bash") or "bash") if os.name == "nt" else "bash"
VENV = Path(sys.prefix)  # bin/cairn test runs proofs under Cairn's venv


def _stub_path(tmp: Path) -> str:
    """A PATH dir whose python3 and python exit 0 silently: the fail-open."""
    d = tmp / "stubs"
    d.mkdir()
    for name in ("python3", "python"):
        f = d / name
        f.write_text("#!/bin/sh\nexit 0\n", newline="\n")
        f.chmod(0o755)
    return str(d) + os.pathsep + os.environ.get("PATH", "")


def _hook(tmp: Path, venv: Path, *args: str, stdin: str = "") -> subprocess.CompletedProcess:
    env = dict(os.environ, CAIRN_VENV=str(venv), PATH=_stub_path(tmp))
    return subprocess.run([BASH, CAIRN.as_posix(), "hook", *args], input=stdin, text=True,
                          capture_output=True, env=env, timeout=120)


def _script(tmp: Path, body: str) -> str:
    s = tmp / "gate.py"
    s.write_text(body)
    return s.as_posix()


def test_a_hook_runs_under_the_venv_interpreter_not_path_python3(tmp_path):
    gate = _script(tmp_path, "import sys\nprint(sys.prefix)\nprint(sys.stdin.read())\nsys.exit(7)\n")
    t0 = time.monotonic()
    got = _hook(tmp_path, VENV, gate, stdin="ping")
    wall = time.monotonic() - t0
    print("hook path wall %.3fs" % wall)
    assert got.returncode == 7, ("the exit code did not pass through", got.returncode, got.stderr)
    lines = got.stdout.splitlines()
    assert lines and Path(lines[0]).resolve() == VENV.resolve(), ("not the venv interpreter", got.stdout)
    assert "ping" in lines, ("stdin did not pass through", got.stdout)


def test_a_hook_that_cannot_find_its_interpreter_exits_2(tmp_path):
    marker = tmp_path / "ran"
    gate = _script(tmp_path, "open(%r, 'w').write('x')\n" % str(marker))
    empty = tmp_path / "no-venv"
    empty.mkdir()
    got = _hook(tmp_path, empty, gate)
    assert got.returncode == 2, ("a hook that cannot start must block", got.returncode, got.stderr)
    assert empty.as_posix() in got.stderr.replace("\\", "/"), ("the interpreter is not named", got.stderr)
    assert not marker.exists(), "the hook ran anyway"


def test_every_registration_launches_through_the_hook_verb():
    hooks = json.loads(SETTINGS.read_text(encoding="utf-8"))["hooks"]
    commands = [h["command"] for groups in hooks.values() for g in groups for h in g["hooks"]]
    assert commands, "no hook registrations read"
    for c in commands:
        assert "bin/cairn hook " in c, ("a hook launches outside the hook verb", c)
        assert "python3" not in c.split(), ("a hook names python3", c)


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main

    raise SystemExit(print_teeth_main(__file__))
