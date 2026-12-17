"""A proofs-only hollow seal carries the subject reading that earned it.

Charter + why: cairn/devices/tester/intention+why.json
Ticket:        CairnCommons/tickets/0c1ee1b8e6d3-a-proofs-only-seal-carries-its-subject-reading.json
Cites:         8c1999f78ca5 (the plan approves the writes; it does not measure the proof),
               38766e251ed4 (the reading that bore this)

WHAT BORE IT, measured 2026-12-17 on 38766e251ed4. Its hollow run reverted
cairn/devices/tester/reseal.py to before a52f0742edda (640de834797e), and both declared teeth
went red. That reading is ``finding["subject"]["readings"]`` (hollow.measure_subject), and it is
what made the verdict green. But the seal stored only ``{"approved": "plan"}``, and the CLI's
summary printed "0 file(s) measured · 1 skipped". A reader of either one sees a hollow that
measured nothing, and cannot tell this seal from a plan-only one. The record of truth dropped the
measurement that earned it (Law 7).

WHERE IT RIDES: ``evidence.hollow_anchor[<ticket>].subject``, beside the reading and never
inside it, the same as verdict and reasons (af696cbaa7b8). It is written only when a subject
reading exists, the way ``revert_mode`` and ``not_run`` are, so no other seal's anchor changes.

WHAT IS SUBSTITUTED: the bus (a scratch table) and ``hollow.measure`` (a fixed finding, so no
worktree is reverted). The CLI and the store's door (``record_hollow``) are the real ones.

One tooth per outcome:

  1. A proofs-only finding with a subject reading, sealed with --seal, lands
     hollow_anchor[<id>].subject equal to the finding's readings.
  2. The CLI's summary names each subject reading: its file, and the teeth it redded.
  3. A finding with no subject reading lands no subject key on the anchor.

    python3 cairn/devices/tester/proofs/test_a_proofs_only_seal_carries_its_subject_reading.py
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

PROVES = {"0c1ee1b8e6d3": {
    "1": "test_a_proofs_only_seal_carries_its_subject_reading",
    "2": "test_the_summary_names_the_subject_reading",
    "3": "test_a_seal_with_no_subject_reading_carries_no_subject_key",
}}

TID = "testing0c1ee"        # the ticket the fixture finding names: never a live ticket
_TOOTH = "test_nothing_is_nothing"
_SUBJECT = "a/subject.py"
_SCRATCH = contextlib.ExitStack()
READINGS = {_SUBJECT: {"anchor": "6" * 40, "ticket": "testingsubj1",
                       "redded": [_TOOTH], "unran": []}}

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
    comp = scratch_dir(f"testing-0c1ee1b8e6d3-{tag}") / "a_fixture_component"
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
    """Seed the fixture's standing green seal through the store's one door."""
    from cairn.tools.validation_store.validation_store import (
        persist_validation, read_validations, source_fingerprint)
    persist_validation({
        "claim": "fixture proof green",
        "caller": "test_a_proofs_only_seal_carries_its_subject_reading.py",
        "date": "2026-12-17T00:00:00",
        "method": "fixture seal",
        "verdict": "green",
        "evidence": {"source_fingerprint": source_fingerprint(str(proof)),
                     "teeth_green": [_TOOTH]},
        "falsifier": "the fixture's source moves",
        "horizon": "until the fixture's source changes",
    }, proof_path=str(proof))
    assert read_validations(str(proof))[-1].get("verdict") == "green", \
        "the fixture's green seal did not land"


def _finding(proof: Path, subject: dict) -> dict:
    """What hollow.measure returns for an approved proofs-only build: fixed, nothing reverted."""
    return {"ticket": TID, "proofs": [str(proof)], "measured": {}, "unran": {}, "hollow": [],
            "skipped": [{"file": str(proof), "why": "instrument"}],
            "approved": {str(proof): "plan"}, "subject": subject,
            "reasons": [], "commit": "0" * 40, "verdict": "green",
            "anchor_rule": "first-build-commit", "anchor_journal": "0" * 40,
            "anchor_first_build": "1" * 40}


@contextlib.contextmanager
def _wired(finding: dict):
    """The CLI's bus is a scratch table and its measure returns ``finding``."""
    from cairn.devices.cairn.tools.scratch_bus.scratch_bus import scratch_bus
    from cairn.devices.tester import hollow
    from cairn.tools import bus_client
    bus = _SCRATCH.enter_context(scratch_bus("hollow_subject"))
    saved_reach, saved_measure = bus_client.reach, hollow.measure
    bus_client.reach = lambda *_d: bus
    hollow.measure = lambda *_a, **_k: finding
    try:
        yield
    finally:
        bus_client.reach, hollow.measure = saved_reach, saved_measure


def _seal(tag: str, subject: dict) -> tuple[dict, str]:
    """Seal a fixture through ``cairn test --hollow <id> --seal``: (standing evidence, stdout)."""
    from cairn.devices.tester import cli
    from cairn.tools.validation_store.validation_store import read_validations
    proof = _fixture_proof(tag)
    _seal_green(proof)
    out = io.StringIO()
    with _wired(_finding(proof, subject)), contextlib.redirect_stdout(out):
        cli.main(["--hollow", TID, "--seal"])
    return read_validations(str(proof))[-1].get("evidence") or {}, out.getvalue()


def test_a_proofs_only_seal_carries_its_subject_reading():
    ev, _ = _seal("carries", {"readings": READINGS, "answered": None, "reasons": []})
    assert ((ev.get("hollow") or {}).get(TID) or {}), "the approved reading did not land"
    anchor = (ev.get("hollow_anchor") or {}).get(TID) or {}
    assert anchor.get("subject") == READINGS, \
        f"the seal's anchor carries subject {anchor.get('subject')!r}, not the finding's readings"


def test_the_summary_names_the_subject_reading():
    _, out = _seal("summary", {"readings": READINGS, "answered": None, "reasons": []})
    lines = [ln for ln in out.splitlines() if _SUBJECT in ln and "subject" in ln]
    assert lines, f"no summary line names the subject reading of {_SUBJECT}:\n{out}"
    assert any(_TOOTH in ln for ln in lines), \
        f"the subject line does not name the tooth it redded: {lines!r}"


def test_a_seal_with_no_subject_reading_carries_no_subject_key():
    ev, _ = _seal("absent", {})
    anchor = (ev.get("hollow_anchor") or {}).get(TID) or {}
    assert anchor, "the anchor did not land"
    assert "subject" not in anchor, \
        f"a finding with no subject reading sealed subject {anchor.get('subject')!r}"


TEETH = [test_a_proofs_only_seal_carries_its_subject_reading,
         test_the_summary_names_the_subject_reading,
         test_a_seal_with_no_subject_reading_carries_no_subject_key]

if __name__ == "__main__":
    try:
        for fn in TEETH:
            _tooth(fn.__name__, fn)
    finally:
        _SCRATCH.close()
    print(f"{PASS} passed, {FAIL} failed out of {PASS + FAIL}")
    sys.exit(1 if FAIL else 0)
