"""Proof for ticket cd40ac53f08a: the tester runs every proof, seals each, and tickets the reds.

Outline 9.4.2.3.7.3 (the daily tier): "Daily, in sleep (5.3.3): every proof." ``run-every-proof``
is the tester's bus verb for it (``tiers.run_every_proof``): its set is every proof git tracks
(``git ls-files '*/proofs/test_*.py'``, sorted), each re-run through reseal.reseal_all with
rerun_proven=True, so a proof whose seal already stands proven runs too. It shares reseal-yellow's
run: the one tier lock, one component at a time, each component's reseals committed path-limited
before the next. Its reds, and the orphans a whole-tree scan finds (outline 9.4.2.3.7.5), go to the
ticketer once, with scan_orphans=True.

Fixture: a scratch git repo with components cairn/a (one proof, sealed proven) and cairn/b (one
proof), plus a tracked seal whose proof is gone. The tester is a stand-in that counts runs and
seals the way the runner does; the ticketer is a stand-in that records its call. NOTRUN is not
this ticket's (eb27604ab267): the run reports whatever reseal_all names.

    bin/cairn test cairn/devices/tester/proofs/test_run_every_proof_seals_each_and_tickets_reds.py
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROOF_TIMEOUT_S = 600

PROVES = {"cd40ac53f08a": {
    "1": "test_every_proof_runs_a_proven_one_included_green_seals_and_red_is_ticketed",
    "2": "test_the_ticketer_scans_for_orphans_and_the_orphan_seal_is_named",
    "3": "test_the_run_shares_the_one_lock_and_commits_each_component_before_the_next",
    "4": "test_the_verb_is_on_the_bus_and_its_set_is_every_tracked_proof_rerun_proven"}}

A_PROOF = "cairn/a/proofs/test_a.py"
B_PROOF = "cairn/b/proofs/test_b.py"
A_SEAL = "cairn/a/validations/test_a.json"
B_SEAL = "cairn/b/validations/test_b.json"
GONE_SEAL = "cairn/c/validations/test_gone.json"
DEVICE = _REPO_ROOT / "cairn" / "devices" / "tester" / "device.py"


def _git(repo: Path, *args: str) -> str:
    # a run under the pre-commit hook carries GIT_DIR/GIT_INDEX_FILE: drop them, or the scratch
    # repo's git would act on the committing repo
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True, env=env).stdout


def _record(proof: Path, verdict: str = "green") -> dict:
    from cairn.tools.validation_store.validation_store import source_fingerprint
    return {"claim": f"{proof.name} passes", "caller": "cd40ac53f08a fixture",
            "date": datetime.now().isoformat(timespec="microseconds"),
            "method": "fixture", "verdict": verdict,
            "evidence": {"source_fingerprint": source_fingerprint(str(proof)),
                         "returncode": 0 if verdict == "green" else 1},
            "falsifier": "fixture", "horizon": "fixture"}


def _component(root: Path, name: str) -> Path:
    c = root / "cairn" / name
    (c / "proofs").mkdir(parents=True)
    (c / "intention+why.json").write_text(json.dumps({"component": name}), encoding="utf-8")
    (c / "proofs" / f"test_{name}.py").write_text(f"# proof {name}\n", encoding="utf-8")
    return c


def _world(tag: str) -> Path:
    """cairn/a sealed proven, cairn/b unsealed, cairn/c holding a tracked seal with no proof, and
    one untracked proof in cairn/a that is not in the set."""
    root = Path(scratch_dir(f"testing-cd40-{tag}-")) / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "proof@cairn.invalid")
    _git(root, "config", "user.name", "run-every-proof proof")
    (root / ".artifact-journal.jsonl").write_text("", encoding="utf-8")
    a = _component(root, "a")
    _component(root, "b")
    (a / "validations").mkdir()
    (root / A_SEAL).write_text(json.dumps([_record(root / A_PROOF)]), encoding="utf-8")
    c = root / "cairn" / "c"
    (c / "validations").mkdir(parents=True)
    (c / "intention+why.json").write_text(json.dumps({"component": "c"}), encoding="utf-8")
    (root / GONE_SEAL).write_text(json.dumps([{"verdict": "green"}]), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    (a / "proofs" / "test_untracked.py").write_text("# untracked\n", encoding="utf-8")
    return root


class _Tester:
    def __init__(self, repo: Path, red: tuple = (), kill_on: tuple = ()):
        self.repo, self.red, self.kill_on, self.runs = repo, red, kill_on, []

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        proof = Path(proof_path)
        rel = proof.relative_to(self.repo).as_posix()
        if rel in self.kill_on:
            raise KeyboardInterrupt(f"fixture: the run is killed at {rel}")
        self.runs.append(rel)
        return _record(proof, verdict="red" if rel in self.red else "green")


class _Raiser:
    def raise_trouble(self, identity, *, why, detail=None):
        pass

    def clear_trouble(self, identity, *, by, what_changed):
        pass


class _Ticketer:
    def __init__(self):
        self.calls = []

    def __call__(self, results, **kw):
        self.calls.append((list(results), kw))
        return []


def _run(repo: Path, **kw) -> dict:
    from cairn.devices.tester.tiers import run_every_proof
    kw.setdefault("tester", _Tester(repo))
    kw.setdefault("raiser", _Raiser())
    kw.setdefault("ticketer", _Ticketer())
    kw.setdefault("home", Path(scratch_dir("testing-cd40-home-")))
    return run_every_proof(root=repo / "cairn", **kw)


def _last(repo: Path, seal: str) -> dict:
    return json.loads((repo / seal).read_text(encoding="utf-8"))[-1]


def test_every_proof_runs_a_proven_one_included_green_seals_and_red_is_ticketed():
    repo = _world("seal")
    before = _last(repo, A_SEAL)
    tester, ticketer = _Tester(repo, red=(B_PROOF,)), _Ticketer()
    reply = _run(repo, tester=tester, ticketer=ticketer)
    assert sorted(tester.runs) == [A_PROOF, B_PROOF], (
        f"every proof did not run, the proven one included: {tester.runs}")
    verdicts = {p["proof"]: p["verdict"] for p in reply["proofs"]}
    assert verdicts == {A_PROOF: "green", B_PROOF: "red"}, f"the verdicts are wrong: {verdicts}"
    after = _last(repo, A_SEAL)
    assert after["date"] != before["date"] and after["verdict"] == "green", (
        "the proven proof's seal was not renewed green")
    assert (repo / B_SEAL).is_file() and _last(repo, B_SEAL)["verdict"] == "red", (
        "the red proof was not sealed red")
    assert reply["red"] == [B_PROOF], f"the reply does not name the red: {reply['red']}"
    assert len(ticketer.calls) == 1, f"the ticketer was not asked once: {ticketer.calls}"
    reds = [r for r in ticketer.calls[0][0] if r.get("outcome") == "red"]
    assert len(reds) == 1 and Path(reds[0]["proof"]).as_posix().endswith(B_PROOF), (
        f"the red did not reach the ticketer once: {ticketer.calls[0][0]}")


def test_the_ticketer_scans_for_orphans_and_the_orphan_seal_is_named():
    from cairn.devices.tester.red_tickets import orphan_keys
    repo = _world("orphan")
    ticketer = _Ticketer()
    _run(repo, ticketer=ticketer)   # all green: a whole-tree run still asks for the orphan scan
    assert len(ticketer.calls) == 1, (
        f"an all-green whole-tree run did not ask the ticketer once: {ticketer.calls}")
    kw = ticketer.calls[0][1]
    assert kw.get("scan_orphans") is True, f"the run did not ask for the orphan scan: {kw}"
    assert Path(kw.get("repo_root")).resolve() == repo.resolve(), (
        f"the scan is not over the run's repo: {kw}")
    named = [o["path"] for o in orphan_keys(Path(kw["repo_root"]))]
    assert GONE_SEAL in named, f"the scan over the run's repo does not name the orphan seal: {named}"


def test_the_run_shares_the_one_lock_and_commits_each_component_before_the_next():
    from cairn.tools.base import flock
    from cairn.devices.tester.tiers import LOCK_NAME, ResealYellowBusy
    repo = _world("lock")
    home = Path(scratch_dir("testing-cd40-lockhome-"))
    tester = _Tester(repo)
    with open(home / LOCK_NAME, "a+") as held:   # reseal-yellow's lock: the one tier lock
        flock.lock(held)
        try:
            _run(repo, tester=tester, home=home)
        except ResealYellowBusy as busy:
            assert "run-every-proof" in str(busy), f"the refusal does not name the run: {busy}"
        else:
            raise AssertionError("run-every-proof ran while the tier lock was held")
        finally:
            flock.unlock(held)
    assert tester.runs == [], f"the refused run ran proofs: {tester.runs}"
    head = _git(repo, "rev-parse", "HEAD").strip()
    try:
        _run(repo, tester=_Tester(repo, kill_on=(B_PROOF,)))
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError("the fixture kill at B did not stop the run")
    shas = _git(repo, "rev-list", f"{head}..HEAD").split()
    assert len(shas) == 1, f"a run killed in B did not leave exactly A's commit: {shas}"
    lines = [l for l in _git(repo, "show", "--name-only", "--format=%s", shas[0]).split("\n") if l.strip()]
    assert lines[0] == "cd40ac53f08a run-every-proof: cairn/a resealed", f"commit subject: {lines[0]}"
    assert lines[1:] and all(f.startswith("cairn/a/") or f == ".artifact-journal.jsonl"
                             for f in lines[1:]), f"A's commit carried more than A's reseals: {lines}"


def test_the_verb_is_on_the_bus_and_its_set_is_every_tracked_proof_rerun_proven():
    from cairn.devices.tester import reseal, tiers
    tree = ast.parse(DEVICE.read_text(encoding="utf-8"))
    verbs = [k.value for node in ast.walk(tree) if isinstance(node, ast.Dict)
             for k in node.keys if isinstance(k, ast.Constant)]
    assert "run-every-proof" in verbs, "run-every-proof is not a declared tester verb"
    handler = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                    and n.name == "_handle_run_every_proof"), None)
    assert handler is not None and "tiers.run_every_proof" in ast.unparse(handler), (
        "the verb's handler does not call tiers.run_every_proof")
    repo = _world("set")
    listed = [p.relative_to(repo).as_posix() for p in tiers.tracked_proofs(repo)]
    assert listed == [A_PROOF, B_PROOF], (
        f"the set is not every tracked proof, sorted, the untracked one excluded: {listed}")
    seen, real = [], reseal.reseal_all

    def spy(proofs, **kw):
        seen.append(kw.get("rerun_proven"))
        return real(proofs, **kw)

    reseal.reseal_all = spy
    try:
        _run(repo)
    finally:
        reseal.reseal_all = real
    assert len(seen) == 2 and all(v is True for v in seen), (
        f"a component's batch ran without rerun_proven=True: {seen}")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
