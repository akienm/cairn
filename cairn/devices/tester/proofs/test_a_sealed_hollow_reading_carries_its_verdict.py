"""A sealed hollow reading carries the run's verdict and reasons beside it.

Charter + why: cairn/devices/tester/intention+why.json
Ticket:        CairnCommons/tickets/af696cbaa7b8-a-sealed-hollow-reading-carries-the-run-s-verdict-and-reasons.json
Parent:        d83b0a3e4605 (the PROVED crossing refuses a ticket whose hollow run returned red)

WHAT BORE IT, measured 2026-12-13 on c811a8b1b8c7. Its hollow run exited 1, verdict red, with
the reason ``unwritten: cairn/devices/cairn/machines/sleep_cycle/token.py``. The seal landed
only the per-file map ({schedule.json: 1 tooth, device.py: 3 teeth}), and the verdict and reasons
went nowhere. The PROVED gate reads only what was sealed, so it read the map as covered and the
ticket crossed. The red has to ride the record for any gate to read it.

WHERE IT RIDES: ``evidence.hollow_anchor[<ticket>]``, beside the reading and never inside it,
because the PROVED gate reads any non-list value inside the reading as an unreadable file
(record_hollow's docstring, and tooth 3 here).

WHAT IS SUBSTITUTED: the bus (a scratch table, so codemother is never wired here and nothing
live crosses) and ``hollow.measure`` (a fixed finding, so no worktree is reverted). The CLI and
the store's door (``record_hollow``) are the real ones.

One tooth per outcome:

  1. A red finding sealed with --seal lands hollow_anchor[<id>].verdict == "red" and .reasons
     equal to the finding's reasons, verbatim and in order.
  2. A green finding sealed with --seal lands verdict "green" and reasons [].
  3. The reading itself, evidence.hollow[<id>], keeps its {file: [teeth]} shape: no verdict or
     reasons key lands inside it.

    python3 cairn/devices/tester/proofs/test_a_sealed_hollow_reading_carries_its_verdict.py
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"af696cbaa7b8": {
    "1": "a_red_seal_carries_its_verdict_and_reasons",
    "2": "a_green_seal_carries_verdict_green_and_no_reasons",
    "3": "the_reading_keeps_its_file_to_teeth_shape",
}}

TID = "testingaf696"        # the ticket the fixture finding names: never a live ticket
_TOOTH = "test_nothing_is_nothing"
_SCRATCH = contextlib.ExitStack()
RED_REASONS = [
    "unwritten: a/token.py was changed by the build but no proof reverts it",
    "unplanned: a/other.py was changed by build commit 1111111 but no outcome writes it",
]

PASS = 0
FAIL = 0


def _tooth(name, fn):
    global PASS, FAIL
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 — a proof reports, never hides
        FAIL += 1
        print(f"  RED   {name}: {type(exc).__name__}: {exc}")
    else:
        PASS += 1
        print(f"  green {name}")


def _fixture_proof(tag: str) -> Path:
    """A component-shaped scratch directory holding one trivially green proof."""
    from cairn.tools.scratch.scratch import scratch_dir
    comp = scratch_dir(f"testing-af696cbaa7b8-{tag}") / "a_fixture_component"
    (comp / "proofs").mkdir(parents=True, exist_ok=True)
    proof = comp / "proofs" / "test_fixture.py"
    proof.write_text(
        f"def {_TOOTH}():\n"
        "    assert True\n"
        f'    print("PASS: {_TOOTH}")\n\n\n'
        'if __name__ == "__main__":\n'
        f"    {_TOOTH}()\n", encoding="utf-8")
    (comp / "history.json").write_text("[]", encoding="utf-8")
    return proof


def _seal_green(proof: Path) -> None:
    """Seed the fixture's standing green seal through the store's one door (never
    ``cairn test --seal``: a proof the tester runs cannot open a second sandbox, measured
    2026-10-02 in test_a_hollow_seal_is_announced.py)."""
    from cairn.tools.validation_store.validation_store import (
        persist_validation, read_validations, source_fingerprint)
    persist_validation({
        "claim": "fixture proof green",
        "caller": "test_a_sealed_hollow_reading_carries_its_verdict.py",
        "date": "2026-12-13T00:00:00",
        "method": "fixture seal",
        "verdict": "green",
        "evidence": {"source_fingerprint": source_fingerprint(str(proof)),
                     "teeth_green": [_TOOTH]},
        "falsifier": "the fixture's source moves",
        "horizon": "until the fixture's source changes",
    }, proof_path=str(proof))
    assert read_validations(str(proof))[-1].get("verdict") == "green", \
        "the fixture's green seal did not land"


def _finding(proof: Path, verdict: str, reasons: list[str]) -> dict:
    """What hollow.measure returns: fixed, so nothing is reverted."""
    return {"ticket": TID, "proofs": [str(proof)], "measured": {"a/file.py": [_TOOTH]},
            "unran": {}, "hollow": [], "skipped": [], "reasons": list(reasons),
            "commit": "0" * 40, "verdict": verdict,
            "anchor_rule": "first-build-commit", "anchor_journal": "0" * 40,
            "anchor_first_build": "1" * 40}


@contextlib.contextmanager
def _wired(finding: dict):
    """The CLI's bus is a scratch table and its measure returns ``finding``."""
    from cairn.devices.cairn.tools.scratch_bus.scratch_bus import scratch_bus
    from cairn.devices.tester import hollow
    from cairn.tools import bus_client
    bus = _SCRATCH.enter_context(scratch_bus("hollow_verdict"))
    saved_reach, saved_measure = bus_client.reach, hollow.measure
    bus_client.reach = lambda *_d: bus
    hollow.measure = lambda *_a, **_k: finding
    try:
        yield
    finally:
        bus_client.reach, hollow.measure = saved_reach, saved_measure


def _seal(tag: str, verdict: str, reasons: list[str]) -> dict:
    """Seal a fixture through ``cairn test --hollow <id> --seal``; the standing evidence."""
    from cairn.devices.tester import cli
    from cairn.tools.validation_store.validation_store import read_validations
    proof = _fixture_proof(tag)
    _seal_green(proof)
    with _wired(_finding(proof, verdict, reasons)):
        cli.main(["--hollow", TID, "--seal"])
    return read_validations(str(proof))[-1].get("evidence") or {}


def a_red_seal_carries_its_verdict_and_reasons():
    ev = _seal("red", "red", RED_REASONS)
    assert isinstance((ev.get("hollow") or {}).get(TID), dict), "the red reading did not land"
    anchor = (ev.get("hollow_anchor") or {}).get(TID) or {}
    assert anchor.get("verdict") == "red", \
        f"a red run sealed with anchor verdict {anchor.get('verdict')!r}, not 'red'"
    assert anchor.get("reasons") == RED_REASONS, \
        f"a red run sealed with reasons {anchor.get('reasons')!r}, not the finding's {RED_REASONS!r}"


def a_green_seal_carries_verdict_green_and_no_reasons():
    ev = _seal("green", "green", [])
    anchor = (ev.get("hollow_anchor") or {}).get(TID) or {}
    assert anchor.get("verdict") == "green", \
        f"a green run sealed with anchor verdict {anchor.get('verdict')!r}, not 'green'"
    assert anchor.get("reasons") == [], \
        f"a green run sealed with reasons {anchor.get('reasons')!r}, not []"


def the_reading_keeps_its_file_to_teeth_shape():
    ev = _seal("shape", "red", RED_REASONS)
    reading = (ev.get("hollow") or {}).get(TID)
    assert reading == {"a/file.py": [_TOOTH]}, \
        f"the sealed reading is {reading!r}, not the finding's file-to-teeth map"
    assert "hollow_anchor" in ev and (ev["hollow_anchor"].get(TID) or {}).get("verdict") == "red", \
        "the verdict did not ride beside the reading"


TEETH = [a_red_seal_carries_its_verdict_and_reasons,
         a_green_seal_carries_verdict_green_and_no_reasons,
         the_reading_keeps_its_file_to_teeth_shape]

if __name__ == "__main__":
    try:
        for fn in TEETH:
            _tooth(fn.__name__, fn)
    finally:
        _SCRATCH.close()
    print(f"{PASS} passed, {FAIL} failed out of {PASS + FAIL}")
    sys.exit(1 if FAIL else 0)
