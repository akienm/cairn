"""Proof for ticket 03fccf65a952: a red whose SORTED door refuses its ticket raises the unticketed
trouble naming the sorted door and each lack as text ('field: why'), and run_proof raises
RedTicketRefused, never a TypeError.

Measured 2026-12-24 on akiendelllinux: learning_block.DoorRefused carries its lacks as
{field, why} dicts; red_tickets passed them into RedTicketRefused unchanged, and the tester's
_raise_unticketed joined them as strings, so the refusal raised TypeError and the red got no
trouble. Ticket 150133a3ca74 owns "the sorted or cast door refuses" but its proof
(test_a_red_whose_cast_a_door_refuses_raises_a_trouble.py) drives only the cast door, whose
CastRefused lacks are strings. That proof is left as it is; this one drives the sorted branch.

Fixture, all marked testing: the shape of that proof, a scratch git checkout with one red proof
and a scratch CairnCommons that is a git tree. The sorted door is replaced by one whose fire raises
DoorRefused('skill:sorted', two {field, why} lacks); the outline check is patched to write nothing.

  1. the refusal leaves one live unticketed trouble whose detail names door 'sorted' and the lacks
     rendered 'field: why', and no ticket lands;
  2. the same refusal raises RedTicketRefused out of run_proof with door 'sorted' and those
     rendered lacks, never a TypeError.

    bin/cairn test cairn/devices/tester/proofs/test_a_red_whose_sorted_door_refuses_raises_a_trouble_naming_each_lack.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {"03fccf65a952": {
    "1": "test_a_refused_sorted_ticket_raises_a_trouble_naming_each_lack_as_text",
    "2": "test_the_sorted_refusal_raises_red_ticket_refused_not_type_error"}}

PROOF = "cairn/a/proofs/test_a.py"
IDENTITY = "tester-red-unticketed:" + PROOF
RED_BODY = '"""testing: a proof that reds."""\nraise SystemExit(1)\n'
LACKS = [{"field": "testing_field_one", "why": "the sorted door's first named lack"},
         {"field": "testing_field_two", "why": "the sorted door's second named lack"}]
RENDERED = ["testing_field_one: the sorted door's first named lack",
            "testing_field_two: the sorted door's second named lack"]


def _git(where: Path, *args: str) -> str:
    got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
    assert got.returncode == 0, (args, got.stderr)
    return got.stdout.strip()


def _world(tag: str, monkeypatch) -> types.SimpleNamespace:
    from cairn.devices.tester import red_tickets
    from cairn.devices.tester.device import TesterDevice
    from cairn.devices.trouble.tools.store import store as trouble_store
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base import transitions
    from cairn.tools.base.ticket_log import _LIVE_CHARTER
    top = Path(scratch_dir(f"testing-03fc-{tag}-"))
    repo, commons = top / "repo", top / "CairnCommons"
    (repo / "cairn" / "a" / "proofs").mkdir(parents=True)
    (repo / "cairn" / "a" / "intention+why.json").write_text(json.dumps({"component": "a"}),
                                                             encoding="utf-8")
    (repo / PROOF).write_text(RED_BODY, encoding="utf-8")
    for cmd in (["init", "-q"], ["add", "-A"]):
        _git(repo, *cmd)
    (commons / "tickets").mkdir(parents=True)
    live = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    shutil.copyfile(live, commons / "tickets" / "_charter+why.json")
    for cmd in (["init", "-q"], ["config", "user.name", "testing"],
                ["config", "user.email", "testing@invalid"], ["add", "-A"],
                ["commit", "-q", "-m", "testing: the store charter"]):
        _git(commons, *cmd)
    monkeypatch.setattr(red_tickets, "ROOTS", {
        "repo": repo, "tickets": commons / "tickets", "commons": commons,
        "berths": top / "berths", "trace": top / "trace",
        "raiser": {"repo": top / "world", "commons": top / "world", "instance": top / "world"}})
    A.set_diagnostic_roots({"CairnCommons": commons, "cairn": repo})
    monkeypatch.setenv(transitions.PROOF_ENV, "testing-03fccf65a952")
    monkeypatch.setattr(red_tickets, "_outline_check", lambda plan, repo, top: [])
    from cairn.machines.learning_block.learning_block import DoorRefused

    class RefusingSortedDoor:
        def fire(self, packet, **kw):
            raise DoorRefused("skill:sorted", [dict(l) for l in LACKS])

    monkeypatch.setattr(red_tickets, "_sorted_door", lambda: RefusingSortedDoor())
    tester = TesterDevice()
    tester.set_diagnostic_roots({"repo": top / "trail", "commons": top / "trail",
                                 "instance": top / "trail"})

    def standing():
        up = set()
        for r in tester.diagnostic_records():
            if r.get("gate") == "raise_trouble":
                up.add(r.get("pointer"))
            elif r.get("gate") == "clear_trouble":
                up.discard(r.get("pointer"))
        return up

    monkeypatch.setattr(trouble_store, "live",
                        lambda *a, **k: [{"id": i} for i in sorted(standing())])
    return types.SimpleNamespace(top=top, repo=repo, commons=commons, tester=tester,
                                 standing=standing)


def _run(w):
    """run_proof over the red; (record or None, the exception it raised or None)."""
    try:
        return w.tester.run_proof(w.repo / PROOF, sink="none", caller="testing 03fccf65a952",
                                  isolation="none"), None
    except Exception as exc:  # noqa: BLE001 — the tooth reads what was raised
        return None, exc


def _gates(w, gate: str) -> list[dict]:
    return [r for r in w.tester.diagnostic_records()
            if r.get("gate") == gate and r.get("pointer") == IDENTITY]


def _tickets(w) -> list[Path]:
    return sorted(p for p in (w.commons / "tickets").glob("*.json")
                  if not p.name.startswith("_") and not p.name.endswith(".state.json"))


def _restore():
    from cairn.tools.artifact import artifact as A
    A.set_diagnostic_roots(None)


def test_a_refused_sorted_ticket_raises_a_trouble_naming_each_lack_as_text(monkeypatch):
    w = _world("raise", monkeypatch)
    try:
        _run(w)
        raised = _gates(w, "raise_trouble")
        assert len(raised) == 1, [(r.get("gate"), r.get("pointer"))
                                  for r in w.tester.diagnostic_records()]
        values = raised[0]["values"]
        assert "the sorted door refused" in values["why"], values
        for line in RENDERED:
            assert line in values["why"], (line, values["why"])
        detail = values["detail"]
        assert detail["door"] == "sorted" and detail["lacks"] == RENDERED, detail
        assert w.standing() == {IDENTITY}, w.standing()
        assert _tickets(w) == [], _tickets(w)
    finally:
        _restore()


def test_the_sorted_refusal_raises_red_ticket_refused_not_type_error(monkeypatch):
    from cairn.devices.tester import red_tickets
    w = _world("loud", monkeypatch)
    try:
        record, exc = _run(w)
        assert record is None, "run_proof returned instead of raising the refusal"
        assert not isinstance(exc, TypeError), repr(exc)
        assert isinstance(exc, red_tickets.RedTicketRefused), repr(exc)
        assert exc.door == "sorted" and exc.lacks == RENDERED, (exc.door, exc.lacks)
    finally:
        _restore()


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
