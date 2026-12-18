"""A tier run that raises after its last component still leaves its record; a failed component is
ticketed with fixes the cast door accepts.

Measured 2026-12-14 (akienasus_cc_0, ticket 5283c90876ef): the 10:33 hourly on akiendelllinux resealed
every yellow component through cairn/tools/windowless_spawn, then the ticketer raised
RedTicketRefused: "the cast door refused the ticket for failed:cairn/devices/cairn: [fixes
'cairn/devices/cairn' resolves to no file]". tiers._run calls the ticketer before it appends the
record line, so ~/.cairn/reseal-yellow.jsonl got no line, and what failed in cairn/devices/cairn was
recorded nowhere (Law 7; outline 9.4.2.3.7.5).

Fixture: the 810f/13dde world (scratch git repo, components cairn/a and cairn/b, stand-in tester,
raiser and ticketer), with tiers.ask_inspect replaced by a report naming the yellow set directly.

Teeth a hollow build could not pass:
  1. THE RECORD SURVIVES A RAISE AFTER THE LAST COMPONENT: the tester raises on a's proof, so the run
     carries a failed item; the ticketer then raises. The raise still reaches the caller, and the
     run's record file holds one line whose ``failed`` names cairn/a with its error and whose
     ``ticketer_error`` names the ticketer's raise.
  2. A FAILED COMPONENT IS CAST WITH FIXES THE CAST DOOR ACCEPTS, AND ONCE: red_tickets._cast over a
     failed item for cairn/a writes fixes naming a's charter (a file), and the cast door's shape
     check finds no fixes lack in it; ticket_what_is_new over the same failed item, beside an open
     ticket that already fixes a's charter, casts nothing.

    bin/cairn test cairn/devices/tester/proofs/test_a_tier_run_that_raises_after_its_last_component_still_records.py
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

PROVES = {"5283c90876ef": {
    "1": "test_the_record_survives_a_raise_after_the_last_component",
    "2": "test_a_failed_component_is_cast_with_fixes_the_door_accepts_and_once"}}

A_PROOF = "cairn/a/proofs/test_a.py"
B_PROOF = "cairn/b/proofs/test_b.py"
CHARTER = "intention+why.json"
WORKFLOW = "code-seam@v2: THINKME -> [TICKETME:waiting] -> BUILDME -> PROVEME -> PROVED"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout


def _record(proof: Path, verdict: str = "green") -> dict:
    from cairn.tools.validation_store.validation_store import source_fingerprint
    fp = source_fingerprint(str(proof)) if proof.is_file() else "gone"
    return {"claim": f"{proof.name} passes", "caller": "record-first fixture",
            "date": datetime.now().isoformat(timespec="microseconds"), "method": "fixture",
            "verdict": verdict,
            "evidence": {"source_fingerprint": fp, "returncode": 0 if verdict == "green" else 1},
            "falsifier": "fixture", "horizon": "fixture"}


def _component(root: Path, name: str) -> Path:
    c = root / "cairn" / name
    (c / "proofs").mkdir(parents=True)
    (c / "validations").mkdir()
    (c / CHARTER).write_text(json.dumps({"component": name}), encoding="utf-8")
    proof = c / "proofs" / f"test_{name}.py"
    proof.write_text(f"# proof {name}\n", encoding="utf-8")
    (c / "validations" / f"test_{name}.json").write_text(json.dumps([_record(proof)]),
                                                         encoding="utf-8")
    return c


def _world(tag: str) -> Path:
    root = Path(scratch_dir(f"testing-rf-{tag}-")) / "repo"
    root.mkdir(parents=True)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "proof@cairn.invalid")
    _git(root, "config", "user.name", "record-first proof")
    (root / ".artifact-journal.jsonl").write_text("", encoding="utf-8")
    _component(root, "a")
    _component(root, "b")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "fixture")
    return root


def _report() -> dict:
    return {"yellow": [
        {"kind": "proof-yellow", "at": "a", "proof": "test_a.py"},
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


class _Refused(Exception):
    pass


class _RaisingTicketer:
    def __init__(self):
        self.calls = 0

    def __call__(self, results, **kw):
        self.calls += 1
        raise _Refused("fixture: the cast door refused the ticket for failed:cairn/a")


def test_the_record_survives_a_raise_after_the_last_component(monkeypatch):
    from cairn.devices.tester import tiers
    repo = _world("rec")
    home = Path(scratch_dir("testing-rf-home-"))
    monkeypatch.setattr(tiers, "ask_inspect", lambda root=None: _report())
    ticketer = _RaisingTicketer()
    raised = None
    try:
        tiers.reseal_yellow(root=repo / "cairn", tester=_Tester(repo, boom=(A_PROOF,)),
                            raiser=_Raiser(), ticketer=ticketer, home=home)
    except _Refused as exc:
        raised = exc
    assert ticketer.calls == 1, f"the ticketer was never asked: {ticketer.calls}"
    assert raised is not None, "the ticketer's raise was swallowed; it must reach the caller (Law 7)"
    rec = home / tiers.RECORD_NAME
    lines = rec.read_text(encoding="utf-8").splitlines() if rec.is_file() else []
    assert len(lines) == 1, f"the run left {len(lines)} record lines, not one: {rec}"
    line = json.loads(lines[0])
    failed = line.get("failed")
    assert isinstance(failed, list), f"the record carries no failed list, only {failed!r}"
    named = {f.get("component"): f for f in failed if isinstance(f, dict)}
    assert "cairn/a" in named and "fails at" in str(named["cairn/a"].get("error")), (
        f"the record does not name a's failure with its error: {line}")
    assert "refused the ticket" in str(line.get("ticketer_error")), (
        f"the record does not name the ticketer's raise: {line}")


def _store(tag: str, fixes: list[str] | None) -> Path:
    top = Path(scratch_dir(f"testing-rf-store-{tag}-")) / "CairnCommons"
    tickets = top / "tickets"
    tickets.mkdir(parents=True)
    _git(top, "init", "-q")
    if fixes is not None:
        (tickets / "aaaaaaaaaaaa-a-fails.json").write_text(json.dumps({
            "id": "aaaaaaaaaaaa", "title": "the component cairn/a reseals without raising",
            "workflow_and_state": WORKFLOW, "fixes": fixes}), encoding="utf-8")
    return tickets


def test_a_failed_component_is_cast_with_fixes_the_door_accepts_and_once(monkeypatch):
    from cairn.devices.tester import red_tickets
    from cairn.tools.base import transitions
    from cairn.tools.base.plan_shape import _shape_lacks
    repo = _world("cast")
    item = {"kind": "failed", "path": "cairn/a", "keys": ["failed:cairn/a"],
            "why": "RuntimeError: fixture: the tester fails at cairn/a/proofs/test_a.py"}
    berth = Path(scratch_dir("testing-rf-berth-")) / "sorted.json"
    berth.write_text("{}", encoding="utf-8")

    class _Door:
        def fire(self, packet, **kw):
            return {"berth": str(berth)}

    cast_docs = []

    def _capture(doc, *, actor, tickets_dir=None):
        cast_docs.append(doc)
        return Path(tickets_dir or ".") / f"{doc['id']}.json"

    monkeypatch.setattr(red_tickets, "_sorted_door", lambda: _Door())
    monkeypatch.setattr(transitions, "cast_ticket", _capture)
    red_tickets._cast(item, repo, None, _store("one", None))
    assert len(cast_docs) == 1, f"the failed item cast {len(cast_docs)} docs"
    fixes = cast_docs[0].get("fixes") or []
    charter = (repo / "cairn" / "a" / CHARTER).as_posix()
    assert fixes and all(Path(p if Path(p).is_absolute() else repo / p).is_file() for p in fixes), (
        f"fixes names no file: {fixes}")
    assert any(Path(p if Path(p).is_absolute() else repo / p).as_posix() == charter for p in fixes), (
        f"fixes does not name a's charter {charter}: {fixes}")
    store_charter = _REPO_ROOT.parent / "CairnCommons" / "tickets" / "_charter+why.json"
    lacks = [lk for lk in _shape_lacks(dict(cast_docs[0]), store_charter) if lk.startswith("fixes")]
    assert not lacks, f"the cast door refuses the failed cast's fixes: {lacks}"

    # once: an open ticket already fixing a's charter means the same failure casts nothing new
    calls = []
    monkeypatch.setattr(red_tickets, "_cast", lambda it, *a, **k: calls.append(it) or (Path("x"), Path("y")))
    monkeypatch.setattr(red_tickets, "_outline_check", lambda *a, **k: [])
    red_tickets.ticket_what_is_new([], repo_root=repo, tickets_dir=_store("empty", None),
                                   failed=[dict(item)])
    assert len(calls) == 1, f"control: with no open ticket the failed item was cast {len(calls)} times"
    calls.clear()
    red_tickets.ticket_what_is_new([], repo_root=repo, tickets_dir=_store("held", [charter]),
                                   failed=[dict(item)])
    assert not calls, f"a second run's failure of cairn/a cast again beside an open ticket: {calls}"


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
