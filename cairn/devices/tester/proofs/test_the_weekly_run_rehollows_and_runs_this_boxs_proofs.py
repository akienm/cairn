"""Proof for ticket 346c75c2f8b7: the weekly run re-takes every standing hollow, then runs this box's proofs.

Outline 9.4.2.3.7.4 (the weekly tier). ``weekly-run`` is the tester's bus verb for it
(``tiers.weekly_run``). Part 1: every proof whose standing seal carries a hollow reading is grouped
by the reading's ticket, and that ticket's hollow is taken again; a reading that is red now (the
proof no longer refuses a hollow build) is a red on the proof. Part 2: every tracked proof re-run
and sealed through reseal.reseal_all, rerun_proven=True, the box's tester the one sealer. Then the
ticketer, once, with the orphan scan on, part 1's reds riding the same call, so a proof is one
ticket however many ways it is red.

Fixture: a scratch git repo with cairn/a (its seal carries a hollow of ticket aaaaaaaaaaaa that
still fails) and cairn/b (its seal carries a hollow of ticket bbbbbbbbbbbb that now passes), plus
cairn/c with no hollow. The tester, ticketer and hollower are stand-ins that record their calls;
red_tickets.red_keys is the real one.

    bin/cairn test cairn/devices/tester/proofs/test_the_weekly_run_rehollows_and_runs_this_boxs_proofs.py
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

PROVES = {"346c75c2f8b7": {
    "1": "test_a_hollow_that_now_passes_is_red_and_ticketed_once",
    "2": "test_a_hollow_that_still_fails_is_green_and_casts_nothing",
    "3": "test_part_two_runs_every_proof_and_seals_through_reseal_all_only"}}

A_PROOF = "cairn/a/proofs/test_a.py"
B_PROOF = "cairn/b/proofs/test_b.py"
C_PROOF = "cairn/c/proofs/test_c.py"
A_SEAL = "cairn/a/validations/test_a.json"
B_SEAL = "cairn/b/validations/test_b.json"
STILL_FAILS, NOW_PASSES = "aaaaaaaaaaaa", "bbbbbbbbbbbb"
DEVICE = _REPO_ROOT / "cairn" / "devices" / "tester" / "device.py"


def _git(repo: Path, *args: str) -> str:
    # a run under the pre-commit hook carries GIT_DIR/GIT_INDEX_FILE: drop them, or the scratch
    # repo's git would act on the committing repo
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True, env=env).stdout


def _record(proof: Path, verdict: str = "green", hollow: dict | None = None) -> dict:
    from cairn.tools.validation_store.validation_store import source_fingerprint
    evidence = {"source_fingerprint": source_fingerprint(str(proof)),
                "returncode": 0 if verdict == "green" else 1}
    if hollow:
        evidence["hollow"] = hollow
    return {"claim": f"{proof.name} passes", "caller": "346c75c2f8b7 fixture",
            "date": datetime.now().isoformat(timespec="microseconds"),
            "method": "fixture", "verdict": verdict, "evidence": evidence,
            "falsifier": "fixture", "horizon": "fixture"}


def _component(root: Path, name: str, hollow: dict | None = None) -> Path:
    c = root / "cairn" / name
    (c / "proofs").mkdir(parents=True)
    (c / "intention+why.json").write_text(json.dumps({"component": name}), encoding="utf-8")
    (c / f"{name}.py").write_text(f"# built {name}\n", encoding="utf-8")
    proof = c / "proofs" / f"test_{name}.py"
    proof.write_text(f"# proof {name}\n", encoding="utf-8")
    if hollow:
        (c / "validations").mkdir()
        (c / "validations" / f"test_{name}.json").write_text(
            json.dumps([_record(proof, hollow=hollow)]), encoding="utf-8")
    return c


def _world(tag: str) -> Path:
    root = Path(scratch_dir(f"testing-346c-{tag}-")) / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "proof@cairn.invalid")
    _git(root, "config", "user.name", "weekly-run proof")
    (root / ".artifact-journal.jsonl").write_text("", encoding="utf-8")
    _component(root, "a", {STILL_FAILS: {"cairn/a/a.py": ["test_a_tooth"]}})
    _component(root, "b", {NOW_PASSES: {"cairn/b/b.py": ["test_b_tooth"]}})
    _component(root, "c")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    return root


class _Tester:
    def __init__(self, repo: Path, red: tuple = (), order: list | None = None):
        self.repo, self.red, self.runs = repo, red, []
        self.order = order if order is not None else []

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        proof = Path(proof_path)
        rel = proof.relative_to(self.repo).as_posix()
        self.runs.append(rel)
        self.order.append(("run", rel))
        return _record(proof, verdict="red" if rel in self.red else "green")


class _Hollower:
    """hollow.measure's stand-in: the reading of STILL_FAILS is green, of NOW_PASSES red with its
    built file hollow, and any ticket in ``raises`` cannot be measured."""

    def __init__(self, repo: Path, order: list | None = None, raises: tuple = (), unran: tuple = ()):
        self.repo, self.calls, self.raises, self.unran = repo, [], raises, unran
        self.order = order if order is not None else []
        self.seals_at_call = {}

    def __call__(self, tid, proofs):
        rels = [Path(p).relative_to(self.repo).as_posix() for p in proofs]
        self.calls.append((tid, rels))
        self.order.append(("hollow", tid))
        for s in (A_SEAL, B_SEAL):
            self.seals_at_call.setdefault(s, (self.repo / s).read_bytes())
        if tid in self.raises:
            raise RuntimeError(f"fixture: {tid} cannot be measured")
        if tid in self.unran:
            return {"ticket": tid, "verdict": "red", "hollow": [], "reasons": ["fixture: unran"]}
        if tid == NOW_PASSES:
            return {"ticket": tid, "verdict": "red", "hollow": ["cairn/b/b.py"]}
        return {"ticket": tid, "verdict": "green", "hollow": []}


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
    from cairn.devices.tester.tiers import weekly_run
    kw.setdefault("tester", _Tester(repo))
    kw.setdefault("hollower", _Hollower(repo))
    kw.setdefault("raiser", _Raiser())
    kw.setdefault("ticketer", _Ticketer())
    kw.setdefault("home", Path(scratch_dir("testing-346c-home-")))
    return weekly_run(root=repo / "cairn", **kw)


def _keys_for(results, repo: Path) -> dict:
    from cairn.devices.tester.red_tickets import red_keys
    return {e["path"]: e["keys"] for e in red_keys(results, repo.resolve())}


def test_a_hollow_that_now_passes_is_red_and_ticketed_once():
    repo = _world("red")
    ticketer = _Ticketer()
    # B is red both ways: its hollow now passes AND its part-2 run is red
    reply = _run(repo, tester=_Tester(repo, red=(B_PROOF,)), ticketer=ticketer)
    assert reply["hollow_red"] == [B_PROOF], f"the hollow red is not reported: {reply['hollow_red']}"
    b = [h for h in reply["hollows"] if h["ticket"] == NOW_PASSES]
    assert b and b[0]["verdict"] == "red" and b[0]["proofs"] == [B_PROOF], (
        f"the re-taken hollow does not read red on B: {reply['hollows']}")
    assert len(ticketer.calls) == 1, f"the ticketer was not asked once: {ticketer.calls}"
    keys = _keys_for(ticketer.calls[0][0], repo)
    assert list(keys) == [B_PROOF], f"B is not exactly one ticket's worth of reds: {keys}"
    assert any(f"hollow:{NOW_PASSES}:cairn/b/b.py" in k for k in keys[B_PROOF]), (
        f"B's ticket does not carry the hollow red: {keys[B_PROOF]}")
    # green in part 2, the hollow red alone still reaches the ticketer
    ticketer = _Ticketer()
    _run(repo, ticketer=ticketer)
    keys = _keys_for(ticketer.calls[0][0], repo)
    assert list(keys) == [B_PROOF], f"a hollow red alone did not reach the ticketer: {keys}"


def test_a_hollow_that_still_fails_is_green_and_casts_nothing():
    repo = _world("green")
    ticketer = _Ticketer()
    reply = _run(repo, ticketer=ticketer)
    a = [h for h in reply["hollows"] if h["ticket"] == STILL_FAILS]
    assert a and a[0]["verdict"] == "green" and a[0]["proofs"] == [A_PROOF], (
        f"the hollow that still fails does not read green on A: {reply['hollows']}")
    assert A_PROOF not in reply["hollow_red"], f"A was reported red: {reply['hollow_red']}"
    assert A_PROOF not in _keys_for(ticketer.calls[0][0], repo), "A reached the ticketer as a red"
    # a reading that cannot be taken is named, never green and never ticketed
    ticketer = _Ticketer()
    reply = _run(repo, ticketer=ticketer, hollower=_Hollower(repo, raises=(STILL_FAILS,)))
    a = [h for h in reply["hollows"] if h["ticket"] == STILL_FAILS]
    assert a and a[0]["verdict"] == "unmeasured" and "cannot be measured" in a[0]["why"], (
        f"an unmeasurable hollow is not named as unmeasured: {reply['hollows']}")
    assert A_PROOF not in _keys_for(ticketer.calls[0][0], repo), "an unmeasured hollow was ticketed"
    # a reading red for another reason (its proof never ran) names no hollow: unmeasured, not red
    ticketer = _Ticketer()
    reply = _run(repo, ticketer=ticketer, hollower=_Hollower(repo, unran=(STILL_FAILS,)))
    a = [h for h in reply["hollows"] if h["ticket"] == STILL_FAILS]
    assert a and a[0]["verdict"] == "unmeasured" and "unran" in a[0]["why"], (
        f"a red reading with no hollow file is not unmeasured: {reply['hollows']}")
    assert A_PROOF not in _keys_for(ticketer.calls[0][0], repo), "a red with no hollow file was ticketed"


def test_part_two_runs_every_proof_and_seals_through_reseal_all_only():
    from cairn.devices.tester import hollow, reseal, tiers
    repo = _world("seal")
    order, seen = [], []
    real = reseal.reseal_all

    def spy(proofs, **kw):
        seen.append(([Path(p).relative_to(repo).as_posix() for p in proofs], kw.get("rerun_proven")))
        order.append(("reseal_all", None))
        return real(proofs, **kw)

    tester, hollower = _Tester(repo, order=order), _Hollower(repo, order=order)
    reseal.reseal_all = spy
    try:
        _run(repo, tester=tester, hollower=hollower)
    finally:
        reseal.reseal_all = real
    assert sorted(tester.runs) == [A_PROOF, B_PROOF, C_PROOF], f"not every proof ran: {tester.runs}"
    assert sorted(p for ps, _ in seen for p in ps) == [A_PROOF, B_PROOF, C_PROOF] and all(
        v is True for _, v in seen), f"part 2 did not pass every proof through reseal_all, rerun_proven: {seen}"
    assert sorted(hollower.calls) == [(STILL_FAILS, [A_PROOF]), (NOW_PASSES, [B_PROOF])], (
        f"part 1 did not re-take exactly the standing hollows: {hollower.calls}")
    first_reseal = order.index(("reseal_all", None))
    assert all(i < first_reseal for i, o in enumerate(order) if o[0] == "hollow"), (
        f"part 1 did not run before part 2: {order}")
    root_commit = _git(repo, "rev-list", "--max-parents=0", "HEAD").strip()
    for s, before in hollower.seals_at_call.items():
        assert before == _git(repo, "show", f"{root_commit}:{s}").encode(), (
            f"part 1 wrote {s} before part 2 sealed")
    # the default hollower is hollow.measure over the named proofs, a reading that seals nothing
    asked, real_measure = [], hollow.measure
    hollow.measure = lambda tid, **kw: asked.append((tid, kw)) or {"verdict": "green", "hollow": []}
    try:
        tiers.default_hollower(repo)(NOW_PASSES, [repo / B_PROOF])
    finally:
        hollow.measure = real_measure
    assert asked and asked[0][0] == NOW_PASSES and asked[0][1].get("proofs") == [str(repo / B_PROOF)], (
        f"the default hollower is not hollow.measure over the named proofs: {asked}")
    _the_verb_is_on_the_bus_and_shares_the_one_lock()


def _the_verb_is_on_the_bus_and_shares_the_one_lock():
    """Constraint 5 rides tooth 3: part 2 is reached by the bus verb, under the one tier lock."""
    from cairn.tools.base import flock
    from cairn.devices.tester.tiers import LOCK_NAME, ResealYellowBusy
    tree = ast.parse(DEVICE.read_text(encoding="utf-8"))
    verbs = [k.value for node in ast.walk(tree) if isinstance(node, ast.Dict)
             for k in node.keys if isinstance(k, ast.Constant)]
    assert "weekly-run" in verbs, "weekly-run is not a declared tester verb"
    handler = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                    and n.name == "_handle_weekly_run"), None)
    assert handler is not None and "tiers.weekly_run" in ast.unparse(handler), (
        "the verb's handler does not call tiers.weekly_run")
    repo = _world("lock")
    home = Path(scratch_dir("testing-346c-lockhome-"))
    tester, hollower = _Tester(repo), _Hollower(repo)
    with open(home / LOCK_NAME, "a+") as held:
        flock.lock(held)
        try:
            _run(repo, tester=tester, hollower=hollower, home=home)
        except ResealYellowBusy as busy:
            assert "weekly-run" in str(busy), f"the refusal does not name the run: {busy}"
        else:
            raise AssertionError("weekly-run ran while the tier lock was held")
        finally:
            flock.unlock(held)
    assert tester.runs == [] and hollower.calls == [], (
        f"the refused run ran something: {tester.runs} {hollower.calls}")


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
