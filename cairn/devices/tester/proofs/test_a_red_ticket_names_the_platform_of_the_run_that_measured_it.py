"""Proof: a red ticket names the platform of the run that measured it (ticket 8a56a45b5460).

Measured 2026-12-28: ``red_keys`` handed ``_cast`` the proof's STANDING seal as the red's record
whenever no record rode the result (``_record_of``), and ``_cast`` stamped
``measured[0].platform`` from that seal's ``evidence.platform``. run_proof hands no record, so a
Linux run's red over a seal last written on Windows was cast as measured on windows, and
``healed`` then waited for a Windows green the red never needed. The how named the same seal as
"record", so a reader of the ticket was pointed at a run that did not find the red.

Three teeth, one per outcome. Each drives ``ticket_what_is_new`` over a scratch repo (one
component, one proof, its seal written by the fixture) with the sorted door and the cast door
replaced by recorders, ``carried``, ``_commons_top`` and ``_outline_check`` stubbed, and the held
path made to raise: nothing is fired, written or committed to the house commons.

  1. A plain run's red (no ``evidence.platform``, no record) over a standing seal naming the
     platform this box is NOT casts with this box's platform in ``measured[0].platform``, and
     the recorded doc passes the real cast door's field and shape checks (a read of the store
     charter), so the stubbed door hides no refusal. And a no-record red whose proof lives only
     in a scratch repo casts through the REAL door (``_cast`` into a scratch git commons carrying
     the store charter, nothing stubbed): measured 2026-12-28, the fix land 3527b158d's no-record
     intent_berth reason named a path that resolves only in the scratch repo, the real door
     refused it ("names no resolvable referent"), and nine red_tickets proofs went red that the
     stubbed door had hidden (memory a-stubbed-door-hides-its-refusal, n=3).
  2. A red whose result carries ``evidence.platform`` casts with that platform, over a standing
     seal naming this box's.
  3. The how names the run that measured the red: with no record it names the proof's run and no
     "record"; with a record it names that record. The keys list stays (``_named_teeth`` reads
     it). And run_proof hands ``record`` only when its run persisted one: sink "validations"
     hands the validation path, sink "none" hands none.

    bin/cairn test cairn/devices/tester/proofs/test_a_red_ticket_names_the_platform_of_the_run_that_measured_it.py
"""

from __future__ import annotations

import json
import platform
import sys
import types
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.scratch.scratch import scratch_dir  # noqa: E402

PROVES = {
    "8a56a45b5460": {
        "1": "test_a_plain_runs_red_carries_this_boxs_platform",
        "2": "test_a_red_carrying_its_platform_casts_with_it",
        "3": "test_the_how_names_the_run_that_measured_the_red",
    },
}

PROOF_TIMEOUT_S = 120

# The scratch repo's red proof sits at this proof's own path, so the cast's ``reads`` resolves
# where the real door's shape check looks (the live repo), as aeba375b8f64's fixture does.
REL = Path(__file__).resolve().relative_to(_REPO_ROOT).as_posix()
COMPONENT = Path(REL).parent.parent.as_posix()
TOOTH = "test_it"
HERE = platform.system().lower()
OTHER = "linux" if HERE == "windows" else "windows"
RED_BODY = '"""testing: a proof that reds."""\nprint("  FAIL test_it")\nraise SystemExit(1)\n'


def _world(tag: str, monkeypatch, seal_platform: str) -> types.SimpleNamespace:
    """A scratch repo whose one proof has a standing seal naming ``seal_platform``, and
    red_tickets wired so a cast is recorded, never fired or landed."""
    from cairn.devices.tester import red_tickets
    from cairn.tools.base import transitions
    top = Path(scratch_dir(f"testing-8a56-{tag}-"))
    repo = top / "repo"
    (repo / COMPONENT / "proofs").mkdir(parents=True)
    (repo / COMPONENT / "validations").mkdir(parents=True)
    (repo / COMPONENT / "intention+why.json").write_text(json.dumps({"component": "testing"}),
                                                         encoding="utf-8")
    (repo / REL).write_text(RED_BODY, encoding="utf-8")
    seal = repo / COMPONENT / "validations" / f"{Path(REL).stem}.json"
    seal.write_text(json.dumps([{"claim": "testing", "date": "2026-12-27T12:00:00",
                                 "verdict": "green",
                                 "evidence": {"platform": seal_platform,
                                              "teeth_green": [TOOTH]}}]), encoding="utf-8")
    docs = []

    class _Door:
        def fire(self, packet, **kw):
            return {"berth": str(top / "berth.json")}

    def cast(doc, **kw):
        docs.append(doc)
        return top / "ticket.json"

    def held(*a, **kw):
        raise AssertionError(f"testing: a cast was held, not recorded: {a[2:]!r}")

    monkeypatch.setattr(red_tickets, "_sorted_door", lambda: _Door())
    monkeypatch.setattr(transitions, "cast_ticket", cast)
    monkeypatch.setattr(red_tickets, "carried", lambda *a, **k: (set(), set()))
    monkeypatch.setattr(red_tickets, "_commons_top", lambda *a, **k: top)
    monkeypatch.setattr(red_tickets, "_outline_check", lambda *a, **k: [])
    monkeypatch.setattr(red_tickets, "_held_loud", held)
    return types.SimpleNamespace(top=top, repo=repo, seal=seal, docs=docs)


def _red(evidence: dict | None = None, **extra) -> dict:
    return {"proof": REL, "verdict": "red",
            "evidence": {"teeth_red": [TOOTH], **(evidence or {})}, **extra}


def _ticket(w, *results) -> dict:
    from cairn.devices.tester import red_tickets
    red_tickets.ticket_what_is_new(list(results), repo_root=w.repo, tickets_dir=w.top / "tickets")
    assert len(w.docs) == 1, [d.get("title") for d in w.docs]
    return w.docs[0]


def _casts_through_the_real_door() -> None:
    """A no-record red over a proof only a scratch repo holds casts through the real door into a
    scratch git commons: no door, no reader, no cast is stubbed (as 58e242c8be4f's fixture)."""
    import shutil
    import subprocess
    import pytest
    from cairn.devices.tester import red_tickets
    from cairn.tools.artifact import artifact as A
    from cairn.tools.base import transitions
    from cairn.tools.base.ticket_log import _LIVE_CHARTER
    top = Path(scratch_dir("testing-8a56-realdoor-"))
    repo, commons = top / "repo", top / "CairnCommons"
    red = "cairn/testing_8a56/proofs/test_only_the_scratch_repo_holds.py"
    (repo / red).parent.mkdir(parents=True)
    (repo / "cairn" / "testing_8a56" / "intention+why.json").write_text(
        json.dumps({"component": "testing"}), encoding="utf-8")
    (repo / red).write_text(RED_BODY, encoding="utf-8")
    (commons / "tickets").mkdir(parents=True)
    live = _LIVE_CHARTER if _LIVE_CHARTER.is_file() else (
        Path.home() / "dev" / "src" / "CairnCommons" / "tickets" / "_charter+why.json")
    shutil.copyfile(live, commons / "tickets" / "_charter+why.json")

    def git(where, *args):
        got = subprocess.run(["git", "-C", str(where), *args], capture_output=True, text=True)
        assert got.returncode == 0, (args, got.stderr)
    for where in (repo, commons):
        for cmd in (["init", "-q"], ["config", "user.name", "testing"],
                    ["config", "user.email", "testing@invalid"], ["add", "-A"],
                    ["commit", "-q", "-m", "testing: the fixture"]):
            git(where, *cmd)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(red_tickets, "ROOTS", {
            "repo": repo, "tickets": commons / "tickets", "commons": commons,
            "berths": top / "berths", "trace": top / "trace",
            "raiser": {"repo": top / "world", "commons": top / "world", "instance": top / "world"}})
        mp.setenv(transitions.PROOF_ENV, "testing-8a56a45b5460")
        A.set_diagnostic_roots({"CairnCommons": commons, "cairn": repo})
        try:
            item = red_tickets.red_keys([_red() | {"proof": str(repo / red)}], repo)[0]
            assert not item.get("record"), item
            plan, _ = red_tickets._cast(item, repo.resolve(), None, commons / "tickets")
        finally:
            A.set_diagnostic_roots(None)
    assert plan and Path(plan).is_file(), f"the real door cast nothing for a no-record red: {plan!r}"


def test_a_plain_runs_red_carries_this_boxs_platform(monkeypatch):
    _casts_through_the_real_door()
    w = _world("plain", monkeypatch, OTHER)
    doc = _ticket(w, _red())
    got = doc["measured"][0].get("platform")
    assert got == HERE, (f"a red this {HERE} run measured was cast as measured on {got!r}, "
                         f"read from the standing seal {w.seal}")
    _passes_the_real_door(doc)


def _passes_the_real_door(doc: dict) -> None:
    """The recorded doc passes the cast door's own field and shape checks over the store charter
    (a read): a stubbed door must not hide a refusal (memory a-stubbed-door-hides-its-refusal)."""
    from cairn.devices.tester import red_tickets
    from cairn.tools.base import transitions
    from cairn.tools.base.ticket_log import log_fields, plan_fields, state_fields
    charter = Path(red_tickets.open_index()["tickets"]) / "_charter+why.json"
    declared = set(plan_fields(charter)) | set(state_fields(charter)) | set(log_fields(charter))
    assert not [k for k in doc if k not in declared], [k for k in doc if k not in declared]
    assert not transitions._shape_lacks(doc, charter), transitions._shape_lacks(doc, charter)


def test_a_red_carrying_its_platform_casts_with_it(monkeypatch):
    w = _world("carried", monkeypatch, HERE)
    doc = _ticket(w, _red({"platform": OTHER}))
    got = doc["measured"][0].get("platform")
    assert got == OTHER, f"the red's own evidence.platform is {OTHER}; the cast says {got!r}"


def test_the_how_names_the_run_that_measured_the_red(monkeypatch):
    from cairn.devices.tester import red_tickets
    w = _world("how", monkeypatch, OTHER)
    doc = _ticket(w, _red())
    how = doc["measured"][0]["how"]
    assert "record" not in how and REL in how, f"no record was written, yet the how says: {how}"
    assert str(w.seal.as_posix()) not in json.dumps(doc), "the cast names the standing seal"
    assert red_tickets._named_teeth(doc, REL) == {TOOTH}, how
    _passes_the_real_door(doc)

    w.docs.clear()
    run = w.top / "run_record.json"
    run.write_text("[]", encoding="utf-8")
    doc = _ticket(w, _red(record=run.as_posix()))
    how = doc["measured"][0]["how"]
    assert f"record {run.as_posix()}" in how, how
    assert red_tickets._named_teeth(doc, REL) == {TOOTH}, how

    # run_proof hands a record only when its run wrote one.
    from cairn.devices.tester import working_bytes
    from cairn.devices.tester.device import TesterDevice
    from cairn.tools.validation_store import validation_store as vs
    handed = []
    monkeypatch.setattr(red_tickets, "ticket_what_is_new", lambda results, **k: handed.extend(results))
    monkeypatch.setattr(vs, "persist_validation", lambda record, **k: "testing")
    monkeypatch.setattr(vs, "with_platform_verdicts", lambda record, path: record)
    monkeypatch.setattr(working_bytes, "unnormalized", lambda *a, **k: [])
    tester = TesterDevice()
    tester.set_diagnostic_roots({"repo": w.top / "trail", "commons": w.top / "trail",
                                 "instance": w.top / "trail"})
    proof = w.repo / REL
    for sink, want in (("validations", vs.validations_path_for(str(proof))), ("none", None)):
        handed.clear()
        # The seal door is stubbed, so nothing is sealed and no scratch is swept.
        record = tester.run_proof(proof, sink=sink, caller="testing 8a56a45b5460", isolation="none",
                                  scratch_sweep={"skipped": "testing: persist_validation is stubbed"})
        assert record["verdict"] == "red", record
        assert len(handed) == 1, handed
        assert handed[0].get("record") == want, (sink, handed[0].get("record"), want)


if __name__ == "__main__":
    from cairn.tools.proof_coverage import print_teeth_main
    raise SystemExit(print_teeth_main(__file__))
