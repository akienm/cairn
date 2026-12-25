"""Teeth for ticket 2c94bb60a6ab — the hollow reverts a subject whose base mode is a symlink.

MEASURED 2026-12-25 on akiendelllinux: asus's close of 67edff8efd4d was refused (rc=6) with
"cairn/devices/cc/0/bin/reboot-ready has mode 120000; only 100644/100755 are reverted". At the
revert base that path was a tracked symlink (the stray one 26cba557b carried); 67ed's build
turned it into a 100755 file. bfcb0d1cab45 put symlink modes out of bounds because no build had
changed one yet. The counterfactual "this build never happened" is the link, so the hollow
restores the link.

The fixture is a two-commit repo. Before the build, bin/v is a symlink to v.old (bytes "old");
the build replaces it with a 100755 file (bytes "new") and edits zz_other.py, which nothing
checks. Teeth 1 and 2 drive the revert and restore over a linked worktree of the fixture; tooth 3
drives measure end to end, with the stand-in (which follows links, so the reverted v reads v.old's
bytes, not HEAD's).

The names this build adds or changes are bound at call time, never at import, so a hollow
revert of hollow.py reds a tooth instead of crashing the proof (as 9319e731c0b7's did).
160000 and other unknown modes stay HollowUnmeasurable; the code that raises predates this
build, and a guard a hollow build passes is no tooth (Law 8).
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

PROVES = {
    "2c94bb60a6ab": {
        "1": "test_a_symlink_base_is_reverted_to_the_link",
        "2": "test_the_restore_puts_heads_file_back",
        "3": "test_measure_reads_the_link_subject_and_restores_it_before_the_next",
    },
}

FIXTURE = "f1x75y41ink0"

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


def _fixture(tmp: Path) -> tuple[Path, Path, Path, str]:
    """Repo + commons + berth store; the build commit turns bin/v from a link into a 100755 file.
    Returns (repo, commons, berths, base sha)."""
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo / "proofs", repo / "bin", commons / "tickets"):
        d.mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "core.fileMode", "true")
    _git(repo, "config", "core.symlinks", "true")
    (repo / "bin" / "v.old").write_text("old\n")
    os.symlink("v.old", repo / "bin" / "v")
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
    return repo, commons, berths, base


def _worktree(repo: Path, tmp: Path) -> Path:
    wt = tmp / "wt"
    proc = _git(repo, "worktree", "add", "-q", "--detach", str(wt), "HEAD")
    assert proc.returncode == 0, proc.stderr
    return wt


def _repo_untouched(repo: Path) -> None:
    assert _mode(repo, "bin/v") == "100755" and not (repo / "bin" / "v").is_symlink(), \
        "the revert leaked into the repo's own tree"
    assert (repo / "bin" / "v").read_text() == "new\n", "the repo's own bin/v was written"


def test_a_symlink_base_is_reverted_to_the_link():
    """Outcome 1: _revert leaves bin/v a link reading v.old, index mode 120000, in the worktree only."""
    from cairn.devices.tester.hollow import _revert
    tmp = scratch_dir("cairn-hollowlink-")
    repo, _c, _b, base = _fixture(tmp)
    wt = _worktree(repo, tmp)
    how = _revert(wt, base, "bin/v", repo_root=repo)
    v = wt / "bin" / "v"
    assert v.is_symlink(), f"bin/v is not a link after the revert ({how!r})"
    assert os.readlink(v) == "v.old", os.readlink(v)
    assert _mode(wt, "bin/v") == "120000", _mode(wt, "bin/v")
    assert how.startswith("reverted"), how
    assert (wt / "bin" / "v.old").read_text() == "old\n", "the revert wrote through the link"
    _repo_untouched(repo)


def test_the_restore_puts_heads_file_back():
    """Outcome 2: _restore after that revert leaves HEAD's 100755 file, bytes and index mode."""
    from cairn.devices.tester.hollow import _restore, _revert
    tmp = scratch_dir("cairn-hollowlink-")
    repo, _c, _b, base = _fixture(tmp)
    wt = _worktree(repo, tmp)
    _revert(wt, base, "bin/v", repo_root=repo)
    _restore(wt, "bin/v")
    v = wt / "bin" / "v"
    assert not v.is_symlink(), "bin/v is still a link after the restore"
    assert v.read_text() == "new\n", v.read_text()
    assert os.stat(v).st_mode & 0o111, "HEAD's exec bit was not restored"
    assert _mode(wt, "bin/v") == "100755", _mode(wt, "bin/v")
    assert (wt / "bin" / "v.old").read_text() == "old\n", "the restore wrote through the link"
    _repo_untouched(repo)


def test_measure_reads_the_link_subject_and_restores_it_before_the_next():
    """Outcome 3: measure reverts v to the link (its tooth reds: the link reads v.old's bytes), then
    measures zz_other.py against HEAD's v (nothing reds, so it reads hollow)."""
    from cairn.devices.tester.hollow import measure
    from cairn.devices.tester.stand_in import StandIn
    tmp = scratch_dir("cairn-hollowlink-")
    repo, commons, berths, _base = _fixture(tmp)
    stand_in = StandIn(repo, {"proofs/test_fixture.py": {"test_v_is_new": ["bin/v"]}})
    f = measure(FIXTURE, repo_root=repo, commons=commons, berths_root=berths, timeout=60,
                tester=stand_in)
    assert f["measured"].get("bin/v") == ["test_v_is_new"], (f["measured"], f.get("skipped"))
    assert f["measured"].get("zz_other.py") == [], f["measured"]
    assert f["hollow"] == ["zz_other.py"], f["hollow"]
    _repo_untouched(repo)


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
