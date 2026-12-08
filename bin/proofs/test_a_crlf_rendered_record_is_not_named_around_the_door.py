"""Proof for ticket e8e60d7e7325: artifactgate asks the door whether a record stands, not the
working copy's hash.

Measured 2026-12-08 on akienlivingroom (core.autocrlf=true): the commons machine's
pull --rebase --autostash popped an uncommitted ticket back as git's CRLF rendering, and the
PostToolUse pass named it a write around the door, while ``artifact.stands_at`` (ticket
af444251c762) answered True for the same bytes. Both of artifactgate's readers,
``unjournaled`` and ``_still_unjournaled``, hashed the working copy; they now ask the door.

1. a record written through the door, then re-rendered CRLF in a core.autocrlf=true root, is
   not named by the PostToolUse hook, and ``_still_unjournaled`` returns [] for it;
2. the same record with its content changed, LF or CRLF, is still named.

Every hook run is a subprocess fed the hook's stdin contract, pointed at two scratch git roots
by CAIRN_ARTIFACT_ROOTS (the door's subprocess seam). Nothing outside tmp_path is written.

    bin/cairn test bin/proofs/test_a_crlf_rendered_record_is_not_named_around_the_door.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GATE = REPO / "bin" / "cmd" / "artifactgate"

# This proof reads no repo file as text (ticket 0b0e12ba2521): the gate is run, never read.
SCANS: list[str] = []

PROVES = {"e8e60d7e7325": {
    "1": "test_a_crlf_rendering_of_a_door_write_is_not_named",
    "2": "test_a_record_whose_content_moved_is_still_named",
}}

RECORD = "troubles/a-scratch-trouble.json"


def _body(n: int) -> str:
    """A canonical record body: the door refuses any other (f9ba6c89844d)."""
    return json.dumps({"x": n, "note": "two\nlines"}, indent=2) + "\n"


def _git(root: Path, *args: str) -> None:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, env=env)


def _roots(tmp: Path) -> dict:
    roots = {}
    for name in ("cairn", "CairnCommons"):
        r = tmp / name
        (r / "troubles").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(r)], check=True)
        _git(r, "config", "core.autocrlf", "true")
        roots[name] = str(r)
    return roots


def _env(roots: dict) -> dict:
    return dict(os.environ, CAIRN_ARTIFACT_ROOTS=json.dumps(roots), PYTHONPATH=str(REPO))


def _hook(roots: dict) -> subprocess.CompletedProcess:
    payload = {"hook_event_name": "PostToolUse", "tool_name": "Bash",
               "tool_input": {"command": "true"}, "cwd": str(REPO)}
    return subprocess.run([sys.executable, str(GATE)], input=json.dumps(payload), text=True,
                          capture_output=True, env=_env(roots), timeout=60)


def _still(target: Path, roots: dict) -> list:
    """The gate's second reader, ``_still_unjournaled``, asked directly in a subprocess."""
    code = ("import json, importlib.machinery as m; "
            "g = m.SourceFileLoader('artifactgate', %r).load_module(); "
            "print(json.dumps(g._still_unjournaled([%r])))" % (str(GATE), str(target)))
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         env=_env(roots), cwd=str(REPO), timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def _door_write(target: Path, body: str, roots: dict) -> None:
    code = ("from cairn.tools.artifact import artifact as d; "
            "d.write(%r, %r, verb='cast', why='proof e8e60d7e7325')" % (str(target), body))
    subprocess.run([sys.executable, "-c", code], check=True, env=_env(roots), cwd=str(REPO),
                   timeout=60)


def _crlf(target: Path) -> None:
    data = target.read_bytes()
    assert b"\r\n" not in data, "the door did not write LF"
    target.write_bytes(data.replace(b"\n", b"\r\n"))


def test_a_crlf_rendering_of_a_door_write_is_not_named(tmp_path):
    roots = _roots(tmp_path)
    target = Path(roots["CairnCommons"]) / RECORD
    _door_write(target, _body(1), roots)
    _crlf(target)
    post = _hook(roots)
    assert post.returncode == 0, ("the CRLF rendering was named", post.returncode, post.stderr)
    assert _still(target, roots) == [], "_still_unjournaled named the CRLF rendering"


def test_a_record_whose_content_moved_is_still_named(tmp_path):
    roots = _roots(tmp_path)
    target = Path(roots["CairnCommons"]) / RECORD
    _door_write(target, _body(1), roots)
    target.write_bytes(_body(2).encode())                       # moved, LF
    lf = _hook(roots)
    assert lf.returncode == 2 and str(target) in lf.stderr, (lf.returncode, lf.stderr)
    target.write_bytes(_body(2).replace("\n", "\r\n").encode())  # moved, CRLF
    crlf = _hook(roots)
    assert crlf.returncode == 2 and str(target) in crlf.stderr, (crlf.returncode, crlf.stderr)
    assert _still(target, roots) == [str(target)], "_still_unjournaled let a moved record pass"


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main

    raise SystemExit(print_teeth_main(__file__))
