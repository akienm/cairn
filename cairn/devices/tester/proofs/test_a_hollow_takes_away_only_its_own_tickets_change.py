"""Teeth for ticket 9fbffaad248a — a hollow takes away only its own ticket's change to a file.

MEASURED 2026-11-14: the 852b hollow reverted scratch.py whole to 29f2393aa463, dropping
e4be129fd (d95796cdfb9b) and d839314f7 (0c2c3f53c2be). MEASURED AGAIN 2026-12-27: 924eaff8ad37's
hollow (28c430245) reverted outline_check.py whole to a217f7bf9, taking away its build 1fd3746da
and eleven later commits by ten other tickets (+387/-27), so its two red teeth could not say
whose change they caught. The whole-file revert answers "this file as it stood at the anchor";
the counterfactual is "this build never happened". So when other tickets changed the file after
the anchor, only the build's own hunks come off; where they will not come off over the later
change, the run refuses by name and never falls back to the whole file.

The fixture: c0 lays down ``f.py`` with ``a()`` near the top. Ticket A's build (it names the
ticket) changes ``a()`` to return 2. A later ticket B appends ``b()`` far below (or, for clause
2, also edits A's own line). Fixture proofs declare A's clause and check ``a()`` or ``b()``.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.tester.hollow import HollowUnmeasurable, measure  # noqa: E402
from cairn.tools.scratch.scratch import git_env, scratch_dir  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

# Three fixture measures, each a handful of child runs; sized like its sibling
# test_hollow_takes_away_the_build_not_the_years_since.py (315 s), which runs five.
PROOF_TIMEOUT_S = 315

PROVES = {
    "9fbffaad248a": {
        "1": "test_a_later_tickets_change_stays_and_the_builds_own_comes_off",
        "2": "test_a_later_change_over_the_builds_own_line_is_refused_by_name",
        "3": "test_with_no_later_change_by_others_the_whole_file_revert_stands",
    },
}

FIXTURE = "f1x79fbffaad"
LATER = "b0b19fbffaad"

_PAD = "".join(f"PAD_{i} = {i}\n" for i in range(12))  # keeps B's append outside A's hunk

_PROOF = '''\
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import f

PROVES = {"%s": {"1": "%s"}}

def %s():
    try:
        return %s
    except Exception:
        return False

if __name__ == "__main__":
    ok = %s()
    print(("ok" if ok else "FAIL") + " %s")
    raise SystemExit(0 if ok else 1)
'''


def _proof_src(name: str, expr: str) -> str:
    return _PROOF % (FIXTURE, name, name, expr, name, name)


def _git(repo, *args, at=None):
    env = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}
    if at:
        env.update(GIT_AUTHOR_DATE=at, GIT_COMMITTER_DATE=at)
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env)


def _fixture(later: str) -> tuple[Path, Path, Path, str, str | None]:
    """later: 'appends' (B appends b() far below), 'overlaps' (B also edits A's own line), or
    'none' (no B). Returns repo, commons, berths, A's sha and B's sha (None without B)."""
    tmp = scratch_dir("cairn-hollow-own-ticket-")
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo / "proofs", commons / "tickets"):
        d.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    (repo / "f.py").write_text("def a():\n    return 1\n\n\n" + _PAD)
    (repo / "proofs" / "test_checks_a.py").write_text(_proof_src("test_a_is_two", "f.a() == 2"))
    (repo / "proofs" / "test_checks_b.py").write_text(
        _proof_src("test_b_is_three", "getattr(f, 'b', lambda: 0)() == 3"))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "before the build", at="2020-01-01T00:00:00")

    src = (repo / "f.py").read_text().replace("    return 1\n", "    return 2\n", 1)
    (repo / "f.py").write_text(src)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", f"{FIXTURE}: the build", at="2020-01-03T00:00:00")
    a = _git(repo, "rev-parse", "HEAD").stdout.strip()

    b = None
    if later != "none":
        src = (repo / "f.py").read_text() + "\n\ndef b():\n    return 3\n"
        if later == "overlaps":
            src = src.replace("    return 2\n", "    return 2  # touched by the later ticket\n", 1)
        (repo / "f.py").write_text(src)
        _git(repo, "add", "-A")
        _git(repo, "commit", "-qm", f"{LATER}: the later ticket", at="2020-01-05T00:00:00")
        b = _git(repo, "rev-parse", "HEAD").stdout.strip()

    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose",
                                 "sub_problems": [{"what": "the build", "kind": "build",
                                                   "writes_to": ["f.py"]}]}))
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME"}]}))
    return repo, commons, berths, a, b


def _measure(fixture, proof: str):
    repo, commons, berths, _, _ = fixture
    return measure(FIXTURE, repo_root=repo, commons=commons, berths_root=berths, timeout=60,
                   log=lambda m: None, proofs=[str(repo / "proofs" / proof)])


def test_a_later_tickets_change_stays_and_the_builds_own_comes_off():
    """Clause 1: B appended b() after A's build. A's hollow leaves b() in place (the proof that
    checks b() stays green, so f.py reads HOLLOW for it) and takes A's change away (the proof
    that checks a() reds), in hunk mode both times."""
    fx = _fixture("appends")
    keeps = _measure(fx, "test_checks_b.py")
    assert keeps["hollow"] == ["f.py"], \
        f"B's later change was taken away with A's: measured={keeps['measured']} hollow={keeps['hollow']}"
    assert keeps.get("revert_mode", {}).get("f.py") == "hunks", keeps.get("revert_mode")
    takes = _measure(fx, "test_checks_a.py")
    assert takes["measured"].get("f.py") == ["test_a_is_two"], takes["measured"]
    assert takes.get("revert_mode", {}).get("f.py") == "hunks", takes.get("revert_mode")


def test_a_later_change_over_the_builds_own_line_is_refused_by_name():
    """Clause 2: B also edited A's own line, so A's hunk will not come off over it. measure
    raises, naming f.py, A's commit and B's commit, and returns no reading at all."""
    fx = _fixture("overlaps")
    a, b = fx[3], fx[4]
    try:
        got = _measure(fx, "test_checks_a.py")
    except HollowUnmeasurable as why:
        said = str(why)
        assert "f.py" in said and a[:12] in said and b[:12] in said, said
        return
    raise AssertionError(f"an overlapping later change returned a reading (a whole-file fallback): "
                         f"measured={got['measured']} revert_mode={got.get('revert_mode')}")


def test_with_no_later_change_by_others_the_whole_file_revert_stands():
    """Clause 3: with no later change by another ticket the whole-file revert stands and reads
    as it always has."""
    f = _measure(_fixture("none"), "test_checks_a.py")
    assert f["measured"].get("f.py") == ["test_a_is_two"], f["measured"]
    assert f.get("revert_mode", {}).get("f.py") == "whole-file", f.get("revert_mode")


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
