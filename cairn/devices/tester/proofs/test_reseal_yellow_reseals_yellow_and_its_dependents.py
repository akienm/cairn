"""Proof for ticket 810fb2fc4a15: the tester reseals every yellow component and its dependents when asked.

Outline 9.4.2.3.7.2 (the hourly tier): a component that passed its own proofs at commit is in
service, yellow, until what depends on it is resealed (ticket ee4e874a2d61). ``reseal-yellow`` is
the tester's bus verb that does that reseal: it reads the yellow set from codemother's ``yellow_set``
over the bus, reseals each yellow component's proofs and the dependent proofs waiting on it, one
component at a time, commits each component's reseals before starting the next, tickets the reds
through red_tickets, and records its wall time once at the end.

Fixture: a scratch git repo holding components cairn/a and cairn/b (the ee4e world). B's proof was
sealed reaching A's seal digest; then A gained a proof and resealed, so A's digest moved: A waits
on B, and B's proof reads yellow. Every proof there stands PROVEN by its own fingerprint, so only
the rerun_proven lane re-runs it. The tester is a stand-in that counts runs and seals the way the
runner does (the reached digests taken at run time); inspect is asked of a scratch codemother over
the bus (inspect_wire), never imported.

    bin/cairn test cairn/devices/tester/proofs/test_reseal_yellow_reseals_yellow_and_its_dependents.py
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROOF_TIMEOUT_S = 600

PROVES = {"810fb2fc4a15": {
    "1": "test_a_yellow_component_and_its_dependent_reseal_and_a_reads_green",
    "2": "test_nothing_yellow_runs_no_proof_and_replies_an_empty_set",
    "3": "test_a_dependent_that_reseals_red_is_ticketed_and_named_red",
    "4": "test_the_yellow_set_is_inspects_both_kinds_and_tiers_reads_no_seal",
    "5": "test_the_verb_asks_inspect_over_the_bus_and_a_refusal_reseals_nothing",
    "6": "test_sealing_goes_only_through_reseal_all_and_the_reply_names_each_verdict",
    "7": "test_rerun_proven_reruns_a_proven_proof_and_moves_its_reached",
    "8": "test_each_component_commits_before_the_next_and_a_kill_keeps_the_first",
    "9": "test_a_second_run_is_refused_by_name_and_the_wall_time_is_recorded_once"},
          "eea6630cd0aa": {
    "2": "test_a_yellow_component_and_its_dependent_reseal_and_a_reads_green"}}

A_PROOFS = ["cairn/a/proofs/test_a.py", "cairn/a/proofs/test_a2.py"]
B_PROOF = "cairn/b/proofs/test_b.py"
TIERS = _REPO_ROOT / "cairn" / "devices" / "tester" / "tiers.py"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout


def _fingerprint(proof: Path) -> str:
    from cairn.tools.validation_store.validation_store import source_fingerprint
    return source_fingerprint(str(proof))


def _record(proof: Path, verdict: str = "green", reached: dict | None = None) -> dict:
    evidence = {"source_fingerprint": _fingerprint(proof), "returncode": 0 if verdict == "green" else 1}
    if reached is not None:
        evidence["reached"] = reached
    return {"claim": f"{proof.name} passes", "caller": "810fb2fc4a15 fixture",
            "date": datetime.now().isoformat(timespec="microseconds"),
            "method": "fixture", "verdict": verdict, "evidence": evidence,
            "falsifier": "fixture", "horizon": "fixture"}


def _seal(proof: Path, reached: dict | None = None) -> None:
    vals = proof.parent.parent / "validations"
    vals.mkdir(exist_ok=True)
    (vals / f"{proof.stem}.json").write_text(json.dumps([_record(proof, reached=reached)]),
                                             encoding="utf-8")


def _component(root: Path, name: str) -> Path:
    c = root / "cairn" / name
    (c / "proofs").mkdir(parents=True)
    (c / "intention+why.json").write_text(json.dumps({"component": name}), encoding="utf-8")
    (c / "proofs" / f"test_{name}.py").write_text(f"# proof {name}\n", encoding="utf-8")
    return c


def _world(tag: str, *, yellow: bool = True) -> Path:
    """The ee4e world in a committed scratch git repo. With ``yellow``, A changed after B sealed."""
    from cairn.tools.validation_store.validation_store import seal_digest
    root = Path(scratch_dir(f"testing-810f-{tag}-")) / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "proof@cairn.invalid")
    _git(root, "config", "user.name", "reseal-yellow proof")
    (root / ".artifact-journal.jsonl").write_text("", encoding="utf-8")
    a, b = _component(root, "a"), _component(root, "b")
    if yellow:
        _seal(a / "proofs" / "test_a.py")
        _seal(b / "proofs" / "test_b.py", reached={"cairn/a": seal_digest(str(a))})
        (a / "proofs" / "test_a2.py").write_text("# a second proof: A changed\n", encoding="utf-8")
        _seal(a / "proofs" / "test_a.py")
        _seal(a / "proofs" / "test_a2.py")
    else:
        _seal(a / "proofs" / "test_a.py")
        _seal(b / "proofs" / "test_b.py", reached={"cairn/a": seal_digest(str(a))})
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    return root


class _Tester:
    """Seals the way the runner does (reached taken now); counts runs; reds or kills by name."""

    def __init__(self, repo: Path, red: tuple = (), kill_on: tuple = ()):
        self.repo, self.red, self.kill_on, self.runs = repo, red, kill_on, []

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        from cairn.tools.validation_store.validation_store import seal_digest
        proof = Path(proof_path)
        rel = proof.relative_to(self.repo).as_posix()
        if rel in self.kill_on:
            raise KeyboardInterrupt(f"fixture: the run is killed at {rel}")
        self.runs.append(rel)
        reached = {"cairn/a": seal_digest(str(self.repo / "cairn" / "a"))} if rel == B_PROOF else None
        return _record(proof, verdict="red" if rel in self.red else "green", reached=reached)


class _Raiser:
    def __init__(self):
        self.raised = []

    def raise_trouble(self, identity, *, why, detail=None):
        self.raised.append(identity)

    def clear_trouble(self, identity, *, by, what_changed):
        pass


class _Ticketer:
    def __init__(self):
        self.calls = []

    def __call__(self, results, **kw):
        self.calls.append((list(results), kw))
        return []


def _inspect(repo: Path) -> dict:
    # the hourly tier reads yellow_set, never the whole inspect (ticket eea6630cd0aa)
    from cairn.tools.inspect_wire.inspect_wire import ask
    return {"yellow": ask("yellow_set", root=repo / "cairn")}


def _waits(report: dict, component: str) -> list:
    return [y for y in report.get("yellow", [])
            if y.get("kind") == "component-waits-on-dependents" and y.get("component") == component]


def _run(repo: Path, **kw) -> dict:
    from cairn.devices.tester.tiers import reseal_yellow
    kw.setdefault("tester", _Tester(repo))
    kw.setdefault("raiser", _Raiser())
    kw.setdefault("ticketer", _Ticketer())
    kw.setdefault("home", Path(scratch_dir("testing-810f-home-")))
    return reseal_yellow(root=repo / "cairn", **kw)


def test_a_yellow_component_and_its_dependent_reseal_and_a_reads_green():
    repo = _world("green")
    before = _inspect(repo)
    assert _waits(before, "a") and _waits(before, "a")[0]["waiting_on"] == [B_PROOF], (
        f"the fixture never read A yellow: {before.get('yellow')}")
    tester = _Tester(repo)
    reply = _run(repo, tester=tester)
    assert sorted(tester.runs) == sorted(A_PROOFS + [B_PROOF]), (
        f"reseal-yellow did not run A's proofs and B's: {tester.runs}")
    after = _inspect(repo)
    assert after.get("yellow") == [], f"A still reads yellow after the run: {after.get('yellow')}"
    assert sorted(p["proof"] for p in reply["proofs"]) == sorted(A_PROOFS + [B_PROOF]), reply


def test_nothing_yellow_runs_no_proof_and_replies_an_empty_set():
    repo = _world("none", yellow=False)
    assert _inspect(repo).get("yellow") == [], "the fixture reads yellow with nothing changed"
    tester = _Tester(repo)
    reply = _run(repo, tester=tester)
    assert tester.runs == [] and reply["proofs"] == [] and reply["commits"] == [], (
        f"nothing was yellow and the run still ran or committed: {tester.runs}, {reply}")


def test_a_dependent_that_reseals_red_is_ticketed_and_named_red():
    from cairn.devices.tester import red_tickets, tiers
    repo = _world("red")
    ticketer = _Ticketer()
    reply = _run(repo, tester=_Tester(repo, red=(B_PROOF,)), ticketer=ticketer)
    assert reply["red"] == [B_PROOF], f"the reply does not name B's red: {reply}"
    assert len(ticketer.calls) == 1, f"the reds were not handed to the ticketer once: {ticketer.calls}"
    results, kw = ticketer.calls[0]
    assert kw.get("scan_orphans") is False, f"a named-set run scanned for orphans: {kw}"
    assert [r for r in results if r.get("outcome") == "red"], f"no red result reached the ticketer: {results}"
    assert tiers.default_ticketer() is red_tickets.ticket_what_is_new, (
        "the run's own ticketer is not red_tickets.ticket_what_is_new")


def test_the_yellow_set_is_inspects_both_kinds_and_tiers_reads_no_seal():
    from cairn.devices.tester.tiers import yellow_proofs
    repo = _world("set")
    root = repo / "cairn"
    report = {"yellow": [
        {"method": "a_reached_component_moved", "component": "b", "at": "b",
         "values": {"proof": "test_b.py", "reached": "cairn/a", "color": "yellow"}},
        {"kind": "component-waits-on-dependents", "component": "a", "at": "a",
         "waiting_on": [B_PROOF]}]}
    got = [p.relative_to(repo).as_posix() for p in yellow_proofs(report, root)]
    assert got == sorted(A_PROOFS + [B_PROOF]), f"the set is not both kinds, deduped and sorted: {got}"
    only_finding = {"yellow": report["yellow"][:1]}
    assert [p.relative_to(repo).as_posix() for p in yellow_proofs(only_finding, root)] == [B_PROOF]
    src = TIERS.read_text(encoding="utf-8")
    for second_reading in ("seal_digest", "_reached_seals", "validation_store", "\"reached\""):
        assert second_reading not in src, f"tiers keeps a second yellow reading: {second_reading}"


def _imports(path: Path) -> list[str]:
    out = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module:
            out.append(node.module)
        elif isinstance(node, ast.Import):
            out += [a.name for a in node.names]
    return out


def test_the_verb_asks_inspect_over_the_bus_and_a_refusal_reseals_nothing():
    from cairn.tools.inspect_wire import inspect_wire as iw
    from cairn.devices.tester.device import TesterDevice
    assert not [m for m in _imports(TIERS) if "build_inspector" in m or "codemother" in m], (
        f"tiers imports codemother's code: {_imports(TIERS)}")
    assert "reseal-yellow" in TesterDevice.declared_verbs(TesterDevice.__new__(TesterDevice)), (
        "the tester device declares no reseal-yellow verb")
    repo = _world("refused")
    tester = _Tester(repo)
    real = iw.ask

    def refuse(judge, *a, **k):
        raise iw.InspectRefused(judge, "testing: codemother is absent")
    iw.ask = refuse
    try:
        try:
            _run(repo, tester=tester)
        except iw.InspectRefused:
            pass
        else:
            raise AssertionError("a refusing codemother returned quietly")
    finally:
        iw.ask = real
    assert tester.runs == [], f"a refused inspect still resealed: {tester.runs}"


def test_sealing_goes_only_through_reseal_all_and_the_reply_names_each_verdict():
    from cairn.devices.tester import reseal as reseal_mod
    repo = _world("door")
    real, calls = reseal_mod.reseal_all, []

    def spy(proofs, **kw):
        calls.append(([Path(p).relative_to(repo).as_posix() for p in proofs], kw))
        return real(proofs, **kw)
    reseal_mod.reseal_all = spy
    try:
        reply = _run(repo)
    finally:
        reseal_mod.reseal_all = real
    assert [c[0] for c in calls] == [sorted(A_PROOFS), [B_PROOF]], (
        f"the run did not seal one component at a time through reseal_all: {calls}")
    assert all(c[1].get("rerun_proven") is True for c in calls), f"rerun_proven not asked: {calls}"
    assert all(set(p) >= {"proof", "verdict"} for p in reply["proofs"]), reply["proofs"]
    assert {p["verdict"] for p in reply["proofs"]} == {"green"}, reply["proofs"]


def test_rerun_proven_reruns_a_proven_proof_and_moves_its_reached():
    from cairn.devices.tester.reseal import reseal
    from cairn.tools.validation_store.validation_store import seal_digest, standing
    repo = _world("lane")
    proof = repo / B_PROOF
    assert standing(str(proof))["proven"], "the fixture's B proof does not stand proven"
    plain = _Tester(repo)
    out = reseal(proof, tester=plain, raiser=_Raiser())
    assert out["outcome"] == "unchanged" and plain.runs == [], f"without the lane it re-ran: {out}"
    lane = _Tester(repo)
    out = reseal(proof, tester=lane, raiser=_Raiser(), rerun_proven=True)
    assert lane.runs == [B_PROOF] and out["ran"], f"rerun_proven did not run the proven proof: {out}"
    seal = json.loads((repo / "cairn/b/validations/test_b.json").read_text(encoding="utf-8"))[-1]
    assert seal["evidence"]["reached"] == {"cairn/a": seal_digest(str(repo / "cairn/a"))}, (
        f"the new seal does not carry A's current digest: {seal['evidence']}")


def _commits_since_fixture(repo: Path) -> list[list[str]]:
    shas = _git(repo, "rev-list", "--reverse", "HEAD~0", "--not", _git(repo, "rev-list",
                "--max-parents=0", "HEAD").strip()).split()
    return [sorted(_git(repo, "show", "--name-only", "--format=", s).split()) for s in shas]


def test_each_component_commits_before_the_next_and_a_kill_keeps_the_first():
    repo = _world("commits")
    reply = _run(repo)
    files = _commits_since_fixture(repo)
    assert len(files) == 2 and len(reply["commits"]) == 2, f"not one commit per component: {files}"
    assert all(f.startswith("cairn/a/") or f == ".artifact-journal.jsonl" for f in files[0]), files
    assert all(f.startswith("cairn/b/") or f == ".artifact-journal.jsonl" for f in files[1]), files
    assert any(f.startswith("cairn/a/validations/") for f in files[0]), files
    assert _git(repo, "status", "--porcelain", "--", "cairn").strip() == "", (
        "the run left seals uncommitted")
    killed = _world("killed")
    try:
        _run(killed, tester=_Tester(killed, kill_on=(B_PROOF,)))
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError("the fixture kill did not fire")
    kfiles = _commits_since_fixture(killed)
    assert len(kfiles) == 1 and any(f.startswith("cairn/a/validations/") for f in kfiles[0]), (
        f"a run killed in B did not leave A's reseals committed: {kfiles}")


def test_a_second_run_is_refused_by_name_and_the_wall_time_is_recorded_once():
    from cairn.tools.base import flock
    from cairn.devices.tester.tiers import LOCK_NAME, RECORD_NAME, ResealYellowBusy
    repo = _world("lock")
    home = Path(scratch_dir("testing-810f-lockhome-"))
    tester = _Tester(repo)
    with open(home / LOCK_NAME, "a+") as held:
        flock.lock(held)
        try:
            _run(repo, tester=tester, home=home)
        except ResealYellowBusy as busy:
            assert "reseal-yellow" in str(busy), f"the refusal does not name the run: {busy}"
        else:
            raise AssertionError("a second run while one held the lock was not refused")
        finally:
            flock.unlock(held)
    assert tester.runs == [], f"the refused run ran proofs: {tester.runs}"
    assert not (home / RECORD_NAME).exists() or not (home / RECORD_NAME).read_text().strip(), (
        "a refused run recorded a wall time")
    reply = _run(repo, home=home)
    lines = [json.loads(l) for l in (home / RECORD_NAME).read_text(encoding="utf-8").splitlines() if l]
    assert len(lines) == 1, f"the wall time was not recorded once: {lines}"
    total = sum(b["seconds"] for b in reply["batches"])
    assert abs(lines[0]["wall_seconds"] - total) < 1e-6 and reply["wall_seconds"] == lines[0]["wall_seconds"], (
        f"the recorded wall time is not the sum across batches: {lines[0]}, {reply['batches']}")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
