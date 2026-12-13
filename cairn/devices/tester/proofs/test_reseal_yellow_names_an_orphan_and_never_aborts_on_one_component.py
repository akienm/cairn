"""reseal-yellow names an orphan seal and goes on; one component's failure never aborts the rest.

Measured 2026-12-13 (akienasus_cc_0, the first real reseal-yellow run on akiendelllinux, 3127.5 s):
inspect named cairn/devices/cc's validations/test_superclaude_bare_box.json yellow, but its proof
was deleted by a217f7bf9 (ticket e179281f6eff). The handler raised FileNotFoundError at cc, the
verb bounced (trouble mail-tester-verb-reseal-yellow-raised), cc's 24 written seals stood
uncommitted, and every component after cc never ran. Outline 9.4.2.3.7.5: every orphaned file a run
sees is ticketed, not raised.

Fixture: the 810f world (scratch git repo, components cairn/a and cairn/b, stand-in tester,
raiser and ticketer), with tiers.ask_inspect replaced by a report naming the yellow set directly.

Teeth a hollow build could not pass:
  1. AN ORPHAN SEAL IS NAMED AND THE RUN GOES ON: the yellow set names a proof in cairn/a whose
     file is gone, its seal standing. The run returns (no raise), the reply's ``orphans`` names
     that seal, the ticketer is handed it as an orphan item (red_tickets.orphan_keys's shape,
     kwarg ``orphans``), and a's real proof and b's proof still run.
  2. ONE COMPONENT'S FAILURE NEVER ABORTS THE REST: the tester raises RuntimeError on a's proof.
     The run returns, the reply's ``failed`` names cairn/a with the error, b's proof still runs and
     b commits. A kill (KeyboardInterrupt) still stops the run: that is 810f's tooth 8, unchanged.
  3. A COMPONENT THAT RAISES IS TICKETED (Law 7; the orchestrator, 2026-12-13: a broad except that
     only reports back is a quiet failure): the ticketer is handed a ``failed`` item for cairn/a
     carrying the exception, and the ticket red_tickets would cast from it names the component
     and the exception (red_tickets._wording, the words _cast files).

    bin/cairn test cairn/devices/tester/proofs/test_reseal_yellow_names_an_orphan_and_never_aborts_on_one_component.py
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

PROOF_TIMEOUT_S = 300

PROVES = {"13dde9c94a6f": {
    "1": "test_an_orphan_seal_is_named_and_the_run_goes_on",
    "2": "test_one_components_failure_never_aborts_the_rest",
    "3": "test_a_component_that_raises_is_ticketed_with_its_error"}}

A_PROOF = "cairn/a/proofs/test_a.py"
GONE = "test_gone.py"
B_PROOF = "cairn/b/proofs/test_b.py"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout


def _record(proof: Path, verdict: str = "green") -> dict:
    from cairn.tools.validation_store.validation_store import source_fingerprint
    fp = source_fingerprint(str(proof)) if proof.is_file() else "gone"
    return {"claim": f"{proof.name} passes", "caller": "reseal-yellow orphan fixture",
            "date": datetime.now().isoformat(timespec="microseconds"), "method": "fixture",
            "verdict": verdict,
            "evidence": {"source_fingerprint": fp, "returncode": 0 if verdict == "green" else 1},
            "falsifier": "fixture", "horizon": "fixture"}


def _component(root: Path, name: str) -> Path:
    c = root / "cairn" / name
    (c / "proofs").mkdir(parents=True)
    (c / "validations").mkdir()
    (c / "intention+why.json").write_text(json.dumps({"component": name}), encoding="utf-8")
    (c / "proofs" / f"test_{name}.py").write_text(f"# proof {name}\n", encoding="utf-8")
    proof = c / "proofs" / f"test_{name}.py"
    (c / "validations" / f"test_{name}.json").write_text(json.dumps([_record(proof)]),
                                                         encoding="utf-8")
    return c


def _world(tag: str) -> Path:
    root = Path(scratch_dir(f"testing-rya-{tag}-")) / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "proof@cairn.invalid")
    _git(root, "config", "user.name", "reseal-yellow orphan proof")
    (root / ".artifact-journal.jsonl").write_text("", encoding="utf-8")
    a = _component(root, "a")
    _component(root, "b")
    # the orphan: a seal whose proof is gone
    (a / "validations" / "test_gone.json").write_text(json.dumps([_record(a / "proofs" / GONE)]), encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    return root


def _report() -> dict:
    """inspect's yellow set: a's two proof names (one orphaned) and b's proof."""
    return {"yellow": [
        {"kind": "proof-yellow", "at": "a", "proof": "test_a.py"},
        {"kind": "proof-yellow", "at": "a", "proof": GONE},
        {"kind": "proof-yellow", "at": "b", "proof": "test_b.py"}]}


class _Tester:
    def __init__(self, repo: Path, boom: tuple = ()):
        self.repo, self.boom, self.runs = repo, boom, []

    def run_proof(self, proof_path, *, sink, caller=None, timeout=120, isolation="none",
                  scratch_sweep=None):
        rel = Path(proof_path).relative_to(self.repo).as_posix()
        if rel in self.boom:
            raise RuntimeError(f"fixture: the tester fails at {rel}")
        self.runs.append(rel)
        return _record(Path(proof_path))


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


def _run(repo: Path, monkeypatch, **kw) -> dict:
    from cairn.devices.tester import tiers
    monkeypatch.setattr(tiers, "ask_inspect", lambda root=None: _report())
    kw.setdefault("tester", _Tester(repo))
    kw.setdefault("raiser", _Raiser())
    kw.setdefault("ticketer", _Ticketer())
    kw.setdefault("home", Path(scratch_dir("testing-rya-home-")))
    return tiers.reseal_yellow(root=repo / "cairn", **kw)


def _committed(repo: Path) -> list[str]:
    return [line.split(" ", 1)[1] for line in _git(repo, "log", "--format=%h %s").splitlines()]


def test_an_orphan_seal_is_named_and_the_run_goes_on(monkeypatch):
    repo = _world("orphan")
    tester, ticketer = _Tester(repo), _Ticketer()
    try:
        reply = _run(repo, monkeypatch, tester=tester, ticketer=ticketer)
    except FileNotFoundError as exc:
        raise AssertionError(f"an orphan seal aborted the run: {exc}") from exc
    seal = "cairn/a/validations/test_gone.json"
    assert seal in [o.get("path") for o in reply.get("orphans") or []], (
        f"the reply does not name the orphan seal: {reply}")
    assert A_PROOF in tester.runs and B_PROOF in tester.runs, (
        f"the run stopped at the orphan: ran {tester.runs}")
    handed = [o for _, kw in ticketer.calls for o in kw.get("orphans") or []
              if o.get("kind") == "orphan" and o.get("path") == seal]
    assert handed, f"the orphan never reached the ticketer: {ticketer.calls}"


def test_one_components_failure_never_aborts_the_rest(monkeypatch):
    repo = _world("boom")
    tester = _Tester(repo, boom=(A_PROOF,))
    try:
        reply = _run(repo, monkeypatch, tester=tester)
    except RuntimeError as exc:
        raise AssertionError(f"one component's failure aborted the run: {exc}") from exc
    failed = {f.get("component"): f for f in reply.get("failed") or []}
    assert "cairn/a" in failed and "fails at" in str(failed["cairn/a"].get("error")), (
        f"the reply does not name a's failure: {reply}")
    assert B_PROOF in tester.runs, f"b never ran after a failed: {tester.runs}"
    assert any("cairn/b" in s for s in _committed(repo)), (
        f"b's reseal was not committed after a failed: {_committed(repo)}")


def test_a_component_that_raises_is_ticketed_with_its_error(monkeypatch):
    repo = _world("ticket")
    ticketer = _Ticketer()
    try:
        _run(repo, monkeypatch, tester=_Tester(repo, boom=(A_PROOF,)), ticketer=ticketer)
    except RuntimeError as exc:
        raise AssertionError(f"the failure was raised, never ticketed: {exc}") from exc
    handed = [f for _, kw in ticketer.calls for f in kw.get("failed") or []
              if f.get("kind") == "failed" and f.get("path") == "cairn/a"]
    assert handed, f"a's failure never reached the ticketer: {ticketer.calls}"
    why = str(handed[0].get("why"))
    assert "RuntimeError" in why and "fails at" in why, f"the item drops the exception: {handed[0]}"
    from cairn.devices.tester import red_tickets
    title, saw, _falsifier, _aim = red_tickets._wording(handed[0])
    assert "cairn/a" in title and "cairn/a" in saw, f"the cast does not name a: {title!r} {saw!r}"
    assert "RuntimeError" in saw and "fails at" in saw, f"the cast drops the exception: {saw!r}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
