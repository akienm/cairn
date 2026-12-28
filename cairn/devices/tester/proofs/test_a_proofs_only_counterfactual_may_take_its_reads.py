"""Teeth for ticket ac4800fd6fd1: a proofs-only build's named counterfactual may take its reads.

MEASURED 2026-12-27: 3213aed6b00c is a proofs-only build. Its one tooth is green from birth, and
its PROVES names only itself, so the subject reading has no earlier ticket to revert before. Its
only hollow is a named counterfactual (--revert-patch) over its subject, reseal.py. hollow.measure
admitted a patch file only if writes_to named it, so the plan listed reseal.py in writes_to though
the build never writes it. The outline check found that this contradicts outline 9.3.5.1.2.1
(question open-8ea50ca1cf33). The orchestrator ruled that the door was wrong for a proofs-only
build: that build's work is a tooth, and the honest counterfactual takes away what the tooth reads.

Each fixture is a two-commit repo. m.py's f() returns 2 from the first commit. The proofs-only
ticket's build commit adds only its proof, whose one declared tooth reads f() == 2, and its
outcomes read m.py. The code ticket's build commit changes n.py, and its outcomes also read m.py.
Neither ticket names zz.py.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import git_env, scratch_dir  # noqa: E402

# The clauses are measure's own, so the proof runner is the stand-in (ticket bd1e927fdec8).
PROOF_TIMEOUT_S = 30

PROVES = {
    "ac4800fd6fd1": {
        "1": "test_a_proofs_only_patch_over_a_read_file_is_measured",
        "2": "test_the_same_patch_on_a_code_ticket_is_refused",
        "3": "test_a_patch_to_a_file_neither_written_nor_read_is_refused_for_both",
    },
}

PROOFS_ONLY, CODE = "ac48proofs01", "ac48code0001"

_PROOF_SRC = '''\
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

PROVES = {"%s": {"1": "test_f_is_two"}}

def test_f_is_two():
    import m
    return m.f() == 2

if __name__ == "__main__":
    ok = test_f_is_two()
    print(("ok" if ok else "FAIL") + " test_f_is_two")
    raise SystemExit(0 if ok else 1)
'''

# The counterfactuals, as plain `git diff`s over each fixture's HEAD.
TAKES_THE_SUBJECT = ("diff --git a/m.py b/m.py\n--- a/m.py\n+++ b/m.py\n@@ -1,2 +1,2 @@\n"
                     " def f():\n-    return 2\n+    return 1\n")
NEITHER = ("diff --git a/zz.py b/zz.py\n--- a/zz.py\n+++ b/zz.py\n@@ -1 +1 @@\n"
           "-Z = 1\n+Z = 0\n")


def _stand_in(repo):
    """The proof runner for the fixture (ticket bd1e927fdec8): its tooth imports m. Bound at call
    time, because a hollow of the tester reverts stand_in.py."""
    from cairn.devices.tester.stand_in import StandIn
    return StandIn(repo, {"proofs/test_fixture.py": {"test_f_is_two": ["m.py"]}})


def _git(repo, *args, env=None):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          env=env or git_env())


def _fixture(tmp: Path, tid: str) -> tuple[Path, Path, Path]:
    """Repo + commons + berth store for one ticket. A proofs-only ticket's build adds its proof;
    a code ticket's build changes n.py, with the proof standing from the first commit."""
    proofs_only = tid == PROOFS_ONLY
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo / "proofs", commons / "tickets", berths):
        d.mkdir(parents=True)
    env = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}
    proof = repo / "proofs" / "test_fixture.py"
    _git(repo, "init", "-q", "-b", "main", env=env)
    (repo / "m.py").write_text("def f():\n    return 2\n")
    (repo / "n.py").write_text("N = 'before the build'\n")
    (repo / "zz.py").write_text("Z = 1\n")
    if not proofs_only:
        proof.write_text(_PROOF_SRC % tid)
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", "before the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-01T00:00:00", "GIT_COMMITTER_DATE": "2020-01-01T00:00:00"})
    if proofs_only:
        proof.write_text(_PROOF_SRC % tid)
    else:
        (repo / "n.py").write_text("N = 'after the build'\n")
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", f"{tid}: the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-03T00:00:00", "GIT_COMMITTER_DATE": "2020-01-03T00:00:00"})

    writes = ["proofs/test_fixture.py"] if proofs_only else ["n.py"]
    (commons / "tickets" / f"{tid}-fixture.json").write_text(json.dumps({
        "id": tid, "outcomes": [{"n": 1, "claim": "f() is two", "writes_to": writes,
                                 "reads": ["m.py"], "after": []}]}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": tid, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": "proofs/test_fixture.py"}]}))
    return repo, commons, berths


def _measure(tid: str, text: str) -> dict:
    """Measure one fixture ticket under one named patch (bound at call time: the build changes
    hollow.py). The patch must never leak into the repo."""
    from cairn.devices.tester.hollow import measure
    tmp = scratch_dir("cairn-hollowreads-")
    repo, commons, berths = _fixture(tmp, tid)
    p = tmp / "counterfactual-0.patch"
    p.write_text(text)
    try:
        return measure(tid, repo_root=repo, commons=commons, berths_root=berths, timeout=60,
                       patches=[str(p)], tester=_stand_in(repo))
    finally:
        assert (repo / "m.py").read_text() == "def f():\n    return 2\n", "the patch leaked into the repo"
        assert (repo / "zz.py").read_text() == "Z = 1\n", "the patch leaked into the repo"


def _refused(tid: str, text: str, word: str) -> None:
    from cairn.devices.tester.hollow import HollowUnmeasurable
    try:
        f = _measure(tid, text)
    except HollowUnmeasurable as why:
        assert "counterfactual-0.patch" in str(why) and word in str(why), str(why)
    else:
        raise AssertionError(f"{tid}: a patch over {word} was measured, not refused "
                             f"(measured {f.get('measured')!r})")


def test_a_proofs_only_patch_over_a_read_file_is_measured():
    """THE DISCRIMINATING TOOTH: the proofs-only ticket writes only its proof and reads m.py. The
    patch takes m.py's f() back to 1, which is the tooth's subject, so it is measured and the
    declared tooth reds."""
    f = _measure(PROOFS_ONLY, TAKES_THE_SUBJECT)
    assert f["measured"] == {"m.py": ["test_f_is_two"]}, (f["measured"], f.get("skipped"))
    assert (f.get("revert_mode") or {}).get("m.py") == "patch", f.get("revert_mode")
    assert f["hollow"] == [], (f["hollow"], f.get("reasons"))


def test_the_same_patch_on_a_code_ticket_is_refused():
    """A code ticket's work is its code. It writes n.py and only reads m.py, so a patch over m.py
    would take away something it did not build. It is refused, naming m.py."""
    _refused(CODE, TAKES_THE_SUBJECT, "m.py")


def test_a_patch_to_a_file_neither_written_nor_read_is_refused_for_both():
    """zz.py is in neither ticket's writes_to nor reads, so neither may take it away."""
    for tid in (PROOFS_ONLY, CODE):
        _refused(tid, NEITHER, "zz.py")


def main() -> int:
    bad = 0
    for name in PROVES["ac4800fd6fd1"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            bad += 1
            print(f"  FAIL  {name}\n        {type(exc).__name__}: {str(exc)[:600]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
