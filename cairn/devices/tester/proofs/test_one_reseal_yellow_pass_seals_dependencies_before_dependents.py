"""Proof for ticket bf66856e64d9: one reseal-yellow pass seals dependencies before their dependents.

Outline 9.4.2.3.7.2 (the hourly tier), Q#342 (open-6951cd6293d9; its reach stays Akien's). Measured
2026-12-18: the hourly tier sealed in path order, so a component was sealed before a component it
reached, recorded that one's seal digest, and the pass then moved it: the dependent read yellow
again next hour and the tier never converged (108 components with reached edges, one 84-member
cycle). The pass now seals in ``seal_order`` and ends with one settle round.

Fixture: scratch git repos (the 810fb2fc4a15 shape). Every proof is sealed true to the tree and
every reached digest is stale, so inspect reads the world yellow. The stand-in tester moves a
component's seal digest on its FIRST reseal in the pass, as the measured closure drift did (ticket
71ff46bd8f47): it writes one file into the component and seals the true new fingerprint, so the
seal stays green and its digest moves mid-pass; later reseals change nothing (closures held
fixed, as 71ff makes them). The tester records the reached digests at run time, as the runner
does; inspect is asked of a scratch codemother over the bus (inspect_wire), never imported, and
tooth 3 is inspect's own yellow after the pass.

  world "pq": cairn/p reaches cairn/q, p alphabetically first, both in the pass.
  world "rs": cairn/r and cairn/s reach each other, a two-member cycle.

    bin/cairn test cairn/devices/tester/proofs/test_one_reseal_yellow_pass_seals_dependencies_before_dependents.py
"""
from __future__ import annotations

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

PROVES = {"bf66856e64d9": {
    "1": "test_a_component_seals_after_what_it_reaches",
    "2": "test_a_cycle_is_named_and_sealed_in_a_stated_order",
    "3": "test_after_one_pass_nothing_reads_yellow_from_a_move_the_pass_made"}}

WORLDS = {"pq": {"p": ["q"], "q": []}, "rs": {"r": ["s"], "s": ["r"]}}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout


def _record(proof: Path, reached: dict | None) -> dict:
    from cairn.tools.validation_store.validation_store import source_fingerprint
    evidence = {"source_fingerprint": source_fingerprint(str(proof)), "returncode": 0}
    if reached is not None:
        evidence["reached"] = reached
    return {"claim": f"{proof.name} passes", "caller": "bf66856e64d9 fixture",
            "date": datetime.now().isoformat(timespec="microseconds"),
            "method": "fixture", "verdict": "green", "evidence": evidence,
            "falsifier": "fixture", "horizon": "fixture"}


def _world(name: str) -> Path:
    graph = WORLDS[name]
    root = Path(scratch_dir(f"testing-bf66-{name}-")) / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "proof@cairn.invalid")
    _git(root, "config", "user.name", "seal-order proof")
    (root / ".artifact-journal.jsonl").write_text("", encoding="utf-8")
    for c in graph:
        d = root / "cairn" / c
        (d / "proofs").mkdir(parents=True)
        (d / "validations").mkdir()
        (d / "intention+why.json").write_text(json.dumps({"component": c}), encoding="utf-8")
        (d / "proofs" / f"test_{c}.py").write_text(f"# proof {c}\n", encoding="utf-8")
    for c, reaches in graph.items():
        proof = root / "cairn" / c / "proofs" / f"test_{c}.py"
        rec = _record(proof, {f"cairn/{r}": "a-digest-from-before" for r in reaches} or None)
        (root / "cairn" / c / "validations" / f"test_{c}.json").write_text(json.dumps([rec]),
                                                                          encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    return root


class _Tester:
    """Seals the way the runner does: the true fingerprint, the reached digests taken now."""

    def __init__(self, repo: Path, graph: dict):
        self.repo, self.graph, self.runs = repo, graph, []

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        from cairn.tools.validation_store.validation_store import seal_digest
        proof = Path(proof_path)
        comp = proof.parent.parent.name
        if f"cairn/{comp}" not in self.runs:
            (proof.parent.parent / "resealed.txt").write_text("moved by the first reseal\n",
                                                             encoding="utf-8")
        self.runs.append(f"cairn/{comp}")
        reached = {f"cairn/{r}": seal_digest(str(self.repo / "cairn" / r)) for r in self.graph[comp]}
        rec = _record(proof, reached or None)
        return rec


class _Raiser:
    def raise_trouble(self, identity, *, why, detail=None):
        pass

    def clear_trouble(self, identity, *, by, what_changed):
        pass


def _ticketer(results, **kw):
    return []


def _inspect(repo: Path) -> dict:
    from cairn.tools.inspect_wire.inspect_wire import ask
    return ask("inspect", root=repo / "cairn")


def _pass(name: str):
    from cairn.devices.tester.tiers import reseal_yellow
    repo = _world(name)
    before = _inspect(repo).get("yellow") or []
    assert before, f"the fixture world {name} read nothing yellow"
    tester = _Tester(repo, WORLDS[name])
    reply = reseal_yellow(root=repo / "cairn", tester=tester, raiser=_Raiser(), ticketer=_ticketer,
                          home=Path(scratch_dir("testing-bf66-home-")))
    return repo, tester, reply


def test_a_component_seals_after_what_it_reaches():
    _, tester, reply = _pass("pq")
    first = {c: tester.runs.index(c) for c in ("cairn/p", "cairn/q")}
    assert first["cairn/q"] < first["cairn/p"], (
        f"p reaches q and was sealed before it: runs {tester.runs}")
    assert reply.get("order") == ["cairn/q", "cairn/p"], f"the reply states no such order: {reply.get('order')}"


def test_a_cycle_is_named_and_sealed_in_a_stated_order():
    _, tester, reply = _pass("rs")
    assert reply.get("cycles") == [["cairn/r", "cairn/s"]], f"the cycle is not named: {reply.get('cycles')}"
    assert reply.get("order") == ["cairn/r", "cairn/s"], f"no stated order: {reply.get('order')}"
    assert tester.runs[:2] == ["cairn/r", "cairn/s"], f"sealed out of the stated order: {tester.runs}"


def test_after_one_pass_nothing_reads_yellow_from_a_move_the_pass_made():
    for name in WORLDS:
        repo, tester, reply = _pass(name)
        after = _inspect(repo).get("yellow") or []
        assert after == [], f"world {name} still reads yellow after one pass: {after} (runs {tester.runs})"
        assert reply.get("unsettled") == [], f"world {name} names something unsettled: {reply.get('unsettled')}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
