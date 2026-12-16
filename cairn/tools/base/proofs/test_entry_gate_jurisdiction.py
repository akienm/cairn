"""Proof: the entry gate guards a CROSSING, not a state.

Ticket ``the-buildme-gates-guard-a-crossing-not-a-state`` (2026-08-14). The gate's
jurisdiction was widened from ``target == "BUILDME"`` (one edge) to also fire at
``wf.here == "BUILDME"`` (leaving BUILDME), so a ticketed build that opened its
journal with the cursor already past BUILDME gets the same chart/intent/sorted
checks as one that crossed into BUILDME.

THREE LEGS:
  A. A complete ticket at BUILDME crosses to PROVEME — the entry gate passes.
  B. A ticket with no chart chain at BUILDME crosses to PROVEME — the gate passes, because
     the chart lane is retired (ticket bf742e22957d, Akien 2026-12-14: "so we scrap the
     pieces of process we currently have for those prebuild steps"). Until 2026-12-15 this
     leg asserted the opposite, an EntryGateRed naming buildme_rides_the_chart.
  C. An unticketed crossing out of BUILDME records "not_checked" — not refused.

PLUS: the entry_gate field always distinguishes states (never absent).

    python3 cairn/tools/base/proofs/test_entry_gate_jurisdiction.py     # exit 0 = green
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from cairn.tools.base import transitions
from cairn.tools.base import ticket_file
from cairn.tools.charter import projector

# ticket 3e08102ef35a clause 3: this proof stands green with every launch() naming ticket_store
PROVES = {"3e08102ef35a": {"3": "test_leg_a_complete_ticket_passes_at_leaving_buildme"},
          "bf742e22957d": {"1": "test_into_buildme_crosses_chartless"}}

_AT_BUILDME = "code-seam@v1: THINKME -> TICKETME -> [BUILDME] -> PROVEME -> LEARNME -> PROVED"
_AT_TICKET = "code-seam@v1: THINKME -> [TICKETME] -> BUILDME -> PROVEME -> LEARNME -> PROVED"


def _entry_world(d: Path, *, cast=("widget",), claims=()):
    tickets = d / "tickets"
    tickets.mkdir(exist_ok=True)
    for t in cast:
        (tickets / f"{t}.json").write_text("{}")
    berths = d / "berths"
    (berths / "0" / "packets").mkdir(parents=True, exist_ok=True)
    for i, t in enumerate(claims):
        (berths / "0" / "packets" / f"validate-20260729T00000{i}-feed.json").write_text(
            json.dumps({"ticket": t}))
    return tickets, berths


def _cleared(comp: Path) -> dict:
    from cairn.tools.validation_store.validation_store import persist_validation, source_fingerprint
    proof = comp / "proofs" / "sealed_fixture.py"
    proof.parent.mkdir(parents=True, exist_ok=True)
    proof.write_text("# fixture\n")
    persist_validation({
        "claim": "fixture proven",
        "caller": "test_entry_gate_jurisdiction.py",
        "date": "2026-08-28T00:00:00",
        "method": "fixture seal",
        "verdict": "green",
        "evidence": {"source_fingerprint": source_fingerprint(str(proof)), "teeth_green": ["test_the_fixture"]},  # a green seal names a tooth (77f15efd5a96)
        "falsifier": "source moves",
        "horizon": "until source changes",
    }, proof_path=str(proof))
    return {"cleared_by": "fixture-owner", "proven_by": str(proof),
            "proven_seal_date": "2026-08-28T00:00:00"}


def test_leg_a_complete_ticket_passes_at_leaving_buildme():
    """A cast ticket WITH a claiming chart chain at BUILDME crosses to PROVEME — the
    widened entry gate fires and PASSES. This is route B from the ticket, now green."""
    import contextlib
    from cairn.tools.inspect_wire.inspect_wire import ask, launch
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        tickets, berths = _entry_world(base, cast=("widget",), claims=("widget",))
        saved = ticket_file._TICKETS
        _world = contextlib.ExitStack()
        ticket_file._TICKETS = tickets
        _world.enter_context(launch(berths=berths, tickets_root=None, crossing_roots=None, ticket_store=tickets))
        try:
            comp = base / "fixture_component"
            comp.mkdir(exist_ok=True)
            hist = str(comp / "history.json")
            state = str(comp / "state.json")
            extra = {"ticket": "widget"}
            extra.update(_cleared(comp))
            new = transitions.emit(_AT_BUILDME, "PROVEME",
                                   history_path=hist, state_path=state, **extra)
            assert "[PROVEME:waiting]" in new, f"crossing did not land: {new}"
            rec = projector.read_history(hist)[0]
            assert rec["entry_gate"].startswith("clean"), \
                f"the entry gate must pass for a complete ticket: {rec['entry_gate']}"
        finally:
            ticket_file._TICKETS = saved
            _world.close()


def test_leg_b_chartless_ticket_crosses_at_leaving_buildme():
    """A cast ticket with NO chart chain at BUILDME crosses to PROVEME — the widened entry
    gate fires, PASSES, and its record carries no chart lane (ticket bf742e22957d). Before
    2026-12-15 this tooth asserted the refusal; the lane it pinned is retired."""
    import contextlib
    from cairn.tools.inspect_wire.inspect_wire import ask, launch
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        tickets, berths = _entry_world(base, cast=("widget",), claims=())
        saved = ticket_file._TICKETS
        _world = contextlib.ExitStack()
        ticket_file._TICKETS = tickets
        _world.enter_context(launch(berths=berths, tickets_root=None, crossing_roots=None, ticket_store=tickets))
        try:
            comp = base / "fixture_component"
            comp.mkdir(exist_ok=True)
            hist = str(comp / "history.json")
            state = str(comp / "state.json")
            extra = {"ticket": "widget"}
            extra.update(_cleared(comp))
            new = transitions.emit(_AT_BUILDME, "PROVEME",
                                   history_path=hist, state_path=state, **extra)
            assert "[PROVEME:waiting]" in new, f"a chartless ticket did not cross: {new}"
            rec = projector.read_history(hist)[0]
            assert rec["entry_gate"].startswith("clean"), \
                f"the entry gate must pass a chartless ticket: {rec['entry_gate']}"
            assert "chart" not in json.dumps(rec.get("entry_record") or rec["entry_gate"]), \
                f"the entry record must carry no chart lane: {rec}"
        finally:
            ticket_file._TICKETS = saved
            _world.close()


def test_leg_c_unticketed_crossing_records_not_checked():
    """An unticketed crossing out of BUILDME records 'not_checked' in the entry_gate
    field rather than refusing — unnamed crossings are not builds."""
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        comp = base / "fixture_component"
        comp.mkdir(exist_ok=True)
        hist = str(comp / "history.json")
        state = str(comp / "state.json")
        extra = _cleared(comp)
        new = transitions.emit(_AT_BUILDME, "PROVEME",
                               history_path=hist, state_path=state, **extra)
        assert "[PROVEME:waiting]" in new, f"crossing did not land: {new}"
        rec = projector.read_history(hist)[0]
        assert rec["entry_gate"] == "not_checked", \
            f"unticketed crossing must record 'not_checked', got: {rec['entry_gate']!r}"


def test_entry_gate_field_always_present():
    """The entry_gate field is always present in the journal record — "not_applicable"
    when no build-relevant crossing, never absent (ticket's gate (3): null must stop
    meaning three things)."""
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        comp = base / "fixture_component"
        comp.mkdir(exist_ok=True)
        hist = str(comp / "history.json")
        state = str(comp / "state.json")
        extra = _cleared(comp)
        at_think = "code-seam@v1: [THINKME] -> TICKETME -> BUILDME -> PROVEME -> LEARNME -> PROVED"
        transitions.emit(at_think, "TICKETME",
                         history_path=hist, state_path=state, **extra)
        rec = projector.read_history(hist)[0]
        assert "entry_gate" in rec, \
            "entry_gate must be present even on non-BUILDME crossings"
        assert rec["entry_gate"] == "not_applicable", \
            f"non-BUILDME crossing must say not_applicable, got: {rec['entry_gate']!r}"


def test_into_buildme_crosses_chartless():
    """bf742e22957d outcome 1: crossing INTO BUILDME with a cast ticket that no chart chain
    claims lands, and the entry record carries no chart lane. Until 2026-12-15 this tooth was
    test_into_buildme_still_refuses_chartless and asserted EntryGateRed."""
    import contextlib
    from cairn.tools.inspect_wire.inspect_wire import ask, launch
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        tickets, berths = _entry_world(base, cast=("widget",), claims=())
        saved = ticket_file._TICKETS
        _world = contextlib.ExitStack()
        ticket_file._TICKETS = tickets
        _world.enter_context(launch(berths=berths, tickets_root=None, crossing_roots=None, ticket_store=tickets))
        try:
            hist = str(base / "history.json")
            state = str(base / "state.json")
            new = transitions.emit(_AT_TICKET, "BUILDME",
                                   history_path=hist, state_path=state, ticket="widget")
            assert "[BUILDME:waiting]" in new, f"a chartless BUILDME did not cross: {new}"
            lanes = [e["identity"] for e in transitions.inspect_entry("widget")]
            assert not [l for l in lanes if "chart" in l], \
                f"the entry record must carry no chart lane: {lanes}"
            rec = projector.read_history(hist)[0]
            assert rec["entry_gate"].startswith("clean"), rec["entry_gate"]
            assert "chart" not in rec["entry_gate"], \
                f"the journal's entry verdict must not claim a chart: {rec['entry_gate']}"
        finally:
            ticket_file._TICKETS = saved
            _world.close()


TEETH = [
    test_leg_a_complete_ticket_passes_at_leaving_buildme,
    test_leg_b_chartless_ticket_crosses_at_leaving_buildme,
    test_leg_c_unticketed_crossing_records_not_checked,
    test_entry_gate_field_always_present,
    test_into_buildme_crosses_chartless,
]

if __name__ == "__main__":
    # THE HOUSE RUNNER (ticket 3e08102ef35a): a tooth that raises prints FAIL under its own
    # name and the run goes on, so the reader sees that tooth red rather than no teeth at all.
    import traceback
    red = 0
    for t in TEETH:
        try:
            t()
            print(f"  PASS  {t.__name__}", flush=True)
        except Exception as exc:  # noqa: BLE001 — a tooth that cannot run is a red, loudly
            traceback.print_exc()
            print(f"  FAIL  {t.__name__}  — raised {type(exc).__name__}: {str(exc)[:300]}", flush=True)
            red += 1
    sys.exit(1 if red else 0)
