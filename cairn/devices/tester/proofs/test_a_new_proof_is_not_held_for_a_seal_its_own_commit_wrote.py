"""Proof for ticket c51bda971407 — a red-first proof is not held for a seal its own commit's reseal wrote.

WHAT IS BEING PROVED. Measured 2026-12-16 on akiendelllinux: 12 of 63 red-first lands logged the new
proof's validation HELD, so no red seal was recorded. In de3881d49dee's log the same hook run STAGED
test_a_proof_declares_its_own_time_limit.json and HELD the new proof "unstaged:
test_a_proof_declares_its_own_time_limit.json". A new proof has no seal, so its closure is the whole
component root (dirty_against_index); a sibling earlier in reseal_all's order reran and wrote its own
validation, and the new proof's pre-run hold read that write as a closure the commit does not carry.
The hook held a proof for its own write.

The rule of ticket 42075a49c121 stands (the commit is what is measured): a seal the run itself wrote
is staged by the same run when its closure is clean, so it is discounted from the hold. A dirty file
the run did not write still holds.

EVERY TOOTH RUNS IN A SCRATCH GIT REPO, NEVER THE LIVE TREE, with a fake tester and a recording raiser
(the shape of test_a_seal_measures_what_the_commit_carries.py).
"""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(_REPO_ROOT))

from cairn.devices.tester import reseal as door  # noqa: E402
from cairn.devices.tester.device import GREEN  # noqa: E402
from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402
from cairn.tools.validation_store.validation_store import (  # noqa: E402
    persist_validation, source_fingerprint, standing, validations_path_for,
)
from cairn.tools.proof_coverage.proof_coverage import print_teeth_main  # noqa: E402

# THE HOOK'S GIT ENVIRONMENT IS NOT THIS PROOF'S (ticket ca9d380fe9d6): the pre-commit reseal runs this
# proof with the commit's GIT_DIR and GIT_INDEX_FILE set, so every GIT_* is dropped before any git is asked.
for _k in [k for k in os.environ if k.startswith("GIT_")]:
    os.environ.pop(_k)

PROVES = {
    "c51bda971407": {
        "1": "test_a_new_proof_behind_a_sibling_the_run_resealed_is_sealed_and_staged",
        "2": "test_a_dirty_file_the_run_did_not_write_still_holds_the_new_proof",
    },
}

_SCAN = "widget/proofs/test_a_scan.py"
_NEW = "widget/proofs/test_b_new.py"
_OTHER = "widget/proofs/test_c_other.py"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout


def _rel(repo: Path, path) -> str:
    return os.path.relpath(path, repo).replace(os.sep, "/")


def _record(proof: Path, closure=None) -> dict:
    evidence = {"source_fingerprint": source_fingerprint(str(proof)), "returncode": 0}
    if closure is not None:
        evidence["fingerprint_closure"] = closure
    return {
        "claim": f"{proof.name} passes",
        "caller": "test_a_new_proof_is_not_held_for_a_seal_its_own_commit_wrote fixture",
        "date": datetime.now().isoformat(timespec="microseconds"),
        "method": "ran the proof as a subprocess and read its exit code",
        "verdict": GREEN,
        "evidence": evidence,
        "falsifier": "the proof exits non-zero, or the fingerprint of the code it proves moves",
        "horizon": "valid until the proof file or the code it proves changes",
    }


class _FakeTester:
    """Records which proofs ran; every run returns a green whose closure is the component's code."""

    def __init__(self):
        self.ran = []

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        self.ran.append(Path(proof_path).name)
        return _record(Path(proof_path), closure=["widget/code.py"])


class _FakeRaiser:
    def __init__(self):
        self.raised = []

    def raise_trouble(self, identity, *, why, detail=None):
        self.raised.append(identity)

    def clear_trouble(self, identity, *, by, what_changed):
        pass


def _red_first_commit() -> Path:
    """A scratch repo shaped like a red-first commit: a sibling proof sealed green and committed
    whose code has since moved in the index (so the hook reruns it and it writes its seal), and a
    NEW proof staged with no seal at all. Nothing is unstaged."""
    repo = scratch_dir("cairn-redfirst-") / "repo"
    (repo / "widget" / "proofs").mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "proof@cairn.invalid")
    _git(repo, "config", "user.name", "red-first proof")
    (repo / "widget" / "code.py").write_text("VALUE = 1\n", encoding="utf-8", newline="\n")
    (repo / "widget" / "notes.md").write_text("notes\n", encoding="utf-8", newline="\n")
    # stage_clean_seals stages the artifact journal beside what it staged, as the live repo carries one
    (repo / ".artifact-journal.jsonl").write_text("", encoding="utf-8")
    for rel in (_SCAN, _OTHER):
        (repo / rel).write_text("assert True\n", encoding="utf-8", newline="\n")
        persist_validation(_record(repo / rel), proof_path=str(repo / rel))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "fixture")
    (repo / "widget" / "code.py").write_text("VALUE = 2\n", encoding="utf-8", newline="\n")
    (repo / _NEW).write_text("assert True\n", encoding="utf-8", newline="\n")
    _git(repo, "add", "widget/code.py", _NEW)
    assert standing(str(repo / _SCAN))["proven"] is False, "the sibling must rerun under the hook"
    assert not Path(validations_path_for(str(repo / _NEW))).exists(), "the new proof must start unsealed"
    assert _git(repo, "status", "--porcelain", "--untracked-files=all").splitlines() == [
        "M  widget/code.py", "A  " + _NEW], "the fixture must start with nothing unstaged"
    return repo


def _hook_run(repo: Path):
    fake, raiser = _FakeTester(), _FakeRaiser()
    out = door.reseal_all([repo / _SCAN, repo / _NEW], tester=fake, raiser=raiser,
                          index_only=True, order_root=repo)
    return out, fake


def _outcome(out: dict, rel: str) -> dict:
    return next(r for r in out["results"] if r["proof"].replace(os.sep, "/").endswith(rel))


# ── tooth 1 ───────────────────────────────────────────────────────────────────────────

def test_a_new_proof_behind_a_sibling_the_run_resealed_is_sealed_and_staged():
    repo = _red_first_commit()
    out, fake = _hook_run(repo)
    assert out["refusals"] == [], out["refusals"]
    assert fake.ran[0] == "test_a_scan.py", f"the sibling must run first, as in the measured holds: {fake.ran}"
    new = _outcome(out, _NEW)
    assert new["outcome"] != "held", (
        f"the new proof was held for the seal its own run wrote: {new.get('because')}")
    assert "test_b_new.py" in fake.ran and new["ran"] is True, new
    got = door.stage_clean_seals(out["results"], root=repo)
    v_new = _rel(repo, validations_path_for(str(repo / _NEW)))
    v_scan = _rel(repo, validations_path_for(str(repo / _SCAN)))
    assert v_new in got["staged"] and v_scan in got["staged"], got
    assert got["held"] == [], got
    staged = _git(repo, "diff", "--cached", "--name-only").split()
    assert v_new in staged, f"the new proof's validation is not in the commit: {staged}"


# ── tooth 2 ───────────────────────────────────────────────────────────────────────────

def test_a_dirty_file_the_run_did_not_write_still_holds_the_new_proof():
    # (a) an unstaged code file of the component
    repo = _red_first_commit()
    (repo / "widget" / "notes.md").write_text("notes, unstaged\n", encoding="utf-8", newline="\n")
    out, fake = _hook_run(repo)
    new = _outcome(out, _NEW)
    assert new["outcome"] == "held" and "test_b_new.py" not in fake.ran, new
    assert "widget/notes.md" in new["because"], new
    assert not Path(validations_path_for(str(repo / _NEW))).exists(), "a hold wrote a seal"

    # (b) a seal already dirty before the run, written by no proof in this run
    repo = _red_first_commit()
    persist_validation(_record(repo / _OTHER), proof_path=str(repo / _OTHER))
    v_other = _rel(repo, validations_path_for(str(repo / _OTHER)))
    assert v_other in _git(repo, "diff", "--name-only").split(), "the fixture seal must be dirty before the run"
    out, fake = _hook_run(repo)
    new = _outcome(out, _NEW)
    assert new["outcome"] == "held" and "test_b_new.py" not in fake.ran, new
    assert v_other in new["because"], new
    v_scan = _rel(repo, validations_path_for(str(repo / _SCAN)))
    assert v_scan not in new["because"], f"the run's own write was named beside the real dirt: {new['because']}"


if __name__ == "__main__":
    raise SystemExit(print_teeth_main(__file__))
