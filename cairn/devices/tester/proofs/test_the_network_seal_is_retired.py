"""Teeth for ticket e4d4f7179997 — the network-seal migration is finished — and for the two
clauses of d80360545e91 that still guard something live.

d80360545e91 retired the network seal and left each standing ``sealed`` record to migrate at its
own proof's next landing, through ``persist_validation``'s ``unsealing_because`` escape. The last
two migrated on 2026-12-02 (test_cgroup resealed; ground_loop's test_staleness.json retired as an
orphan of 4313a42d3), so the reseal door's escape and the teeth that posed sealed records retired
with them (outline 1.3.7.1.1: a standing proof that a thing stays gone is history kept as code).
What stays live: the hollow measures bare, and ``--netns`` refuses.

e4d4f7179997 (1) scans every standing validation in the house for a measured seal verdict;
(2) reads reseal.py's source and drives the reseal door over a green standing record in a scratch
directory; (3) reads this module's own declarations. d80360545e91 (3) runs ``measure`` over a
fixture repo through a stub tester; (4) runs ``bin/cairn test --netns`` over a fixture proof that
leaves a marker if it is ever run.

    cairn test cairn/devices/tester/proofs/test_the_network_seal_is_retired.py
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

PROVES = {
    "e4d4f7179997": {
        "1": "test_no_standing_validation_reads_a_measured_seal",
        "2": "test_the_reseal_door_carries_no_unsealing_escape",
        "3": "test_this_proof_declares_its_budget_and_keeps_the_live_teeth",
    },
    "d80360545e91": {
        "3": "test_the_hollow_measures_bare_inside_the_instance_seal",
        "4": "test_netns_refuses_and_runs_nothing",
    },
}

# Sized from a measured run: 56s whole on 2026-12-02 (e4d4f7179997 red-first), about 5x headroom.
PROOF_TIMEOUT_S = 300

_TICKET = "d80360545e91"
CAIRN = _REPO_ROOT / "bin" / "cairn"
GREEN_SRC = "print('  ok   network-seal-retired fixture')\nraise SystemExit(0)\n"


def _pose_standing(proof: Path, verdict: str, *, fingerprint: str | None = None) -> None:
    """A real standing VALIDATION beside `proof` carrying the named seal verdict.

    Built from a genuine run at ``none`` and re-fingerprinted, so the record is the shape the
    tester reads in life. ``fingerprint`` overrides the recorded one when a fixture needs its
    standing seal to read stale (the reseal door re-runs only a proof whose closure moved)."""
    from cairn.tools.validation_store import validation_store as vs
    from cairn.devices.tester.device import TesterDevice

    real = TesterDevice().run_proof(proof, sink="none", isolation="none")
    evidence = dict(real["evidence"],
                    seal=dict(real["evidence"]["seal"], verdict=verdict),
                    source_fingerprint=fingerprint or vs.source_fingerprint(str(proof)))
    vs.persist_validation(dict(real, evidence=evidence), proof_path=str(proof))


def _latest(proof: Path) -> dict:
    from cairn.tools.validation_store import validation_store as vs
    trail = vs.read_validations(str(proof))
    assert trail, f"no validation landed beside {proof}"
    return trail[-1]


class _FakeRaiser:
    """Records what the door raised and cleared, so the proof files nothing into the live
    trouble store (a proof seeding the tree it reads)."""

    def __init__(self):
        self.raised, self.cleared = [], []

    def raise_trouble(self, identity, *, why, detail=None):
        self.raised.append({"identity": identity, "why": why, "detail": detail or {}})

    def clear_trouble(self, identity, *, by, what_changed):
        self.cleared.append({"identity": identity, "by": by, "what_changed": what_changed})


class _AskedTester:
    """The real tester, recording the isolation each run was asked for."""

    def __init__(self):
        from cairn.devices.tester.device import TesterDevice
        self.real, self.asked = TesterDevice(), []

    def run_proof(self, path, **kw):
        self.asked.append(kw.get("isolation"))
        return self.real.run_proof(path, **kw)


_HOLLOW_FIXTURE = "f1x7d8036000"
_HOLLOW_PROOF_SRC = '''\
PROVES = {"%s": {"1": "test_sealed_tooth"}}
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import subject

if __name__ == "__main__":
    print(("ok" if subject.VALUE == 2 else "FAIL") + " test_sealed_tooth")
'''


def _git(repo: Path, *args: str, env=None) -> None:
    out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                         env=env or git_env())
    assert out.returncode == 0, f"fixture git {args}: {out.stderr.strip()}"


def _hollow_fixture(tmp: Path) -> tuple[Path, Path, Path]:
    """One proof standing 'sealed' over one changed file; the build commit dates after the
    journal's BUILDME, as in the live corpus (shape of test_the_hollow_measures_at_the_seals_depth)."""
    repo, commons, berths = tmp / "repo", tmp / "commons", tmp / "berths"
    (repo / "proofs").mkdir(parents=True)
    (commons / "tickets").mkdir(parents=True)
    env = {**git_env(), "GIT_AUTHOR_NAME": "fixture", "GIT_AUTHOR_EMAIL": "f@x",
           "GIT_COMMITTER_NAME": "fixture", "GIT_COMMITTER_EMAIL": "f@x"}
    _git(repo, "init", "-q", "-b", "main", env=env)
    (repo / "proofs" / "test_sealed.py").write_text(_HOLLOW_PROOF_SRC % _HOLLOW_FIXTURE)
    for value, date in ((1, "2020-01-01T00:00:00"), (2, "2020-01-03T00:00:00")):
        (repo / "subject.py").write_text(f"VALUE = {value}\n")
        _git(repo, "add", "-A", env=env)
        _git(repo, "commit", "-qm", f"commit {value}",
             env={**env, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
    validation = repo / "validations" / "test_sealed.json"
    validation.parent.mkdir(parents=True)
    validation.write_text(json.dumps([{"verdict": "green", "evidence": {
        "seal": {"verdict": "sealed", "detail": "fixture"}}}]), encoding="utf-8")

    packet = berths / "0" / "packets" / f"decompose-20200103T000000-{_HOLLOW_FIXTURE}.json"
    packet.parent.mkdir(parents=True)
    packet.write_text(json.dumps({"ticket": _HOLLOW_FIXTURE, "stage": "decompose", "sub_problems": [
        {"what": "the build", "kind": "build", "writes_to": ["subject.py"]}]}), encoding="utf-8")
    (commons / "tickets" / f"{_HOLLOW_FIXTURE}-fixture.json").write_text(
        json.dumps({"id": _HOLLOW_FIXTURE}))
    (repo / "history.json").write_text(json.dumps({"entries": [
        {"ticket": _HOLLOW_FIXTURE, "direction": "forward", "actor": "fixture",
         "at": "2020-01-02T00:00:00", "to": "BUILDME",
         "proven_by": ["proofs/test_sealed.py"]}]}), encoding="utf-8")
    return repo, commons, berths


class _Recording:
    """Hands back the declared tooth green and records the isolation each run was asked for."""

    def __init__(self):
        self.asked: list[str] = []

    def run_proof(self, path, **kw):
        self.asked.append(kw.get("isolation"))
        return {"evidence": {"teeth_green": ["test_sealed_tooth"], "teeth_red": [],
                             "returncode": 0, "stderr_tail": ""}}


def test_the_hollow_measures_bare_inside_the_instance_seal():
    from cairn.devices.tester import hollow
    from cairn.devices.tester.isolation import inside_a_seal, inside_an_instance_seal

    assert inside_an_instance_seal() and not inside_a_seal(), (
        "precondition: this tooth measures a hollow started inside the tester's instance "
        "sandbox with no network seal around it — run it through `cairn test`")
    repo, commons, berths = _hollow_fixture(Path(str(scratch_dir("network-seal-retired-hollow-"))))
    depth = hollow.seal_isolation(repo / "proofs" / "test_sealed.py")
    assert depth == "none", f"hollow.seal_isolation reads {depth!r} for a sealed proof, want 'none'"
    tester = _Recording()
    try:
        hollow.measure(_HOLLOW_FIXTURE, repo_root=repo, commons=commons, berths_root=berths,
                       timeout=60, tester=tester)
    except hollow.HollowUnmeasurable as why:
        raise AssertionError(f"the hollow refused instead of measuring: {why}") from why
    assert tester.asked and set(tester.asked) == {"none"}, \
        f"the hollow asked isolation {tester.asked}, want only 'none'"
    return True


def test_netns_refuses_and_runs_nothing():
    from cairn.devices.tester import isolation
    from cairn.tools.validation_store import validation_store as vs

    proofs = Path(str(scratch_dir("network-seal-retired-netns-"))) / "proofs"
    proofs.mkdir(parents=True)
    marker = proofs.parent / "ran.marker"
    proof = proofs / "test_must_not_run.py"
    proof.write_text(f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n"
                     "raise SystemExit(0)\n", encoding="utf-8")
    for args in (("--netns",), ("--seal", "--netns")):
        r = subprocess.run([str(CAIRN), "test", *args, str(proof)],
                           capture_output=True, text=True, timeout=300)
        text = r.stdout + r.stderr
        assert r.returncode == 2, f"`cairn test {' '.join(args)}` exited {r.returncode}, want 2:\n{text}"
        assert _TICKET in text, f"`cairn test {' '.join(args)}` did not name {_TICKET}:\n{text}"
        assert not marker.exists(), f"`cairn test {' '.join(args)}` ran the proof"
        assert not Path(vs.validations_path_for(str(proof))).exists(), \
            f"`cairn test {' '.join(args)}` landed a validation"

    for name in ("netns", "seal"):
        try:
            isolation.get_isolation(name)
        except ValueError as why:
            assert _TICKET in str(why), f"get_isolation({name!r}) refused without naming {_TICKET}: {why}"
        else:
            raise AssertionError(f"get_isolation({name!r}) still builds a network seal")
    assert _TICKET in str(getattr(isolation, "NETWORK_SEAL_RETIRED", "")), \
        f"isolation.NETWORK_SEAL_RETIRED is missing or does not name {_TICKET}"
    return True


def test_no_standing_validation_reads_a_measured_seal():
    """Every standing validation in the house, read at its last trail entry: none carries a
    measured seal (sealed, indeterminate, breached). Those are the verdicts the store's guard
    demands an escape for, so zero of them is what lets the escape's callers retire."""
    from cairn.devices.tester.isolation import BREACHED, INDETERMINATE, SEALED

    measured = {SEALED, INDETERMINATE, BREACHED}
    read, hits = 0, []
    for path in sorted((_REPO_ROOT / "cairn").rglob("validations/*.json")):
        trail = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(trail, dict):
            trail = trail.get("trail") or trail.get("validations") or [trail]
        if not trail:
            continue
        read += 1
        seal = ((trail[-1].get("evidence") or {}).get("seal") or {}).get("verdict")
        if seal in measured:
            hits.append(f"{path.relative_to(_REPO_ROOT)}: {seal}")
    assert read > 100, f"read only {read} standing validations; the scan would pass on an empty house"
    assert not hits, f"{len(hits)} standing validation(s) still read a measured seal:\n" + "\n".join(hits)
    return True


def test_the_reseal_door_carries_no_unsealing_escape():
    from cairn.devices.tester import reseal as reseal_mod

    source = Path(reseal_mod.__file__).read_text(encoding="utf-8")
    for word in ("unsealing_because", "NETWORK_SEAL_RETIRED"):
        assert word not in source, f"reseal.py still names {word}"

    proofs = Path(str(scratch_dir("network-seal-retired-reseal-"))) / "proofs"
    proofs.mkdir(parents=True)
    proof = proofs / "test_resealed.py"
    proof.write_text(GREEN_SRC, encoding="utf-8")
    _pose_standing(proof, "open", fingerprint="stale-fixture-fingerprint")

    tester = _AskedTester()
    out = reseal_mod.reseal(proof, tester=tester, raiser=_FakeRaiser())
    assert out.get("ran") is True, f"the reseal door did not run the proof: {out}"
    assert tester.asked == ["none"], f"the reseal door asked isolation {tester.asked}, want ['none']"
    record = _latest(proof)
    evidence = record.get("evidence") or {}
    assert record.get("verdict") == "green", f"landed {record.get('verdict')!r}, want green: {out}"
    assert evidence.get("source_fingerprint") != "stale-fixture-fingerprint", \
        "the reseal persisted nothing: the standing record is still the posed one"
    assert "unsealing_because" not in evidence, \
        f"a reseal over no sealed record wrote unsealing_because={evidence['unsealing_because']!r}"
    return True


def test_this_proof_declares_its_budget_and_keeps_the_live_teeth():
    me = sys.modules[__name__]
    budget = getattr(me, "PROOF_TIMEOUT_S", None)
    assert isinstance(budget, int) and budget > 120, \
        f"PROOF_TIMEOUT_S is {budget!r}; it must be declared above the 120s default"
    kept = PROVES.get("d80360545e91") or {}
    for clause, tooth in (("3", "test_the_hollow_measures_bare_inside_the_instance_seal"),
                          ("4", "test_netns_refuses_and_runs_nothing")):
        assert kept.get(clause) == tooth, f"d80360545e91 clause {clause} keyed to {kept.get(clause)!r}, want {tooth}"
        assert callable(getattr(me, tooth, None)), f"{tooth} is keyed but not defined"
    return True


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
