"""Proof for ticket af444251c762 — a record stands at the bytes git commits from it, not at
git's checkout rendering of them.

Measured 2026-12-08 on akienlivingroom (core.autocrlf=true from the system gitconfig):
clearance refused cda2dec497f1 at PROVEME because its certificate's working copy, re-checked
out CRLF by the commons machine's pull --rebase, hashed 3c437f62586c while its committed blob
hashed 2e5bd42d264e, the journal's sha_after. ``artifact.stands_at`` is the one answer every
reader of a working copy asks.

The world is a scratch git repo standing in for the commons (``set_diagnostic_roots``), with
core.autocrlf set in the repo's own config. No live repo, journal or park is touched.

  1. stands_at is True for exact bytes, for a committed record re-checked out CRLF, and for an
     uncommitted record rewritten CRLF; False when one content byte of the CRLF copy changed,
     and False when the repo would commit the CRLF bytes as they are (core.autocrlf false);
  2. park_hand_edit refuses a CRLF rendering as already matching the journal, parking nothing,
     and reland re-lands a parked entry whose record stands only as its CRLF rendering.

    bin/cairn test cairn/tools/artifact/proofs/test_a_record_stands_at_its_committed_bytes.py
"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

PROVES = {
    "af444251c762": {"1": "test_stands_at_tells_a_rendering_from_a_change",
                     "2": "test_reland_and_park_hand_edit_read_a_rendering_as_standing"},
}

_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
_ENV.update(GIT_TERMINAL_PROMPT="0")
_ROOT = "CairnCommons"
_REL = "ideas/a.json"


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          text=True, env=_ENV).stdout


def _doc(n: int) -> str:
    return json.dumps({"n": n, "lines": ["one", "two"]}, indent=2) + "\n"


@contextlib.contextmanager
def _world(autocrlf: str = "true"):
    """A scratch commons with ideas/a.json written LF through the door and committed."""
    from cairn.tools.artifact import artifact as A
    from cairn.tools.scratch.scratch import scratch_dir
    with scratch_dir("cairn-af44-") as t:
        tmp = Path(t)
        root = tmp / "commons"
        (root / "ideas").mkdir(parents=True)
        _git(root, "init", "-q", "-b", "main")
        for k, v in (("user.email", "proof@example.invalid"), ("user.name", "proof"),
                     ("commit.gpgsign", "false"), ("core.autocrlf", autocrlf)):
            _git(root, "config", k, v)
        A.set_diagnostic_roots({_ROOT: root, "parked": tmp / "parked"})
        try:
            A.write(root / _REL, _doc(0), verb="cast", why="proof: the base record")
            _git(root, "add", "-A")
            _git(root, "commit", "-qm", "base")
            yield A, root, tmp
        finally:
            A.set_diagnostic_roots(None)


def _rerender(root: Path) -> bytes:
    """Remove the record and let git check it out again: the rendering a pull leaves."""
    (root / _REL).unlink()
    _git(root, "checkout", "--", _REL)
    data = (root / _REL).read_bytes()
    assert b"\r\n" in data, "the world did not render CRLF: core.autocrlf=true was not applied"
    return data


def test_stands_at_tells_a_rendering_from_a_change():
    faults = []
    with _world() as (A, root, _):
        assert hasattr(A, "stands_at"), "the door has no stands_at"
        sha = A.last_sha(A.read_journal(root), _REL)
        if not A.stands_at(root, _REL, sha):
            faults.append("exact LF bytes do not stand at their own sha")
        crlf = _rerender(root)
        if not A.stands_at(root, _REL, sha):
            faults.append("a committed record re-checked out CRLF does not stand")
        (root / _REL).write_bytes(crlf.replace(b'"two"', b'"twX"'))
        if A.stands_at(root, _REL, sha):
            faults.append("a CRLF copy with one content byte changed stands")
        A.write(root / _REL, _doc(1), verb="cast", why="proof: an uncommitted write")
        sha1 = A.last_sha(A.read_journal(root), _REL)
        (root / _REL).write_bytes(_doc(1).encode().replace(b"\n", b"\r\n"))
        if not A.stands_at(root, _REL, sha1):
            faults.append("an uncommitted record rewritten CRLF does not stand")
    with _world("false") as (A, root, _):
        sha = A.last_sha(A.read_journal(root), _REL)
        (root / _REL).write_bytes(_doc(0).encode().replace(b"\n", b"\r\n"))
        if A.stands_at(root, _REL, sha):
            faults.append("a CRLF copy stands where git would commit it CRLF (autocrlf false)")
    assert not faults, "; ".join(faults)


def test_reland_and_park_hand_edit_read_a_rendering_as_standing():
    faults = []
    with _world() as (A, root, tmp):
        sha = A.last_sha(A.read_journal(root), _REL)
        crlf = _rerender(root)
        try:
            A.park_hand_edit(root / _REL, why="proof: a rendering is not a hand edit")
            faults.append("park_hand_edit parked a pure CRLF rendering")
        except A.Refused as exc:
            if "already matches" not in str(exc):
                faults.append(f"park_hand_edit refused for another reason: {exc}")
        if (root / _REL).read_bytes() != crlf:
            faults.append("park_hand_edit touched the rendered record")
        # a parked entry, made by hand in the door's own shape: the record moved 0 -> 2, the
        # line was lost, and the record now stands only as its CRLF rendering
        two = _doc(2).encode()
        entry = {"path": _REL, "verb": "cast", "why": "the lost write", "sha_before": sha,
                 "sha_after": A._sha(two), "caller": "proof", "at": "2026-12-08T00:00:00Z"}
        entry["entry"] = A._entry_sha(entry)
        park = A.orphan_park(root)
        park.parent.mkdir(parents=True, exist_ok=True)
        park.write_text(json.dumps(entry, sort_keys=True) + "\n", encoding="utf-8")
        (root / _REL).write_bytes(two.replace(b"\n", b"\r\n"))
        out = A.reland(_ROOT, why="proof: re-land over a CRLF rendering")
        if len(out.get("relanded") or []) != 1:
            faults.append(f"reland did not re-land the rendered record: {out}")
        if A.last_sha(A.read_journal(root), _REL) != A._sha(two):
            faults.append("the journal's last sha is not the re-landed sha_after")
    assert not faults, "; ".join(faults)


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
