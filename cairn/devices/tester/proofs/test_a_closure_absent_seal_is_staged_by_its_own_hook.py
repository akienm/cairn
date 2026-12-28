"""A seal with no closure is staged by the hook run that wrote it, and still held for real dirt.

WHAT IS BEING PROVED (ticket 295af4e6589f, measured 2026-12-28). A seal whose run could not
attribute a closure (``fingerprint_closure_absent``) is judged by ``dirty_against_index`` over
its whole component root. The seal's OWN fresh write lies under that root, so
``stage_clean_seals`` always found it dirty and held it: the two cc seals
(test_a_launch_moves_off_a_held_instance, test_superclaude_memory_scope) were rewritten and left
unstaged by five commits' hooks, 2026-12-25..28, and each needed a second "leftover" commit.
c51bda971407 exempted the run's written seals in the hold BEFORE the run; the stage after it
must take the same exemption, and nothing more: a source file the commit does not carry still
holds the seal (Law 8).

EVERY TOOTH RUNS IN A SCRATCH GIT REPO, NEVER THE LIVE TREE: the function runs ``git add``.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402


def stage_clean_seals(*args, **kwargs):
    """Bound at CALL time, never at import, so the hollow reading reds the teeth."""
    from cairn.devices.tester.reseal import stage_clean_seals as subject
    return subject(*args, **kwargs)


PROVES = {
    "295af4e6589f": {
        "1": "test_a_closure_absent_seal_the_hook_wrote_is_staged",
        "2": "test_a_closure_absent_seal_is_still_held_for_an_unstaged_source_file",
    },
}

_A = "widget/proofs/test_a.py"
_B = "widget/proofs/test_b.py"
_VA = "widget/validations/test_a.json"
_VB = "widget/validations/test_b.json"
_JOURNAL = ".artifact-journal.jsonl"
# The hook's git env would aim every git call below at the committing repo (a scratch repo
# must never inherit GIT_DIR / GIT_INDEX_FILE / GIT_WORK_TREE).
_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True, env=_ENV).stdout


def _seal_no_closure(note: str) -> str:
    """A green seal shaped as the runner writes one when it could attribute no closure."""
    return json.dumps([{"verdict": "green", "seal": "sealed", "evidence": {
        "fingerprint_closure_absent": "2 process(es) the run started wrote no reach line",
        "teeth_green": [f"pid {note}"]}}]) + "\n"


def _repo() -> Path:
    """One committed component with two closure-absent seals, then a staged code change and
    the hook run's fresh writes of BOTH seals (unstaged), as the hook leaves them before staging."""
    repo = scratch_dir("cairn-closureabsent-") / "repo"
    (repo / "widget" / "proofs").mkdir(parents=True)
    (repo / "widget" / "validations").mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "proof@cairn.invalid")
    _git(repo, "config", "user.name", "closure-absent proof")
    (repo / "widget" / "code.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo / "widget" / "other.py").write_text("OTHER = 1\n", encoding="utf-8")
    for proof, val in ((_A, _VA), (_B, _VB)):
        (repo / proof).write_text("assert True\n", encoding="utf-8")
        (repo / val).write_text(_seal_no_closure("100"), encoding="utf-8")
    (repo / _JOURNAL).write_text("", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "fixture")
    (repo / "widget" / "code.py").write_text("VALUE = 2\n", encoding="utf-8")
    _git(repo, "add", "widget/code.py")
    for val in (_VA, _VB):                       # the pids drift, so both seals rewrite
        (repo / val).write_text(_seal_no_closure("200"), encoding="utf-8")
    (repo / _JOURNAL).write_text('{"rel": "fixture"}\n', encoding="utf-8")
    return repo


def _results():
    return [{"proof": _A, "outcome": "resealed"}, {"proof": _B, "outcome": "resealed"}]


def test_a_closure_absent_seal_the_hook_wrote_is_staged():
    repo = _repo()
    got = stage_clean_seals(_results(), root=repo)
    assert sorted(got["staged"]) == [_VA, _VB] and got["held"] == [], (
        f"a closure-absent seal was held for its own (or its sibling's) fresh write: {got}")
    _git(repo, "commit", "-qm", "the commit the hook rides")
    left = _git(repo, "status", "--porcelain").strip()
    assert left == "", f"the commit left behind what its hook rewrote: {left!r}"


def test_a_closure_absent_seal_is_still_held_for_an_unstaged_source_file():
    repo = _repo()
    (repo / "widget" / "other.py").write_text("OTHER = 2\n", encoding="utf-8")
    got = stage_clean_seals(_results(), root=repo)
    assert got["staged"] == [], f"a seal over source the commit does not carry was staged: {got}"
    assert [h["because"] for h in got["held"]] == [["widget/other.py"], ["widget/other.py"]], (
        f"the hold should name the unstaged source file, and only it: {got['held']}")


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
