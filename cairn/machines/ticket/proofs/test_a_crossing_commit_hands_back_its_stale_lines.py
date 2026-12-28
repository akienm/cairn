"""Proof for ticket b8a2d32421ee: a crossing's records commit hands its reseal's STALE lines to the
caller.

Measured 2026-12-27: 25dc86ca3 ("crossing records: 452d4e2eb479 passed into BUILDME") staged two
records inside the closure of base's test_the_standing_corpus_parses seal. The pre-commit reseal
computed the STALE line (ticket 420b962c6080, ``_print_stale`` in cairn/devices/tester/cli.py), but
``commit_crossing_records`` runs git with ``capture_output`` and, on success, discards what the hook
printed, so the seal sat stale on main until 3ba20f30a585's PROVED was refused on it.

The world is a scratch git repo with a local identity and an executable ``.git/hooks/pre-commit``
that echoes a fixed text and exits 0, never the house tree. Each tooth commits two record files
through the published function and reads the caller's stderr.

    bin/cairn test cairn/machines/ticket/proofs/test_a_crossing_commit_hands_back_its_stale_lines.py
"""
from __future__ import annotations

import contextlib
import io
import os
import stat
import subprocess
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

PROVES = {"b8a2d32421ee": {
    "1": "test_a_stale_line_the_hook_printed_reaches_the_callers_stderr",
    "2": "test_a_hook_with_no_stale_line_adds_none",
    "3": "test_the_return_is_head_and_the_commit_holds_only_the_two_records",
}}

# The shape _print_stale prints (cairn/devices/tester/cli.py), on the hook's stdout.
_STALE = ("  STALE   cairn/tools/base/proofs/test_a_fixture.py  (not re-run; its seal's closure "
          "names cairn/tools/base/history.json)")
_QUIET = "reseal: 137 unchanged"


def _git(cwd, *args) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", env=env)
    assert out.returncode == 0, f"git {args}: {out.stderr}"
    return out.stdout


def _world(name: str, hook_text: str) -> tuple[Path, Path, Path]:
    """A scratch repo with one commit, a hook that prints ``hook_text``, and two dirty records."""
    from cairn.tools.scratch.scratch import scratch_dir
    root = Path(scratch_dir(f"crossing-stale-{name}"))
    _git(root, "init", "-q")
    _git(root, "config", "user.name", "fixture")
    _git(root, "config", "user.email", "fixture@example.invalid")
    comp = root / "comp"
    comp.mkdir()
    hist, state = comp / ("hist" + "ory.json"), comp / ("sta" + "te.json")
    other = root / "unrelated.txt"
    for p in (hist, state, other):
        p.write_text("[]\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "seed")
    hook = root / ".git" / "hooks" / "pre-commit"
    hook.write_text("#!/usr/bin/env bash\ncat <<'EOF'\n" + hook_text + "\nEOF\nexit 0\n",
                    encoding="utf-8")
    hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    for p in (hist, state, other):
        p.write_text('[{"n": 1}]\n', encoding="utf-8")
    return root, hist, state


def _commit(hist: Path, state: Path) -> tuple[str | None, str]:
    from cairn.machines.ticket.ticket import commit_crossing_records
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        sha = commit_crossing_records(hist, state, "fixture passed into BUILDME")
    return sha, err.getvalue()


def test_a_stale_line_the_hook_printed_reaches_the_callers_stderr():
    _root, hist, state = _world("one", "reseal: 2 proof(s) sealed\n" + _STALE + "\n" + _QUIET)
    _sha, err = _commit(hist, state)
    want = "crossing records: " + _STALE.strip()
    assert want in err, f"the STALE line did not reach the caller; stderr was {err!r}"
    assert _QUIET not in err, f"a non-STALE hook line was relayed too: {err!r}"


def test_a_hook_with_no_stale_line_adds_none():
    _root, hist, state = _world("two", _QUIET)
    _sha, err = _commit(hist, state)
    assert "STALE" not in err, f"a STALE line appeared from a hook that printed none: {err!r}"


def test_the_return_is_head_and_the_commit_holds_only_the_two_records():
    root, hist, state = _world("three", _STALE)
    sha, _err = _commit(hist, state)
    head = _git(root, "rev-parse", "HEAD").strip()
    assert sha == head, f"returned {sha!r}, HEAD is {head!r}"
    names = sorted(_git(root, "show", "--name-only", "--format=", "HEAD").split())
    assert names == ["comp/history.json", "comp/state.json"], f"the commit holds {names}"
    assert "unrelated.txt" in _git(root, "status", "--short"), "the unrelated dirt was swept in"


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main

    raise SystemExit(print_teeth_main(__file__))
