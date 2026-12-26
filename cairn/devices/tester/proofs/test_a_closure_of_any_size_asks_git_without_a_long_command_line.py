"""Proof for ticket 890f9a0e4738: the pre-commit reseal asks git about a closure of any size
without a command line that grows with it.

MEASURED 2026-12-25 on akienyoga9i: seven hook reseals died at reseal.py:1343,
``dirty_against_index`` -> ``git diff --name-only -- *closure`` -> CreateProcess ->
``FileNotFoundError: [WinError 206] The filename or extension is too long``. One proof's seal
closure (system_rackmount's presence-subscriber proof, 1560 files) is a 107,038-char command line
against CreateProcess's 32,767. Two more spawns take the same list (``ls-files --others`` beside
it, ``working_bytes.unnormalized``'s ``ls-files -s -z``), and git 2.46/2.53 refuse
``--pathspec-from-file`` for diff and ls-files, so the list cannot ride a file either.

THE SPY IS CreateProcess's REFUSAL ON EVERY PLATFORM: while a tooth runs, ``subprocess.run``
raises ``FileNotFoundError(206, ...)`` for any argv whose Windows spelling
(``subprocess.list2cmdline``) is over 32,767 chars, so Linux's ~2 MB ARG_MAX cannot hide the
defect. EVERY TOOTH RUNS IN A SCRATCH GIT REPO with core.autocrlf=true, never the live tree.

  1. A CLOSURE PAST THE LIMIT IS ANSWERED, and no spawn's command line passes 32,767 chars.
  2. ONE MODIFIED, ONE UNTRACKED, ONE CRLF-STALE among 1,600 entries: exactly those three, the
     same answer as over the 3-entry closure.
  3. NO SEAL (closure None) IS THE COMPONENT ROOT, a directory: a dirty file under it is held.
     (Green on the old code too: it guards the directory form a path intersection must keep.)
  4. THE CALLERS' PROOFS STAY GREEN: the three proofs over this predicate, each run under this
     run's own tester environment, exit 0.

    bin/cairn test cairn/devices/tester/proofs/test_a_closure_of_any_size_asks_git_without_a_long_command_line.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {"890f9a0e4738": {
    "1": "test_a_closure_past_the_limit_is_answered_without_a_long_command_line",
    "2": "test_the_three_dirty_kinds_are_found_among_sixteen_hundred",
    "3": "test_no_seal_holds_a_dirty_file_under_the_component_root",
    "4": "test_the_callers_proofs_stay_green",
}}

# Measured on akienyoga9i 2026-12-25 (see the build's commit); x1.5.
PROOF_TIMEOUT_S = 300

LIMIT = 32767
MODIFIED = "widget/widget_code.py"
STALE = "widget/widget_stale.py"
CLEAN = "widget/widget_clean.py"
UNTRACKED = "widget/widget_new.py"
PROOF = "widget/proofs/test_widget.py"
THREE = sorted([MODIFIED, STALE, UNTRACKED])
CALLERS = ("test_a_seal_over_stale_crlf_bytes_is_refused.py",
           "test_a_seal_measures_what_the_commit_carries.py",
           "test_a_new_proof_is_not_held_for_a_seal_its_own_commit_wrote.py")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout


def _repo() -> Path:
    """A scratch repo, core.autocrlf=true: STALE is checked out CRLF before the eol=lf pin
    lands (git calls it unchanged, its bytes are not a checkout's); MODIFIED is edited;
    UNTRACKED is new; CLEAN and PROOF are rewritten LF after the pin, so they are clean."""
    from cairn.tools.scratch.scratch import scratch_dir
    repo = Path(scratch_dir("testing-890f9a0e4738-")) / "repo"
    (repo / "widget" / "proofs").mkdir(parents=True)
    _git(repo, "init", "-q")
    for k, v in (("core.autocrlf", "true"), ("user.email", "fixture@cairn"),
                 ("user.name", "fixture"), ("commit.gpgsign", "false")):
        _git(repo, "config", k, v)
    files = {MODIFIED: b"X = 1\n", STALE: b"Y = 1\n", CLEAN: b"Z = 1\n",
             PROOF: b"raise SystemExit(0)\n"}
    for rel, data in files.items():
        (repo / rel).write_bytes(data)
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "one")
    for rel in files:
        (repo / rel).unlink()
    _git(repo, "checkout", "--", ".")                    # pre-pin checkout under autocrlf: CRLF
    (repo / ".gitattributes").write_bytes(b"*.py text eol=lf\n")
    _git(repo, "add", ".gitattributes")
    _git(repo, "commit", "-qm", "pin")
    (repo / CLEAN).write_bytes(files[CLEAN])             # LF again: what a checkout writes now
    (repo / PROOF).write_bytes(files[PROOF])
    (repo / MODIFIED).write_bytes(b"X = 2\n")            # a genuine edit
    (repo / UNTRACKED).write_bytes(b"N = 1\n")
    assert b"\r\n" in (repo / STALE).read_bytes(), "fixture: STALE is not CRLF"
    return repo


def _drop(repo: Path) -> None:
    shutil.rmtree(repo.parent, ignore_errors=True)


def _closure(n: int = 1600) -> list[str]:
    """``n`` entries, ~70 chars each: the three dirty kinds, CLEAN, and synthetic absent paths."""
    pad = [f"widget/deep/module_{i:05d}/a_long_enough_file_name_for_the_closure.py"
           for i in range(n - 4)]
    return [MODIFIED, STALE, CLEAN, UNTRACKED, *pad]


@contextmanager
def _create_process_limit(seen: list[int]):
    """CreateProcess's refusal on every platform, for the length of the block."""
    real = subprocess.run

    def spy(args, *a, **kw):
        if isinstance(args, (list, tuple)):
            n = len(subprocess.list2cmdline([str(x) for x in args]))
            seen.append(n)
            if n > LIMIT:
                raise FileNotFoundError(206, "The filename or extension is too long "
                                             f"({n} chars, the spy's CreateProcess)")
        return real(args, *a, **kw)
    subprocess.run = spy
    try:
        yield
    finally:
        subprocess.run = real


def dirty_against_index(*a, **k):
    """Bound at call time, so the spy and a hollow reading both see the live module."""
    from cairn.devices.tester.reseal import dirty_against_index as subject
    return subject(*a, **k)


# ── 1 ───────────────────────────────────────────────────────────────────────
def test_a_closure_past_the_limit_is_answered_without_a_long_command_line():
    repo = _repo()
    try:
        closure = _closure()
        argv = ["git", "-C", str(repo), "diff", "--name-only", "--", *closure, PROOF]
        assert len(subprocess.list2cmdline(argv)) > LIMIT, "fixture: the closure is not past the limit"
        seen: list[int] = []
        with _create_process_limit(seen):
            dirty_against_index(PROOF, closure, repo)
        assert seen, "the predicate spawned nothing: the spy measured no command line"
        assert max(seen) <= LIMIT, f"a spawn's command line reached {max(seen)} chars"
    finally:
        _drop(repo)


# ── 2 ───────────────────────────────────────────────────────────────────────
def test_the_three_dirty_kinds_are_found_among_sixteen_hundred():
    repo = _repo()
    try:
        small = dirty_against_index(PROOF, [MODIFIED, STALE, UNTRACKED], repo)
        assert small == THREE, f"the 3-entry closure answered {small}"
        with _create_process_limit([]):
            big = dirty_against_index(PROOF, _closure(), repo)
        assert big == THREE, f"the 1,600-entry closure answered {big}, the 3-entry {small}"
    finally:
        _drop(repo)


# ── 3 ───────────────────────────────────────────────────────────────────────
def test_no_seal_holds_a_dirty_file_under_the_component_root():
    repo = _repo()
    try:
        with _create_process_limit([]):
            held = dirty_against_index(PROOF, None, repo)
        assert MODIFIED in held and UNTRACKED in held, f"the component root held {held}"
        assert CLEAN not in held and PROOF not in held, f"a clean file was held: {held}"
    finally:
        _drop(repo)


# ── 4 ───────────────────────────────────────────────────────────────────────
def test_the_callers_proofs_stay_green():
    here = Path(__file__).resolve().parent
    for name in CALLERS:
        done = subprocess.run([sys.executable, str(here / name)], capture_output=True, text=True,
                              cwd=str(_REPO_ROOT), env=dict(os.environ), timeout=240)
        assert done.returncode == 0, (f"{name} exited {done.returncode}:\n"
                                      f"{(done.stdout + done.stderr)[-1500:]}")


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
