"""Proof for ticket 150133a3ca74: a red whose cast a door refuses raises a trouble naming the door
and every lack, still fails the run loud, and stays new, so a later run tickets it.

Measured 2026-11-23 on akiendell (Windows): a batch seal sealed three proofs red and the tester's
red cast wrote three sorted berths and no ticket file. red_tickets._cast fires the sorted door
before cast_ticket, so a berth with no ticket is what a CastRefused leaves; run_proof caught only
StoreUnreachable, so the refusal's lacks went to an uncaptured console and the red was ticketed
by nobody.

Fixture, all marked testing (the shapes of test_a_red_that_cannot_be_ticketed_raises_a_trouble.py
and test_a_red_casts_only_into_its_own_commons.py): a scratch git checkout with one component and
one red proof, and a scratch CairnCommons that IS a git tree, so the store is reachable and the
refusal is the cast door's own. The cast door is made to refuse by patching transitions'
cast_ticket to raise CastRefused with two named lacks; the outline check, which reads with a
model, is patched to write nothing. The tester runs over a scratch trail, and the trouble store's
live() is folded from that trail's raises and clears.

  1. a red whose cast the cast door refuses leaves a live unticketed trouble for that proof whose
     detail names the door 'cast' and the lacks the door named;
  2. the same refusal still raises out of run_proof (the run fails loud, not silently on);
  3. the red stays new after a refusal: the next run tries again, and once the door admits it the
     ticket is written and the trouble clears.

    bin/cairn test cairn/devices/tester/proofs/test_a_red_whose_cast_a_door_refuses_raises_a_trouble.py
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

# The judged plan carries one outcome (clauses 1-3 folded into its claim), so one key: the tooth
# that drives a refused cast into its trouble. Teeth 2 and 3 pin the raise and the recovery beside it.
PROVES = {"150133a3ca74": {
    "1": "test_a_refused_cast_raises_a_trouble_naming_the_door_and_its_lacks"}}

PROOF = "cairn/a/proofs/test_a.py"
IDENTITY = "tester-red-unticketed:" + PROOF
RED_BODY = '"""testing: a proof that reds."""\nraise SystemExit(1)\n'
LACKS = ["testing lack one: the cast door's first named lack",
         "testing lack two: the cast door's second named lack"]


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
    top = Path(scratch_dir(f"testing-1501-{tag}-"))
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
    monkeypatch.setenv(transitions.PROOF_ENV, "testing-150133a3ca74")
    monkeypatch.setattr(red_tickets, "_outline_check", lambda plan, repo, top: [])
    door = types.SimpleNamespace(refusing=True)
    real_cast = transitions.cast_ticket

    def cast_ticket(doc, **kw):
        if door.refusing:
            raise transitions.CastRefused(LACKS)
        return real_cast(doc, **kw)

    monkeypatch.setattr(transitions, "cast_ticket", cast_ticket)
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
                                 standing=standing, door=door)


def _run(w):
    """run_proof over the red; (record or None, the exception it raised or None)."""
    try:
        return w.tester.run_proof(w.repo / PROOF, sink="none", caller="testing 150133a3ca74",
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


def test_a_refused_cast_raises_a_trouble_naming_the_door_and_its_lacks(monkeypatch):
    w = _world("raise", monkeypatch)
    try:
        _run(w)
        raised = _gates(w, "raise_trouble")
        assert len(raised) == 1, [(r.get("gate"), r.get("pointer"))
                                  for r in w.tester.diagnostic_records()]
        values = raised[0]["values"]
        assert "the cast door refused" in values["why"] and str(w.repo / PROOF) in values["why"], values
        detail = values["detail"]
        assert detail["proof"] == str(w.repo / PROOF), detail
        assert detail["door"] == "cast" and detail["lacks"] == LACKS, detail
        assert w.standing() == {IDENTITY}, w.standing()
        assert _tickets(w) == [], _tickets(w)
    finally:
        _restore()


def test_the_refusal_still_raises_out_of_run_proof(monkeypatch):
    from cairn.devices.tester import red_tickets
    w = _world("loud", monkeypatch)
    try:
        record, exc = _run(w)
        assert record is None, "run_proof returned instead of raising the refusal"
        assert isinstance(exc, red_tickets.RedTicketRefused), repr(exc)
        assert not isinstance(exc, red_tickets.StoreUnreachable), repr(exc)
        assert exc.door == "cast" and exc.lacks == LACKS, (exc.door, exc.lacks)
    finally:
        _restore()


def test_the_next_run_tickets_the_red_and_the_trouble_clears(monkeypatch):
    w = _world("again", monkeypatch)
    try:
        _run(w)
        assert w.standing() == {IDENTITY}, w.standing()
        assert _tickets(w) == []
        w.door.refusing = False
        record, exc = _run(w)
        assert exc is None and record["verdict"] == "red", (record, exc)
        plans = _tickets(w)
        assert len(plans) == 1, plans
        # a scratch repo's fixes entry is absolute (red_tickets._fixes_path), so read it as a path
        fixes = json.loads(plans[0].read_text(encoding="utf-8"))["fixes"]
        assert fixes == [(w.repo / PROOF).as_posix()], fixes
        clears = _gates(w, "clear_trouble")
        assert len(clears) == 1 and w.standing() == set(), (clears, w.standing())
    finally:
        _restore()


if __name__ == "__main__":
    from cairn.tools.proof_coverage.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
