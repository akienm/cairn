"""Teeth for ticket e82df9037b9d — the hollow measures a counterfactual named by a patch.

MEASURED 2026-11-29 on akiendell: 74aded3d7606's build cannot be hollow-measured. Its whole-file
revert takes away a later ticket's code in the same file, and its hunks do not reverse-apply onto
HEAD because that later commit (8cd54bef06d4) overlaps them. akiendell named the counterfactual by
hand instead, as two patches over HEAD, and measured them by hand. `cairn test --hollow T
--revert-patch P` lets the door take that reading: the patch is applied over HEAD in the scratch
worktree, every declared tooth runs, and the seal's anchor carries the patch's sha256.

The fixture for teeth 1-3 is a two-commit repo whose build commit changes m.py's f() from 1 to 2
and edits n.py, which nothing checks. Its proof's one declared tooth reads f() == 2. Tooth 4 stubs
measure and drives the CLI, the way test_a_hollow_seal_is_announced.py does, because a sealed run
inside the tester's sandbox cannot open a second one.
"""
from __future__ import annotations

import contextlib
import hashlib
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
    "e82df9037b9d": {
        "1": "test_a_patch_that_takes_the_build_away_reds_the_declared_tooth",
        "2": "test_a_patch_no_declared_tooth_reads_leaves_the_file_hollow",
        "3": "test_a_patch_that_will_not_apply_or_reaches_outside_writes_to_is_refused",
        "4": "test_the_cli_seals_the_patch_hash_beside_the_reading",
    },
}

FIXTURE = "e82dfixture1"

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
''' % FIXTURE

# The counterfactuals, as plain `git diff`s over the fixture's HEAD.
TAKES_THE_BUILD = ("diff --git a/m.py b/m.py\n--- a/m.py\n+++ b/m.py\n@@ -1,2 +1,2 @@\n"
                   " def f():\n-    return 2\n+    return 1\n")
READ_BY_NOTHING = ("diff --git a/m.py b/m.py\n--- a/m.py\n+++ b/m.py\n@@ -1,2 +1,3 @@\n"
                   "+# a comment no tooth reads\n def f():\n     return 2\n")
WILL_NOT_APPLY = ("diff --git a/m.py b/m.py\n--- a/m.py\n+++ b/m.py\n@@ -1,2 +1,2 @@\n"
                  " def f():\n-    return 3\n+    return 1\n")
OUTSIDE = ("diff --git a/zz.py b/zz.py\n--- a/zz.py\n+++ b/zz.py\n@@ -1 +1 @@\n"
           "-Z = 1\n+Z = 0\n")


def _stand_in(repo, sees_m=True):
    """The proof runner for the fixture (ticket bd1e927fdec8): its tooth imports m. Bound at call
    time: the hollow of bd1e927fdec8 reverts stand_in.py."""
    from cairn.devices.tester.stand_in import StandIn
    reads = ["m.py"] if sees_m else ["proofs/test_fixture.py"]
    return StandIn(repo, {"proofs/test_fixture.py": {"test_f_is_two": reads}})


def _git(repo, *args, env=None):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          env=env or git_env())


def _fixture(tmp: Path) -> tuple[Path, Path, Path]:
    """Repo + commons + berth store, wired like a real ticket whose build sets f() to 2."""
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    for d in (repo / "proofs", commons / "tickets"):
        d.mkdir(parents=True)
    env = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}
    _git(repo, "init", "-q", "-b", "main", env=env)
    (repo / "m.py").write_text("def f():\n    return 1\n")
    (repo / "n.py").write_text("N = 'before the build'\n")
    (repo / "zz.py").write_text("Z = 1\n")
    (repo / "proofs" / "test_fixture.py").write_text(_PROOF_SRC)
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", "before the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-01T00:00:00", "GIT_COMMITTER_DATE": "2020-01-01T00:00:00"})
    (repo / "m.py").write_text("def f():\n    return 2\n")
    (repo / "n.py").write_text("N = 'after the build'\n")
    _git(repo, "add", "-A", env=env)
    _git(repo, "commit", "-qm", f"{FIXTURE}: the build",
         env={**env, "GIT_AUTHOR_DATE": "2020-01-03T00:00:00", "GIT_COMMITTER_DATE": "2020-01-03T00:00:00"})

    berth = berths / "0" / "packets" / f"decompose-20200103T000000-{FIXTURE}.json"
    berth.parent.mkdir(parents=True)
    berth.write_text(json.dumps({"ticket": FIXTURE, "stage": "decompose",
                                 "sub_problems": [{"what": "the build", "kind": "build",
                                                   "writes_to": ["m.py", "n.py"]}]}))
    (commons / "tickets" / f"{FIXTURE}-fixture.json").write_text(json.dumps({"id": FIXTURE}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": FIXTURE, "direction": "forward", "actor": "fixture", "at": "2020-01-02T00:00:00",
         "to": "BUILDME", "proven_by": "proofs/test_fixture.py"}]}))
    return repo, commons, berths


def _measure(*texts: str, sees_m: bool = True) -> tuple[dict, list[Path]]:
    """Measure the fixture under the named patches (bound at call time: the build adds ``patches``)."""
    from cairn.devices.tester.hollow import measure
    tmp = scratch_dir("cairn-hollowpatch-")
    repo, commons, berths = _fixture(tmp)
    patches = []
    for i, text in enumerate(texts):
        p = tmp / f"counterfactual-{i}.patch"
        p.write_text(text)
        patches.append(p)
    f = measure(FIXTURE, repo_root=repo, commons=commons, berths_root=berths, timeout=60,
                patches=[str(p) for p in patches], tester=_stand_in(repo, sees_m))
    assert (repo / "m.py").read_text() == "def f():\n    return 2\n", "the patch leaked into the repo"
    return f, patches


def test_a_patch_that_takes_the_build_away_reds_the_declared_tooth():
    """THE DISCRIMINATING TOOTH: the patch sets f() back to 1 and the declared tooth reds; n.py,
    which the patch leaves alone, is not measured, because the patch replaces the per-file revert."""
    f, (p,) = _measure(TAKES_THE_BUILD)
    assert f["measured"] == {"m.py": ["test_f_is_two"]}, (f["measured"], f["skipped"])
    assert (f.get("revert_mode") or {}).get("m.py") == "patch", f.get("revert_mode")
    assert f.get("patches") == {str(p): hashlib.sha256(TAKES_THE_BUILD.encode()).hexdigest()}, \
        f.get("patches")
    assert f["hollow"] == [] and f["verdict"] == "green", (f["hollow"], f["reasons"])


def test_a_patch_no_declared_tooth_reads_leaves_the_file_hollow():
    """A patch that adds a comment reds nothing, so m.py reads hollow and its unseen diff is the
    patch itself: the operator is told exactly what was taken away."""
    # The patch is a comment, which f() == 2 cannot see; the stand-in says so by reading only the
    # proof's own file for this tooth, so the clause left to measure is what a green tooth makes.
    f, _ = _measure(READ_BY_NOTHING, sees_m=False)
    assert f["measured"] == {"m.py": []}, f["measured"]
    assert f["hollow"] == ["m.py"], f["hollow"]
    assert (f.get("unseen") or {}).get("m.py") == READ_BY_NOTHING, f.get("unseen")


def test_a_patch_that_will_not_apply_or_reaches_outside_writes_to_is_refused():
    """Neither is a counterfactual of this build: one does not fit HEAD, the other takes away a
    file the build did not write. Each is refused up front, naming the patch."""
    from cairn.devices.tester.hollow import HollowUnmeasurable
    for text, word in ((WILL_NOT_APPLY, "apply"), (OUTSIDE, "zz.py")):
        try:
            _measure(text)
        except HollowUnmeasurable as why:
            assert "counterfactual-0.patch" in str(why) and word in str(why), str(why)
        else:
            raise AssertionError(f"a patch naming {word!r} was measured, not refused")


def test_the_cli_seals_the_patch_hash_beside_the_reading():
    """--revert-patch reaches measure resolved, and the seal's anchor carries {patch: sha256}."""
    from cairn.devices.cairn.tools.scratch_bus.scratch_bus import scratch_bus
    from cairn.devices.tester import cli, hollow
    from cairn.tools import bus_client
    from cairn.tools.validation_store.validation_store import (
        persist_validation, read_validations, source_fingerprint)
    tid, tooth = "testinge82df", "test_nothing_is_nothing"
    comp = scratch_dir("testing-e82df9037b9d-cli") / "a_fixture_component"
    (comp / "proofs").mkdir(parents=True)
    proof = comp / "proofs" / "test_fixture.py"
    proof.write_text(f"def {tooth}():\n    assert True\n")
    (comp / "history.json").write_text("[]")
    persist_validation({"claim": "fixture proof green", "caller": Path(__file__).name,
                        "date": "2026-11-29T00:00:00", "method": "fixture seal", "verdict": "green",
                        "evidence": {"source_fingerprint": source_fingerprint(str(proof)),
                                     "teeth_green": [tooth]},
                        "falsifier": "the fixture's source moves",
                        "horizon": "until the fixture's source changes"}, proof_path=str(proof))
    patch = comp / "counterfactual.patch"
    patch.write_text(TAKES_THE_BUILD)
    sha = hashlib.sha256(TAKES_THE_BUILD.encode()).hexdigest()
    seen: dict = {}

    def _stub(*_a, **kw):
        seen.update(kw)
        return {"ticket": tid, "proofs": [str(proof)], "measured": {"a/file.py": [tooth]},
                "unran": {}, "hollow": [], "skipped": [], "reasons": [], "commit": "0" * 40,
                "verdict": "green", "anchor_rule": "first-build-commit", "anchor_journal": "0" * 40,
                "anchor_first_build": "1" * 40, "revert_mode": {"a/file.py": "patch"},
                "patches": {str(patch.resolve()): sha}}

    with contextlib.ExitStack() as stack:
        bus = stack.enter_context(scratch_bus("hollow_patch"))
        saved = bus_client.reach, hollow.measure
        bus_client.reach, hollow.measure = (lambda *_d: bus), _stub
        stack.callback(lambda: (setattr(bus_client, "reach", saved[0]), setattr(hollow, "measure", saved[1])))
        rc = cli.main(["--hollow", tid, "--revert-patch", str(patch), "--seal"])
    assert rc == 0, f"the hollow run exited {rc}"
    assert seen.get("patches") == [str(patch.resolve())], f"measure was handed {seen.get('patches')!r}"
    anchor = ((read_validations(str(proof))[-1].get("evidence") or {}).get("hollow_anchor") or {}).get(tid) or {}
    assert anchor.get("patch") == {str(patch.resolve()): sha}, f"the anchor carries {anchor!r}"


def main() -> int:
    bad = 0
    for name in PROVES["e82df9037b9d"].values():
        try:
            globals()[name]()
            print(f"  PASS  {name}")
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — argparse refusing a flag exits
            bad += 1
            print(f"  FAIL  {name}\n        {type(exc).__name__}: {str(exc)[:600]}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
