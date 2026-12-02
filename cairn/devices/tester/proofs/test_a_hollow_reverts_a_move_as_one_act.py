"""Teeth for ticket 2cf3329694e5 — a hollow reverts a move as one act, and expands a directory
over its own ticket's commits only.

MEASURED 2026-12-01 at f942a413f26d's PROVEME: its hollow (the proxy move) ran 3h24m of an
estimated 8-11 h before SIGTERM. Its writes_to named whole directories that expanded to 227
files, each reverted alone with both proofs rerun at 2-3 min apiece. A move is one act, so the
per-file loop only multiplied the run. And ``_expand_dirs`` still grepped the whole message after
38a790293259 narrowed ``_build_commits`` to subjects, so a commit that merely cited the ticket
added its files to the expansion.

The fixtures are scratch repos built as test_hollow_follows_a_move.py builds them; the proof
runner is the stand-in (ticket bd1e927fdec8), whose ``calls`` count how often the proof ran.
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

PROVES = {
    "2cf3329694e5": {
        "1": "test_a_build_that_moves_several_files_is_reverted_as_one_unit_and_run_once",
        "2": "test_a_proof_that_passes_with_the_move_reverted_reads_hollow_for_the_unit",
        "3": "test_a_commit_that_only_cites_the_ticket_adds_nothing_to_a_directory_expansion",
        "4": "test_a_commit_whose_subject_begins_with_the_ticket_still_expands",
    },
}

PROOF_TIMEOUT_S = 60

FIXTURE = "2cf3f1a70001"
MOVED = ("a", "b", "c")
PAD = "# padding so git sees a rename\n" * 20
PROOF = "proofs/test_fixture.py"
TOOTH = "test_the_moved_modules_are_there"


def _git(repo, *args, env=None):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          env=env or git_env())


def _env():
    return {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
            "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}


def _commit(repo, msg, day):
    at = f"2020-01-{day:02d}T00:00:00"
    _git(repo, "add", "-A", env=_env())
    _git(repo, "commit", "-qm", msg, env={**_env(), "GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at})
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _move_fixture(tmp: Path):
    """A repo whose one build commit MOVES old/{a,b,c}.py to new/, a commons holding the ticket,
    and a decompose berth naming the three sources as the build's writes_to."""
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo / "proofs", repo / "old", commons / "tickets"):
        d.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main", env=_env())
    for m in MOVED:
        (repo / "old" / f"{m}.py").write_text(f"NAME = {m!r}\n" + PAD)
    (repo / "proofs" / "steady.txt").write_text("the build never touches this\n")
    (repo / PROOF).write_text(f'PROVES = {{"{FIXTURE}": {{"1": "{TOOTH}"}}}}\n')
    _commit(repo, "before the build", 1)
    (repo / "new").mkdir()
    for m in MOVED:
        _git(repo, "mv", f"old/{m}.py", f"new/{m}.py", env=_env())
    _commit(repo, f"{FIXTURE}: the build moves old/ to new/", 3)
    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose",
                                 "sub_problems": [{"what": "the build", "kind": "build",
                                                   "writes_to": [f"old/{m}.py" for m in MOVED]}]}))
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": PROOF}]}))
    return repo, commons, berths


def _measure(tooth_files: list[str]):
    """Bound at call time: the hollow of this ticket reverts hollow.py."""
    from cairn.devices.tester.hollow import measure
    from cairn.devices.tester.stand_in import StandIn
    repo, commons, berths = _move_fixture(scratch_dir("cairn-hollowunit-"))
    runner = StandIn(repo, {PROOF: {TOOTH: tooth_files}})
    f = measure(FIXTURE, repo_root=repo, commons=commons, berths_root=berths, timeout=60, tester=runner)
    return f, runner


def _the_unit(f: dict) -> dict:
    units = f.get("move_units") or []
    assert len(units) == 1, ("one move, one unit", units)
    return units[0]


def test_a_build_that_moves_several_files_is_reverted_as_one_unit_and_run_once():
    """THE DISCRIMINATING TOOTH. Per-file reversion runs the proof once per moved file (1 + 3
    calls); the unit runs it once for the move (1 + 1), and its one reading names all three."""
    f, runner = _measure([f"new/{m}.py" for m in MOVED])
    assert len(runner.calls) == 2, ("baseline + one run for the move", len(runner.calls), f["measured"])
    unit = _the_unit(f)
    assert sorted(unit["files"]) == [f"new/{m}.py" for m in MOVED], unit
    assert unit["teeth"] == [TOOTH], unit
    for m in MOVED:
        assert f["measured"].get(f"new/{m}.py") == [TOOTH], f["measured"]
        assert f["moved"].get(f"new/{m}.py") == f"old/{m}.py", f["moved"]
    assert f["hollow"] == [] and f["verdict"] == "green", (f["hollow"], f["reasons"])


def test_a_proof_that_passes_with_the_move_reverted_reads_hollow_for_the_unit():
    """A tooth that reads only a file the build never touched stays green with the move taken
    back, so the unit, and every file in it, reads HOLLOW."""
    f, runner = _measure(["proofs/steady.txt"])
    assert len(runner.calls) == 2, len(runner.calls)
    unit = _the_unit(f)
    assert unit["teeth"] == [], unit
    assert sorted(f["hollow"]) == [f"new/{m}.py" for m in MOVED], f["hollow"]


def _dir_fixture():
    """A repo with dir/{x,y,z}.py at the anchor; after it, the ticket's own build commit changes
    x, a commit whose SUBJECT cites the ticket mid-sentence changes y, and one citing it only in
    the body changes z."""
    repo = scratch_dir("cairn-hollowdirs-") / "repo"
    (repo / "dir").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main", env=_env())
    for n in "xyz":
        (repo / "dir" / f"{n}.py").write_text(f"{n} = 1\n")
    anchor = _commit(repo, "before the build", 1)
    (repo / "dir" / "x.py").write_text("x = 2\n")
    _commit(repo, f"{FIXTURE}: the build changes x", 3)
    (repo / "dir" / "y.py").write_text("y = 2\n")
    _commit(repo, f"other: a scrub that cites {FIXTURE} in its subject", 4)
    (repo / "dir" / "z.py").write_text("z = 2\n")
    _commit(repo, f"other: a body mention\n\nsee {FIXTURE}", 5)
    return repo, anchor


def _expand():
    from cairn.devices.tester.hollow import _expand_dirs
    repo, anchor = _dir_fixture()
    files, skips = _expand_dirs(["dir"], anchor, repo, tid=FIXTURE)
    return files, skips


def test_a_commit_that_only_cites_the_ticket_adds_nothing_to_a_directory_expansion():
    files, _ = _expand()
    assert "dir/y.py" not in files, ("a subject that cites the ticket is not its build", files)
    assert "dir/z.py" not in files, ("a body mention is not its build", files)


def test_a_commit_whose_subject_begins_with_the_ticket_still_expands():
    files, skips = _expand()
    assert files == ["dir/x.py"], (files, skips)


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
