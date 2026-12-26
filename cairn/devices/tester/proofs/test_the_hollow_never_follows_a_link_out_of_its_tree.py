"""Teeth for ticket 17bc1106e33f: the hollow never follows a laid link out of its worktree.

MEASURED 2026-12-25 on akiendelllinux: 67edff8efd4d's first hollow reading called
cairn/devices/cc/0/bin/reboot-ready hollow. The base link at c306eef38 was absolute, into
/home/akien/dev/src/wt-67edff8efd4d/..., which still existed. 2c94bb60a6ab's revert laid that link
in the hollow worktree, and the tooth read the build's own bytes through it. Once the worktree was
cleared the tooth redded (asus re-seal 7386bd81b, 0 hollow). A reading that depends on whether an
outside tree happens to exist is no counterfactual, so a laid link whose target resolves outside the
hollow worktree is taken away, and the subject is HollowUnmeasurable, named.

The fixture is a two-commit repo. Before the build, bin/v is an ABSOLUTE link to a live file
outside the repo that already holds the build's bytes ("new"). The build replaces bin/v with a
100755 file "new" and edits zz_other.py. Under the old revert the link is laid, the stand-in
follows it, the tooth stays green and bin/v reads hollow: the false reading, reproduced.

The names are bound at call time, never at import, so a hollow revert of hollow.py reds a tooth
instead of crashing the proof.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import git_env, scratch_dir  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROOF_TIMEOUT_S = 60

PROOF_TIMEOUT_S = 60

PROVES = {
    "17bc1106e33f": {
        "1": "test_a_link_out_of_the_tree_is_refused_and_not_left_behind",
        "2": "test_measure_refuses_the_link_subject_loudly",
    },
}

FIXTURE = "f1x0u7s1de00"

_PROOF_SRC = '''\
PROVES = {"%s": {"1": "test_v_is_new"}}

def test_v_is_new():
    return True

if __name__ == "__main__":
    print("ok test_v_is_new")
''' % FIXTURE

_ENV = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
        "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=_ENV)


def _mode(repo, rel):
    out = _git(repo, "ls-files", "-s", "--", rel).stdout
    return out.split(None, 1)[0] if out.strip() else ""


def _fixture(tmp: Path) -> tuple[Path, Path, Path, str, Path]:
    """Repo + commons + berths + an outside file; bin/v's base is an absolute link to that file.
    Returns (repo, commons, berths, base sha, outside file)."""
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    outside = tmp / "elsewhere" / "v"
    for d in (repo / "proofs", repo / "bin", commons / "tickets", outside.parent):
        d.mkdir(parents=True)
    outside.write_text("new\n")
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "core.fileMode", "true")
    _git(repo, "config", "core.symlinks", "true")
    os.symlink(str(outside), repo / "bin" / "v")
    (repo / "zz_other.py").write_text("MARK = 'before the build'\n")
    (repo / "proofs" / "test_fixture.py").write_text(_PROOF_SRC)
    _git(repo, "add", "-A")
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "before the build"], env={
        **_ENV, "GIT_AUTHOR_DATE": "2020-01-01T00:00:00", "GIT_COMMITTER_DATE": "2020-01-01T00:00:00"},
        capture_output=True)
    base = _git(repo, "rev-parse", "HEAD").stdout.strip()
    assert _mode(repo, "bin/v") == "120000", f"fixture: bin/v is not a link at base: {_mode(repo, 'bin/v')!r}"

    (repo / "bin" / "v").unlink()
    (repo / "bin" / "v").write_text("new\n")
    (repo / "bin" / "v").chmod(0o755)
    (repo / "zz_other.py").write_text("MARK = 'after the build'\n")
    _git(repo, "add", "-A")
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", f"{FIXTURE}: the build"], env={
        **_ENV, "GIT_AUTHOR_DATE": "2020-01-03T00:00:00", "GIT_COMMITTER_DATE": "2020-01-03T00:00:00"},
        capture_output=True)
    assert _mode(repo, "bin/v") == "100755", f"fixture: the build did not make v a file: {_mode(repo, 'bin/v')!r}"

    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose",
                                 "sub_problems": [{"what": "the build", "kind": "build",
                                                   "writes_to": ["bin/v", "zz_other.py"]}]}))
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": "proofs/test_fixture.py"}]}))
    return repo, commons, berths, base, outside


def _worktree(repo: Path, tmp: Path) -> Path:
    wt = tmp / "wt"
    proc = _git(repo, "worktree", "add", "-q", "--detach", str(wt), "HEAD")
    assert proc.returncode == 0, proc.stderr
    return wt


def _untouched(repo: Path, outside: Path) -> None:
    assert _mode(repo, "bin/v") == "100755" and not (repo / "bin" / "v").is_symlink(), \
        "the revert leaked into the repo's own tree"
    assert (repo / "bin" / "v").read_text() == "new\n", "the repo's own bin/v was written"
    assert outside.read_text() == "new\n", "the outside file was written through the link"


def test_a_link_out_of_the_tree_is_refused_and_not_left_behind():
    """Outcome 1: _revert raises HollowUnmeasurable naming bin/v, and no link is left in the worktree."""
    from cairn.devices.tester.hollow import HollowUnmeasurable, _revert
    tmp = scratch_dir("cairn-hollowout-")
    repo, _c, _b, base, outside = _fixture(tmp)
    wt = _worktree(repo, tmp)
    try:
        how = _revert(wt, base, "bin/v", repo_root=repo)
    except HollowUnmeasurable as exc:
        assert "bin/v" in str(exc), f"the refusal does not name the subject: {exc}"
    else:
        raise AssertionError(f"the revert laid a link out of the tree and went on ({how!r})")
    v = wt / "bin" / "v"
    assert not v.is_symlink(), f"a link out of the tree was left in the worktree: {os.readlink(v)}"
    _untouched(repo, outside)


def test_measure_refuses_the_link_subject_loudly():
    """Outcome 2: measure raises HollowUnmeasurable rather than read bin/v through the outside link."""
    from cairn.devices.tester.hollow import HollowUnmeasurable, measure
    from cairn.devices.tester.stand_in import StandIn
    tmp = scratch_dir("cairn-hollowout-")
    repo, commons, berths, _base, outside = _fixture(tmp)
    stand_in = StandIn(repo, {"proofs/test_fixture.py": {"test_v_is_new": ["bin/v"]}})
    try:
        f = measure(FIXTURE, repo_root=repo, commons=commons, berths_root=berths, timeout=60,
                    tester=stand_in)
    except HollowUnmeasurable as exc:
        assert "bin/v" in str(exc), f"the refusal does not name the subject: {exc}"
    else:
        raise AssertionError(f"measure read bin/v through a link out of its tree: "
                             f"measured={f.get('measured')} hollow={f.get('hollow')}")
    _untouched(repo, outside)


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
