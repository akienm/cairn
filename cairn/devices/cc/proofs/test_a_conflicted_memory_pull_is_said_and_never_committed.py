"""Proof for ticket 813f26771371 — a conflicted memory pull is said aloud and its markers are never committed.

Measured 2026-12-26 (git 2.53.0): `git pull -q --rebase --autostash` exits 0 when the autostash pop
conflicts, leaving the file unmerged (UU) with conflict markers and the stash kept. memory_sync.pull()
read only the exit code, so it said nothing and pushed; the next Stop's push() ran `add -A` and
committed the markers. asus's cc-memory MEMORY.md carried 18 nested marker layers; this box's clone
carries two committed marker blocks.

The teeth, one per outcome:
  1. a pull whose autostash pop conflicts prints a CC MEMORY SYNC line on stderr naming the unmerged
     file and the kept stash, pushes nothing, and returns 0;
  2. push() over unmerged paths, or over a changed file holding a conflict-marker line, commits
     nothing, says which files, and returns 0;
  3. a clean pull and a clean push stay silent on stderr, and the clean push still commits.

Every tooth runs over scratch git repos (a bare origin and two clones); ~/dev/src/cc-memory is never
touched. The script is loaded from its path at CALL time, so a hollow revert reds the teeth.

Run bare:  PYTHONPATH=. python3 cairn/devices/cc/proofs/test_a_conflicted_memory_pull_is_said_and_never_committed.py
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

PROVES = {
    "813f26771371": {
        "1": "test_a_conflicted_pull_is_said_and_pushes_nothing",
        "2": "test_push_over_unmerged_or_marked_files_commits_nothing",
        "3": "test_a_clean_pull_and_push_stay_silent_and_the_push_commits",
    },
}

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "memory_sync.py"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True).stdout


def _module(clone: Path):
    spec = importlib.util.spec_from_file_location("memory_sync_under_proof", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.CLONE = clone
    return mod


def _call(mod, verb: str) -> tuple[int, str]:
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rc = getattr(mod, verb)()
    return rc, err.getvalue()


class World:
    """A bare origin and two clones, A and B, sharing one committed note."""

    def __enter__(self):
        from cairn.tools.scratch.scratch import scratch_dir
        self.dir = scratch_dir("memory-sync-proof-")
        self.origin = self.dir / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True)
        self.a, self.b = self.dir / "a", self.dir / "b"
        for c in (self.a, self.b):
            subprocess.run(["git", "clone", "-q", str(self.origin), str(c)], check=True,
                           capture_output=True)
            for k, v in (("user.name", "proof"), ("user.email", "proof@local"),
                         ("commit.gpgsign", "false"), ("core.autocrlf", "false")):
                _git(c, "config", k, v)
        (self.a / "note.md").write_text("line one\nline two\n", encoding="utf-8", newline="\n")
        _git(self.a, "add", "-A")
        _git(self.a, "commit", "-q", "-m", "seed")
        _git(self.a, "push", "-q", "-u", "origin", "main")
        _git(self.b, "pull", "-q")
        _git(self.b, "branch", "-q", "--set-upstream-to=origin/main", "main")
        return self

    def origin_head(self) -> str:
        return _git(self.origin, "rev-parse", "main").strip()

    def commits(self, clone: Path) -> int:
        return int(_git(clone, "rev-list", "--count", "HEAD").strip())

    def conflict_b(self) -> None:
        """A pushes a change to line two; B holds one local commit and an uncommitted edit of the same line."""
        (self.a / "note.md").write_text("line one\nline two from A\n", encoding="utf-8", newline="\n")
        _git(self.a, "commit", "-q", "-am", "A edits line two")
        _git(self.a, "push", "-q")
        (self.b / "other.md").write_text("B's own note\n", encoding="utf-8", newline="\n")
        _git(self.b, "add", "other.md")
        _git(self.b, "commit", "-q", "-m", "B's local commit")
        (self.b / "note.md").write_text("line one\nline two from B\n", encoding="utf-8", newline="\n")

    def __exit__(self, *exc):
        shutil.rmtree(self.dir, ignore_errors=True)


def test_a_conflicted_pull_is_said_and_pushes_nothing():
    with World() as w:
        w.conflict_b()
        before = w.origin_head()
        rc, err = _call(_module(w.b), "pull")
        unmerged = _git(w.b, "diff", "--name-only", "--diff-filter=U").split()
        assert unmerged == ["note.md"], f"the fixture must leave note.md unmerged: {unmerged}"
        assert rc == 0, rc
        assert "CC MEMORY SYNC" in err and "note.md" in err and "stash" in err, (
            f"a conflicted pull must say so, naming the file and the stash: {err!r}")
        time.sleep(0.5)
        assert w.origin_head() == before, "a conflicted pull pushed B's commit"


def test_push_over_unmerged_or_marked_files_commits_nothing():
    with World() as w:
        w.conflict_b()
        mod = _module(w.b)
        _call(mod, "pull")
        n = w.commits(w.b)
        rc, err = _call(mod, "push")
        assert rc == 0 and w.commits(w.b) == n, f"push committed over an unmerged path: {w.commits(w.b)} vs {n}"
        assert "note.md" in err, f"push must name the unmerged file: {err!r}"
    with World() as w:
        mod = _module(w.b)
        (w.b / "note.md").write_text("line one\n<<<<<<< Updated upstream\nx\n=======\ny\n>>>>>>> Stashed changes\n",
                                     encoding="utf-8", newline="\n")
        n = w.commits(w.b)
        rc, err = _call(mod, "push")
        assert rc == 0 and w.commits(w.b) == n, f"push committed conflict markers: {w.commits(w.b)} vs {n}"
        assert "note.md" in err, f"push must name the marked file: {err!r}"


def test_a_clean_pull_and_push_stay_silent_and_the_push_commits():
    with World() as w:
        (w.a / "fresh.md").write_text("from A\n", encoding="utf-8", newline="\n")
        _git(w.a, "add", "-A")
        _git(w.a, "commit", "-q", "-m", "A adds a note")
        _git(w.a, "push", "-q")
        mod = _module(w.b)
        rc, err = _call(mod, "pull")
        assert rc == 0 and err == "", f"a clean pull must be silent: {rc} {err!r}"
        assert (w.b / "fresh.md").exists(), "the clean pull did not take A's note"
        (w.b / "mine.md").write_text("from B\n", encoding="utf-8", newline="\n")
        n = w.commits(w.b)
        rc, err = _call(mod, "push")
        assert rc == 0 and err == "", f"a clean push must be silent: {rc} {err!r}"
        assert w.commits(w.b) == n + 1, f"the clean push must commit: {w.commits(w.b)} vs {n}"


TEETH = [test_a_conflicted_pull_is_said_and_pushes_nothing,
         test_push_over_unmerged_or_marked_files_commits_nothing,
         test_a_clean_pull_and_push_stay_silent_and_the_push_commits]


def main() -> int:
    failed = []
    for tooth in TEETH:
        try:
            tooth()
        except BaseException as e:                   # noqa: BLE001 — the reason is the record
            failed.append(tooth.__name__)
            print(f"  FAIL  {tooth.__name__}: {type(e).__name__}: {str(e)[:300]}")
            continue
        print(f"  PASS  {tooth.__name__}")
    if failed:
        print(f"red — {len(failed)} of {len(TEETH)} teeth: {', '.join(failed)}")
        return 1
    print(f"green — {len(TEETH)} teeth: a conflicted memory pull is said aloud and never committed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
