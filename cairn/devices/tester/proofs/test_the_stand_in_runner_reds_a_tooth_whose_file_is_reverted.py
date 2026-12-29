"""Teeth for ticket bd1e927fdec8 — the hollow's plan-clause proofs run against a stand-in proof runner.

Outline 9.4.2.3.2.2. MEASURED 2026-12-02 by stack sampling under the seal: the real proof runner
was 86-94% of each plan-clause proof's wall, 90 to 190 s apiece, re-proving run_proof's contract
in every proof whose clause is measure's own. So ``stand_in.StandIn`` stands in for
``tester.run_proof`` there, through measure's existing ``tester=`` parameter, and run_proof's
contract is proved once, at its own proofs.

  (1) the stand-in's contract: the keys measure reads, and a tooth reds exactly when a file it
      names differs in the worktree; a tooth naming no file raises;
  (2) every converted proof hands measure the stand-in, every real-runner call in the sorted
      proofs says why on the line above it, and a converted proof still reds when measure's
      revert is broken (Law 8: the stand-in is not a way for a hollow build to pass);
  (3) no proof that calls run_proof directly uses the stand-in;
  (4) each converted proof whose teeth are all measure's own declares a time limit of at most
      30s, read the way run_proof reads it, so the tester reds any one that grows past it on
      every future run. (Re-scoped 2026-12-02 by the orchestrator from a one-time table; the
      before/after table stands beside it as a measured row on the ticket.)

And for ticket 1cd393b26d3c, the stand-in sees a mode change that only git's index holds.
MEASURED 2026-12-28 on Windows, whose filesystem keeps no exec bit: the hollow reverted a mode-only
build in the index, and the stand-in, reading the disk alone, called the file unchanged.
  (1) a tooth reds when the index mode alone differs, on Linux as on Windows;
  (2) unchanged files stay green, and a file no index holds is still compared on disk.

Every tooth imports stand_in INSIDE its body, so a reverted stand_in.py reds teeth instead of
breaking this file's import.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import git_env, scratch_dir  # noqa: E402
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

PROVES = {
    "bd1e927fdec8": {
        "1": "test_a_tooth_reds_exactly_when_a_file_it_names_is_reverted",
        "2": "test_the_converted_proofs_hand_measure_the_stand_in_and_still_red",
        "3": "test_no_proof_of_run_proof_uses_the_stand_in",
        "4": "test_each_converted_proof_declares_a_limit_of_at_most_30s",
    },
    "1cd393b26d3c": {
        "1": "test_a_tooth_reds_when_only_the_index_mode_differs",
        "2": "test_unchanged_files_stay_green_and_an_unindexed_file_is_compared_on_disk",
    },
}

PROOF_TIMEOUT_S = 30

_PROOFS = Path(__file__).resolve().parent
_ME = Path(__file__).name

# Converted proofs whose teeth are all measure's own: each declares <= 30s (clause 4).
PURE = (
    "test_a_file_a_fixme_repair_first_writes_is_reverted_by_its_hunks.py",
    "test_an_unseen_revert_notifies_the_operator.py",
    "test_hollow_anchors_before_the_build_that_stands.py",
    "test_hollow_anchors_without_a_journaled_buildme.py",
    "test_hollow_follows_a_move.py",
    "test_hollow_measures_a_deletion.py",
    "test_the_8p_question_opens_beside_records.py",
    "test_the_hollow_anchor_ignores_instrument_commits.py",
    "test_the_hollow_measures_a_named_counterfactual_patch.py",
    "test_the_hollow_measures_an_edited_neighbour_proof_by_its_own_teeth.py",
    "test_the_hollow_reds_a_build_file_outside_writes_to.py",
    "test_the_hollow_reverts_a_commons_file.py",
    "test_the_hollow_reverts_a_mode_only_build.py",
    "test_the_hollow_skips_only_the_instrument.py",
    "test_the_hollow_worktree_always_has_its_commons_beside.py",
    "test_the_prediction_is_the_hollow_run_early.py",
)
# Converted proofs that also keep a tooth on the real runner or re-run neighbour proofs: their
# measured limit is larger, and they are held to the stand-in by clause 2 only.
MIXED = (
    "test_hollow.py",
    "test_the_hollow_measures_the_repaired_build.py",
    "test_the_tester_records_an_approved_proofs_only_build.py",
)
# A converted proof that reaches measure only through another proof's helper.
VIA = {"test_the_8p_question_opens_beside_records.py":
       "test_the_tester_records_an_approved_proofs_only_build.py"}
# Proofs whose clauses are child behaviour (UNRAN, an import crash): the real runner, on purpose.
REAL = (
    "test_hollow_takes_away_the_build_not_the_years_since.py",
    "test_the_hollow_reads_a_tooth_this_host_cannot_run_as_unread.py",
    "test_the_teeth_that_measure_the_tester.py",
)
_CALL = re.compile(r"\bmeasure\(")
_WHY = "THE REAL RUNNER, ON PURPOSE"


def _git(root, *args):
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, env=git_env())
    assert proc.returncode == 0, (args, proc.stderr)
    return proc.stdout


def _exec(path):
    return os.stat(path).st_mode & 0o111 != 0


def _red(repo, wt, teeth):
    from cairn.devices.tester.stand_in import StandIn
    s = StandIn(repo, {"proofs/test_fixture.py": teeth})
    return s.run_proof(wt / "proofs" / "test_fixture.py", sink="none")["evidence"]["teeth_red"]


def _world(index=True):
    """A fixture repo and a worktree copy of it, side by side; two teeth on two files. With
    ``index`` each holds its files in a git index, where a mode stands on a filesystem that keeps
    no exec bit; without it both are plain folders."""
    tmp = scratch_dir("cairn-standin-")
    repo, wt = tmp / "repo", tmp / "wt"
    (repo / "proofs").mkdir(parents=True)
    (repo / "proofs" / "test_fixture.py").write_text("# fixture\n")
    (repo / "a.py").write_text("A = 2\n")
    (repo / "b.py").write_text("B = 2\n")
    if index:
        _git(repo, "init", "-q")
        _git(repo, "add", "-A")
    shutil.copytree(repo, wt)
    return repo, wt


def test_a_tooth_reds_exactly_when_a_file_it_names_is_reverted():
    """Green at the baseline; a.py taken back reds the tooth naming a.py and only it; an exec-bit
    change reds it too; a tooth naming no file and an undeclared proof both raise."""
    from cairn.devices.tester.stand_in import StandIn
    repo, wt = _world()
    s = StandIn(repo, {"proofs/test_fixture.py": {"t_a": ["a.py"], "t_b": ["b.py"],
                                                  "t_gone": ["never.py"]}})
    proof = wt / "proofs" / "test_fixture.py"

    ev = s.run_proof(proof, sink="none", caller="fixture", timeout=7, isolation="none")["evidence"]
    for key in ("teeth_green", "teeth_red", "not_run_teeth", "returncode", "stderr_tail"):
        assert key in ev, (key, ev)
    assert ev["conditions"]["timeout"] == 7, ev
    assert ev["teeth_green"] == ["t_a", "t_b", "t_gone"] and ev["teeth_red"] == [], ev
    assert ev["returncode"] == 0, ev

    (wt / "a.py").write_text("A = 1\n")
    ev = s.run_proof(proof, sink="none")["evidence"]
    assert ev["teeth_red"] == ["t_a"] and ev["teeth_green"] == ["t_b", "t_gone"], ev
    assert ev["returncode"] != 0, ev

    (wt / "a.py").write_text("A = 2\n")
    # on disk and in the index, as the hollow's _set_mode does it (ticket 1cd393b26d3c)
    os.chmod(wt / "b.py", 0o755)
    _git(wt, "update-index", "--chmod=+x", "b.py")
    ev = s.run_proof(proof, sink="none")["evidence"]
    assert ev["teeth_red"] == ["t_b"], ev
    assert len(s.calls) == 3 and s.calls[0][1]["caller"] == "fixture", s.calls

    try:
        StandIn(repo, {"proofs/test_fixture.py": {"t_none": []}})
    except ValueError as e:
        assert "names no file" in str(e), e
    else:
        raise AssertionError("a tooth naming no file built a stand-in that reads green always")
    try:
        s.run_proof(wt / "proofs" / "test_other.py", sink="none")
    except KeyError:
        pass
    else:
        raise AssertionError("an undeclared proof was answered instead of refused")


def test_a_tooth_reds_when_only_the_index_mode_differs():
    """b.py's index mode alone goes to 100755, its bytes and disk mode the repo's: the tooth naming
    b.py reds, the one naming a.py does not, and putting the mode back greens it."""
    repo, wt = _world()
    teeth = {"t_a": ["a.py"], "t_b": ["b.py"]}
    _git(wt, "update-index", "--chmod=+x", "b.py")
    assert _git(wt, "ls-files", "-s", "--", "b.py").startswith("100755 "), "fixture: no index change"
    assert _exec(wt / "b.py") == _exec(repo / "b.py"), "fixture: the disk mode changed too"
    assert (wt / "b.py").read_bytes() == (repo / "b.py").read_bytes(), "fixture: the bytes changed too"
    assert _red(repo, wt, teeth) == ["t_b"], "a mode change in the index was not seen"
    _git(wt, "update-index", "--chmod=-x", "b.py")
    assert _red(repo, wt, teeth) == [], "the restored mode still reads as changed"


def test_unchanged_files_stay_green_and_an_unindexed_file_is_compared_on_disk():
    """Untouched files read green, tracked or not; a file no index holds, in a git checkout or in a
    plain folder, still reds when its bytes change."""
    repo, wt = _world()
    for root in (repo, wt):
        (root / "loose.py").write_text("L = 1\n")
    teeth = {"t_a": ["a.py"], "t_loose": ["loose.py"]}
    assert _red(repo, wt, teeth) == [], "an unchanged file read as changed"
    (wt / "loose.py").write_text("L = 2\n")
    assert _red(repo, wt, teeth) == ["t_loose"], "an untracked file's change was missed"

    repo, wt = _world(index=False)
    teeth = {"t_a": ["a.py"], "t_b": ["b.py"]}
    assert _red(repo, wt, teeth) == [], "an unchanged plain folder read as changed"
    (wt / "b.py").write_text("B = 1\n")
    assert _red(repo, wt, teeth) == ["t_b"], "a plain folder's change was missed"


def test_a_disk_exec_bit_with_no_index_still_reds():
    """In plain folders an exec bit alone reds the tooth. A filesystem that keeps no exec bit cannot
    be asked, so there the tooth is skipped, never green."""
    repo, wt = _world(index=False)
    os.chmod(wt / "b.py", 0o755)
    if not _exec(wt / "b.py"):
        import pytest
        pytest.skip("this filesystem keeps no exec bit")
    assert _red(repo, wt, {"t_a": ["a.py"], "t_b": ["b.py"]}) == ["t_b"]


def test_the_converted_proofs_hand_measure_the_stand_in_and_still_red():
    """Each converted proof (or the helper it reaches measure through) passes tester= built from
    the stand-in; each measure call in a real-runner proof carries its why on the line above; and
    with measure's revert broken, two converted proofs' discriminating teeth red."""
    for name in PURE + MIXED:
        src = (_PROOFS / VIA.get(name, name)).read_text()
        assert "tester=" in src and ("_stand_in(" in src or "StandIn(" in src), \
            f"{name} does not hand measure the stand-in"
    for name in REAL:
        lines = (_PROOFS / name).read_text().splitlines()
        calls = [i for i, l in enumerate(lines)
                 if _CALL.search(l) and not l.lstrip().startswith(("#", "def ")) and "lambda" not in l]
        assert calls, f"{name}: no measure call found"
        unexplained = [i + 1 for i in calls if _WHY not in lines[i - 1]
                       and "hollow.measure = " not in lines[i]]
        assert not unexplained, f"{name}: real-runner calls without their why at lines {unexplained}"

    import importlib.util
    import cairn.devices.tester.hollow as H
    saved = (H._revert, H._revert_hunks)
    H._revert = H._revert_hunks = lambda *a, **k: "reverted"
    try:
        for name, tooth in (("test_the_hollow_reverts_a_commons_file.py",
                             "test_a_checked_commons_file_is_reverted_and_its_tooth_reds"),
                            ("test_hollow_measures_a_deletion.py", None)):
            spec = importlib.util.spec_from_file_location(f"bd1e_{name[:-3]}", _PROOFS / name)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            teeth = [tooth] if tooth else sorted(n for n in dir(mod) if n.startswith("test_"))
            reds = 0
            for t in teeth:
                try:
                    reds += getattr(mod, t)() is False
                except Exception:  # noqa: BLE001 — a red tooth is what this break must produce
                    reds += 1
            assert reds, f"{name} stayed green with measure's revert broken: a hollow green"
    finally:
        H._revert, H._revert_hunks = saved


def test_no_proof_of_run_proof_uses_the_stand_in():
    """run_proof's contract is proved against a real child, once: no proof that calls run_proof
    itself, other than the converted ones, names stand_in."""
    converted = set(PURE) | set(MIXED) | {_ME}
    direct = [p for p in sorted(_PROOFS.glob("test_*.py"))
              if p.name not in converted and ".run_proof(" in p.read_text()]
    assert direct, "no proof calls run_proof: the reading found nothing to check"
    # the module and the class by name; a local called stand_in (test_tester's fixture) is not one
    leaks = [p.name for p in direct
             if re.search(r"tester\.stand_in\b|\bStandIn\b|import stand_in\b", p.read_text())]
    assert not leaks, f"run_proof's own proofs use the stand-in: {leaks}"


def test_each_converted_proof_declares_a_limit_of_at_most_30s():
    """Read through device.declared_timeout, the reader run_proof uses: each pure converted proof
    declares a limit, and it is at most 30s."""
    from cairn.devices.tester.device import declared_timeout
    over = {n: declared_timeout(_PROOFS / n) for n in PURE}
    bad = {n: t for n, t in over.items() if t is None or t > 30}
    assert not bad, f"converted proofs with no limit or one over 30s: {bad}"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
