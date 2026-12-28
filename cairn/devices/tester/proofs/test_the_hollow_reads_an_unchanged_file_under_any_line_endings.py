"""Teeth for ticket 7c0a7bc40e90 — the hollow reads a file the build never changed as unwritten
when the checkout's line endings differ from git's.

MEASURED 2026-12-28 on akienlivingroom (Windows, core.autocrlf=true): git stored a file LF and
checked it out CRLF. _revert compared the worktree's raw bytes with the blob, so a file no build
had touched came back "reverted", no tooth redded, and the hollow called it hollow.

Every fixture commits its exact bytes with core.autocrlf=false and then sets it true, so the
checkouts the hollow makes convert line endings on Linux as they do on Windows. Two files stand
unchanged: one git stores LF (checked out CRLF) and one git stores CRLF (checked out as stored).
The second is there because ``git hash-object --path`` calls it changed; ``git diff`` does not.

_revert and measure are bound at call time, so a hollow revert of hollow.py reds a tooth.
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

PROOF_TIMEOUT_S = 120

PROVES = {
    "7c0a7bc40e90": {
        "1": "test_an_unchanged_file_reads_unwritten_under_any_line_endings",
        "2": "test_a_changed_file_is_still_reverted_to_the_anchor",
    },
}

FIXTURE = "f1x7c0a11ne5"

_PROOF_SRC = '''\
PROVES = {"%s": {"1": "test_subject_is_new"}}

def test_subject_is_new():
    return True

if __name__ == "__main__":
    print("ok test_subject_is_new")
''' % FIXTURE

_ENV = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
        "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}

_LF = b"".join(b"LINE_%d = %d\n" % (i, i) for i in range(40))
_CRLF = _LF.replace(b"\n", b"\r\n")


def _git(repo, *args, at=None) -> str:
    env = {**_ENV, **({"GIT_AUTHOR_DATE": at, "GIT_COMMITTER_DATE": at} if at else {})}
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=env)
    assert proc.returncode == 0, (args, proc.stderr)
    return proc.stdout.strip()


def _fixture() -> tuple[Path, Path, str]:
    """(tmp, repo, anchor): the build changes subject.py (stored LF) and the mode of tool.py; it
    leaves kept_lf.py and kept_crlf.py alone. The repo then converts line endings on checkout."""
    tmp = scratch_dir("cairn-hollowcrlf-")
    repo = tmp / "repo"
    (repo / "proofs").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "core.autocrlf", "false")
    for name in ("kept_lf.py", "subject.py", "tool.py"):
        (repo / name).write_bytes(_LF)
    (repo / "kept_crlf.py").write_bytes(_CRLF)
    (repo / "proofs" / "test_fixture.py").write_bytes(_PROOF_SRC.encode())
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "before the build", at="2020-01-01T00:00:00")
    anchor = _git(repo, "rev-parse", "HEAD")
    (repo / "subject.py").write_bytes(_LF + b"BUILT = 1\n")
    _git(repo, "add", "subject.py")
    _git(repo, "update-index", "--chmod=+x", "tool.py")
    _git(repo, "commit", "-qm", f"{FIXTURE}: the build", at="2020-01-03T00:00:00")
    _git(repo, "config", "core.autocrlf", "true")
    # the repo's own copy is checked out again, as a box with this setting holds it: the stand-in
    # compares the hollow's checkout with it byte for byte
    for name in ("kept_lf.py", "subject.py", "tool.py"):
        (repo / name).unlink()
    _git(repo, "checkout", "-q", "--", ".")
    return tmp, repo, anchor


def _worktree(tmp: Path, repo: Path) -> Path:
    wt = tmp / "wt"
    _git(repo, "worktree", "add", "-q", "--detach", str(wt), "HEAD")
    assert (wt / "kept_lf.py").read_bytes() == _CRLF, "fixture: the checkout did not convert line endings"
    assert (wt / "kept_crlf.py").read_bytes() == _CRLF, "fixture: the CRLF blob was not checked out as stored"
    return wt


def test_an_unchanged_file_reads_unwritten_under_any_line_endings():
    """Outcome 1: _revert calls both untouched files unchanged and leaves their bytes alone, and
    measure lists them as unwritten, not hollow, beside the subject the build did write."""
    from cairn.devices.tester.hollow import _revert, measure
    from cairn.devices.tester.stand_in import StandIn
    tmp, repo, anchor = _fixture()
    wt = _worktree(tmp, repo)
    for rel in ("kept_lf.py", "kept_crlf.py"):
        how = _revert(wt, anchor, rel, repo_root=repo)
        assert how == "unchanged", f"{rel}, which no build changed, came back {how!r}"
        assert (wt / rel).read_bytes() == _CRLF, f"{rel} was called unchanged and rewritten"

    commons, berths = tmp / "commons", tmp / "berths"
    (commons / "tickets").mkdir(parents=True)
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}))
    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose", "sub_problems": [
        {"what": "the build", "kind": "build",
         "writes_to": ["subject.py", "kept_lf.py", "kept_crlf.py"]}]}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": "proofs/test_fixture.py"}]}))
    f = measure(FIXTURE, repo_root=repo, commons=commons, berths_root=berths, timeout=60,
                tester=StandIn(repo, {"proofs/test_fixture.py": {"test_subject_is_new": ["subject.py"]}}))
    assert f["hollow"] == [], ("a file the build never changed read hollow", f["hollow"])
    assert sorted(f["unchanged"]) == ["kept_crlf.py", "kept_lf.py"], (f["unchanged"], f["skipped"])
    assert f["measured"].get("subject.py") == ["test_subject_is_new"], f["measured"]


def test_a_changed_file_is_still_reverted_to_the_anchor():
    """Outcome 2: in the same checkout the build's own changes come back reverted: the subject
    holds the anchor's content, and a file whose mode alone changed has the anchor's mode."""
    from cairn.devices.tester.hollow import _revert
    tmp, repo, anchor = _fixture()
    wt = _worktree(tmp, repo)
    how = _revert(wt, anchor, "subject.py", repo_root=repo)
    assert how.startswith("reverted"), f"a file the build changed came back {how!r}"
    assert (wt / "subject.py").read_bytes().replace(b"\r\n", b"\n") == _LF, "not the anchor's content"
    how = _revert(wt, anchor, "tool.py", repo_root=repo)
    assert how.startswith("reverted"), f"a mode-only change came back {how!r}"
    assert _git(wt, "ls-files", "-s", "--", "tool.py").startswith("100644 "), "the mode was not reverted"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
