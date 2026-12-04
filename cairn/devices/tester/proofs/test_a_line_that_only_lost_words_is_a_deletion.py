"""Teeth for ticket eda3b1f8492c: a line that only lost words is part of a deletion (outline
9.4.2.3.2.3.1).

The hollow judges a build on its retire record when every measured change is a deletion
(9.4.2.3.2.3). Before this ticket any added line made a build "no deletion", so cutting a kind out
of a list in an error message ("a, b or c" to "a or b") sent the whole build back to the reversion
path, where no tooth reds. Measured 2026-12-03: 27f5ad6f62dc's build 04f0deb67 removed 35 lines
from sieve.py and 42 from test_import_sieve.py and rewrote one line in each that way; its hollow
reverted and read sieve.py HOLLOW.

The rule: an added line counts as part of a deletion only when its tokens (words and punctuation)
are a sub-multiset, strictly smaller, of ONE removed line's tokens in the same hunk, each removed
line answering for at most one added line. Order is not asked: both of 04f0's lines keep their
words in a new order ("a, b or c" to "a or b"), so an ordered-subsequence rule refuses them.

And the file must still lose a whole line: a build whose every change only trims words is an
edit, not a cut (the fixture of 763379e32e3b drops one marker comment and is reverted as before).

One tooth, three fixtures, each a two-commit repo with a retire record naming no caller:

  - the build cuts a branch and the message only lost words (reordered): judged as a
    retirement, green;
  - the build cuts a branch and the message gained a word: no deletion, and the reversion reads
    it file by file;
  - the build cuts no line and the message only lost words: no deletion, read file by file.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import git_env, scratch_dir  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROOF_TIMEOUT_S = 60

PROVES = {
    "eda3b1f8492c": {
        "1": "test_a_line_that_only_lost_words_is_a_deletion",
    },
}

FIXTURE = "de1e7e0022e5"

_PROOF_SRC = '''\
PROVES = {"%s": {"1": "test_the_branch_is_cut"}}

def test_the_branch_is_cut():
    return True

if __name__ == "__main__":
    print("ok test_the_branch_is_cut")
''' % FIXTURE

_SIEVE_BEFORE = ("def check(kind):\n    if kind == 'device_isolation':\n        return 1\n"
                 "    raise ValueError(f\"unknown kind {kind!r}: dynamic_import, "
                 "subprocess_dial or device_isolation\")\n")
_LOST_WORDS = ("def check(kind):\n"
               "    raise ValueError(f\"unknown kind {kind!r}: dynamic_import or subprocess_dial\")\n")
_TRIMMED_ONLY = ("def check(kind):\n    if kind == 'device_isolation':\n        return 1\n"
                 "    raise ValueError(f\"unknown kind {kind!r}: dynamic_import or subprocess_dial\")\n")
_GAINED_A_WORD = ("def check(kind):\n"
                  "    raise ValueError(f\"unknown kind {kind!r}: dynamic_import or subprocess_dial "
                  "or sole_path\")\n")


def _measure_fn():
    """hollow.measure, bound at CALL time: the hollow reading of this ticket reverts hollow.py."""
    from cairn.devices.tester.hollow import measure
    return measure


def _stand_in(repo):
    from cairn.devices.tester.stand_in import StandIn
    return StandIn(repo, {"proofs/test_fixture.py": {"test_the_branch_is_cut": ["sieve.py"]}})


def _git(repo, *args, env=None):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          env=env or git_env())


def _fixture(after: str) -> tuple[Path, Path, Path, str]:
    tmp = scratch_dir("cairn-lostwords-")
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo / "proofs", commons / "tickets"):
        d.mkdir(parents=True)
    env = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}
    _git(repo, "init", "-q", "-b", "main", env=env)
    (repo / "sieve.py").write_text(_SIEVE_BEFORE)
    (repo / "proofs" / "test_fixture.py").write_text(_PROOF_SRC)
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", "before the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-01T00:00:00", "GIT_COMMITTER_DATE": "2020-01-01T00:00:00"})
    (repo / "sieve.py").write_text(after)
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", f"{FIXTURE}: the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-03T00:00:00", "GIT_COMMITTER_DATE": "2020-01-03T00:00:00"})
    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose",
                                 "sub_problems": [{"what": "the build", "kind": "build",
                                                   "writes_to": ["sieve.py"]}]}))
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": "proofs/test_fixture.py"}]}))
    rel = f"measurements/retire/{FIXTURE}-20200104T000000000000Z.json"
    p = commons / rel
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"ticket": FIXTURE, "mode": "restored", "targets": ["sieve.py"],
                             "callers": [], "exit": 0}))
    return repo, commons, berths, rel


def _run(repo, commons, berths) -> dict:
    return _measure_fn()(FIXTURE, repo_root=repo, commons=commons, berths_root=berths,
                         timeout=60, tester=_stand_in(repo))


def test_a_line_that_only_lost_words_is_a_deletion():
    # the message lost words (and the rest moved): a deletion, judged on its record
    repo, commons, berths, rel = _fixture(_LOST_WORDS)
    f = _run(repo, commons, berths)
    assert f["measured"] == {"judged_as": "retirement", "record": rel, "callers": []}, \
        f"a line that only lost words made the build no deletion: {f['measured']}"
    assert f["verdict"] == "green", f["reasons"]

    # the message gained a word: no deletion, the reversion reads it file by file
    repo, commons, berths, _ = _fixture(_GAINED_A_WORD)
    f = _run(repo, commons, berths)
    assert "judged_as" not in f["measured"] and "sieve.py" in f["measured"], f["measured"]

    # no whole line cut, the message only lost words: an edit, not a cut
    repo, commons, berths, _ = _fixture(_TRIMMED_ONLY)
    f = _run(repo, commons, berths)
    assert "judged_as" not in f["measured"] and "sieve.py" in f["measured"], \
        f"a build that only trimmed words was judged a deletion: {f['measured']}"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
