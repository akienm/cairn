"""Teeth for ticket 7d2c7178ee9f, clause 3 — a deletion-only build is judged on its retire record.

Outline 9.4.2.3.2.3: "A build whose measured changes are only deletions is judged on its retire
record (1.3.7.1.1.1), not on a reversion tooth, and its hollow reading says it was judged as a
retirement." The only tooth that reds when a deletion is reverted is a proof that the thing stays
gone, which 1.3.7.1.1 calls history kept as code. So the hollow does not revert such a build: it
reads the newest ``measurements/retire/<id>-*.json`` and its ``measured`` IS the reading the seal
carries, ``{judged_as: retirement, record: <commons-relative path>, callers: [...]}``.

The fixture is a two-commit repo whose build commit cuts a branch out of ``sieve.py`` (lines
removed, none added) and deletes ``gone.py`` whole. One tooth, five readings of it:

  - the within-file deletion with no record is RED, its reason naming the retire command, and no
    worktree is made (nothing was reverted);
  - the same with a record whose callers are empty is GREEN, the reading exactly the three keys;
  - a record naming a caller is RED, naming the caller;
  - a record that does not cover a deleted file is RED;
  - a whole-file deletion WITH a record is judged on it too, and a build that adds a line is not
    a deletion at all (its reading stays a file map).

A WHOLE-FILE DELETION WITH NO RECORD keeps its reversion: ticket 7bd839827172's teeth
(test_hollow_measures_a_deletion.py) restore a deleted file and watch a tooth red, and that
reading is the one a deletion made outside retire still earns until a record is written.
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
    "7d2c7178ee9f": {
        "3": "test_a_deletion_only_build_is_judged_on_its_retire_record",
    },
}

FIXTURE = "de1e7e0011e5"

_PROOF_SRC = '''\
PROVES = {"%s": {"1": "test_the_branch_is_cut"}}

def test_the_branch_is_cut():
    return True

if __name__ == "__main__":
    print("ok test_the_branch_is_cut")
''' % FIXTURE

_SIEVE_BEFORE = ("def check(kind):\n    if kind == 'device_isolation':\n        return 1\n"
                 "    return 0\n")
_SIEVE_AFTER = "def check(kind):\n    return 0\n"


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


def _fixture(writes_to: list, *, add_a_line: bool = False) -> tuple[Path, Path, Path]:
    tmp = scratch_dir("cairn-retirejudge-")
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo / "proofs", commons / "tickets"):
        d.mkdir(parents=True)
    env = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}
    _git(repo, "init", "-q", "-b", "main", env=env)
    (repo / "sieve.py").write_text(_SIEVE_BEFORE)
    (repo / "gone.py").write_text("G = 1\n")
    (repo / "proofs" / "test_fixture.py").write_text(_PROOF_SRC)
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", "before the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-01T00:00:00", "GIT_COMMITTER_DATE": "2020-01-01T00:00:00"})
    (repo / "sieve.py").write_text(_SIEVE_AFTER + ("X = 1\n" if add_a_line else ""))
    (repo / "gone.py").unlink()
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", f"{FIXTURE}: the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-03T00:00:00", "GIT_COMMITTER_DATE": "2020-01-03T00:00:00"})
    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose",
                                 "sub_problems": [{"what": "the build", "kind": "build",
                                                   "writes_to": writes_to}]}))
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": "proofs/test_fixture.py"}]}))
    return repo, commons, berths


def _record(commons: Path, stamp: str, *, targets: list, callers: list) -> str:
    rel = f"measurements/retire/{FIXTURE}-{stamp}.json"
    p = commons / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ticket": FIXTURE, "mode": "restored", "targets": targets,
                             "callers": callers, "exit": 1 if callers else 0}))
    return rel


def _run(repo, commons, berths) -> dict:
    return _measure_fn()(FIXTURE, repo_root=repo, commons=commons, berths_root=berths,
                         timeout=60, tester=_stand_in(repo))


def test_a_deletion_only_build_is_judged_on_its_retire_record():
    # a within-file deletion with no record: red, naming the command, and nothing reverted
    repo, commons, berths = _fixture(["sieve.py"])
    f = _run(repo, commons, berths)
    assert f["measured"] == {"judged_as": "retirement", "record": None, "callers": []}, f["measured"]
    assert f["verdict"] == "red", f
    assert any(f"cairn codemother retire --restored" in r and f"--ticket {FIXTURE}" in r
               and "sieve.py" in r for r in f["reasons"]), f["reasons"]
    assert f["worktree"] is None, "a retirement reverts nothing, so it makes no worktree"

    # a record with no caller: green, and the reading is the three keys exactly
    rel = _record(commons, "20200104T000000000000Z", targets=["sieve.py"], callers=[])
    f = _run(repo, commons, berths)
    assert f["verdict"] == "green", f["reasons"]
    assert f["measured"] == {"judged_as": "retirement", "record": rel, "callers": []}, f["measured"]

    # the NEWEST record names a caller: red, naming it
    _record(commons, "20200105T000000000000Z", targets=["sieve.py"],
            callers=["proofs/test_kind.py"])
    f = _run(repo, commons, berths)
    assert f["verdict"] == "red" and f["measured"]["callers"] == ["proofs/test_kind.py"], f
    assert any("proofs/test_kind.py" in r for r in f["reasons"]), f["reasons"]

    # a record that does not cover a deleted file: red
    repo, commons, berths = _fixture(["sieve.py", "gone.py"])
    _record(commons, "20200104T000000000000Z", targets=["sieve.py"], callers=[])
    f = _run(repo, commons, berths)
    assert f["verdict"] == "red" and any("gone.py" in r for r in f["reasons"]), f

    # a whole-file deletion with a record is judged on it
    rel = _record(commons, "20200106T000000000000Z", targets=["sieve.py", "gone.py"], callers=[])
    f = _run(repo, commons, berths)
    assert f["verdict"] == "green", f["reasons"]
    assert f["measured"] == {"judged_as": "retirement", "record": rel, "callers": []}, f["measured"]

    # a build that adds a line is no deletion: the reversion reads it, file by file
    repo, commons, berths = _fixture(["sieve.py"], add_a_line=True)
    _record(commons, "20200104T000000000000Z", targets=["sieve.py"], callers=[])
    f = _run(repo, commons, berths)
    assert "judged_as" not in f["measured"] and "sieve.py" in f["measured"], f["measured"]


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
