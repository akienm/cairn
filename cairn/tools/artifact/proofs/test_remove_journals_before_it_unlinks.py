#!/usr/bin/env python3
"""Proof that artifact.remove journals before it unlinks (ticket 10e514a6990b).

MEASURED 2026-12-09 on akienlivingroom: remove() read the bytes, unlinked the file, then appended the
journal entry. The append's os.replace raised PermissionError (WinError 5: the journal was held open,
most likely by the PostToolUse hook reading it). So the e8878cb2865d ticket log was gone and the
journal had no row for it. It was restored by hand to its journaled sha 4f4bc9adb215.

The world is scratch (``set_diagnostic_roots``). The journal's replace is made to fail the way the
Windows box failed it: ``os.replace`` onto this world's journal raises PermissionError, and every
other replace runs as normal.
  (1) when the journal append fails, remove() raises, the record still stands at its journaled sha,
      the journal is byte-identical, and it has no remove row;
  (2) a remove that succeeds still journals sha_after absent and leaves no file, as before.

    bin/cairn test cairn/tools/artifact/proofs/test_remove_journals_before_it_unlinks.py
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

PROVES = {"10e514a6990b": {
    "1": "test_a_failed_journal_append_leaves_the_record_standing",
    "2": "test_a_remove_that_succeeds_journals_absent_and_leaves_no_file",
}}

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'ok' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


import contextlib


@contextlib.contextmanager
def _scratch():
    """(door, scratch cairn root) for one tooth; the live roots are restored after it."""
    from cairn.tools.artifact import artifact as A
    with tempfile.TemporaryDirectory(prefix="cairn-remove-journal-first-") as d:
        try:
            yield A, _world(A, Path(d))
        finally:
            A.set_diagnostic_roots(None)


def _world(A, tmp: Path) -> Path:
    commons, cairn = tmp / "CairnCommons", tmp / "cairn"
    commons.mkdir()
    (cairn / "tools" / "comp" / "validations").mkdir(parents=True)
    for r in (commons, cairn):
        subprocess.run(["git", "-C", str(r), "init", "-q"], check=True)
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": cairn, "parked": tmp / "parked",
                            "trail": tmp / "trail"})
    return cairn


def _rows(A, cairn: Path) -> list[dict]:
    j = A.journal_path(cairn)
    if not j.exists():
        return []
    return [json.loads(x) for x in j.read_text(encoding="utf-8").splitlines() if x.strip()]


class _JournalHeldOpen:
    """os.replace onto ``journal`` raises as WinError 5 did; every other replace is the real one."""

    def __init__(self, journal: Path) -> None:
        self.journal, self.real, self.refused = journal.resolve(), os.replace, 0

    def __call__(self, src, dst, *a, **kw):
        if Path(dst).resolve() == self.journal:
            self.refused += 1
            raise PermissionError(13, "the journal is held open by another reader (scratch WinError 5)")
        return self.real(src, dst, *a, **kw)

    def __enter__(self):
        os.replace = self
        return self

    def __exit__(self, *exc):
        os.replace = self.real
        return False


def test_a_failed_journal_append_leaves_the_record_standing() -> None:
    with _scratch() as (A, cairn):
        _failed_append(A, cairn)


def _failed_append(A, cairn: Path) -> None:
    name = "test_a_failed_journal_append_leaves_the_record_standing"
    rec = cairn / "tools" / "comp" / "validations" / "held.json"
    body = json.dumps({"verdict": "green"}, indent=2) + "\n"
    A.write(rec, body, verb="seal", why="proof: a record the remove will fail on")
    journal = A.journal_path(cairn)
    before = journal.read_bytes()
    sha = hashlib.sha256(rec.read_bytes()).hexdigest()
    with _JournalHeldOpen(journal) as held:
        try:
            A.remove(rec, why="proof: a remove whose journal append fails")
            raised = None
        except Exception as exc:  # noqa: BLE001 — the raise is the point
            raised = exc
    rows = [r for r in _rows(A, cairn) if str(r.get("path", "")).endswith("held.json")]
    standing = rec.exists() and hashlib.sha256(rec.read_bytes()).hexdigest() == sha
    journaled = A.last_sha(_rows(A, cairn), rec.relative_to(cairn).as_posix())
    ok = (held.refused >= 1 and raised is not None and standing and journaled == sha
          and journal.read_bytes() == before and not any(r.get("verb") == "remove" for r in rows))
    check(name, ok, f"replace refused {held.refused}x, raised={type(raised).__name__ if raised else None}, "
                    f"record standing at its sha={standing}, journal's last sha={journaled and journaled[:12]} "
                    f"(want {sha[:12]}), journal byte-identical={journal.read_bytes() == before}, "
                    f"remove rows={sum(r.get('verb') == 'remove' for r in rows)}")
    assert ok, f"{name}: {FAILURES}"


def test_a_remove_that_succeeds_journals_absent_and_leaves_no_file() -> None:
    with _scratch() as (A, cairn):
        _clean_remove(A, cairn)


def _clean_remove(A, cairn: Path) -> None:
    name = "test_a_remove_that_succeeds_journals_absent_and_leaves_no_file"
    rec = cairn / "tools" / "comp" / "validations" / "gone.json"
    A.write(rec, json.dumps({"n": 1}, indent=2) + "\n", verb="seal", why="proof: a record removed cleanly")
    out = A.remove(rec, why="proof: a remove that succeeds")
    rows = [r for r in _rows(A, cairn) if str(r.get("path", "")).endswith("gone.json")]
    last = rows[-1] if rows else {}
    ok = (not rec.exists() and out.get("journaled") is True and last.get("verb") == "remove"
          and last.get("sha_after") == "absent")
    check(name, ok, f"gone={not rec.exists()} last row={last.get('verb')}/{last.get('sha_after')}")
    assert ok, f"{name}: gone={not rec.exists()} last row={last}"


def main() -> int:
    for t in (test_a_failed_journal_append_leaves_the_record_standing,
              test_a_remove_that_succeeds_journals_absent_and_leaves_no_file):
        try:
            t()
        except AssertionError:
            pass                       # check() already named it
        except Exception as exc:  # noqa: BLE001 — a tooth's red is any failure, named
            check(t.__name__, False, f"{type(exc).__name__}: {exc}")
    print("GREEN" if not FAILURES else f"RED — {len(FAILURES)} failure(s)")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    raise SystemExit(main())
